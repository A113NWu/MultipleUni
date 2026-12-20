package com.multipleuni.app

import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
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
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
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
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject

@Composable
fun SocialScreen(api: ApiClient, me: JSONObject) {
    val scope = rememberCoroutineScope()
    val context = LocalContext.current
    val profile = me.optJSONObject("user") ?: me
    val myUid = profile.optLong("id", 0L)
    val myName = profile.optString("name").ifBlank { profile.optString("username") }.ifBlank { "成员" }
    val myAvatar = profile.optString("avatar")
    val isAdminViewer = profile.optBoolean("is_admin")

    var posts by remember { mutableStateOf<List<JSONObject>>(emptyList()) }
    var input by remember { mutableStateOf("") }
    var attached by remember { mutableStateOf<List<JSONObject>>(emptyList()) }
    var uploading by remember { mutableStateOf(false) }
    var busy by remember { mutableStateOf(false) }
    var loading by remember { mutableStateOf(true) }
    var error by remember { mutableStateOf("") }
    var reload by remember { mutableStateOf(0) }
    var deleteTarget by remember { mutableStateOf<JSONObject?>(null) }

    LaunchedEffect(reload) {
        try {
            val res = withContext(Dispatchers.IO) { api.socialFeed() }
            posts = jsonArray(res, "posts")
            error = ""
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            error = e.message ?: "动态加载失败"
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
                val mime = mimeOf(context, uri, name)
                val bytes = withContext(Dispatchers.IO) { readUriBytes(context, uri) }
                if (bytes.size > 20 * 1024 * 1024) throw IllegalStateException("文件超过 20MB")
                val meta = withContext(Dispatchers.IO) { api.socialUpload(bytes, name, mime) }
                attached = attached + meta
            } catch (e: Exception) {
                error = e.message ?: "上传失败"
            } finally {
                uploading = false
            }
        }
    }

    fun publish() {
        val text = input.trim()
        if (busy) return
        if (text.isEmpty() && attached.isEmpty()) {
            error = "写点什么或添加附件吧"
            return
        }
        busy = true
        error = ""
        scope.launch {
            try {
                withContext(Dispatchers.IO) { api.socialPost(text, attached) }
                input = ""
                attached = emptyList()
                reload++
            } catch (e: Exception) {
                error = e.message ?: "发布失败"
            } finally {
                busy = false
            }
        }
    }

    LazyColumn(
        Modifier.fillMaxSize().padding(horizontal = 14.dp, vertical = 10.dp)
    ) {
        item {
            ScreenHeader("社交动态", "Markdown 帖子 · 图片与附件 · 点赞评论") {
                TextButton(onClick = { reload++ }) {
                    Text("刷新", color = TextMuted, fontSize = 12.sp)
                }
            }
        }
        item {
            CardBox(padding = 12.dp) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    RemoteAvatar(myAvatar, 28.dp, api.baseUrl, myName)
                    Spacer(Modifier.width(8.dp))
                    Text("发布新动态", color = TextMain, fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
                }
                Spacer(Modifier.height(8.dp))
                OutlinedTextField(
                    value = input,
                    onValueChange = { input = it },
                    placeholder = { Text("分享你的近况（支持 Markdown）…", fontSize = 13.sp) },
                    modifier = Modifier.fillMaxWidth(),
                    maxLines = 5
                )
                if (attached.isNotEmpty()) {
                    Spacer(Modifier.height(8.dp))
                    attached.forEach { meta ->
                        Row(
                            Modifier.fillMaxWidth().padding(vertical = 3.dp)
                                .clip(RoundedCornerShape(9.dp)).background(InputBg)
                                .border(1.dp, Border, RoundedCornerShape(9.dp))
                                .padding(horizontal = 9.dp, vertical = 7.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Text(
                                (if (meta.optString("kind") == "image") "🖼 " else "📄 ") + meta.optString("name", "文件"),
                                color = TextMain, fontSize = 12.sp,
                                maxLines = 1, overflow = TextOverflow.Ellipsis,
                                modifier = Modifier.weight(1f)
                            )
                            Spacer(Modifier.width(8.dp))
                            Text(
                                "移除", color = Danger, fontSize = 11.sp,
                                modifier = Modifier.clickable {
                                    attached = attached.filter { it.optString("url") != meta.optString("url") }
                                }
                            )
                        }
                    }
                }
                Spacer(Modifier.height(10.dp))
                Row(verticalAlignment = Alignment.CenterVertically) {
                    AppOutlinedButton(
                        text = if (uploading) "上传中…" else "添加附件",
                        onClick = { picker.launch(arrayOf("*/*")) },
                        enabled = !uploading
                    )
                    Spacer(Modifier.weight(1f))
                    AppButton(
                        text = "发布",
                        onClick = { publish() },
                        enabled = !busy && !uploading,
                        loading = busy
                    )
                }
            }
            Spacer(Modifier.height(8.dp))
        }
        if (error.isNotBlank()) {
            item { ErrorLine(error) }
        }
        if (loading && posts.isEmpty()) {
            item { LoadingBox() }
        }
        if (!loading && posts.isEmpty() && error.isBlank()) {
            item { EmptyHint("还没有动态，来发布第一条吧。") }
        }
        items(posts, key = { "social-post-${it.optLong("id", 0L)}" }) { post ->
            SocialPostItem(
                api = api,
                post = post,
                myUid = myUid,
                isAdminViewer = isAdminViewer,
                onChanged = { reload++ },
                onDeleteRequest = { deleteTarget = post }
            )
            Spacer(Modifier.height(8.dp))
        }
        item { Spacer(Modifier.height(16.dp)) }
    }

    val target = deleteTarget
    if (target != null) {
        AlertDialog(
            onDismissRequest = { deleteTarget = null },
            title = { Text("删除动态") },
            text = { Text("确定删除这条动态吗？") },
            confirmButton = {
                TextButton(onClick = {
                    val id = target.optLong("id", 0L)
                    deleteTarget = null
                    scope.launch {
                        try {
                            withContext(Dispatchers.IO) { api.socialDelete(id) }
                            reload++
                        } catch (e: Exception) {
                            error = e.message ?: "删除失败"
                        }
                    }
                }) { Text("删除", color = Danger) }
            },
            dismissButton = {
                TextButton(onClick = { deleteTarget = null }) { Text("取消") }
            }
        )
    }
}

@Composable
private fun SocialCommentRow(
    api: ApiClient,
    c: JSONObject,
    reply: Boolean,
    isAdminViewer: Boolean,
    onReply: (Long, String) -> Unit,
    onDelete: () -> Unit
) {
    val cid = c.optLong("id", 0L)
    Row(
        Modifier.fillMaxWidth().padding(vertical = 4.dp)
            .clip(RoundedCornerShape(10.dp)).background(InputBg)
            .padding(horizontal = 10.dp, vertical = 8.dp),
        verticalAlignment = Alignment.Top
    ) {
        Column(Modifier.weight(1f)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    c.optString("username", "成员"),
                    color = Accent, fontSize = if (reply) 10.5.sp else 11.sp,
                    fontWeight = FontWeight.SemiBold
                )
                val toName = c.optString("reply_to_username")
                if (toName.isNotBlank()) {
                    Spacer(Modifier.width(4.dp))
                    Text("回复 @$toName", color = ReplyText, fontSize = 10.sp)
                }
                if (c.optBoolean("is_ai")) {
                    Spacer(Modifier.width(4.dp))
                    StatePill("AI", Ok)
                }
                Spacer(Modifier.width(6.dp))
                Text(timeText(c.optLong("created", 0L)), color = TextMuted, fontSize = 9.sp)
            }
            Spacer(Modifier.height(3.dp))
            val cmd = c.optString("md")
            if (cmd.isNotBlank()) {
                MarkdownText(cmd, baseSize = if (reply) 12.5.sp else 13.sp, baseUrl = api.baseUrl)
            }
            MediaList(c.optJSONArray("media"), api.baseUrl)
        }
        Column(horizontalAlignment = Alignment.End) {
            Text(
                "回复", color = TextMuted, fontSize = 10.sp,
                modifier = Modifier.clickable { onReply(cid, c.optString("username", "成员")) }.padding(4.dp)
            )
            if (c.optBoolean("mine") || isAdminViewer) {
                Text(
                    "删除", color = Danger, fontSize = 10.sp,
                    modifier = Modifier.clickable { onDelete() }.padding(4.dp)
                )
            }
        }
    }
}

@Composable
private fun SocialPostItem(
    api: ApiClient,
    post: JSONObject,
    myUid: Long,
    isAdminViewer: Boolean,
    onChanged: () -> Unit,
    onDeleteRequest: () -> Unit
) {
    val scope = rememberCoroutineScope()
    val postId = post.optLong("id", 0L)
    val uid = post.optLong("uid", 0L)
    val username = post.optString("username", "成员")
    val mine = post.optBoolean("mine") || (uid > 0 && uid == myUid)
    var expanded by remember(postId) { mutableStateOf(false) }
    var commentText by remember(postId) { mutableStateOf("") }
    var commentBusy by remember(postId) { mutableStateOf(false) }
    var replyTarget by remember(postId) { mutableStateOf<Long?>(null) }
    var replyName by remember(postId) { mutableStateOf("") }
    var localError by remember(postId) { mutableStateOf("") }
    val comments = remember(post) { jsonArray(post, "comments") }
    val rootComments = remember(post) {
        val all = jsonArray(post, "comments")
        val ids = all.map { it.optLong("id", 0L) }.toSet()
        all.filter { it.optLong("parent_id", 0L) <= 0L || !ids.contains(it.optLong("parent_id", 0L)) }
    }
    val repliesByParent = remember(post) {
        val map = HashMap<Long, MutableList<JSONObject>>()
        jsonArray(post, "comments").forEach { c ->
            val parentId = c.optLong("parent_id", 0L)
            if (parentId > 0L) map.getOrPut(parentId) { ArrayList() }.add(c)
        }
        map
    }
    val commentCount = if (comments.isNotEmpty()) comments.size else post.optInt("comment_count", 0)
    fun deleteComment(cid: Long) {
        scope.launch {
            try {
                withContext(Dispatchers.IO) { api.socialCommentDelete(postId, cid) }
                onChanged()
            } catch (e: Exception) {
                localError = e.message ?: "删除失败"
            }
        }
    }

    CardBox(padding = 12.dp) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            RemoteAvatar(post.optString("avatar"), 32.dp, api.baseUrl, username)
            Spacer(Modifier.width(8.dp))
            Column(Modifier.weight(1f)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        username, color = Accent, fontSize = 13.sp, fontWeight = FontWeight.SemiBold,
                        maxLines = 1, overflow = TextOverflow.Ellipsis
                    )
                    if (post.optBoolean("is_ai")) {
                        Spacer(Modifier.width(5.dp))
                        StatePill("AI", Ok)
                    }
                    if (post.optBoolean("is_admin")) {
                        Spacer(Modifier.width(5.dp))
                        StatePill("管理员", Accent)
                    }
                }
                Text(dateTimeText(post.optLong("created", 0L)), color = TextMuted, fontSize = 10.sp)
            }
            if (uid > 0 && uid != myUid) {
                val followed = post.optBoolean("followed")
                TextButton(
                    onClick = {
                        scope.launch {
                            try {
                                withContext(Dispatchers.IO) { api.socialFollow(uid, !followed) }
                                onChanged()
                            } catch (e: Exception) {
                                localError = e.message ?: "操作失败"
                            }
                        }
                    },
                    contentPadding = androidx.compose.foundation.layout.PaddingValues(horizontal = 6.dp, vertical = 0.dp)
                ) {
                    Text(
                        if (followed) "已关注" else "＋关注",
                        color = if (followed) TextMuted else Accent, fontSize = 11.sp
                    )
                }
            }
            if (mine || isAdminViewer) {
                TextButton(
                    onClick = onDeleteRequest,
                    contentPadding = androidx.compose.foundation.layout.PaddingValues(horizontal = 6.dp, vertical = 0.dp)
                ) {
                    Text("删除", color = Danger, fontSize = 11.sp)
                }
            }
        }
        val body = post.optString("md")
        if (body.isNotBlank()) {
            Spacer(Modifier.height(6.dp))
            MarkdownText(body, baseSize = 14.sp, baseUrl = api.baseUrl)
        }
        MediaList(post.optJSONArray("media"), api.baseUrl, Modifier.padding(top = 2.dp))
        Spacer(Modifier.height(4.dp))
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(
                (if (post.optBoolean("liked")) "♥ " else "♡ ") + post.optInt("like_count", 0) + " 赞",
                color = if (post.optBoolean("liked")) Accent else TextMuted,
                fontSize = 12.sp, fontWeight = if (post.optBoolean("liked")) FontWeight.SemiBold else FontWeight.Normal,
                modifier = Modifier.clip(RoundedCornerShape(8.dp)).clickable {
                    if (postId <= 0) return@clickable
                    scope.launch {
                        try {
                            withContext(Dispatchers.IO) { api.socialLike(postId) }
                            onChanged()
                        } catch (e: Exception) {
                            localError = e.message ?: "操作失败"
                        }
                    }
                }.padding(horizontal = 4.dp, vertical = 5.dp)
            )
            Spacer(Modifier.width(8.dp))
            Text(
                "💬 评论 $commentCount",
                color = if (expanded) Accent else TextMuted, fontSize = 12.sp,
                modifier = Modifier.clip(RoundedCornerShape(8.dp)).clickable { expanded = !expanded }
                    .padding(horizontal = 4.dp, vertical = 5.dp)
            )
        }
        ErrorLine(localError)
        if (expanded) {
            Spacer(Modifier.height(4.dp))
            if (comments.isEmpty()) {
                Text("还没有评论。", color = TextMuted, fontSize = 11.sp)
            }
            rootComments.forEach { c ->
                val cid = c.optLong("id", 0L)
                SocialCommentRow(
                    api = api,
                    c = c,
                    reply = false,
                    isAdminViewer = isAdminViewer,
                    onReply = { id, name -> replyTarget = id; replyName = name },
                    onDelete = { deleteComment(cid) }
                )
                val replies = repliesByParent[cid]
                if (!replies.isNullOrEmpty()) {
                    Column(
                        Modifier.fillMaxWidth().padding(start = 10.dp, top = 2.dp),
                        verticalArrangement = Arrangement.spacedBy(4.dp)
                    ) {
                        replies.forEach { r ->
                            SocialCommentRow(
                                api = api,
                                c = r,
                                reply = true,
                                isAdminViewer = isAdminViewer,
                                onReply = { id, name -> replyTarget = id; replyName = name },
                                onDelete = { deleteComment(r.optLong("id", 0L)) }
                            )
                        }
                    }
                }
            }
            Spacer(Modifier.height(6.dp))
            if (replyTarget != null) {
                Row(
                    Modifier.fillMaxWidth().padding(bottom = 4.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text("回复 @$replyName", color = Accent, fontSize = 11.sp, fontWeight = FontWeight.Medium)
                    Spacer(Modifier.width(8.dp))
                    Text(
                        "取消", color = TextMuted, fontSize = 11.sp,
                        modifier = Modifier.clickable { replyTarget = null; replyName = "" }.padding(2.dp)
                    )
                }
            }
            Row(verticalAlignment = Alignment.Bottom) {
                OutlinedTextField(
                    value = commentText,
                    onValueChange = { commentText = it },
                    placeholder = {
                        Text(
                            if (replyTarget != null) "回复 @$replyName…（支持 Markdown）"
                            else "写评论（支持 Markdown）…",
                            fontSize = 12.sp
                        )
                    },
                    modifier = Modifier.weight(1f),
                    maxLines = 3
                )
                Spacer(Modifier.width(8.dp))
                AppButton(
                    text = "发送",
                    onClick = {
                        val md = commentText.trim()
                        if (md.isEmpty() || commentBusy) return@AppButton
                        commentBusy = true
                        localError = ""
                        val target = replyTarget
                        scope.launch {
                            try {
                                withContext(Dispatchers.IO) { api.socialComment(postId, md, target) }
                                commentText = ""
                                replyTarget = null
                                replyName = ""
                                onChanged()
                            } catch (e: Exception) {
                                localError = e.message ?: "评论失败"
                            } finally {
                                commentBusy = false
                            }
                        }
                    },
                    enabled = commentText.isNotBlank() && !commentBusy,
                    loading = commentBusy
                )
            }
        }
    }
}
