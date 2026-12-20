package com.multipleuni.app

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
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject

@Composable
fun HomeScreen(
    api: ApiClient,
    onOpenBlog: (Long) -> Unit,
    onOpenInbox: () -> Unit,
    onOpenSocial: () -> Unit
) {
    var sidebar by remember { mutableStateOf<JSONObject?>(null) }
    var posts by remember { mutableStateOf<List<JSONObject>>(emptyList()) }
    var loading by remember { mutableStateOf(true) }
    var error by remember { mutableStateOf("") }
    var reload by remember { mutableStateOf(0) }

    LaunchedEffect(reload) {
        loading = true
        val errors = ArrayList<String>()
        try {
            sidebar = withContext(Dispatchers.IO) { api.sidebar() }
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            errors.add(e.message ?: "侧栏加载失败")
        }
        try {
            val feed = withContext(Dispatchers.IO) { api.socialFeed() }
            posts = jsonArray(feed, "posts")
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            errors.add(e.message ?: "动态加载失败")
        }
        error = errors.joinToString(" · ")
        loading = false
    }

    LazyColumn(
        Modifier.fillMaxSize().padding(horizontal = 14.dp, vertical = 10.dp)
    ) {
        item {
            ScreenHeader("首页", "MultipleUni 社区总览") {
                TextButton(onClick = { reload++ }) {
                    Text("刷新", color = TextMuted, fontSize = 12.sp)
                }
            }
        }
        if (error.isNotBlank()) {
            item { ErrorLine(error) }
        }
        if (loading && sidebar == null && posts.isEmpty()) {
            item { LoadingBox() }
        }
        val side = sidebar
        if (side != null) {
            item {
                InfoRail(side, onOpenBlog, onOpenInbox)
                Spacer(Modifier.height(14.dp))
            }
        }
        item {
            Row(
                Modifier.fillMaxWidth().padding(bottom = 4.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text("最新动态", color = TextMain, fontSize = 16.sp, fontWeight = FontWeight.SemiBold)
                Spacer(Modifier.weight(1f))
                TextButton(onClick = onOpenSocial) {
                    Text("全部动态 →", color = Accent, fontSize = 12.sp)
                }
            }
        }
        if (posts.isEmpty() && !loading) {
            item { EmptyHint("还没有动态，去「动态」发布第一条吧。") }
        }
        items(posts, key = { "home-post-${it.optLong("id", 0L)}" }) { post ->
            HomePostCard(api, post)
            Spacer(Modifier.height(8.dp))
        }
        item { Spacer(Modifier.height(16.dp)) }
    }
}

@Composable
private fun InfoRail(
    side: JSONObject,
    onOpenBlog: (Long) -> Unit,
    onOpenInbox: () -> Unit
) {
    Column(
        Modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(10.dp)
    ) {
        // 当前在线用户
        RailCard {
            RailTitle("当前在线用户")
            Row(verticalAlignment = Alignment.Bottom) {
                Text(
                    "${side.optInt("online", 0)}",
                    color = Accent, fontSize = 30.sp, fontWeight = FontWeight.Bold
                )
                Spacer(Modifier.width(8.dp))
                Text(
                    "最近 5 分钟活跃", color = TextMuted, fontSize = 11.sp,
                    modifier = Modifier.padding(bottom = 4.dp)
                )
            }
        }

        // 主要话题热度
        RailCard {
            RailTitle("主要话题热度")
            val topics = jsonArray(side, "topics")
            if (topics.isEmpty()) {
                EmptyHint("暂无话题数据")
            } else {
                val maxScore = topics.maxOfOrNull { it.optInt("score", 0) }?.coerceAtLeast(1) ?: 1
                topics.take(5).forEach { topic ->
                    val score = topic.optInt("score", 0)
                    val fraction = (score.toFloat() / maxScore.toFloat()).coerceIn(0.08f, 1f)
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(
                            "#${topic.optString("tag")}", color = TextMain, fontSize = 12.sp,
                            maxLines = 1, overflow = TextOverflow.Ellipsis,
                            modifier = Modifier.weight(1f)
                        )
                        val strength = topic.optString("strength")
                        if (strength.isNotBlank()) {
                            Text(strength, color = Accent, fontSize = 10.sp)
                        }
                    }
                    Spacer(Modifier.height(3.dp))
                    Box(
                        Modifier.fillMaxWidth().height(4.dp).clip(RoundedCornerShape(999.dp))
                            .background(InputBg)
                    ) {
                        Box(
                            Modifier.fillMaxWidth(fraction).height(4.dp)
                                .clip(RoundedCornerShape(999.dp))
                                .background(Brush.horizontalGradient(listOf(AccentDeep, Accent)))
                        )
                    }
                    Spacer(Modifier.height(7.dp))
                }
            }
        }

        // 服务器信息
        RailCard {
            RailTitle("服务器信息")
            val server = side.optJSONObject("server")
            if (server == null) {
                EmptyHint("正在读取…")
            } else {
                val online = server.optBoolean("online")
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Box(
                        Modifier.size(8.dp).clip(CircleShape)
                            .background(if (online) Ok else Danger)
                    )
                    Spacer(Modifier.width(6.dp))
                    Text(
                        if (online) "MC 服务器在线" else "MC 服务器离线",
                        color = if (online) Ok else Danger,
                        fontSize = 14.sp, fontWeight = FontWeight.SemiBold
                    )
                }
                Spacer(Modifier.height(6.dp))
                Text(
                    "${server.optInt("players_online", 0)} / ${server.optInt("players_max", 0)} 名玩家在线",
                    color = TextMain, fontSize = 13.sp
                )
                val addr = server.optString("address")
                if (addr.isNotBlank()) {
                    Text("端口 $addr", color = TextMuted, fontSize = 12.sp)
                }
                val pub = server.optString("public")
                if (pub.isNotBlank()) {
                    Text(pub, color = TextMuted, fontSize = 11.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                }
            }
        }

        // 最新通知
        RailCard(onClick = onOpenInbox) {
            RailTitle("最新通知")
            val notifications = jsonArray(side, "notifications")
            if (notifications.isEmpty()) {
                EmptyHint("暂无通知")
            } else {
                notifications.take(3).forEach { n ->
                    val unread = !n.optBoolean("read")
                    Row(verticalAlignment = Alignment.Top) {
                        if (unread) {
                            Box(
                                Modifier.padding(top = 5.dp).size(6.dp).clip(CircleShape)
                                    .background(Accent)
                            )
                            Spacer(Modifier.width(6.dp))
                        }
                        Column(Modifier.weight(1f)) {
                            Text(
                                n.optString("text", "新消息"), color = TextMain, fontSize = 12.sp,
                                maxLines = 2, overflow = TextOverflow.Ellipsis
                            )
                            Text(
                                timeText(n.optLong("created", 0L)),
                                color = TextMuted, fontSize = 10.sp
                            )
                        }
                    }
                    Spacer(Modifier.height(7.dp))
                }
            }
        }

        // 当前最火博客
        RailCard {
            RailTitle("当前最火博客")
            val blog = side.optJSONObject("blog")
            if (blog == null) {
                EmptyHint("暂无文章")
            } else {
                Column(
                    Modifier.fillMaxWidth().clickable { onOpenBlog(blog.optLong("id", 0L)) }
                ) {
                    Text(
                        blog.optString("title", "无标题"),
                        color = TextMain, fontSize = 14.sp, fontWeight = FontWeight.SemiBold,
                        maxLines = 3, overflow = TextOverflow.Ellipsis
                    )
                    Spacer(Modifier.height(4.dp))
                    Text(
                        blog.optString("username") + " · " + blog.optInt("views", 0) + " 次阅读",
                        color = TextMuted, fontSize = 11.sp
                    )
                    Spacer(Modifier.height(4.dp))
                    val excerpt = blog.optString("excerpt")
                    if (excerpt.isNotBlank()) {
                        Text(
                            excerpt, color = TextMuted, fontSize = 11.sp,
                            maxLines = 2, overflow = TextOverflow.Ellipsis
                        )
                    }
                    Spacer(Modifier.height(6.dp))
                    Text("阅读全文 →", color = Accent, fontSize = 11.sp)
                }
            }
        }
    }
}

@Composable
private fun RailCard(onClick: (() -> Unit)? = null, content: @Composable () -> Unit) {
    var base = Modifier.fillMaxWidth().clip(RoundedCornerShape(14.dp)).background(Surface)
        .border(1.dp, Border, RoundedCornerShape(14.dp))
    if (onClick != null) base = base.clickable(onClick = onClick)
    Column(base.padding(12.dp)) { content() }
}

@Composable
private fun RailTitle(text: String) {
    Text(text, color = TextMuted, fontSize = 11.sp, fontWeight = FontWeight.Medium)
    Spacer(Modifier.height(6.dp))
}

@Composable
private fun HomePostCard(api: ApiClient, post: JSONObject) {
    CardBox(padding = 12.dp) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            RemoteAvatar(post.optString("avatar"), 30.dp, api.baseUrl, post.optString("username", "成员"))
            Spacer(Modifier.width(8.dp))
            Column(Modifier.weight(1f)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        post.optString("username", "成员"),
                        color = Accent, fontSize = 12.sp, fontWeight = FontWeight.SemiBold,
                        maxLines = 1, overflow = TextOverflow.Ellipsis
                    )
                    if (post.optBoolean("is_ai")) {
                        Spacer(Modifier.width(5.dp))
                        StatePill("AI", Ok)
                    }
                }
                Text(timeText(post.optLong("created", 0L)), color = TextMuted, fontSize = 10.sp)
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
                color = if (post.optBoolean("liked")) Accent else TextMuted, fontSize = 11.sp
            )
            Spacer(Modifier.width(12.dp))
            Text("评论 ${post.optInt("comment_count", 0)}", color = TextMuted, fontSize = 11.sp)
        }
    }
}
