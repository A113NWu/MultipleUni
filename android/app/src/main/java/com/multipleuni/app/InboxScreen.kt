package com.multipleuni.app

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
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
import androidx.compose.foundation.layout.widthIn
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

@Composable
fun InboxScreen(
    api: ApiClient,
    me: JSONObject,
    onOpenBlog: (Long) -> Unit,
    onNavigate: (String) -> Unit,
    onRefreshBadge: () -> Unit
) {
    val scope = rememberCoroutineScope()
    val profile = me.optJSONObject("user") ?: me
    val myUid = profile.optLong("id", 0L)

    var tab by remember { mutableStateOf(0) }
    var notifications by remember { mutableStateOf<List<JSONObject>>(emptyList()) }
    var notifyUnread by remember { mutableStateOf(0) }
    var threads by remember { mutableStateOf<List<JSONObject>>(emptyList()) }
    var dmUnread by remember { mutableStateOf(0) }
    var members by remember { mutableStateOf<List<JSONObject>>(emptyList()) }
    var loading by remember { mutableStateOf(true) }
    var error by remember { mutableStateOf("") }
    var reload by remember { mutableStateOf(0) }
    var activePeer by remember { mutableStateOf<Long?>(null) }
    var showMembers by remember { mutableStateOf(false) }

    LaunchedEffect(reload) {
        loading = true
        val errors = ArrayList<String>()
        try {
            val res = withContext(Dispatchers.IO) { api.notifyList() }
            notifications = jsonArray(res, "items")
            notifyUnread = res.optInt("unread", notifications.count { !it.optBoolean("read") })
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            errors.add(e.message ?: "通知加载失败")
        }
        try {
            val res = withContext(Dispatchers.IO) { api.dmThreads() }
            threads = jsonArray(res, "threads")
            dmUnread = res.optInt("unread", 0)
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            errors.add(e.message ?: "私信加载失败")
        }
        try {
            val res = withContext(Dispatchers.IO) { api.chatMembers() }
            members = jsonArray(res, "members")
        } catch (e: CancellationException) {
            throw e
        } catch (_: Exception) {
        }
        error = errors.joinToString(" · ")
        loading = false
    }

    fun memberFor(uid: Long): JSONObject? =
        members.firstOrNull { it.has("id") && !it.isNull("id") && it.optLong("id", 0L) == uid }

    fun nameOf(uid: Long): String =
        memberFor(uid)?.optString("name")?.takeIf { it.isNotBlank() } ?: "用户 #$uid"

    fun avatarOf(uid: Long): String = memberFor(uid)?.optString("avatar") ?: ""

    fun handleLink(raw: String) {
        val link = raw.trim()
        when {
            link.startsWith("/blog/") -> {
                link.removePrefix("/blog/").trim('/').toLongOrNull()?.let { onOpenBlog(it) }
            }
            link.startsWith("/dm/") -> {
                val peer = link.removePrefix("/dm/").trim('/').toLongOrNull()
                if (peer != null && peer > 0) {
                    tab = 1
                    activePeer = peer
                }
            }
            link == "/social" || link.startsWith("/social?") || link.startsWith("/social#") -> onNavigate("social")
            link == "/inbox" || link.startsWith("/inbox?") || link.startsWith("/inbox#") -> {
                tab = 0
                onNavigate("inbox")
            }
        }
    }

    fun openNotification(item: JSONObject) {
        val id = item.optLong("id", 0L)
        val link = item.optString("link")
        scope.launch {
            try {
                if (id > 0) withContext(Dispatchers.IO) { api.notifyRead(id) }
                notifications = notifications.map {
                    if (it.optLong("id", 0L) == id) JSONObject(it.toString()).put("read", true) else it
                }
                notifyUnread = notifications.count { !it.optBoolean("read") }
                onRefreshBadge()
            } catch (_: Exception) {
            }
            handleLink(link)
        }
    }

    fun deleteNotification(item: JSONObject) {
        val id = item.optLong("id", 0L)
        if (id <= 0) return
        scope.launch {
            try {
                withContext(Dispatchers.IO) { api.notifyDelete(id) }
                notifications = notifications.filter { it.optLong("id", 0L) != id }
                notifyUnread = notifications.count { !it.optBoolean("read") }
                onRefreshBadge()
            } catch (e: Exception) {
                error = e.message ?: "删除失败"
            }
        }
    }

    fun markAllRead() {
        scope.launch {
            try {
                withContext(Dispatchers.IO) { api.notifyRead() }
                notifications = notifications.map { JSONObject(it.toString()).put("read", true) }
                notifyUnread = 0
                onRefreshBadge()
            } catch (e: Exception) {
                error = e.message ?: "操作失败"
            }
        }
    }

    val peer = activePeer
    if (peer != null) {
        DmChatScreen(
            api = api,
            me = me,
            peerId = peer,
            peerName = nameOf(peer),
            peerAvatar = avatarOf(peer),
            onBack = {
                activePeer = null
                reload++
                onRefreshBadge()
            },
            onChanged = { onRefreshBadge() }
        )
        return
    }

    Column(Modifier.fillMaxSize().padding(horizontal = 14.dp, vertical = 10.dp)) {
        ScreenHeader("消息通知", "站内通知与私信") {
            TextButton(onClick = { reload++; onRefreshBadge() }) {
                Text("刷新", color = TextMuted, fontSize = 12.sp)
            }
        }
        Row(
            Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            TabPill(if (notifyUnread > 0) "通知 $notifyUnread" else "通知", active = tab == 0) { tab = 0 }
            TabPill(if (dmUnread > 0) "私信 $dmUnread" else "私信", active = tab == 1) { tab = 1 }
            Spacer(Modifier.weight(1f))
            if (tab == 0 && notifyUnread > 0) {
                TextButton(onClick = { markAllRead() }) {
                    Text("全部已读", color = Accent, fontSize = 11.sp)
                }
            } else if (tab == 1) {
                TextButton(onClick = { showMembers = true }) {
                    Text("＋ 发起新私信", color = Accent, fontSize = 11.sp)
                }
            }
        }
        ErrorLine(error)
        Spacer(Modifier.height(4.dp))
        if (tab == 0) {
            if (loading && notifications.isEmpty()) {
                LoadingBox()
            }
            LazyColumn(Modifier.weight(1f).fillMaxWidth()) {
                items(notifications, key = { "notif-${it.optLong("id", 0L)}" }) { item ->
                    NotificationRow(
                        item = item,
                        onClick = { openNotification(item) },
                        onDelete = { deleteNotification(item) }
                    )
                    Spacer(Modifier.height(6.dp))
                }
                if (notifications.isEmpty() && !loading) {
                    item { EmptyHint("还没有通知。收到点赞、评论或私信时会出现在这里。") }
                }
                item { Spacer(Modifier.height(16.dp)) }
            }
        } else {
            if (loading && threads.isEmpty()) {
                LoadingBox()
            }
            LazyColumn(Modifier.weight(1f).fillMaxWidth()) {
                items(threads, key = { "thread-${it.optLong("peer", 0L)}" }) { thread ->
                    val peerId = thread.optLong("peer", 0L)
                    DmThreadRow(
                        api = api,
                        thread = thread,
                        myUid = myUid,
                        peerName = nameOf(peerId),
                        peerAvatar = avatarOf(peerId),
                        onClick = { activePeer = peerId }
                    )
                    Spacer(Modifier.height(6.dp))
                }
                if (threads.isEmpty() && !loading) {
                    item { EmptyHint("还没有私信。点击「发起新私信」选择成员开始聊天。") }
                }
                item { Spacer(Modifier.height(16.dp)) }
            }
        }
    }

    if (showMembers) {
        AlertDialog(
            onDismissRequest = { showMembers = false },
            title = { Text("发起新私信") },
            text = {
                Column(
                    Modifier.heightIn(max = 380.dp).verticalScroll(rememberScrollState())
                ) {
                    val candidates = members.filter {
                        it.has("id") && !it.isNull("id") &&
                            it.optLong("id", 0L) > 0 && it.optLong("id", 0L) != myUid
                    }
                    if (candidates.isEmpty()) {
                        Text("暂无可选成员", color = TextMuted, fontSize = 12.sp)
                    }
                    candidates.forEach { member ->
                        val uid = member.optLong("id", 0L)
                        Row(
                            Modifier.fillMaxWidth().clickable {
                                showMembers = false
                                tab = 1
                                activePeer = uid
                            }.padding(vertical = 8.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            RemoteAvatar(
                                member.optString("avatar"), 32.dp, api.baseUrl,
                                member.optString("name", "成员")
                            )
                            Spacer(Modifier.width(9.dp))
                            Column(Modifier.weight(1f)) {
                                Text(
                                    member.optString("name", "成员"),
                                    color = TextMain, fontSize = 13.sp, fontWeight = FontWeight.Medium
                                )
                                val sub = member.optString("title").ifBlank {
                                    if (member.optBoolean("ai")) "AI 成员" else ""
                                }
                                if (sub.isNotBlank()) {
                                    Text(sub, color = TextMuted, fontSize = 10.sp)
                                }
                            }
                        }
                    }
                }
            },
            confirmButton = {
                TextButton(onClick = { showMembers = false }) { Text("关闭") }
            }
        )
    }
}

@Composable
private fun NotificationRow(
    item: JSONObject,
    onClick: () -> Unit,
    onDelete: () -> Unit
) {
    val unread = !item.optBoolean("read")
    Row(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp)).background(Surface)
            .border(1.dp, Border, RoundedCornerShape(12.dp))
            .clickable(onClick = onClick)
            .padding(horizontal = 12.dp, vertical = 10.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Text(
            when (item.optString("kind")) {
                "like" -> "♥"
                "comment" -> "💬"
                "follow" -> "＋"
                "follow_update" -> "▤"
                "dm" -> "✉"
                else -> "•"
            },
            color = if (unread) Accent else TextMuted,
            fontSize = 15.sp
        )
        Spacer(Modifier.width(10.dp))
        Column(Modifier.weight(1f)) {
            Text(
                item.optString("text"),
                color = TextMain, fontSize = 13.sp,
                fontWeight = if (unread) FontWeight.SemiBold else FontWeight.Normal
            )
            val sub = listOf(
                item.optString("actor"),
                dateTimeText(item.optLong("created", 0L))
            ).filter { it.isNotBlank() }.joinToString(" · ")
            if (sub.isNotBlank()) {
                Text(sub, color = TextMuted, fontSize = 10.sp)
            }
        }
        if (unread) {
            Box(Modifier.size(7.dp).clip(CircleShape).background(Accent))
            Spacer(Modifier.width(6.dp))
        }
        Text(
            "删除", color = Danger, fontSize = 10.sp,
            modifier = Modifier.clickable(onClick = onDelete).padding(4.dp)
        )
    }
}

@Composable
private fun DmThreadRow(
    api: ApiClient,
    thread: JSONObject,
    myUid: Long,
    peerName: String,
    peerAvatar: String,
    onClick: () -> Unit
) {
    val unread = thread.optInt("unread", 0)
    Row(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp)).background(Surface)
            .border(1.dp, Border, RoundedCornerShape(12.dp))
            .clickable(onClick = onClick)
            .padding(horizontal = 12.dp, vertical = 10.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        RemoteAvatar(peerAvatar, 38.dp, api.baseUrl, peerName)
        Spacer(Modifier.width(10.dp))
        Column(Modifier.weight(1f)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    peerName, color = TextMain, fontSize = 14.sp, fontWeight = FontWeight.SemiBold,
                    maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f)
                )
                Spacer(Modifier.width(6.dp))
                Text(timeText(thread.optLong("last_time", 0L)), color = TextMuted, fontSize = 10.sp)
            }
            Spacer(Modifier.height(2.dp))
            val prefix = if (thread.optLong("last_from", 0L) == myUid) "我：" else ""
            Text(
                prefix + thread.optString("last_text"),
                color = TextMuted, fontSize = 12.sp,
                maxLines = 1, overflow = TextOverflow.Ellipsis
            )
        }
        if (unread > 0) {
            Spacer(Modifier.width(8.dp))
            Box(
                Modifier.clip(RoundedCornerShape(999.dp)).background(Accent)
                    .padding(horizontal = 6.dp, vertical = 2.dp)
            ) {
                Text(
                    if (unread > 99) "99+" else unread.toString(),
                    color = OnAccent, fontSize = 10.sp, fontWeight = FontWeight.Bold
                )
            }
        }
    }
}

@Composable
private fun DmChatScreen(
    api: ApiClient,
    me: JSONObject,
    peerId: Long,
    peerName: String,
    peerAvatar: String,
    onBack: () -> Unit,
    onChanged: () -> Unit
) {
    val scope = rememberCoroutineScope()
    val listState = rememberLazyListState()
    val myUid = (me.optJSONObject("user") ?: me).optLong("id", 0L)
    var messages by remember(peerId) { mutableStateOf<List<JSONObject>>(emptyList()) }
    var lastId by remember(peerId) { mutableStateOf(0L) }
    var input by remember(peerId) { mutableStateOf("") }
    var error by remember(peerId) { mutableStateOf("") }
    var sending by remember(peerId) { mutableStateOf(false) }
    var loading by remember(peerId) { mutableStateOf(true) }

    fun merge(res: JSONObject): Int {
        val arr = res.optJSONArray("messages") ?: return 0
        if (arr.length() == 0) return 0
        val added = ArrayList<JSONObject>()
        val existing = messages.map { it.optLong("id", 0L) }.toSet()
        for (i in 0 until arr.length()) {
            val m = arr.optJSONObject(i) ?: continue
            val id = m.optLong("id", 0L)
            if (id > lastId) lastId = id
            if (id !in existing) added.add(m)
        }
        if (added.isNotEmpty()) {
            messages = (messages + added).sortedBy { it.optLong("id", 0L) }
        }
        return added.size
    }

    LaunchedEffect(peerId) {
        lastId = 0L
        messages = emptyList()
        error = ""
        loading = true
        try {
            withContext(Dispatchers.IO) { api.dmRead(peerId) }
        } catch (_: Exception) {
        }
        while (true) {
            try {
                val res = withContext(Dispatchers.IO) { api.dmThread(peerId, lastId) }
                val added = merge(res)
                error = ""
                if (loading) {
                    loading = false
                    onChanged()
                }
                if (added > 0) onChanged()
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                error = e.message ?: "私信加载失败"
                loading = false
            }
            delay(4000)
        }
    }

    LaunchedEffect(messages.size) {
        if (messages.isNotEmpty()) {
            listState.animateScrollToItem(messages.size - 1)
        }
    }

    fun send() {
        val text = input.trim()
        if (text.isEmpty() || sending) return
        sending = true
        error = ""
        scope.launch {
            try {
                withContext(Dispatchers.IO) { api.dmSend(peerId, text) }
                input = ""
                val res = withContext(Dispatchers.IO) { api.dmThread(peerId, lastId) }
                if (merge(res) > 0) onChanged()
            } catch (e: Exception) {
                error = e.message ?: "发送失败"
            } finally {
                sending = false
            }
        }
    }

    Column(Modifier.fillMaxSize()) {
        Row(
            Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 10.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            TextButton(onClick = onBack) { Text("← 返回", color = TextMuted) }
            RemoteAvatar(peerAvatar, 30.dp, api.baseUrl, peerName)
            Spacer(Modifier.width(8.dp))
            Column(Modifier.weight(1f)) {
                Text(
                    peerName, color = TextMain, fontSize = 15.sp, fontWeight = FontWeight.SemiBold,
                    maxLines = 1, overflow = TextOverflow.Ellipsis
                )
                Text("私信 · 每 4 秒自动刷新", color = TextMuted, fontSize = 10.sp)
            }
        }
        ErrorLine(error, Modifier.padding(horizontal = 14.dp))
        Box(Modifier.weight(1f).fillMaxWidth()) {
            if (loading && messages.isEmpty()) {
                LoadingBox()
            }
            LazyColumn(
                state = listState,
                modifier = Modifier.fillMaxSize().padding(horizontal = 14.dp),
                verticalArrangement = Arrangement.spacedBy(5.dp)
            ) {
                items(messages, key = { "dm-msg-${it.optLong("id", 0L)}" }) { msg ->
                    DmBubble(msg, mine = msg.optLong("from", 0L) == myUid)
                }
                if (!loading && messages.isEmpty()) {
                    item { EmptyHint("还没有消息，发一条打个招呼吧。") }
                }
            }
        }
        Row(
            Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 8.dp),
            verticalAlignment = Alignment.Bottom
        ) {
            OutlinedTextField(
                value = input,
                onValueChange = { input = it },
                placeholder = { Text("发私信给 $peerName…", fontSize = 13.sp) },
                modifier = Modifier.weight(1f),
                maxLines = 4
            )
            Spacer(Modifier.width(8.dp))
            AppButton(
                text = "发送",
                onClick = { send() },
                enabled = input.isNotBlank() && !sending,
                loading = sending
            )
        }
    }
}

@Composable
private fun DmBubble(msg: JSONObject, mine: Boolean) {
    Row(
        Modifier.fillMaxWidth().padding(vertical = 2.dp),
        horizontalArrangement = if (mine) Arrangement.End else Arrangement.Start
    ) {
        Column(
            Modifier.widthIn(max = 290.dp).clip(RoundedCornerShape(14.dp))
                .background(if (mine) Accent else Surface)
                .border(1.dp, if (mine) Accent else Border, RoundedCornerShape(14.dp))
                .padding(horizontal = 11.dp, vertical = 8.dp)
        ) {
            Text(
                msg.optString("text"),
                color = if (mine) OnAccent else TextMain,
                fontSize = 14.sp, lineHeight = 20.sp
            )
            Spacer(Modifier.height(2.dp))
            Text(
                timeText(msg.optLong("created", 0L)),
                color = if (mine) OnAccent.copy(alpha = 0.7f) else TextMuted,
                fontSize = 9.sp,
                modifier = Modifier.align(Alignment.End)
            )
        }
    }
}
