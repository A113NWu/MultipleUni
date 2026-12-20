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
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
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
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.text.SimpleDateFormat
import java.util.Locale

@Composable
fun McScreen(api: ApiClient) {
    val context = LocalContext.current
    val clipboard = LocalClipboardManager.current
    var status by remember { mutableStateOf<JSONObject?>(null) }
    var loading by remember { mutableStateOf(true) }
    var error by remember { mutableStateOf("") }
    var reload by remember { mutableStateOf(0) }

    LaunchedEffect(reload) {
        loading = true
        try {
            status = withContext(Dispatchers.IO) { api.mcStatus() }
            error = ""
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            error = e.message ?: "MC 状态加载失败"
        } finally {
            loading = false
        }
    }

    fun copy(label: String, value: String) {
        if (value.isBlank()) return
        clipboard.setText(AnnotatedString(value))
        Toast.makeText(context, "已复制$label", Toast.LENGTH_SHORT).show()
    }

    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState())
            .padding(horizontal = 14.dp, vertical = 10.dp)
    ) {
        ScreenHeader("MC 服务器", "Minecraft 服务器状态与加入方式") {
            TextButton(onClick = { reload++ }) {
                Text("刷新", color = TextMuted, fontSize = 12.sp)
            }
        }
        ErrorLine(error)
        if (loading && status == null) {
            LoadingBox()
        }
        val s = status
        if (s != null) {
            val online = s.optBoolean("online")
            CardBox(padding = 14.dp) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Box(
                        Modifier.size(9.dp).clip(CircleShape)
                            .background(if (online) Ok else Danger)
                    )
                    Spacer(Modifier.width(8.dp))
                    Text(
                        if (online) "服务器在线" else "服务器离线",
                        color = if (online) Ok else Danger,
                        fontSize = 16.sp, fontWeight = FontWeight.Bold
                    )
                }
                val motd = s.optString("motd")
                if (motd.isNotBlank()) {
                    Spacer(Modifier.height(8.dp))
                    Text(motd, color = TextMain, fontSize = 13.sp)
                }
                Spacer(Modifier.height(10.dp))
                val version = s.optString("version")
                if (version.isNotBlank()) {
                    Text("版本：$version", color = TextMuted, fontSize = 12.sp)
                }
                Text(
                    "玩家：${s.optInt("players_online", 0)} / ${s.optInt("players_max", 0)}",
                    color = TextMuted, fontSize = 12.sp
                )
                Text("端口：${s.optString("address")}", color = TextMuted, fontSize = 12.sp)
            }

            Spacer(Modifier.height(12.dp))
            CardBox(padding = 14.dp) {
                Text("加入地址", color = TextMain, fontSize = 14.sp, fontWeight = FontWeight.SemiBold)
                Spacer(Modifier.height(8.dp))
                AddressRow("局域网地址", s.optString("lan")) { copy("局域网地址", s.optString("lan")) }
                Spacer(Modifier.height(8.dp))
                val pub = s.optString("public")
                AddressRow("公网地址", pub) { copy("公网地址", pub) }
                Spacer(Modifier.height(8.dp))
                AddressRow("服务器端口", s.optString("address")) { copy("端口", s.optString("address")) }
            }

            Spacer(Modifier.height(12.dp))
            CardBox(padding = 14.dp) {
                Text(
                    "在线玩家（${s.optInt("players_online", 0)}）",
                    color = TextMain, fontSize = 14.sp, fontWeight = FontWeight.SemiBold
                )
                Spacer(Modifier.height(6.dp))
                val sample = jsonArray(s, "sample")
                if (sample.isEmpty()) {
                    Text("当前没有可见的在线玩家。", color = TextMuted, fontSize = 12.sp)
                } else {
                    Row(
                        Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                        horizontalArrangement = Arrangement.spacedBy(6.dp)
                    ) {
                        sample.forEach { p ->
                            Box(
                                Modifier.clip(RoundedCornerShape(999.dp)).background(InputBg)
                                    .border(1.dp, Border, RoundedCornerShape(999.dp))
                                    .padding(horizontal = 9.dp, vertical = 5.dp)
                            ) {
                                Text(p.optString("name", "玩家"), color = TextMain, fontSize = 12.sp)
                            }
                        }
                    }
                }
            }

            Spacer(Modifier.height(12.dp))
            CardBox(padding = 14.dp) {
                Text(
                    "模组（${s.optInt("mods", 0)} 个）",
                    color = TextMain, fontSize = 14.sp, fontWeight = FontWeight.SemiBold
                )
                Spacer(Modifier.height(6.dp))
                val mods = s.optJSONArray("mod_names")
                if (mods == null || mods.length() == 0) {
                    Text("未检测到模组列表。", color = TextMuted, fontSize = 12.sp)
                } else {
                    val names = ArrayList<String>()
                    for (i in 0 until minOf(mods.length(), 40)) {
                        names.add(mods.optString(i))
                    }
                    Text(
                        names.joinToString(" · ") + if (mods.length() > 40) " 等" else "",
                        color = TextMuted, fontSize = 12.sp
                    )
                }
            }

            Spacer(Modifier.height(12.dp))
            CardBox(padding = 14.dp) {
                Text("加入说明", color = TextMain, fontSize = 14.sp, fontWeight = FontWeight.SemiBold)
                Spacer(Modifier.height(6.dp))
                val ver = s.optString("version")
                Text(
                    "1. 打开 Minecraft${if (ver.isNotBlank()) "（$ver）" else ""}\n" +
                        "2. 进入「多人游戏」→「添加服务器」\n" +
                        "3. 在服务器地址中填入上面的局域网或公网地址\n" +
                        "4. 确认端口为 ${s.optString("address")} 后加入世界\n" +
                        "5. 需要模组整合包时，可从网页端 MC 页面下载",
                    color = TextMuted, fontSize = 12.sp, lineHeight = 20.sp
                )
            }
            Spacer(Modifier.height(20.dp))
        }
    }
}

@Composable
private fun AddressRow(label: String, value: String, onCopy: () -> Unit) {
    Row(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(10.dp)).background(InputBg)
            .border(1.dp, Border, RoundedCornerShape(10.dp))
            .padding(horizontal = 10.dp, vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Column(Modifier.weight(1f)) {
            Text(label, color = TextMuted, fontSize = 10.sp)
            Text(
                value.ifBlank { "未设置" }, color = TextMain, fontSize = 13.sp,
                fontFamily = androidx.compose.ui.text.font.FontFamily.Monospace,
                maxLines = 1, overflow = TextOverflow.Ellipsis
            )
        }
        Spacer(Modifier.width(8.dp))
        AppOutlinedButton(
            text = "复制",
            onClick = onCopy,
            enabled = value.isNotBlank()
        )
    }
}

// ---------------- 活动 ----------------

private fun parseActivityTime(value: String): Long? {
    val v = value.trim()
    if (v.isEmpty()) return null
    return try {
        SimpleDateFormat("yyyy-MM-dd'T'HH:mm", Locale.getDefault()).parse(v)?.time
    } catch (_: Exception) {
        null
    }
}

private fun activityState(item: JSONObject): String {
    if (!item.optBoolean("enabled", true)) return "未上线"
    val now = System.currentTimeMillis()
    val deadline = parseActivityTime(item.optString("deadline"))
    if (item.optBoolean("ended") || (deadline != null && now >= deadline)) return "已结束"
    val start = parseActivityTime(item.optString("start"))
    if (start != null && now < start) return "即将开始"
    return "进行中"
}

private fun activityStateColor(label: String): Color = when (label) {
    "进行中" -> Ok
    "即将开始" -> Warn
    "已结束" -> TextMuted
    else -> Danger
}

private fun activityActive(item: JSONObject): Boolean {
    if (!item.optBoolean("enabled", true)) return false
    val now = System.currentTimeMillis()
    val start = parseActivityTime(item.optString("start"))
    val deadline = parseActivityTime(item.optString("deadline"))
    val started = start == null || now >= start
    val ended = item.optBoolean("ended") || (deadline != null && now >= deadline)
    return started && !ended
}

private fun prettyTime(value: String, emptyLabel: String): String {
    val v = value.trim()
    if (v.isEmpty()) return emptyLabel
    return v.replace('T', ' ')
}

@Composable
fun ActivitiesScreen(api: ApiClient, me: JSONObject) {
    var items by remember { mutableStateOf<List<JSONObject>>(emptyList()) }
    var loading by remember { mutableStateOf(true) }
    var error by remember { mutableStateOf("") }
    var reload by remember { mutableStateOf(0) }
    var selected by remember { mutableStateOf<JSONObject?>(null) }

    LaunchedEffect(reload) {
        loading = true
        try {
            val res = withContext(Dispatchers.IO) { api.activitiesList() }
            items = jsonArray(res, "items")
            if (selected == null) error = ""
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            error = e.message ?: "活动加载失败"
        } finally {
            loading = false
        }
    }

    val current = selected
    if (current != null) {
        ActivityDetail(
            api = api,
            me = me,
            item = current,
            onBack = { selected = null; error = ""; reload++ }
        )
        return
    }

    LazyColumn(
        Modifier.fillMaxSize().padding(horizontal = 14.dp, vertical = 10.dp)
    ) {
        item {
            ScreenHeader("活动", "摄影比赛与图文活动") {
                TextButton(onClick = { reload++ }) {
                    Text("刷新", color = TextMuted, fontSize = 12.sp)
                }
            }
        }
        if (error.isNotBlank()) item { ErrorLine(error) }
        if (loading && items.isEmpty()) item { LoadingBox() }
        if (!loading && items.isEmpty() && error.isBlank()) {
            item { EmptyHint("暂时没有已上线的活动。") }
        }
        items(items, key = { "activity-${it.optLong("id", 0L)}" }) { item ->
            ActivityCard(item) { selected = item; error = "" }
            Spacer(Modifier.height(8.dp))
        }
        item { Spacer(Modifier.height(16.dp)) }
    }
}

@Composable
private fun ActivityCard(item: JSONObject, onClick: () -> Unit) {
    val state = activityState(item)
    CardBox(padding = 14.dp, modifier = Modifier.padding(vertical = 2.dp), onClick = onClick) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            StatePill(if (item.optString("kind") == "photo") "摄影比赛" else "图文活动", Accent)
            Spacer(Modifier.width(6.dp))
            StatePill(state, activityStateColor(state))
        }
        Spacer(Modifier.height(8.dp))
        Text(
            item.optString("title", "活动"),
            color = TextMain, fontSize = 17.sp, fontWeight = FontWeight.Bold,
            maxLines = 2, overflow = TextOverflow.Ellipsis
        )
        val subtitle = item.optString("subtitle")
        if (subtitle.isNotBlank()) {
            Spacer(Modifier.height(4.dp))
            Text(
                subtitle, color = TextMuted, fontSize = 12.sp,
                maxLines = 2, overflow = TextOverflow.Ellipsis
            )
        }
        Spacer(Modifier.height(8.dp))
        Text(
            "开始：${prettyTime(item.optString("start"), "立即")} · 截止：${prettyTime(item.optString("deadline"), "未设置")}",
            color = TextMuted, fontSize = 11.sp
        )
    }
}

@Composable
private fun ActivityDetail(
    api: ApiClient,
    me: JSONObject,
    item: JSONObject,
    onBack: () -> Unit
) {
    val scope = rememberCoroutineScope()
    val context = LocalContext.current
    val profile = me.optJSONObject("user") ?: me
    val myUid = profile.optLong("id", 0L)
    val isAdminViewer = profile.optBoolean("is_admin")
    val aid = item.optLong("id", 0L)
    val isPhoto = item.optString("kind") == "photo"
    val active = activityActive(item)
    val state = activityState(item)

    var entries by remember { mutableStateOf<List<JSONObject>>(emptyList()) }
    var entriesLoading by remember { mutableStateOf(false) }
    var entriesError by remember { mutableStateOf("") }
    var entriesReload by remember { mutableStateOf(0) }
    var entryTitle by remember { mutableStateOf("") }
    var uploading by remember { mutableStateOf(false) }
    var votingId by remember { mutableStateOf(0L) }
    var deleteTarget by remember { mutableStateOf<JSONObject?>(null) }
    var notice by remember { mutableStateOf("") }

    LaunchedEffect(isPhoto, entriesReload) {
        if (!isPhoto) return@LaunchedEffect
        entriesLoading = true
        try {
            val res = withContext(Dispatchers.IO) { api.contestList() }
            val all = jsonArray(res, "entries")
            entries = all.filter { it.optInt("aid", 1) == aid.toInt() }
            entriesError = ""
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            entriesError = e.message ?: "作品加载失败"
        } finally {
            entriesLoading = false
        }
    }

    val picker = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri == null) return@rememberLauncherForActivityResult
        scope.launch {
            uploading = true
            notice = ""
            entriesError = ""
            try {
                val rawName = displayName(context, uri)
                val mime = mimeOf(context, uri, rawName)
                val name = ensureImageName(rawName, mime)
                val bytes = withContext(Dispatchers.IO) { readUriBytes(context, uri) }
                if (bytes.size > 15 * 1024 * 1024) throw IllegalStateException("图片超过 15MB")
                val title = entryTitle.trim().ifBlank { "无题" }
                withContext(Dispatchers.IO) { api.contestUpload(aid, title, bytes, name, mime) }
                entryTitle = ""
                notice = "投稿成功"
                entriesReload++
            } catch (e: Exception) {
                entriesError = e.message ?: "上传失败"
            } finally {
                uploading = false
            }
        }
    }

    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState())
            .padding(horizontal = 14.dp, vertical = 10.dp)
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            TextButton(onClick = onBack) { Text("← 返回", color = TextMuted) }
            Spacer(Modifier.weight(1f))
        }
        Row(verticalAlignment = Alignment.CenterVertically) {
            StatePill(if (isPhoto) "摄影比赛" else "图文活动", Accent)
            Spacer(Modifier.width(6.dp))
            StatePill(state, activityStateColor(state))
        }
        Spacer(Modifier.height(8.dp))
        Text(
            item.optString("title", "活动"),
            color = TextMain, fontSize = 22.sp, fontWeight = FontWeight.Bold
        )
        val subtitle = item.optString("subtitle")
        if (subtitle.isNotBlank()) {
            Spacer(Modifier.height(6.dp))
            Text(subtitle, color = TextMuted, fontSize = 13.sp)
        }
        Spacer(Modifier.height(10.dp))
        Row(
            Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            TimePill("开始：" + prettyTime(item.optString("start"), "立即"))
            TimePill("截止：" + prettyTime(item.optString("deadline"), "未设置"))
        }
        Spacer(Modifier.height(12.dp))
        val desc = item.optString("desc")
        if (desc.isNotBlank()) {
            CardBox(padding = 14.dp) {
                Text("活动说明", color = TextMain, fontSize = 14.sp, fontWeight = FontWeight.SemiBold)
                Spacer(Modifier.height(6.dp))
                MarkdownText(desc, baseSize = 13.5.sp, baseUrl = api.baseUrl)
            }
            Spacer(Modifier.height(12.dp))
        }
        val rules = item.optString("rules")
        if (rules.isNotBlank()) {
            CardBox(padding = 14.dp) {
                Text("活动规则", color = TextMain, fontSize = 14.sp, fontWeight = FontWeight.SemiBold)
                Spacer(Modifier.height(6.dp))
                MarkdownText(rules, baseSize = 13.5.sp, baseUrl = api.baseUrl)
            }
            Spacer(Modifier.height(12.dp))
        }
        if (isPhoto) {
            CardBox(padding = 14.dp) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        "参赛作品（${entries.size}）",
                        color = TextMain, fontSize = 14.sp, fontWeight = FontWeight.SemiBold
                    )
                    Spacer(Modifier.weight(1f))
                    TextButton(onClick = { entriesReload++ }) {
                        Text("刷新", color = TextMuted, fontSize = 11.sp)
                    }
                }
                if (active) {
                    Spacer(Modifier.height(4.dp))
                    OutlinedTextField(
                        value = entryTitle,
                        onValueChange = { entryTitle = it },
                        label = { Text("作品标题（选填）") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth()
                    )
                    Spacer(Modifier.height(8.dp))
                    AppButton(
                        text = if (uploading) "上传中…" else "上传作品图片",
                        onClick = { picker.launch(arrayOf("image/*")) },
                        enabled = !uploading,
                        loading = uploading
                    )
                    Spacer(Modifier.height(4.dp))
                } else {
                    Spacer(Modifier.height(4.dp))
                    Text(
                        if (state == "即将开始") "活动尚未开始，开始后即可投稿与投票。"
                        else "活动已结束，投稿与投票已关闭。",
                        color = TextMuted, fontSize = 12.sp
                    )
                }
                NoticeLine(notice)
                ErrorLine(entriesError)
                if (entriesLoading && entries.isEmpty()) {
                    LoadingBox()
                }
                if (!entriesLoading && entries.isEmpty()) {
                    EmptyHint("还没有作品。")
                }
            }
            entries.forEach { entry ->
                Spacer(Modifier.height(10.dp))
                ContestEntryCard(
                    api = api,
                    entry = entry,
                    myUid = myUid,
                    isAdminViewer = isAdminViewer,
                    active = active,
                    voting = votingId == entry.optLong("id", 0L),
                    onVote = {
                        val id = entry.optLong("id", 0L)
                        if (id <= 0 || votingId != 0L) return@ContestEntryCard
                        votingId = id
                        entriesError = ""
                        scope.launch {
                            try {
                                withContext(Dispatchers.IO) { api.contestVote(id) }
                                entriesReload++
                            } catch (e: Exception) {
                                entriesError = e.message ?: "投票失败"
                            } finally {
                                votingId = 0L
                            }
                        }
                    },
                    onDelete = { deleteTarget = entry }
                )
            }
            Spacer(Modifier.height(12.dp))
        }
        Spacer(Modifier.height(20.dp))
    }

    val target = deleteTarget
    if (target != null) {
        AlertDialog(
            onDismissRequest = { deleteTarget = null },
            title = { Text("删除作品") },
            text = { Text("确定删除作品「${target.optString("title", "无题")}」吗？") },
            confirmButton = {
                TextButton(onClick = {
                    val id = target.optLong("id", 0L)
                    deleteTarget = null
                    scope.launch {
                        try {
                            withContext(Dispatchers.IO) { api.contestDelete(id) }
                            entriesReload++
                        } catch (e: Exception) {
                            entriesError = e.message ?: "删除失败"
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
private fun TimePill(text: String) {
    Box(
        Modifier.clip(RoundedCornerShape(999.dp)).background(InputBg)
            .border(1.dp, Border, RoundedCornerShape(999.dp))
            .padding(horizontal = 10.dp, vertical = 5.dp)
    ) {
        Text(text, color = TextMuted, fontSize = 11.sp)
    }
}

@Composable
private fun ContestEntryCard(
    api: ApiClient,
    entry: JSONObject,
    myUid: Long,
    isAdminViewer: Boolean,
    active: Boolean,
    voting: Boolean,
    onVote: () -> Unit,
    onDelete: () -> Unit
) {
    val mine = entry.optLong("uid", 0L) == myUid && myUid > 0
    CardBox(padding = 12.dp) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(
                entry.optString("username", "成员"),
                color = Accent, fontSize = 12.sp, fontWeight = FontWeight.SemiBold
            )
            if (entry.optBoolean("is_ai")) {
                Spacer(Modifier.width(5.dp))
                StatePill("AI", Ok)
            }
            Spacer(Modifier.weight(1f))
            Text("${entry.optInt("count", 0)} 票", color = TextMain, fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
        }
        Spacer(Modifier.height(4.dp))
        Text(
            entry.optString("title", "无题"),
            color = TextMain, fontSize = 15.sp, fontWeight = FontWeight.SemiBold
        )
        Spacer(Modifier.height(8.dp))
        RemoteImage(entry.optString("url"), baseUrl = api.baseUrl)
        Spacer(Modifier.height(8.dp))
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(timeText(entry.optLong("created", 0L)), color = TextMuted, fontSize = 10.sp)
            Spacer(Modifier.weight(1f))
            if (mine || isAdminViewer) {
                TextButton(onClick = onDelete) {
                    Text("删除", color = Danger, fontSize = 11.sp)
                }
            }
            val voted = entry.optBoolean("voted")
            if (voted) {
                StatePill("已投票", Accent)
            } else if (active) {
                Spacer(Modifier.width(6.dp))
                AppOutlinedButton(
                    text = if (voting) "投票中…" else "投票",
                    onClick = onVote,
                    enabled = !voting,
                    contentColor = Accent
                )
            }
        }
    }
}

fun ensureImageName(name: String, mime: String): String {
    val ext = name.substringAfterLast('.', "").lowercase(Locale.ROOT)
    if (ext in listOf("jpg", "jpeg", "png", "webp", "gif")) return name
    val mimeExt = when {
        mime.contains("png") -> "png"
        mime.contains("gif") -> "gif"
        mime.contains("webp") -> "webp"
        else -> "jpg"
    }
    val base = if (name.contains('.')) name.substringBeforeLast('.') else name
    return "$base.$mimeExt"
}
