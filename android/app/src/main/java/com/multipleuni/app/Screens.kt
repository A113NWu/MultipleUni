package com.multipleuni.app

import android.content.Intent
import android.net.Uri
import android.provider.OpenableColumns
import android.widget.Toast
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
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

private val TAB_LABELS = listOf("联邦", "聊天", "网盘", "我的")
private val TAB_ICONS = listOf("⇄", "✳", "☁", "◔")

@Composable
fun MainScreen(
    api: ApiClient,
    me: JSONObject,
    onLogout: () -> Unit,
    onChangeServer: (String) -> Unit
) {
    var tab by remember { mutableStateOf(0) }
    Column(Modifier.fillMaxSize().background(Bg)) {
        Row(
            Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 10.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Column(Modifier.weight(1f)) {
                Text("MultipleUni", color = TextMain, fontSize = 20.sp, fontWeight = FontWeight.Bold)
                Text(shortServer(api.baseUrl), color = TextMuted, fontSize = 11.sp)
            }
            TextButton(onClick = onLogout) { Text("退出", color = TextMuted, fontSize = 13.sp) }
        }
        Box(Modifier.weight(1f)) {
            when (tab) {
                0 -> FederationScreen(api, me)
                1 -> ChatScreen(api)
                2 -> CloudScreen(api)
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
fun FederationScreen(api: ApiClient, me: JSONObject) {
    val isAdmin = me.optBoolean("is_admin")
    val scope = rememberCoroutineScope()
    val clipboard = LocalClipboardManager.current
    val listState = rememberLazyListState()

    var status by remember { mutableStateOf<JSONObject?>(null) }
    var messages by remember { mutableStateOf<List<JSONObject>>(emptyList()) }
    var lastId by remember { mutableStateOf(0L) }
    var input by remember { mutableStateOf("") }
    var error by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var showInvite by remember { mutableStateOf(false) }
    var inviteToken by remember { mutableStateOf("") }
    var showJoin by remember { mutableStateOf(false) }
    var joinToken by remember { mutableStateOf("") }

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
                status = withContext(Dispatchers.IO) { api.fedStatus() }
                merge(withContext(Dispatchers.IO) { api.fedMessages(lastId) })
                error = ""
            } catch (e: java.util.concurrent.CancellationException) {
                throw e
            } catch (e: Exception) {
                error = e.message ?: "联邦连接失败"
            }
            delay(3500)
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
                withContext(Dispatchers.IO) { api.fedSend(text) }
                input = ""
                merge(withContext(Dispatchers.IO) { api.fedMessages(lastId) })
            } catch (e: Exception) {
                error = e.message ?: "发送失败"
            } finally {
                busy = false
            }
        }
    }

    Column(Modifier.fillMaxSize().padding(horizontal = 14.dp, vertical = 10.dp)) {
        val node = status?.optJSONObject("node")
        val peerCount = status?.optInt("peer_count", 0) ?: 0
        Column(
            Modifier.fillMaxWidth().clip(RoundedCornerShape(14.dp)).background(Surface)
                .padding(14.dp)
        ) {
            Text("联邦大厅", color = TextMain, fontSize = 17.sp, fontWeight = FontWeight.SemiBold)
            Spacer(Modifier.height(4.dp))
            Text(
                "节点 ${node?.optString("name") ?: "读取中"} · ${node?.optString("id") ?: ""}",
                color = TextMuted, fontSize = 11.sp
            )
            Text(
                "已连接 $peerCount 台服务器",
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
                            Text(
                                p.optString("name") + " · " + shortServer(p.optString("url")),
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
                            merge(withContext(Dispatchers.IO) { api.fedMessages(lastId) })
                        } catch (e: Exception) {
                            error = e.message ?: "同步失败"
                        }
                    }
                }
            ) { Text("同步", fontSize = 12.sp) }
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
                placeholder = { Text("对联邦里的所有人说点什么…", fontSize = 13.sp) },
                modifier = Modifier.weight(1f),
                maxLines = 3
            )
            Button(onClick = { send() }, enabled = !busy) {
                Text("发送", fontSize = 13.sp)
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
                            merge(withContext(Dispatchers.IO) { api.fedMessages(lastId) })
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
        Text("本服务器聊天室", color = TextMain, fontSize = 17.sp, fontWeight = FontWeight.SemiBold)
        Text("只属于这台服务器，不会进入联邦大厅。", color = TextMuted, fontSize = 11.sp)
        if (error.isNotBlank()) {
            Spacer(Modifier.height(6.dp))
            Text(error, color = Color(0xFFFF8A8A), fontSize = 11.sp)
        }
        Spacer(Modifier.height(8.dp))
        LazyColumn(state = listState, modifier = Modifier.weight(1f).fillMaxWidth()) {
            items(messages) { msg -> MessageRow(msg, showOrigin = false) }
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
            if (showOrigin) {
                Text(
                    " · " + msg.optString("origin_name", "本机"),
                    color = TextMuted, fontSize = 10.sp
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
        Text(
            user?.optString("name") ?: "成员",
            color = TextMain, fontSize = 24.sp, fontWeight = FontWeight.Bold
        )
        Text(
            if (user?.optBoolean("is_admin") == true) "管理员" else "成员",
            color = Accent, fontSize = 12.sp
        )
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
