package com.multipleuni.app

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
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject

// ---------------- 联邦 ----------------

@Composable
fun FederationScreen(api: ApiClient, me: JSONObject, onOpenChat: () -> Unit) {
    val isAdmin = (me.optJSONObject("user") ?: me).optBoolean("is_admin")
    val scope = rememberCoroutineScope()
    val clipboard = LocalClipboardManager.current
    val context = LocalContext.current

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

    val sharedPicker = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri == null) return@rememberLauncherForActivityResult
        scope.launch {
            uploadingShared = true
            uploadTip = ""
            try {
                val name = displayName(context, uri)
                val bytes = withContext(Dispatchers.IO) { readUriBytes(context, uri) }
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
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                error = e.message ?: "联邦连接失败"
            }
            try {
                shared = withContext(Dispatchers.IO) { api.fedShared() }
                sharedError = ""
            } catch (e: CancellationException) {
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
        ScreenHeader("联邦", "多服务器联邦网络与共享存储")
        val node = status?.optJSONObject("node")
        val peerCount = status?.optInt("peer_count", 0) ?: 0
        CardBox(padding = 14.dp) {
            Text("联邦节点", color = TextMain, fontSize = 16.sp, fontWeight = FontWeight.SemiBold)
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
                                .border(1.dp, Border, RoundedCornerShape(20.dp))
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
            ErrorLine(error)
        }

        Spacer(Modifier.height(10.dp))
        Row(
            Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            if (isAdmin) {
                AppOutlinedButton(
                    text = "生成邀请",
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
                )
                AppOutlinedButton(text = "加入联邦", onClick = { showJoin = true })
            }
            AppOutlinedButton(
                text = "同步",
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
            )
            AppButton(text = "聊天室", onClick = onOpenChat)
        }

        Spacer(Modifier.height(14.dp))
        CardBox(padding = 14.dp) {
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
        CardBox(padding = 14.dp) {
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
                    color = if (sharedError.isBlank()) TextMuted else Danger,
                    fontSize = 11.sp
                )
            }
            Spacer(Modifier.height(8.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                AppOutlinedButton(
                    text = if (uploadingShared) "上传中…" else "上传到共享目录",
                    onClick = { sharedPicker.launch(arrayOf("*/*")) },
                    enabled = !uploadingShared
                )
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
                val nodeObj = group.optJSONObject("node") ?: JSONObject()
                val stats = group.optJSONObject("stats") ?: JSONObject()
                val files = group.optJSONArray("files") ?: JSONArray()
                Spacer(Modifier.height(10.dp))
                Text(
                    (nodeObj.optString("name").ifBlank { nodeObj.optString("id") }) +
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
                                                "/fed-storage/${ApiClient.enc(nodeObj.optString("id"))}/${ApiClient.enc(fname)}"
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
        Spacer(Modifier.height(20.dp))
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

// ---------------- 聊天室 ----------------

@Composable
fun ChatScreen(api: ApiClient, me: JSONObject) {
    val scope = rememberCoroutineScope()
    val context = LocalContext.current
    val listState = rememberLazyListState()
    val profile = me.optJSONObject("user") ?: me
    val isAdmin = profile.optBoolean("is_admin")

    var messages by remember { mutableStateOf<List<JSONObject>>(emptyList()) }
    var lastId by remember { mutableStateOf(0L) }
    var input by remember { mutableStateOf("") }
    var error by remember { mutableStateOf("") }
    var info by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var uploading by remember { mutableStateOf(false) }
    var aiBusy by remember { mutableStateOf(false) }
    var deletingId by remember { mutableStateOf(0L) }

    fun merge(res: JSONObject) {
        val arr = res.optJSONArray("messages") ?: return
        if (arr.length() == 0) return
        val existing = messages.map { it.optLong("id", 0L) }.toSet()
        val added = ArrayList<JSONObject>()
        for (i in 0 until arr.length()) {
            val item = arr.optJSONObject(i) ?: continue
            val id = item.optLong("id", 0L)
            if (id > lastId) lastId = id
            if (id !in existing) added.add(item)
        }
        if (added.isNotEmpty()) messages = (messages + added).takeLast(300)
    }

    LaunchedEffect(Unit) {
        while (true) {
            try {
                merge(withContext(Dispatchers.IO) { api.chatMessages(lastId) })
                error = ""
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                error = e.message ?: "聊天室连接失败"
            }
            delay(3000)
        }
    }

    val lastMessageId = messages.lastOrNull()?.optLong("id", 0L) ?: 0L
    LaunchedEffect(lastMessageId) {
        if (messages.isNotEmpty()) {
            listState.animateScrollToItem(messages.size - 1)
        }
    }

    val picker = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri == null) return@rememberLauncherForActivityResult
        scope.launch {
            uploading = true
            error = ""
            info = ""
            try {
                val name = displayName(context, uri)
                val mime = mimeOf(context, uri, name)
                val bytes = withContext(Dispatchers.IO) { readUriBytes(context, uri) }
                if (bytes.size > 25 * 1024 * 1024) throw IllegalStateException("文件超过 25MB")
                val meta = withContext(Dispatchers.IO) { api.chatUpload(bytes, name, mime) }
                val kind = meta.optString("kind")
                val type = if (kind == "image" || mime.startsWith("image/")) "image" else "file"
                withContext(Dispatchers.IO) { api.chatSend("", type, meta) }
                merge(withContext(Dispatchers.IO) { api.chatMessages(lastId) })
            } catch (e: Exception) {
                error = e.message ?: "发送失败"
            } finally {
                uploading = false
            }
        }
    }

    fun send() {
        val text = input.trim()
        if (text.isEmpty() || busy) return
        busy = true
        error = ""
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

    fun callAi() {
        if (aiBusy) return
        aiBusy = true
        error = ""
        info = ""
        scope.launch {
            try {
                val res = withContext(Dispatchers.IO) { api.chatAi() }
                if (res.optBoolean("ok")) {
                    info = "已呼叫 Aize，回复稍后出现在聊天室。"
                } else {
                    error = "Aize 暂时无法回应"
                }
            } catch (e: Exception) {
                error = e.message ?: "呼叫 Aize 失败"
            } finally {
                aiBusy = false
            }
        }
    }

    fun deleteMessage(msg: JSONObject) {
        val id = msg.optLong("id", 0L)
        if (id <= 0 || deletingId != 0L) return
        deletingId = id
        error = ""
        scope.launch {
            try {
                withContext(Dispatchers.IO) { api.chatDelete(id) }
                messages = messages.filter { it.optLong("id", 0L) != id }
            } catch (e: Exception) {
                error = e.message ?: "删除失败"
            } finally {
                deletingId = 0L
            }
        }
    }

    Column(Modifier.fillMaxSize().padding(horizontal = 14.dp, vertical = 10.dp)) {
        ScreenHeader("聊天室", "本机与联邦消息都在这里；远端消息会标注来源服务器")
        ErrorLine(error)
        NoticeLine(info)
        if (uploading) {
            Text("附件上传中…", color = TextMuted, fontSize = 11.sp)
        }
        Spacer(Modifier.height(6.dp))
        LazyColumn(
            state = listState,
            modifier = Modifier.weight(1f).fillMaxWidth(),
            verticalArrangement = Arrangement.spacedBy(6.dp)
        ) {
            items(messages, key = { "chat-${it.optLong("id", 0L)}" }) { msg ->
                MessageRow(
                    api = api,
                    msg = msg,
                    isAdmin = isAdmin,
                    deleting = deletingId == msg.optLong("id", 0L),
                    onDelete = { deleteMessage(msg) }
                )
            }
            if (messages.isEmpty()) {
                item { EmptyHint("还没有消息，来说第一句吧。") }
            }
        }
        Spacer(Modifier.height(6.dp))
        Row(
            Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            AppOutlinedButton(
                text = if (uploading) "上传中…" else "＋ 图片/文件",
                onClick = { picker.launch(arrayOf("*/*")) },
                enabled = !uploading
            )
            AppOutlinedButton(
                text = if (aiBusy) "呼叫中…" else "呼叫 Aize",
                onClick = { callAi() },
                enabled = !aiBusy,
                contentColor = Accent
            )
        }
        Spacer(Modifier.height(6.dp))
        Row(
            Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.Bottom,
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            OutlinedTextField(
                value = input,
                onValueChange = { input = it },
                placeholder = { Text("说点什么…", fontSize = 13.sp) },
                modifier = Modifier.weight(1f),
                maxLines = 3
            )
            AppButton(
                text = "发送",
                onClick = { send() },
                enabled = input.isNotBlank() && !busy,
                loading = busy
            )
        }
    }
}

@Composable
private fun MessageRow(
    api: ApiClient,
    msg: JSONObject,
    isAdmin: Boolean,
    deleting: Boolean,
    onDelete: () -> Unit
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val name = msg.optString("name", "成员")
    val role = msg.optString("role")
    val type = msg.optString("type")
    val file = msg.optJSONObject("file")
    val text = msg.optString("text")

    Column(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp)).background(Surface)
            .border(1.dp, Border, RoundedCornerShape(12.dp))
            .padding(horizontal = 11.dp, vertical = 9.dp)
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            RemoteAvatar(msg.optString("avatar"), 26.dp, api.baseUrl, name)
            Spacer(Modifier.width(6.dp))
            Text(
                name,
                color = if (role == "ai") Ok else Accent,
                fontSize = 12.sp, fontWeight = FontWeight.SemiBold,
                maxLines = 1, overflow = TextOverflow.Ellipsis
            )
            val title = msg.optString("title")
            if (title.isNotBlank()) {
                Spacer(Modifier.width(5.dp))
                StatePill(title, Warn)
            }
            if (role == "ai") {
                Spacer(Modifier.width(5.dp))
                StatePill("AI", Ok)
            } else if (role == "admin") {
                Spacer(Modifier.width(5.dp))
                StatePill("管理员", Accent)
            }
            if (msg.optBoolean("remote")) {
                Spacer(Modifier.width(4.dp))
                Text(
                    "· 联邦 " + msg.optString("origin_name", "远端"),
                    color = Color(0xFF9FC7FF), fontSize = 10.sp,
                    maxLines = 1, overflow = TextOverflow.Ellipsis
                )
            }
            Spacer(Modifier.weight(1f))
            Text(
                timeText(msg.optLong("ts", msg.optLong("created", 0L))),
                color = TextMuted, fontSize = 10.sp
            )
        }
        Spacer(Modifier.height(4.dp))
        val fileUrl = file?.optString("url") ?: ""
        if (type == "image" || (file != null && file.optString("kind") == "image")) {
            if (fileUrl.isNotBlank()) {
                RemoteImage(fileUrl, baseUrl = api.baseUrl)
            }
            if (text.isNotBlank()) {
                Spacer(Modifier.height(4.dp))
                Text(text, color = TextMain, fontSize = 14.sp)
            }
        } else if (file != null) {
            val fname = file.optString("name", "文件")
            val size = file.optLong("size", 0L)
            val rowModifier = Modifier.fillMaxWidth().clip(RoundedCornerShape(10.dp))
                .background(InputBg).border(1.dp, Border, RoundedCornerShape(10.dp))
            val clickableModifier = if (fileUrl.isNotBlank() && !deleting) {
                rowModifier.clickable {
                    scope.launch {
                        try {
                            var saved: String? = null
                            withContext(Dispatchers.IO) {
                                api.downloadTo(fileUrl) { input -> saved = saveDownload(context, fname, input) }
                            }
                            Toast.makeText(
                                context,
                                if (saved != null) "已保存到 $saved" else "保存失败",
                                Toast.LENGTH_LONG
                            ).show()
                        } catch (e: Exception) {
                            Toast.makeText(context, e.message ?: "下载失败", Toast.LENGTH_SHORT).show()
                        }
                    }
                }
            } else rowModifier
            Row(
                clickableModifier.padding(horizontal = 10.dp, vertical = 8.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text("📄", fontSize = 15.sp)
                Spacer(Modifier.width(8.dp))
                Column(Modifier.weight(1f)) {
                    Text(
                        fname, color = TextMain, fontSize = 12.sp,
                        maxLines = 1, overflow = TextOverflow.Ellipsis
                    )
                    Text("点击保存 · " + fmtBytes(size), color = TextMuted, fontSize = 10.sp)
                }
            }
            if (text.isNotBlank()) {
                Spacer(Modifier.height(4.dp))
                Text(text, color = TextMain, fontSize = 13.sp)
            }
        } else if (text.isNotBlank()) {
            Text(text, color = TextMain, fontSize = 14.sp, lineHeight = 20.sp)
        }
        if (isAdmin) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
                val delModifier = if (!deleting) Modifier.clickable { onDelete() } else Modifier
                Text(
                    if (deleting) "删除中…" else "删除",
                    color = Danger, fontSize = 10.sp,
                    modifier = delModifier.padding(4.dp)
                )
            }
        }
    }
}

// ---------------- 云盘 ----------------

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
    var renameEntry by remember { mutableStateOf<JSONObject?>(null) }
    var renameName by remember { mutableStateOf("") }

    LaunchedEffect(path, reload) {
        loading = true
        error = ""
        try {
            val res = withContext(Dispatchers.IO) { api.cloudList(path) }
            path = res.optString("path", path)
            entries = jsonArray(res, "entries")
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
        ScreenHeader("我的网盘", "独立存储在这台服务器上 · " + quotaText(quota))
        Spacer(Modifier.height(2.dp))
        Text(path, color = Accent, fontSize = 12.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
        Spacer(Modifier.height(8.dp))
        Row(
            Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            AppButton(
                text = if (uploading) "上传中…" else "上传",
                onClick = { picker.launch(arrayOf("*/*")) },
                enabled = !uploading
            )
            AppOutlinedButton(text = "新建文件夹", onClick = { showMkdir = true })
            if (path != "/") {
                AppOutlinedButton(text = "上一级", onClick = { path = parentPath(path) })
            }
        }
        ErrorLine(error)
        Spacer(Modifier.height(6.dp))
        if (loading) {
            LoadingBox()
        } else {
            LazyColumn(Modifier.weight(1f).fillMaxWidth()) {
                items(entries, key = { "cloud-${it.optString("path")}" }) { entry ->
                    val isDir = entry.optBoolean("dir")
                    Row(
                        Modifier.fillMaxWidth().clickable {
                            if (isDir) {
                                path = entry.optString("path", path)
                            } else {
                                val link = entry.optString("download")
                                if (link.isNotBlank()) {
                                    openExternal(context, api.downloadUrl(link))
                                }
                            }
                        }.padding(vertical = 9.dp),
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
                        TextButton(
                            onClick = {
                                renameEntry = entry
                                renameName = entry.optString("name")
                            },
                            contentPadding = androidx.compose.foundation.layout.PaddingValues(horizontal = 6.dp, vertical = 0.dp)
                        ) { Text("重命名", color = Accent, fontSize = 11.sp) }
                        TextButton(
                            onClick = { deleteEntry = entry },
                            contentPadding = androidx.compose.foundation.layout.PaddingValues(horizontal = 6.dp, vertical = 0.dp)
                        ) { Text("删除", color = Danger, fontSize = 11.sp) }
                    }
                }
                if (entries.isEmpty()) {
                    item { EmptyHint("这里还是空的，上传第一个文件吧。") }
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

    val renameTarget = renameEntry
    if (renameTarget != null) {
        AlertDialog(
            onDismissRequest = { renameEntry = null },
            title = { Text("重命名") },
            text = {
                OutlinedTextField(
                    value = renameName,
                    onValueChange = { renameName = it },
                    label = { Text("新名称") },
                    singleLine = true
                )
            },
            confirmButton = {
                TextButton(onClick = {
                    val name = renameName.trim()
                    if (name.isEmpty()) return@TextButton
                    renameEntry = null
                    scope.launch {
                        try {
                            withContext(Dispatchers.IO) {
                                api.cloudRename(renameTarget.optString("path"), name)
                            }
                            reload++
                        } catch (e: Exception) {
                            error = e.message ?: "重命名失败"
                        }
                    }
                }) { Text("保存") }
            },
            dismissButton = { TextButton(onClick = { renameEntry = null }) { Text("取消") } }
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
                }) { Text("删除", color = Danger) }
            },
            dismissButton = { TextButton(onClick = { deleteEntry = null }) { Text("取消") } }
        )
    }
}

// ---------------- 设置 / 个人中心 ----------------

@Composable
fun ProfileScreen(
    api: ApiClient,
    me: JSONObject,
    onLogout: () -> Unit,
    onChangeServer: (String) -> Unit,
    onMeUpdated: (JSONObject) -> Unit
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val user = me.optJSONObject("user")
    val server = me.optJSONObject("server")
    val quota = me.optJSONObject("quota")
    val federation = me.optJSONObject("federation")
    val node = federation?.optJSONObject("node")
    val userName = (user?.optString("name") ?: "成员").ifBlank { "成员" }
    val sponsor = user?.optString("sponsor") ?: ""
    val isAdmin = user?.optBoolean("is_admin") == true

    var showServer by remember { mutableStateOf(false) }
    var serverInput by remember { mutableStateOf(api.baseUrl) }
    var avatarUploading by remember { mutableStateOf(false) }
    var tip by remember { mutableStateOf("") }
    var error by remember { mutableStateOf("") }

    val picker = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri == null) return@rememberLauncherForActivityResult
        scope.launch {
            avatarUploading = true
            tip = ""
            error = ""
            try {
                val rawName = displayName(context, uri)
                val mime = mimeOf(context, uri, rawName)
                val name = ensureImageName(rawName, mime)
                val bytes = withContext(Dispatchers.IO) { readUriBytes(context, uri) }
                if (bytes.size > 6 * 1024 * 1024) throw IllegalStateException("头像不能超过 6MB")
                withContext(Dispatchers.IO) { api.uploadAvatar(bytes, name, mime) }
                val fresh = withContext(Dispatchers.IO) { api.me() }
                onMeUpdated(fresh)
                tip = "头像已更新"
            } catch (e: Exception) {
                error = e.message ?: "头像上传失败"
            } finally {
                avatarUploading = false
            }
        }
    }

    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState())
            .padding(horizontal = 16.dp, vertical = 12.dp)
    ) {
        ScreenHeader("设置", "个人中心与服务器信息")
        Row(verticalAlignment = Alignment.CenterVertically) {
            RemoteAvatar(
                user?.optString("avatar") ?: "",
                64.dp, api.baseUrl,
                userName
            )
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f)) {
                Text(
                    userName,
                    color = TextMain, fontSize = 22.sp, fontWeight = FontWeight.Bold,
                    maxLines = 1, overflow = TextOverflow.Ellipsis
                )
                Spacer(Modifier.height(4.dp))
                Row(verticalAlignment = Alignment.CenterVertically) {
                    if (sponsor.isNotBlank()) {
                        StatePill(sponsor, Warn)
                        Spacer(Modifier.width(6.dp))
                    }
                    Text(
                        if (isAdmin) "管理员" else "成员",
                        color = if (sponsor.isBlank()) Accent else TextMuted,
                        fontSize = 12.sp
                    )
                }
            }
        }
        Spacer(Modifier.height(12.dp))
        AppOutlinedButton(
            text = if (avatarUploading) "上传中…" else "更换头像",
            onClick = { picker.launch(arrayOf("image/*")) },
            enabled = !avatarUploading
        )
        if (!user?.optString("signature").isNullOrBlank()) {
            Spacer(Modifier.height(8.dp))
            Text(user?.optString("signature") ?: "", color = TextMuted, fontSize = 13.sp)
        }
        ErrorLine(error)
        NoticeLine(tip)

        Spacer(Modifier.height(14.dp))
        CardBox(padding = 14.dp) {
            Text("服务器", color = TextMuted, fontSize = 11.sp)
            Spacer(Modifier.height(4.dp))
            Text(
                server?.optString("title")?.ifBlank { "MultipleUni" } ?: "MultipleUni",
                color = TextMain, fontSize = 16.sp, fontWeight = FontWeight.SemiBold
            )
            val tagline = server?.optString("tagline") ?: ""
            if (tagline.isNotBlank()) {
                Text(tagline, color = TextMuted, fontSize = 12.sp)
            }
            Text(api.baseUrl, color = TextMuted, fontSize = 12.sp)
        }
        Spacer(Modifier.height(12.dp))
        CardBox(padding = 14.dp) {
            Text("网盘", color = TextMuted, fontSize = 11.sp)
            Spacer(Modifier.height(4.dp))
            Text(quotaText(quota), color = TextMain, fontSize = 14.sp, fontWeight = FontWeight.Medium)
            Text("每个服务器独立存储，不与联邦共享文件。", color = TextMuted, fontSize = 12.sp)
        }
        Spacer(Modifier.height(12.dp))
        CardBox(padding = 14.dp) {
            Text("联邦节点", color = TextMuted, fontSize = 11.sp)
            Spacer(Modifier.height(4.dp))
            Text(
                node?.optString("name")?.ifBlank { "MultipleUni" } ?: "MultipleUni",
                color = TextMain, fontSize = 14.sp, fontWeight = FontWeight.Medium
            )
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

        Spacer(Modifier.height(12.dp))
        CardBox(
            padding = 14.dp,
            onClick = { openExternal(context, "https://github.com/A113NWu/MultipleUni/releases/latest") }
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text("下载中心", color = TextMain, fontSize = 14.sp, fontWeight = FontWeight.SemiBold)
                    Text("获取 Android / Windows 最新客户端", color = TextMuted, fontSize = 12.sp)
                }
                Text("→", color = Accent, fontSize = 18.sp)
            }
        }

        Spacer(Modifier.height(20.dp))
        AppOutlinedButton(
            text = "切换服务器地址",
            onClick = { showServer = true },
            modifier = Modifier.fillMaxWidth()
        )
        Spacer(Modifier.height(10.dp))
        AppButton(
            text = "退出登录",
            onClick = onLogout,
            modifier = Modifier.fillMaxWidth()
        )
        Spacer(Modifier.height(24.dp))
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
