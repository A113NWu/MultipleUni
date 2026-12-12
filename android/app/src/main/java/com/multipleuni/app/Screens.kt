package com.multipleuni.app

import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.provider.OpenableColumns
import android.widget.Toast
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

private val TAB_LABELS = listOf("动态", "博客", "聊天", "网盘", "联邦", "我的")
private val TAB_ICONS = listOf("◎", "▤", "✳", "☁", "⇄", "◔")
private const val TAB_INBOX = 6

@Composable
fun MainScreen(
    api: ApiClient,
    me: JSONObject,
    onLogout: () -> Unit,
    onChangeServer: (String) -> Unit
) {
    var tab by remember { mutableStateOf(0) }
    var unread by remember { mutableStateOf(0) }
    val context = LocalContext.current
    val permissionLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) {}

    LaunchedEffect(Unit) {
        ensureNotifyChannel(context)
        if (Build.VERSION.SDK_INT >= 33 &&
            context.checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS) !=
            PackageManager.PERMISSION_GRANTED
        ) {
            permissionLauncher.launch(android.Manifest.permission.POST_NOTIFICATIONS)
        }
        var lastId = -1L
        while (true) {
            try {
                val res = withContext(Dispatchers.IO) { api.notifyUnread() }
                val latest = res.optLong("latest_id", 0L)
                unread = res.optInt("unread", 0)
                if (lastId >= 0 && latest > lastId) {
                    val list = withContext(Dispatchers.IO) { api.notifyList() }
                    val items = list.optJSONArray("items")
                    val item = if (items != null && items.length() > 0) items.optJSONObject(0) else null
                    if (item != null && item.optLong("id", 0L) > lastId) {
                        showActivityNotification(
                            context,
                            item.optLong("id", 0L).toInt(),
                            "MultipleUni",
                            item.optString("text", "你有一条新消息")
                        )
                    }
                }
                if (latest > lastId) lastId = latest
            } catch (e: java.util.concurrent.CancellationException) {
                throw e
            } catch (_: Exception) {
            }
            delay(45000)
        }
    }

    val profile = me.optJSONObject("user") ?: me
    val username = profile.optString("name").ifBlank { profile.optString("username") }
        .ifBlank { "成员" }
    val avatar = profile.optString("avatar")

    Column(Modifier.fillMaxSize().background(Bg)) {
        Row(
            Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 8.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Column(Modifier.weight(1f)) {
                Text("MultipleUni", color = TextMain, fontSize = 19.sp, fontWeight = FontWeight.Bold)
                Text(shortServer(api.baseUrl), color = TextMuted, fontSize = 11.sp)
            }
            Box {
                Box(
                    Modifier.size(34.dp)
                        .clip(RoundedCornerShape(10.dp))
                        .background(InputBg)
                        .border(1.dp, Border, RoundedCornerShape(10.dp))
                        .clickable { tab = TAB_INBOX },
                    contentAlignment = Alignment.Center
                ) {
                    Icon(
                        painter = painterResource(R.drawable.ic_bell),
                        contentDescription = "消息中心",
                        tint = TextMuted,
                        modifier = Modifier.size(18.dp)
                    )
                }
                if (unread > 0) {
                    Box(
                        Modifier.align(Alignment.TopEnd)
                            .padding(top = 2.dp, end = 4.dp)
                            .clip(RoundedCornerShape(9.dp))
                            .background(Color(0xFFF2685E))
                            .padding(horizontal = 4.dp, vertical = 1.dp)
                    ) {
                        Text(
                            if (unread > 99) "99+" else unread.toString(),
                            color = Color.White, fontSize = 9.sp, fontWeight = FontWeight.Bold
                        )
                    }
                }
            }
            Spacer(Modifier.width(8.dp))
            Row(
                verticalAlignment = Alignment.CenterVertically,
                modifier = Modifier
                    .clip(RoundedCornerShape(18.dp))
                    .background(Surface)
                    .clickable { tab = 5 }
                    .padding(horizontal = 8.dp, vertical = 4.dp)
            ) {
                RemoteAvatar(avatar, 26.dp, api.baseUrl, username)
                Spacer(Modifier.width(6.dp))
                Text(
                    username, color = TextMain, fontSize = 12.sp,
                    fontWeight = FontWeight.Medium, maxLines = 1,
                    overflow = TextOverflow.Ellipsis
                )
            }
        }
        Box(Modifier.weight(1f)) {
            when (tab) {
                0 -> SocialScreen(api)
                1 -> BlogScreen(api)
                2 -> ChatScreen(api)
                3 -> CloudScreen(api)
                4 -> FederationScreen(api, me) { tab = 2 }
                TAB_INBOX -> InboxScreen(api) { unread = 0 }
                else -> ProfileScreen(api, me, onLogout, onChangeServer)
            }
        }
        NavigationBar(containerColor = Surface) {
            TAB_LABELS.forEachIndexed { index, label ->
                NavigationBarItem(
                    selected = tab == index,
                    onClick = { tab = index },
                    icon = { Text(TAB_ICONS[index], fontSize = 17.sp) },
                    label = { Text(label, fontSize = 11.sp) }
                )
            }
        }
    }
}

@Composable
fun InboxScreen(api: ApiClient, onRead: () -> Unit) {
    var items by remember { mutableStateOf<List<JSONObject>>(emptyList()) }
    var error by remember { mutableStateOf("") }
    var reload by remember { mutableStateOf(0) }

    LaunchedEffect(reload) {
        try {
            val res = withContext(Dispatchers.IO) { api.notifyList() }
            val arr = res.optJSONArray("items") ?: JSONArray()
            val list = ArrayList<JSONObject>()
            for (i in 0 until arr.length()) arr.optJSONObject(i)?.let { list.add(it) }
            items = list
            error = ""
            withContext(Dispatchers.IO) { api.notifyRead() }
            onRead()
        } catch (e: java.util.concurrent.CancellationException) {
            throw e
        } catch (e: Exception) {
            error = e.message ?: "消息加载失败"
        }
    }

    Column(Modifier.fillMaxSize().padding(horizontal = 14.dp, vertical = 10.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text("消息", color = TextMain, fontSize = 17.sp, fontWeight = FontWeight.SemiBold)
                Text("点赞、评论、关注与系统通知", color = TextMuted, fontSize = 11.sp)
            }
            TextButton(onClick = { reload++ }) { Text("刷新", color = TextMuted, fontSize = 12.sp) }
        }
        if (error.isNotBlank()) {
            Spacer(Modifier.height(6.dp))
            Text(error, color = Color(0xFFFF8A8A), fontSize = 11.sp)
        }
        Spacer(Modifier.height(8.dp))
        LazyColumn(Modifier.fillMaxSize()) {
            items(items) { item ->
                val unread = !item.optBoolean("read")
                Row(
                    Modifier.fillMaxWidth().padding(vertical = 5.dp)
                        .clip(RoundedCornerShape(12.dp)).background(Surface)
                        .padding(horizontal = 12.dp, vertical = 11.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(
                        when (item.optString("kind")) {
                            "like" -> "♥"
                            "comment" -> "💬"
                            "follow" -> "＋"
                            else -> "•"
                        },
                        color = if (unread) Accent else TextMuted,
                        fontSize = 15.sp
                    )
                    Spacer(Modifier.width(10.dp))
                    Column(Modifier.weight(1f)) {
                        Text(
                            item.optString("text"), color = TextMain, fontSize = 13.sp,
                            fontWeight = if (unread) FontWeight.SemiBold else FontWeight.Normal
                        )
                        Text(
                            (item.optString("actor") + " · " + timeText(item.optLong("created", 0L))).trim(' ', '·'),
                            color = TextMuted, fontSize = 10.sp
                        )
                    }
                    if (unread) {
                        Box(Modifier.size(7.dp).clip(CircleShape).background(Accent))
                    }
                }
            }
            if (items.isEmpty()) {
                item { Text("还没有消息。收到点赞或评论时会出现在这里。", color = TextMuted, fontSize = 12.sp) }
            }
        }
    }
}

@Composable
fun FederationScreen(api: ApiClient, me: JSONObject, onOpenChat: () -> Unit) {
    val isAdmin = (me.optJSONObject("user") ?: me).optBoolean("is_admin")
    val scope = rememberCoroutineScope()
    val clipboard = LocalClipboardManager.current

    var status by remember { mutableStateOf<JSONObject?>(null) }
    var error by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var showInvite by remember { mutableStateOf(false) }
    var inviteToken by remember { mutableStateOf("") }
    var showJoin by remember { mutableStateOf(false) }
    var joinToken by remember { mutableStateOf("") }
    var shared by remember { mutableStateOf<JSONObject?>(null) }
    var sharedError by remember { mutableStateOf("") }
    var uploadingShared by remember { mutableStateOf(false) }
    var downloading by remember { mutableStateOf("") }
    var uploadTip by remember { mutableStateOf("") }
    val context = LocalContext.current

    val sharedPicker = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri == null) return@rememberLauncherForActivityResult
        scope.launch {
            uploadingShared = true
            uploadTip = ""
            try {
                val name = displayName(context, uri)
                val bytes = withContext(Dispatchers.IO) {
                    context.contentResolver.openInputStream(uri)?.use { it.readBytes() }
                        ?: throw IllegalStateException("无法读取文件")
                }
                if (bytes.size > 50 * 1024 * 1024) throw IllegalStateException("文件超过 50MB")
                withContext(Dispatchers.IO) { api.uploadShared(name, bytes) }
                uploadTip = "已上传 $name"
                shared = withContext(Dispatchers.IO) { api.fedShared() }
            } catch (e: Exception) {
                uploadTip = e.message ?: "上传失败"
            } finally {
                uploadingShared = false
            }
        }
    }

    LaunchedEffect(Unit) {
        while (true) {
            try {
                status = withContext(Dispatchers.IO) { api.fedStatus() }
                error = ""
            } catch (e: java.util.concurrent.CancellationException) {
                throw e
            } catch (e: Exception) {
                error = e.message ?: "联邦连接失败"
            }
            try {
                shared = withContext(Dispatchers.IO) { api.fedShared() }
                sharedError = ""
            } catch (e: java.util.concurrent.CancellationException) {
                throw e
            } catch (e: Exception) {
                shared = null
                sharedError = e.message ?: "共享存储不可用"
            }
            delay(8000)
        }
    }

    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState())
            .padding(horizontal = 14.dp, vertical = 10.dp)
    ) {
        val node = status?.optJSONObject("node")
        val peerCount = status?.optInt("peer_count", 0) ?: 0
        Column(
            Modifier.fillMaxWidth().clip(RoundedCornerShape(14.dp)).background(Surface)
                .padding(14.dp)
        ) {
            Text("联邦节点", color = TextMain, fontSize = 17.sp, fontWeight = FontWeight.SemiBold)
            Spacer(Modifier.height(4.dp))
            Text(
                "节点 ${node?.optString("name") ?: "读取中"} · ${node?.optString("id") ?: ""}",
                color = TextMuted, fontSize = 11.sp
            )
            val relay = status?.optJSONObject("relay")
            Text(
                "已连接 $peerCount 台服务器" +
                    if (relay != null) " · 最快转发 ${relay.optString("name")}" +
                        (relay.optLong("latency_ms", 0L).takeIf { it > 0 }?.let { "（${it}ms）" } ?: "")
                    else "",
                color = if (peerCount > 0) Ok else TextMuted, fontSize = 12.sp
            )
            val peers = status?.optJSONArray("peers") ?: JSONArray()
            if (peers.length() > 0) {
                Spacer(Modifier.height(8.dp))
                Row(
                    Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    for (i in 0 until peers.length()) {
                        val p = peers.optJSONObject(i) ?: continue
                        Row(
                            Modifier.clip(RoundedCornerShape(20.dp)).background(InputBg)
                                .padding(horizontal = 10.dp, vertical = 6.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Box(
                                Modifier.size(7.dp).clip(CircleShape)
                                    .background(if (p.optBoolean("online")) Ok else TextMuted)
                            )
                            Spacer(Modifier.width(6.dp))
                            val latency = p.optLong("latency_ms", 0L)
                            Text(
                                p.optString("name") + " · " + shortServer(p.optString("url")) +
                                    if (latency > 0) " · ${latency}ms" else "",
                                color = TextMuted, fontSize = 11.sp
                            )
                        }
                    }
                }
            }
        }

        if (error.isNotBlank()) {
            Spacer(Modifier.height(6.dp))
            Text(error, color = Color(0xFFFF8A8A), fontSize = 11.sp)
        }

        Spacer(Modifier.height(8.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            if (isAdmin) {
                OutlinedButton(
                    onClick = {
                        scope.launch {
                            try {
                                val res = withContext(Dispatchers.IO) { api.fedInvite() }
                                inviteToken = res.optString("token")
                                showInvite = true
                            } catch (e: Exception) {
                                error = e.message ?: "生成邀请失败"
                            }
                        }
                    }
                ) { Text("生成邀请", fontSize = 12.sp) }
                OutlinedButton(onClick = { showJoin = true }) {
                    Text("加入联邦", fontSize = 12.sp)
                }
            }
            OutlinedButton(
                onClick = {
                    scope.launch {
                        try {
                            withContext(Dispatchers.IO) { api.fedSync() }
                            status = withContext(Dispatchers.IO) { api.fedStatus() }
                        } catch (e: Exception) {
                            error = e.message ?: "同步失败"
                        }
                    }
                }
            ) { Text("同步", fontSize = 12.sp) }
            Button(onClick = onOpenChat) { Text("聊天室", fontSize = 12.sp) }
        }

        Spacer(Modifier.height(14.dp))
        Column(
            Modifier.fillMaxWidth().clip(RoundedCornerShape(14.dp)).background(Surface)
                .padding(14.dp)
        ) {
            Text("联邦聊天已合并", color = TextMain, fontSize = 14.sp, fontWeight = FontWeight.SemiBold)
            Spacer(Modifier.height(4.dp))
            Text(
                "聊天室里的消息会自动发给联邦节点，远端消息也会显示在同一个聊天室，并标注来源服务器。",
                color = TextMuted, fontSize = 12.sp
            )
            Spacer(Modifier.height(8.dp))
            Text(
                "转发规则：优先选择实测延迟最低的在线节点；如果不可达，自动换下一快的节点。",
                color = TextMuted, fontSize = 12.sp
            )
        }

        Spacer(Modifier.height(14.dp))
        Column(
            Modifier.fillMaxWidth().clip(RoundedCornerShape(14.dp)).background(Surface)
                .padding(14.dp)
        ) {
            Text("共享存储", color = TextMain, fontSize = 14.sp, fontWeight = FontWeight.SemiBold)
            val total = shared?.optJSONObject("total")
            if (total != null) {
                Text(
                    "共 ${total.optInt("nodes", 0)} 个节点 · 共享 " +
                        "${total.optInt("shared_files", 0)} 个文件（${fmtBytes(total.optLong("shared_bytes", 0L))}）" +
                        " · 总容量 ${fmtBytes(total.optLong("disk_total", 0L))}" +
                        " · 剩余 ${fmtBytes(total.optLong("disk_free", 0L))}",
                    color = TextMuted, fontSize = 11.sp
                )
            } else {
                Text(
                    sharedError.ifBlank { "正在读取共享存储…" },
                    color = if (sharedError.isBlank()) TextMuted else Color(0xFFFF8A8A),
                    fontSize = 11.sp
                )
            }
            Spacer(Modifier.height(8.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                OutlinedButton(
                    onClick = { sharedPicker.launch(arrayOf("*/*")) },
                    enabled = !uploadingShared
                ) { Text(if (uploadingShared) "上传中…" else "上传到共享目录", fontSize = 12.sp) }
                if (uploadTip.isNotBlank()) {
                    Text(uploadTip, color = TextMuted, fontSize = 11.sp)
                }
            }
            val nodes = shared?.optJSONArray("nodes") ?: JSONArray()
            if (nodes.length() == 0 && shared != null) {
                Spacer(Modifier.height(6.dp))
                Text("还没有可用的共享节点", color = TextMuted, fontSize = 11.sp)
            }
            for (i in 0 until nodes.length()) {
                val group = nodes.optJSONObject(i) ?: continue
                val node = group.optJSONObject("node") ?: JSONObject()
                val stats = group.optJSONObject("stats") ?: JSONObject()
                val files = group.optJSONArray("files") ?: JSONArray()
                Spacer(Modifier.height(10.dp))
                Text(
                    (node.optString("name").ifBlank { node.optString("id") }) +
                        if (group.optBoolean("local")) "（本机）" else "",
                    color = TextMain, fontSize = 12.sp, fontWeight = FontWeight.Medium
                )
                Text(
                    "${files.length()} 个文件 · ${fmtBytes(stats.optLong("shared_bytes", 0L))}" +
                        " · 剩余 ${fmtBytes(stats.optLong("disk_free", 0L))}",
                    color = TextMuted, fontSize = 10.sp
                )
                for (j in 0 until minOf(files.length(), 40)) {
                    val file = files.optJSONObject(j) ?: continue
                    val fname = file.optString("name")
                    Row(
                        Modifier.fillMaxWidth().clickable {
                            if (downloading.isBlank()) {
                                scope.launch {
                                    downloading = fname
                                    try {
                                        var saved: String? = null
                                        withContext(Dispatchers.IO) {
                                            api.downloadTo(
                                                "/fed-storage/${ApiClient.enc(node.optString("id"))}/${ApiClient.enc(fname)}"
                                            ) { input -> saved = saveDownload(context, fname, input) }
                                        }
                                        Toast.makeText(
                                            context,
                                            if (saved != null) "已保存到 $saved" else "保存失败",
                                            Toast.LENGTH_LONG
                                        ).show()
                                    } catch (e: Exception) {
                                        Toast.makeText(context, e.message ?: "下载失败", Toast.LENGTH_SHORT).show()
                                    } finally {
                                        downloading = ""
                                    }
                                }
                            }
                        }.padding(vertical = 8.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text("📄", fontSize = 15.sp)
                        Spacer(Modifier.width(8.dp))
                        Text(
                            fname, color = TextMain, fontSize = 12.sp,
                            maxLines = 1, overflow = TextOverflow.Ellipsis,
                            modifier = Modifier.weight(1f)
                        )
                        Text(
                            if (downloading == fname) "下载中…" else fmtBytes(file.optLong("size", 0L)),
                            color = TextMuted, fontSize = 10.sp
                        )
                    }
                }
                if (files.length() > 40) {
                    Text("仅显示前 40 个文件", color = TextMuted, fontSize = 10.sp)
                }
            }
        }
    }

    if (showInvite) {
        AlertDialog(
            onDismissRequest = { showInvite = false },
            title = { Text("邀请其他服务器") },
            text = {
                Column {
                    Text("把邀请码发给另一位服务器管理员，7 天内有效且只能用一次。", color = TextMuted, fontSize = 12.sp)
                    Spacer(Modifier.height(10.dp))
                    OutlinedTextField(
                        value = inviteToken,
                        onValueChange = {},
                        readOnly = true,
                        modifier = Modifier.fillMaxWidth().heightIn(min = 90.dp)
                    )
                }
            },
            confirmButton = {
                TextButton(onClick = {
                    clipboard.setText(AnnotatedString(inviteToken))
                }) { Text("复制") }
            },
            dismissButton = {
                TextButton(onClick = { showInvite = false }) { Text("关闭") }
            }
        )
    }

    if (showJoin) {
        AlertDialog(
            onDismissRequest = { showJoin = false },
            title = { Text("用邀请码加入联邦") },
            text = {
                Column {
                    Text("粘贴对方服务器生成的邀请码。", color = TextMuted, fontSize = 12.sp)
                    Spacer(Modifier.height(10.dp))
                    OutlinedTextField(
                        value = joinToken,
                        onValueChange = { joinToken = it },
                        modifier = Modifier.fillMaxWidth().heightIn(min = 90.dp),
                        placeholder = { Text("邀请码") }
                    )
                }
            },
            confirmButton = {
                TextButton(onClick = {
                    val token = joinToken.trim()
                    if (token.isEmpty()) return@TextButton
                    scope.launch {
                        busy = true
                        try {
                            withContext(Dispatchers.IO) { api.fedJoin(token) }
                            showJoin = false
                            joinToken = ""
                            status = withContext(Dispatchers.IO) { api.fedStatus() }
                        } catch (e: Exception) {
                            error = e.message ?: "加入失败"
                        } finally {
                            busy = false
                        }
                    }
                }) { Text("加入") }
            },
            dismissButton = {
                TextButton(onClick = { showJoin = false }) { Text("取消") }
            }
        )
    }
}

@Composable
fun ChatScreen(api: ApiClient) {
    val scope = rememberCoroutineScope()
    val listState = rememberLazyListState()
    var messages by remember { mutableStateOf<List<JSONObject>>(emptyList()) }
    var lastId by remember { mutableStateOf(0L) }
    var input by remember { mutableStateOf("") }
    var error by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }

    fun merge(res: JSONObject) {
        val arr = res.optJSONArray("messages") ?: return
        if (arr.length() == 0) return
        val added = ArrayList<JSONObject>()
        for (i in 0 until arr.length()) {
            val item = arr.optJSONObject(i) ?: continue
            added.add(item)
            val id = item.optLong("id", 0L)
            if (id > lastId) lastId = id
        }
        if (added.isNotEmpty()) messages = (messages + added).takeLast(300)
    }

    LaunchedEffect(Unit) {
        while (true) {
            try {
                merge(withContext(Dispatchers.IO) { api.chatMessages(lastId) })
                error = ""
            } catch (e: java.util.concurrent.CancellationException) {
                throw e
            } catch (e: Exception) {
                error = e.message ?: "聊天室连接失败"
            }
            delay(3000)
        }
    }

    LaunchedEffect(messages.size) {
        if (messages.isNotEmpty()) listState.animateScrollToItem(messages.size - 1)
    }

    fun send() {
        val text = input.trim()
        if (text.isEmpty() || busy) return
        busy = true
        scope.launch {
            try {
                withContext(Dispatchers.IO) { api.sendChat(text) }
                input = ""
                merge(withContext(Dispatchers.IO) { api.chatMessages(lastId) })
            } catch (e: Exception) {
                error = e.message ?: "发送失败"
            } finally {
                busy = false
            }
        }
    }

    Column(Modifier.fillMaxSize().padding(horizontal = 14.dp, vertical = 10.dp)) {
        Text("聊天室", color = TextMain, fontSize = 17.sp, fontWeight = FontWeight.SemiBold)
        Text("本机与联邦消息都在这里；远端消息会标注来源服务器。", color = TextMuted, fontSize = 11.sp)
        if (error.isNotBlank()) {
            Spacer(Modifier.height(6.dp))
            Text(error, color = Color(0xFFFF8A8A), fontSize = 11.sp)
        }
        Spacer(Modifier.height(8.dp))
        LazyColumn(state = listState, modifier = Modifier.weight(1f).fillMaxWidth()) {
            items(messages) { msg -> MessageRow(msg, showOrigin = true) }
        }
        Row(
            Modifier.fillMaxWidth().padding(top = 8.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            OutlinedTextField(
                value = input,
                onValueChange = { input = it },
                placeholder = { Text("说点什么…", fontSize = 13.sp) },
                modifier = Modifier.weight(1f),
                maxLines = 3
            )
            Button(onClick = { send() }, enabled = !busy) {
                Text("发送", fontSize = 13.sp)
            }
        }
    }
}

@Composable
private fun MessageRow(msg: JSONObject, showOrigin: Boolean) {
    val text = messageText(msg)
    Column(
        Modifier.fillMaxWidth().padding(vertical = 4.dp)
            .clip(RoundedCornerShape(10.dp)).background(Surface)
            .padding(horizontal = 11.dp, vertical = 8.dp)
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(
                msg.optString("name", "成员"),
                color = Accent, fontSize = 12.sp, fontWeight = FontWeight.SemiBold
            )
            if (showOrigin && msg.optBoolean("remote")) {
                Text(
                    " · 联邦 " + msg.optString("origin_name", "远端"),
                    color = Color(0xFF9FC7FF), fontSize = 10.sp
                )
            }
            Spacer(Modifier.weight(1f))
            Text(timeText(msg.optLong("ts", 0L)), color = TextMuted, fontSize = 10.sp)
        }
        Spacer(Modifier.height(3.dp))
        Text(text, color = TextMain, fontSize = 14.sp)
    }
}

@Composable
fun CloudScreen(api: ApiClient) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var path by remember { mutableStateOf("/") }
    var entries by remember { mutableStateOf<List<JSONObject>>(emptyList()) }
    var quota by remember { mutableStateOf<JSONObject?>(null) }
    var loading by remember { mutableStateOf(false) }
    var uploading by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf("") }
    var reload by remember { mutableStateOf(0) }
    var showMkdir by remember { mutableStateOf(false) }
    var mkdirName by remember { mutableStateOf("") }
    var deleteEntry by remember { mutableStateOf<JSONObject?>(null) }

    LaunchedEffect(path, reload) {
        loading = true
        error = ""
        try {
            val res = withContext(Dispatchers.IO) { api.cloudList(path) }
            path = res.optString("path", path)
            val arr = res.optJSONArray("entries") ?: JSONArray()
            val list = ArrayList<JSONObject>()
            for (i in 0 until arr.length()) arr.optJSONObject(i)?.let { list.add(it) }
            entries = list
            quota = res.optJSONObject("quota")
        } catch (e: Exception) {
            error = e.message ?: "网盘加载失败"
        } finally {
            loading = false
        }
    }

    val picker = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri == null) return@rememberLauncherForActivityResult
        scope.launch {
            uploading = true
            error = ""
            try {
                val name = displayName(context, uri)
                val size = displaySize(context, uri)
                val stream = context.contentResolver.openInputStream(uri)
                if (stream == null) throw IllegalStateException("无法读取文件")
                withContext(Dispatchers.IO) { api.cloudUpload(path, name, stream, size) }
                reload++
            } catch (e: Exception) {
                error = e.message ?: "上传失败"
            } finally {
                uploading = false
            }
        }
    }

    Column(Modifier.fillMaxSize().padding(horizontal = 14.dp, vertical = 10.dp)) {
        Text("我的网盘", color = TextMain, fontSize = 17.sp, fontWeight = FontWeight.SemiBold)
        Text(
            "独立存储在这台服务器上 · " + quotaText(quota),
            color = TextMuted, fontSize = 11.sp
        )
        Spacer(Modifier.height(6.dp))
        Text(path, color = Accent, fontSize = 12.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
        Spacer(Modifier.height(8.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(onClick = { picker.launch(arrayOf("*/*")) }, enabled = !uploading) {
                Text(if (uploading) "上传中…" else "上传", fontSize = 12.sp)
            }
            OutlinedButton(onClick = { showMkdir = true }) { Text("新建文件夹", fontSize = 12.sp) }
            if (path != "/") {
                OutlinedButton(onClick = { path = parentPath(path) }) { Text("上一级", fontSize = 12.sp) }
            }
        }
        if (error.isNotBlank()) {
            Spacer(Modifier.height(6.dp))
            Text(error, color = Color(0xFFFF8A8A), fontSize = 11.sp)
        }
        Spacer(Modifier.height(8.dp))
        if (loading) {
            Box(Modifier.fillMaxWidth().padding(20.dp), contentAlignment = Alignment.Center) {
                CircularProgressIndicator(color = Accent, modifier = Modifier.size(26.dp))
            }
        } else {
            LazyColumn(Modifier.weight(1f).fillMaxWidth()) {
                items(entries) { entry ->
                    val isDir = entry.optBoolean("dir")
                    Row(
                        Modifier.fillMaxWidth().clickable {
                            if (isDir) {
                                path = entry.optString("path", path)
                            } else {
                                val link = entry.optString("download")
                                if (link.isNotBlank()) {
                                    try {
                                        context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(api.downloadUrl(link))))
                                    } catch (_: Exception) {
                                        Toast.makeText(context, "没有可打开该文件的应用", Toast.LENGTH_SHORT).show()
                                    }
                                }
                            }
                        }.padding(vertical = 10.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text(if (isDir) "📁" else "📄", fontSize = 18.sp)
                        Spacer(Modifier.width(10.dp))
                        Column(Modifier.weight(1f)) {
                            Text(
                                entry.optString("name"),
                                color = TextMain, fontSize = 14.sp,
                                maxLines = 1, overflow = TextOverflow.Ellipsis
                            )
                            if (!isDir) {
                                Text(
                                    fmtBytes(entry.optLong("size", 0L)),
                                    color = TextMuted, fontSize = 10.sp
                                )
                            }
                        }
                        TextButton(onClick = { deleteEntry = entry }) {
                            Text("删除", color = Color(0xFFFF8A8A), fontSize = 11.sp)
                        }
                    }
                }
                if (entries.isEmpty()) {
                    item {
                        Text("这里还是空的，上传第一个文件吧。", color = TextMuted, fontSize = 12.sp)
                    }
                }
            }
        }
    }

    if (showMkdir) {
        AlertDialog(
            onDismissRequest = { showMkdir = false },
            title = { Text("新建文件夹") },
            text = {
                OutlinedTextField(
                    value = mkdirName,
                    onValueChange = { mkdirName = it },
                    label = { Text("文件夹名称") },
                    singleLine = true
                )
            },
            confirmButton = {
                TextButton(onClick = {
                    val name = mkdirName.trim()
                    if (name.isEmpty()) return@TextButton
                    scope.launch {
                        try {
                            withContext(Dispatchers.IO) { api.cloudMkdir(path, name) }
                            showMkdir = false
                            mkdirName = ""
                            reload++
                        } catch (e: Exception) {
                            error = e.message ?: "创建失败"
                        }
                    }
                }) { Text("创建") }
            },
            dismissButton = { TextButton(onClick = { showMkdir = false }) { Text("取消") } }
        )
    }

    val target = deleteEntry
    if (target != null) {
        AlertDialog(
            onDismissRequest = { deleteEntry = null },
            title = { Text("删除") },
            text = { Text("确定删除「${target.optString("name")}」吗？") },
            confirmButton = {
                TextButton(onClick = {
                    deleteEntry = null
                    scope.launch {
                        try {
                            withContext(Dispatchers.IO) { api.cloudDelete(target.optString("path")) }
                            reload++
                        } catch (e: Exception) {
                            error = e.message ?: "删除失败"
                        }
                    }
                }) { Text("删除", color = Color(0xFFFF8A8A)) }
            },
            dismissButton = { TextButton(onClick = { deleteEntry = null }) { Text("取消") } }
        )
    }
}

@Composable
fun ProfileScreen(
    api: ApiClient,
    me: JSONObject,
    onLogout: () -> Unit,
    onChangeServer: (String) -> Unit
) {
    val user = me.optJSONObject("user")
    val server = me.optJSONObject("server")
    val quota = me.optJSONObject("quota")
    val federation = me.optJSONObject("federation")
    val node = federation?.optJSONObject("node")
    var showServer by remember { mutableStateOf(false) }
    var serverInput by remember { mutableStateOf(api.baseUrl) }

    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState())
            .padding(horizontal = 18.dp, vertical = 16.dp)
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            RemoteAvatar(
                user?.optString("avatar") ?: "",
                46.dp, api.baseUrl,
                user?.optString("name") ?: "成员"
            )
            Spacer(Modifier.width(12.dp))
            Column {
                Text(
                    user?.optString("name") ?: "成员",
                    color = TextMain, fontSize = 24.sp, fontWeight = FontWeight.Bold
                )
                Text(
                    if (user?.optBoolean("is_admin") == true) "管理员" else "成员",
                    color = Accent, fontSize = 12.sp
                )
            }
        }
        if (!user?.optString("signature").isNullOrBlank()) {
            Spacer(Modifier.height(6.dp))
            Text(user?.optString("signature") ?: "", color = TextMuted, fontSize = 13.sp)
        }

        Spacer(Modifier.height(20.dp))
        InfoCard("服务器", server?.optString("title") ?: "MultipleUni") {
            Text(server?.optString("tagline") ?: "", color = TextMuted, fontSize = 12.sp)
            Text(api.baseUrl, color = TextMuted, fontSize = 12.sp)
        }
        Spacer(Modifier.height(12.dp))
        InfoCard("网盘") {
            Text(quotaText(quota), color = TextMain, fontSize = 14.sp)
            Text("每个服务器独立存储，不与联邦共享文件。", color = TextMuted, fontSize = 12.sp)
        }
        Spacer(Modifier.height(12.dp))
        InfoCard("联邦节点") {
            Text(node?.optString("name") ?: "MultipleUni", color = TextMain, fontSize = 14.sp)
            Text(node?.optString("id") ?: "", color = TextMuted, fontSize = 12.sp)
            Text(
                "已连接 ${federation?.optInt("peer_count", 0) ?: 0} 台服务器",
                color = TextMuted, fontSize = 12.sp
            )
            val relay = federation?.optJSONObject("relay")
            if (relay != null) {
                val ms = relay.optLong("latency_ms", 0L)
                Text(
                    "最快转发：${relay.optString("name")}" + if (ms > 0) "（${ms}ms）" else "",
                    color = TextMuted, fontSize = 12.sp
                )
            }
        }

        Spacer(Modifier.height(24.dp))
        OutlinedButton(onClick = { showServer = true }, modifier = Modifier.fillMaxWidth()) {
            Text("切换服务器地址")
        }
        Spacer(Modifier.height(10.dp))
        Button(onClick = onLogout, modifier = Modifier.fillMaxWidth()) {
            Text("退出登录")
        }
    }

    if (showServer) {
        AlertDialog(
            onDismissRequest = { showServer = false },
            title = { Text("服务器地址") },
            text = {
                OutlinedTextField(
                    value = serverInput,
                    onValueChange = { serverInput = it },
                    label = { Text("http://192.168.1.10:8081") },
                    singleLine = true
                )
            },
            confirmButton = {
                TextButton(onClick = {
                    val url = api.normalize(serverInput)
                    if (url.isNotEmpty()) {
                        showServer = false
                        onChangeServer(url)
                    }
                }) { Text("保存") }
            },
            dismissButton = { TextButton(onClick = { showServer = false }) { Text("取消") } }
        )
    }
}

@Composable
private fun InfoCard(title: String, value: String? = null, content: @Composable () -> Unit) {
    Column(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(14.dp)).background(Surface)
            .padding(14.dp)
    ) {
        Text(title, color = TextMuted, fontSize = 11.sp)
        if (value != null) {
            Spacer(Modifier.height(4.dp))
            Text(value, color = TextMain, fontSize = 16.sp, fontWeight = FontWeight.SemiBold)
        }
        Spacer(Modifier.height(6.dp))
        content()
    }
}

@Composable
fun SocialScreen(api: ApiClient) {
    val scope = rememberCoroutineScope()
    var posts by remember { mutableStateOf<List<JSONObject>>(emptyList()) }
    var input by remember { mutableStateOf("") }
    var error by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var reload by remember { mutableStateOf(0) }

    LaunchedEffect(reload) {
        try {
            val res = withContext(Dispatchers.IO) { api.socialFeed() }
            val arr = res.optJSONArray("posts") ?: JSONArray()
            val list = ArrayList<JSONObject>()
            for (i in 0 until arr.length()) arr.optJSONObject(i)?.let { list.add(it) }
            posts = list
            error = ""
        } catch (e: java.util.concurrent.CancellationException) {
            throw e
        } catch (e: Exception) {
            error = e.message ?: "动态加载失败"
        }
    }

    fun send() {
        val text = input.trim()
        if (text.isEmpty() || busy) return
        busy = true
        scope.launch {
            try {
                withContext(Dispatchers.IO) { api.socialPost(text) }
                input = ""
                reload++
            } catch (e: Exception) {
                error = e.message ?: "发布失败"
            } finally {
                busy = false
            }
        }
    }

    fun like(post: JSONObject) {
        val id = post.optLong("id", 0L)
        if (id <= 0) return
        scope.launch {
            try {
                withContext(Dispatchers.IO) { api.socialLike(id) }
                reload++
            } catch (_: Exception) {
            }
        }
    }

    Column(Modifier.fillMaxSize().padding(horizontal = 14.dp, vertical = 10.dp)) {
        Text("社交动态", color = TextMain, fontSize = 17.sp, fontWeight = FontWeight.SemiBold)
        Text("Markdown 帖子 · 点赞；向下滚动查看大家的近况。", color = TextMuted, fontSize = 11.sp)
        if (error.isNotBlank()) {
            Spacer(Modifier.height(6.dp))
            Text(error, color = Color(0xFFFF8A8A), fontSize = 11.sp)
        }
        Spacer(Modifier.height(8.dp))
        Row(
            Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            OutlinedTextField(
                value = input,
                onValueChange = { input = it },
                placeholder = { Text("说点什么…", fontSize = 13.sp) },
                modifier = Modifier.weight(1f),
                maxLines = 3
            )
            Button(onClick = { send() }, enabled = !busy) {
                Text("发布", fontSize = 13.sp)
            }
        }
        Spacer(Modifier.height(8.dp))
        LazyColumn(Modifier.weight(1f).fillMaxWidth()) {
            items(posts) { post ->
                Column(
                    Modifier.fillMaxWidth().padding(vertical = 5.dp)
                        .clip(RoundedCornerShape(12.dp)).background(Surface)
                        .padding(horizontal = 12.dp, vertical = 10.dp)
                ) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(
                            post.optString("username", "成员"),
                            color = Accent, fontSize = 12.sp, fontWeight = FontWeight.SemiBold
                        )
                        if (post.optBoolean("is_ai")) {
                            Text(" · AI", color = Ok, fontSize = 10.sp)
                        }
                        Spacer(Modifier.weight(1f))
                        Text(timeText(post.optLong("created", 0L)), color = TextMuted, fontSize = 10.sp)
                    }
                    val body = post.optString("md")
                    if (body.isNotBlank()) {
                        Spacer(Modifier.height(4.dp))
                        MarkdownText(body, baseSize = 14.sp, baseUrl = api.baseUrl)
                    }
                    Spacer(Modifier.height(6.dp))
                    TextButton(onClick = { like(post) }) {
                        Text(
                            (if (post.optBoolean("liked")) "♥ " else "♡ ") +
                                post.optInt("like_count", 0) + " 赞",
                            color = if (post.optBoolean("liked")) Accent else TextMuted,
                            fontSize = 11.sp
                        )
                    }
                }
            }
            if (posts.isEmpty()) {
                item { Text("还没有动态，来发布第一条吧。", color = TextMuted, fontSize = 12.sp) }
            }
        }
    }
}

@Composable
fun BlogScreen(api: ApiClient) {
    val scope = rememberCoroutineScope()
    var view by remember { mutableStateOf("list") }
    var posts by remember { mutableStateOf<List<JSONObject>>(emptyList()) }
    var current by remember { mutableStateOf<JSONObject?>(null) }
    var title by remember { mutableStateOf("") }
    var md by remember { mutableStateOf("") }
    var error by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var reload by remember { mutableStateOf(0) }

    LaunchedEffect(reload) {
        try {
            val res = withContext(Dispatchers.IO) { api.blogList() }
            val arr = res.optJSONArray("posts") ?: JSONArray()
            val list = ArrayList<JSONObject>()
            for (i in 0 until arr.length()) arr.optJSONObject(i)?.let { list.add(it) }
            posts = list
            error = ""
        } catch (e: java.util.concurrent.CancellationException) {
            throw e
        } catch (e: Exception) {
            error = e.message ?: "博客加载失败"
        }
    }

    fun open(id: Long) {
        scope.launch {
            try {
                val res = withContext(Dispatchers.IO) { api.blogGet(id) }
                current = res.optJSONObject("post")
                view = "detail"
            } catch (e: Exception) {
                error = e.message ?: "文章加载失败"
            }
        }
    }

    fun publish() {
        val t = title.trim()
        val body = md.trim()
        if (t.isEmpty() || body.isEmpty() || busy) return
        busy = true
        scope.launch {
            try {
                val res = withContext(Dispatchers.IO) { api.blogSave(t, body) }
                val id = res.optLong("id", 0L)
                title = ""
                md = ""
                reload++
                if (id > 0) open(id) else view = "list"
            } catch (e: Exception) {
                error = e.message ?: "发布失败"
            } finally {
                busy = false
            }
        }
    }

    Column(Modifier.fillMaxSize().padding(horizontal = 14.dp, vertical = 10.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text(
                    when (view) {
                        "detail" -> current?.optString("title") ?: "文章"
                        "compose" -> "写文章"
                        else -> "博客"
                    },
                    color = TextMain, fontSize = 17.sp, fontWeight = FontWeight.SemiBold,
                    maxLines = 1, overflow = TextOverflow.Ellipsis
                )
                Text(
                    if (view == "list") "Markdown 长文 · 封面 · 附件" else "支持 Markdown 与链接渲染",
                    color = TextMuted, fontSize = 11.sp
                )
            }
            if (view == "list") {
                Button(onClick = { view = "compose" }) { Text("写文章", fontSize = 12.sp) }
            } else {
                TextButton(onClick = { view = "list"; current = null }) { Text("返回", color = TextMuted) }
            }
        }
        if (error.isNotBlank()) {
            Spacer(Modifier.height(6.dp))
            Text(error, color = Color(0xFFFF8A8A), fontSize = 11.sp)
        }
        Spacer(Modifier.height(8.dp))
        when (view) {
            "compose" -> Column(
                Modifier.fillMaxSize().verticalScroll(rememberScrollState())
            ) {
                OutlinedTextField(
                    value = title, onValueChange = { title = it },
                    label = { Text("标题") }, singleLine = true,
                    modifier = Modifier.fillMaxWidth()
                )
                Spacer(Modifier.height(10.dp))
                OutlinedTextField(
                    value = md, onValueChange = { md = it },
                    label = { Text("正文（Markdown）") },
                    modifier = Modifier.fillMaxWidth().heightIn(min = 280.dp)
                )
                Spacer(Modifier.height(12.dp))
                Button(onClick = { publish() }, enabled = !busy, modifier = Modifier.fillMaxWidth()) {
                    Text(if (busy) "发布中…" else "发布文章", fontSize = 14.sp)
                }
            }
            "detail" -> Column(
                Modifier.fillMaxSize().verticalScroll(rememberScrollState())
            ) {
                val p = current
                if (p != null) {
                    Text(p.optString("title"), color = TextMain, fontSize = 22.sp, fontWeight = FontWeight.Bold)
                    Spacer(Modifier.height(4.dp))
                    Text(
                        p.optString("username") + " · " + p.optInt("views", 0) + " 次阅读",
                        color = TextMuted, fontSize = 11.sp
                    )
                    Spacer(Modifier.height(12.dp))
                    MarkdownText(p.optString("md"), baseSize = 14.sp, baseUrl = api.baseUrl)
                }
            }
            else -> LazyColumn(Modifier.fillMaxSize()) {
                items(posts) { p ->
                    Column(
                        Modifier.fillMaxWidth().padding(vertical = 5.dp)
                            .clip(RoundedCornerShape(12.dp)).background(Surface)
                            .clickable { open(p.optLong("id", 0L)) }
                            .padding(horizontal = 14.dp, vertical = 13.dp)
                    ) {
                        Text(
                            p.optString("title", "无标题"), color = TextMain,
                            fontSize = 16.sp, fontWeight = FontWeight.SemiBold,
                            maxLines = 2, overflow = TextOverflow.Ellipsis
                        )
                        if (!p.optString("excerpt").isNullOrBlank()) {
                            Spacer(Modifier.height(4.dp))
                            Text(
                                p.optString("excerpt"), color = TextMuted, fontSize = 12.sp,
                                maxLines = 2, overflow = TextOverflow.Ellipsis
                            )
                        }
                        Spacer(Modifier.height(6.dp))
                        Text(
                            p.optString("username") + " · " + p.optInt("views", 0) + " 次阅读",
                            color = TextMuted, fontSize = 10.sp
                        )
                    }
                }
                if (posts.isEmpty()) {
                    item { Text("还没有文章，点击右上角写第一篇。", color = TextMuted, fontSize = 12.sp) }
                }
            }
        }
    }
}

private fun messageText(msg: JSONObject): String {
    val text = msg.optString("text")
    if (text.isNotBlank()) return text
    return when (msg.optString("type")) {
        "image" -> "[图片]"
        "file" -> "[文件]"
        else -> ""
    }
}

private fun timeText(ts: Long): String {
    if (ts <= 0) return ""
    return SimpleDateFormat("HH:mm", Locale.getDefault()).format(Date(ts * 1000))
}

private fun shortServer(url: String): String =
    url.removePrefix("https://").removePrefix("http://").trimEnd('/')

private fun fmtBytes(value: Long): String {
    var n = value.toDouble()
    for (unit in listOf("B", "KB", "MB", "GB")) {
        if (n < 1024 || unit == "GB") {
            return if (unit == "B" || unit == "KB") "${n.toInt()} $unit"
            else java.lang.String.format(Locale.US, "%.1f %s", n, unit)
        }
        n /= 1024
    }
    return "$value B"
}

private fun quotaText(quota: JSONObject?): String {
    if (quota == null) return "容量未知"
    val used = quota.optLong("used", 0L)
    val limit = quota.optLong("limit", 0L)
    return if (limit <= 0) "已用 ${fmtBytes(used)}" else "已用 ${fmtBytes(used)} / ${fmtBytes(limit)}"
}

private fun parentPath(path: String): String {
    val idx = path.trimEnd('/').lastIndexOf('/')
    return if (idx <= 0) "/" else path.trimEnd('/').substring(0, idx)
}

private fun displayName(context: android.content.Context, uri: Uri): String {
    var name = "upload.bin"
    context.contentResolver.query(uri, null, null, null, null)?.use { cursor ->
        val idx = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME)
        if (idx >= 0 && cursor.moveToFirst()) name = cursor.getString(idx) ?: name
    }
    return name
}

private fun displaySize(context: android.content.Context, uri: Uri): Long {
    context.contentResolver.query(uri, arrayOf(OpenableColumns.SIZE), null, null, null)?.use { cursor ->
        val idx = cursor.getColumnIndex(OpenableColumns.SIZE)
        if (idx >= 0 && cursor.moveToFirst() && !cursor.isNull(idx)) return cursor.getLong(idx)
    }
    return -1L
}

private fun saveDownload(
    context: android.content.Context,
    name: String,
    input: java.io.InputStream
): String? {
    val safe = name.substringAfterLast('/').ifBlank { "download.bin" }
    return try {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            val values = android.content.ContentValues().apply {
                put(android.provider.MediaStore.MediaColumns.DISPLAY_NAME, safe)
                put(android.provider.MediaStore.MediaColumns.MIME_TYPE, "application/octet-stream")
                put(
                    android.provider.MediaStore.MediaColumns.RELATIVE_PATH,
                    android.os.Environment.DIRECTORY_DOWNLOADS
                )
                put(android.provider.MediaStore.MediaColumns.IS_PENDING, 1)
            }
            val uri = context.contentResolver
                .insert(android.provider.MediaStore.Downloads.EXTERNAL_CONTENT_URI, values) ?: return null
            context.contentResolver.openOutputStream(uri)?.use { out -> input.copyTo(out) } ?: return null
            values.clear()
            values.put(android.provider.MediaStore.MediaColumns.IS_PENDING, 0)
            context.contentResolver.update(uri, values, null, null)
            "下载/" + safe
        } else {
            val dir = context.getExternalFilesDir(android.os.Environment.DIRECTORY_DOWNLOADS)
                ?: context.filesDir
            if (!dir.exists()) dir.mkdirs()
            val file = java.io.File(dir, safe)
            file.outputStream().use { out -> input.copyTo(out) }
            file.absolutePath
        }
    } catch (_: Exception) {
        null
    }
}
