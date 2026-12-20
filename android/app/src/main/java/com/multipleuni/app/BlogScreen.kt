package com.multipleuni.app

import android.widget.Toast
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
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
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject

@Composable
private fun BlogCommentRow(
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
                Spacer(Modifier.width(6.dp))
                Text(timeText(c.optLong("created", 0L)), color = TextMuted, fontSize = 9.sp)
            }
            Spacer(Modifier.height(3.dp))
            val cmd = c.optString("md")
            if (cmd.isNotBlank()) {
                MarkdownText(cmd, baseSize = if (reply) 12.5.sp else 13.sp, baseUrl = api.baseUrl)
            }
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
fun BlogScreen(
    api: ApiClient,
    me: JSONObject,
    openPostId: Long?,
    onOpenHandled: () -> Unit
) {
    val scope = rememberCoroutineScope()
    val context = LocalContext.current
    val profile = me.optJSONObject("user") ?: me
    val myUid = profile.optLong("id", 0L)
    val isAdminViewer = profile.optBoolean("is_admin")

    var view by remember { mutableStateOf("list") }
    var showFav by remember { mutableStateOf(false) }
    var posts by remember { mutableStateOf<List<JSONObject>>(emptyList()) }
    var loading by remember { mutableStateOf(true) }
    var error by remember { mutableStateOf("") }
    var reload by remember { mutableStateOf(0) }

    var current by remember { mutableStateOf<JSONObject?>(null) }
    var detailLoading by remember { mutableStateOf(false) }

    var editingId by remember { mutableStateOf<Long?>(null) }
    var title by remember { mutableStateOf("") }
    var md by remember { mutableStateOf("") }
    var attached by remember { mutableStateOf<List<JSONObject>>(emptyList()) }
    var uploading by remember { mutableStateOf(false) }
    var saving by remember { mutableStateOf(false) }

    var commentText by remember { mutableStateOf("") }
    var commentBusy by remember { mutableStateOf(false) }
    var replyTarget by remember { mutableStateOf<Long?>(null) }
    var replyName by remember { mutableStateOf("") }
    var showDeleteConfirm by remember { mutableStateOf(false) }

    fun open(id: Long) {
        if (id <= 0) return
        view = "detail"
        current = null
        detailLoading = true
        error = ""
        commentText = ""
        scope.launch {
            try {
                val res = withContext(Dispatchers.IO) { api.blogGet(id) }
                current = res.optJSONObject("post")
            } catch (e: Exception) {
                error = e.message ?: "文章加载失败"
            } finally {
                detailLoading = false
            }
        }
    }

    LaunchedEffect(openPostId) {
        val id = openPostId
        if (id != null && id > 0) {
            open(id)
            onOpenHandled()
        }
    }

    LaunchedEffect(reload, showFav) {
        loading = true
        try {
            val res = withContext(Dispatchers.IO) {
                if (showFav) api.blogFavorites() else api.blogList()
            }
            posts = jsonArray(res, "posts")
            if (view == "list") error = ""
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            error = e.message ?: "博客加载失败"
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
                if (bytes.size > 25 * 1024 * 1024) throw IllegalStateException("文件超过 25MB")
                val meta = withContext(Dispatchers.IO) { api.blogUpload(bytes, name, mime) }
                attached = attached + meta
            } catch (e: Exception) {
                error = e.message ?: "上传失败"
            } finally {
                uploading = false
            }
        }
    }

    fun updateCurrent(transform: (JSONObject) -> Unit) {
        val p = current ?: return
        val copy = JSONObject(p.toString())
        transform(copy)
        current = copy
    }

    fun savePost() {
        val t = title.trim()
        val body = md.trim()
        if (t.isEmpty() || body.isEmpty()) {
            error = "请填写标题和正文"
            return
        }
        if (saving) return
        saving = true
        error = ""
        scope.launch {
            try {
                val res = withContext(Dispatchers.IO) {
                    api.blogSave(editingId, t, body, attached)
                }
                val id = res.optLong("id", editingId ?: 0L)
                title = ""
                md = ""
                attached = emptyList()
                editingId = null
                reload++
                if (id > 0) open(id) else view = "list"
            } catch (e: Exception) {
                error = e.message ?: "发布失败"
            } finally {
                saving = false
            }
        }
    }

    when (view) {
        "compose" -> Column(
            Modifier.fillMaxSize().verticalScroll(rememberScrollState())
                .padding(horizontal = 14.dp, vertical = 10.dp)
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                TextButton(onClick = {
                    view = "list"
                    error = ""
                    editingId = null
                }) { Text("← 返回", color = TextMuted) }
                Spacer(Modifier.weight(1f))
                Text(
                    if (editingId != null) "编辑文章" else "写文章",
                    color = TextMain, fontSize = 17.sp, fontWeight = FontWeight.SemiBold
                )
                Spacer(Modifier.weight(1f))
                Spacer(Modifier.width(56.dp))
            }
            ErrorLine(error)
            Spacer(Modifier.height(6.dp))
            OutlinedTextField(
                value = title,
                onValueChange = { title = it },
                label = { Text("标题") },
                singleLine = true,
                modifier = Modifier.fillMaxWidth()
            )
            Spacer(Modifier.height(10.dp))
            OutlinedTextField(
                value = md,
                onValueChange = { md = it },
                label = { Text("正文（Markdown）") },
                modifier = Modifier.fillMaxWidth().heightIn(min = 260.dp)
            )
            Spacer(Modifier.height(10.dp))
            Row(verticalAlignment = Alignment.CenterVertically) {
                AppOutlinedButton(
                    text = if (uploading) "上传中…" else "添加图片/附件",
                    onClick = { picker.launch(arrayOf("*/*")) },
                    enabled = !uploading
                )
            }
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
                        Text(
                            "移除", color = Danger, fontSize = 11.sp,
                            modifier = Modifier.clickable {
                                attached = attached.filter { it.optString("url") != meta.optString("url") }
                            }
                        )
                    }
                }
            }
            Spacer(Modifier.height(14.dp))
            AppButton(
                text = if (saving) "保存中…" else if (editingId != null) "保存修改" else "发布文章",
                onClick = { savePost() },
                enabled = !saving && !uploading,
                loading = saving,
                modifier = Modifier.fillMaxWidth()
            )
            Spacer(Modifier.height(20.dp))
        }

        "detail" -> Column(
            Modifier.fillMaxSize().verticalScroll(rememberScrollState())
                .padding(horizontal = 14.dp, vertical = 10.dp)
        ) {
            val p = current
            Row(verticalAlignment = Alignment.CenterVertically) {
                TextButton(onClick = {
                    view = "list"
                    current = null
                    error = ""
                    reload++
                }) { Text("← 返回", color = TextMuted) }
                Spacer(Modifier.weight(1f))
                val canManage = p != null && (
                    p.optLong("uid", 0L) == myUid && myUid > 0 || isAdminViewer
                    )
                if (canManage) {
                    TextButton(onClick = {
                        val post = p ?: return@TextButton
                        editingId = post.optLong("id", 0L)
                        title = post.optString("title")
                        md = post.optString("md")
                        attached = jsonArray(post, "media")
                        error = ""
                        view = "compose"
                    }) { Text("编辑", color = Accent) }
                    TextButton(onClick = { showDeleteConfirm = true }) {
                        Text("删除", color = Danger)
                    }
                }
            }
            ErrorLine(error)
            if (detailLoading && p == null) {
                LoadingBox()
            }
            if (p != null) {
                val postId = p.optLong("id", 0L)
                Text(
                    p.optString("title", "无标题"),
                    color = TextMain, fontSize = 22.sp, fontWeight = FontWeight.Bold
                )
                Spacer(Modifier.height(6.dp))
                Text(
                    p.optString("username") + " · " + dateTimeText(p.optLong("created", 0L)) +
                        " · " + p.optInt("views", 0) + " 次阅读",
                    color = TextMuted, fontSize = 11.sp
                )
                Spacer(Modifier.height(12.dp))
                val cover = p.optString("cover")
                val body = p.optString("md")
                val mediaCount = p.optJSONArray("media")?.length() ?: 0
                if (cover.isNotBlank() && !body.contains(cover) && mediaCount == 0) {
                    RemoteImage(cover, baseUrl = api.baseUrl)
                    Spacer(Modifier.height(8.dp))
                }
                if (body.isNotBlank()) {
                    MarkdownText(body, baseSize = 14.sp, baseUrl = api.baseUrl)
                }
                MediaList(p.optJSONArray("media"), api.baseUrl, Modifier.padding(top = 4.dp))
                Spacer(Modifier.height(10.dp))
                Row(
                    Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    val liked = p.optBoolean("liked")
                    AppOutlinedButton(
                        text = (if (liked) "♥ " else "♡ ") + p.optInt("like_count", 0) + " 赞",
                        onClick = {
                            scope.launch {
                                try {
                                    val res = withContext(Dispatchers.IO) { api.blogLike(postId) }
                                    updateCurrent {
                                        it.put("liked", res.optBoolean("liked"))
                                        it.put("like_count", res.optInt("count", it.optInt("like_count", 0)))
                                    }
                                    reload++
                                } catch (e: Exception) {
                                    error = e.message ?: "操作失败"
                                }
                            }
                        },
                        contentColor = if (liked) Accent else TextMain
                    )
                    val faved = p.optBoolean("favorited")
                    AppOutlinedButton(
                        text = (if (faved) "★ " else "☆ ") + p.optInt("favorite_count", 0) + " 收藏",
                        onClick = {
                            scope.launch {
                                try {
                                    val res = withContext(Dispatchers.IO) { api.blogFavorite(postId) }
                                    updateCurrent {
                                        it.put("favorited", res.optBoolean("favorited"))
                                        it.put("favorite_count", res.optInt("count", it.optInt("favorite_count", 0)))
                                    }
                                    if (showFav) reload++
                                } catch (e: Exception) {
                                    error = e.message ?: "操作失败"
                                }
                            }
                        },
                        contentColor = if (faved) Accent else TextMain
                    )
                    AppOutlinedButton(
                        text = "分享到动态",
                        onClick = {
                            scope.launch {
                                try {
                                    withContext(Dispatchers.IO) { api.blogShare(postId) }
                                    Toast.makeText(context, "已分享到动态", Toast.LENGTH_SHORT).show()
                                } catch (e: Exception) {
                                    error = e.message ?: "分享失败"
                                }
                            }
                        }
                    )
                }
                Spacer(Modifier.height(16.dp))
                val comments = remember(p) { jsonArray(p, "comments") }
                val rootComments = remember(p) {
                    val ids = comments.map { it.optLong("id", 0L) }.toSet()
                    comments.filter { it.optLong("parent_id", 0L) <= 0L || !ids.contains(it.optLong("parent_id", 0L)) }
                }
                val repliesByParent = remember(p) {
                    val map = HashMap<Long, MutableList<JSONObject>>()
                    comments.forEach { c ->
                        val parentId = c.optLong("parent_id", 0L)
                        if (parentId > 0L) map.getOrPut(parentId) { ArrayList() }.add(c)
                    }
                    map
                }
                fun deleteComment(cid: Long) {
                    scope.launch {
                        try {
                            withContext(Dispatchers.IO) { api.blogCommentDelete(postId, cid) }
                            updateCurrent { obj ->
                                val arr = obj.optJSONArray("comments") ?: JSONArray()
                                val next = JSONArray()
                                for (i in 0 until arr.length()) {
                                    val item = arr.optJSONObject(i) ?: continue
                                    val iid = item.optLong("id", 0L)
                                    if (iid != cid && item.optLong("parent_id", 0L) != cid) next.put(item)
                                }
                                obj.put("comments", next)
                                obj.put("comment_count", next.length())
                            }
                        } catch (e: Exception) {
                            error = e.message ?: "删除失败"
                        }
                    }
                }
                CardBox(padding = 12.dp) {
                    Text(
                        "评论 ${comments.size}",
                        color = TextMain, fontSize = 14.sp, fontWeight = FontWeight.SemiBold
                    )
                    Spacer(Modifier.height(6.dp))
                    if (comments.isEmpty()) {
                        Text("还没有评论。", color = TextMuted, fontSize = 12.sp)
                    }
                    rootComments.forEach { c ->
                        val cid = c.optLong("id", 0L)
                        BlogCommentRow(
                            api = api, c = c, reply = false, isAdminViewer = isAdminViewer,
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
                                    BlogCommentRow(
                                        api = api, c = r, reply = true, isAdminViewer = isAdminViewer,
                                        onReply = { id, name -> replyTarget = id; replyName = name },
                                        onDelete = { deleteComment(r.optLong("id", 0L)) }
                                    )
                                }
                            }
                        }
                    }
                    Spacer(Modifier.height(8.dp))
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
                                    else "写下你的评论（支持 Markdown）…",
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
                                val text = commentText.trim()
                                if (text.isEmpty() || commentBusy) return@AppButton
                                commentBusy = true
                                error = ""
                                val target = replyTarget
                                scope.launch {
                                    try {
                                        val res = withContext(Dispatchers.IO) { api.blogComment(postId, text, target) }
                                        commentText = ""
                                        replyTarget = null
                                        replyName = ""
                                        val newComment = res.optJSONObject("comment")
                                        updateCurrent { obj ->
                                            val arr = obj.optJSONArray("comments") ?: JSONArray()
                                            if (newComment != null) arr.put(newComment)
                                            obj.put("comments", arr)
                                            obj.put("comment_count", arr.length())
                                        }
                                    } catch (e: Exception) {
                                        error = e.message ?: "评论失败"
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
            Spacer(Modifier.height(24.dp))
        }

        else -> LazyColumn(
            Modifier.fillMaxSize().padding(horizontal = 14.dp, vertical = 10.dp)
        ) {
            item {
                ScreenHeader("博客", "Markdown 长文 · 收藏 · 评论与分享") {
                    TextButton(onClick = { reload++ }) {
                        Text("刷新", color = TextMuted, fontSize = 12.sp)
                    }
                }
            }
            item {
                Row(
                    Modifier.fillMaxWidth().padding(bottom = 8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    TabPill("全部", active = !showFav) { showFav = false }
                    TabPill("我的收藏", active = showFav) { showFav = true }
                    Spacer(Modifier.weight(1f))
                    AppButton(
                        text = "写文章",
                        onClick = {
                            editingId = null
                            title = ""
                            md = ""
                            attached = emptyList()
                            error = ""
                            view = "compose"
                        }
                    )
                }
            }
            if (error.isNotBlank()) {
                item { ErrorLine(error) }
            }
            if (loading && posts.isEmpty()) {
                item { LoadingBox() }
            }
            if (!loading && posts.isEmpty()) {
                item {
                    EmptyHint(if (showFav) "还没有收藏的文章。" else "还没有文章，点击右上角写第一篇。")
                }
            }
            items(posts, key = { "blog-post-${it.optLong("id", 0L)}" }) { post ->
                CardBox(
                    padding = 13.dp,
                    modifier = Modifier.padding(vertical = 4.dp),
                    onClick = { open(post.optLong("id", 0L)) }
                ) {
                    Text(
                        post.optString("title", "无标题"),
                        color = TextMain, fontSize = 16.sp, fontWeight = FontWeight.SemiBold,
                        maxLines = 2, overflow = TextOverflow.Ellipsis
                    )
                    val excerpt = post.optString("excerpt")
                    if (excerpt.isNotBlank()) {
                        Spacer(Modifier.height(5.dp))
                        Text(
                            excerpt, color = TextMuted, fontSize = 12.sp,
                            maxLines = 2, overflow = TextOverflow.Ellipsis
                        )
                    }
                    Spacer(Modifier.height(8.dp))
                    Text(
                        post.optString("username") + " · " + dateTimeText(post.optLong("created", 0L)),
                        color = TextMuted, fontSize = 10.sp
                    )
                    Spacer(Modifier.height(3.dp))
                    Text(
                        "阅读 ${post.optInt("views", 0)} · 赞 ${post.optInt("like_count", 0)} · 收藏 ${post.optInt("favorite_count", 0)} · 评论 ${post.optInt("comment_count", 0)}",
                        color = TextMuted, fontSize = 10.sp
                    )
                }
            }
            item { Spacer(Modifier.height(16.dp)) }
        }
    }

    if (showDeleteConfirm) {
        AlertDialog(
            onDismissRequest = { showDeleteConfirm = false },
            title = { Text("删除文章") },
            text = { Text("确定删除这篇文章吗？此操作无法撤销。") },
            confirmButton = {
                TextButton(onClick = {
                    showDeleteConfirm = false
                    val id = current?.optLong("id", 0L) ?: 0L
                    if (id <= 0) return@TextButton
                    scope.launch {
                        try {
                            withContext(Dispatchers.IO) { api.blogDelete(id) }
                            current = null
                            view = "list"
                            reload++
                        } catch (e: Exception) {
                            error = e.message ?: "删除失败"
                        }
                    }
                }) { Text("删除", color = Danger) }
            },
            dismissButton = {
                TextButton(onClick = { showDeleteConfirm = false }) { Text("取消") }
            }
        )
    }
}
