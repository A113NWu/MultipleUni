package com.multipleuni.app

import android.content.pm.PackageManager
import android.os.Build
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
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.DrawerValue
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.ModalDrawerSheet
import androidx.compose.material3.ModalNavigationDrawer
import androidx.compose.material3.Text
import androidx.compose.material3.rememberDrawerState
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
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject

private data class NavItem(val id: String, val label: String, val icon: String)

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun MainScreen(
    api: ApiClient,
    me: JSONObject,
    onLogout: () -> Unit,
    onChangeServer: (String) -> Unit,
    onMeChanged: (JSONObject) -> Unit,
    dark: Boolean,
    onToggleTheme: () -> Unit
) {
    val drawerState = rememberDrawerState(DrawerValue.Closed)
    val scope = rememberCoroutineScope()
    val context = LocalContext.current
    var screen by remember { mutableStateOf("home") }
    var blogOpenId by remember { mutableStateOf<Long?>(null) }
    var badgeTick by remember { mutableStateOf(0) }
    var notifyUnread by remember { mutableStateOf(0) }
    var dmUnread by remember { mutableStateOf(0) }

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
                notifyUnread = res.optInt("unread", 0)
                try {
                    dmUnread = withContext(Dispatchers.IO) { api.dmThreads().optInt("unread", 0) }
                } catch (_: Exception) {
                }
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
            } catch (e: CancellationException) {
                throw e
            } catch (_: Exception) {
            }
            delay(45000)
        }
    }

    LaunchedEffect(badgeTick) {
        try {
            notifyUnread = withContext(Dispatchers.IO) { api.notifyUnread().optInt("unread", 0) }
        } catch (_: Exception) {
        }
        try {
            dmUnread = withContext(Dispatchers.IO) { api.dmThreads().optInt("unread", 0) }
        } catch (_: Exception) {
        }
    }

    val profile = me.optJSONObject("user") ?: me
    val username = profile.optString("name").ifBlank { profile.optString("username") }
        .ifBlank { "成员" }
    val avatar = profile.optString("avatar")
    val isAdmin = profile.optBoolean("is_admin")
    val combinedUnread = notifyUnread + dmUnread

    val navItems = remember(isAdmin) {
        buildList {
            add(NavItem("home", "首页", "⌂"))
            add(NavItem("social", "动态", "◎"))
            add(NavItem("blog", "博客", "▤"))
            add(NavItem("mc", "MC", "⛏"))
            add(NavItem("activities", "活动", "✦"))
            add(NavItem("chat", "聊天室", "✳"))
            add(NavItem("federation", "联邦", "⇄"))
            if (isAdmin) add(NavItem("ops", "运维", "⚙"))
            else add(NavItem("ops", "反馈", "✎"))
            add(NavItem("cloud", "云盘", "☁"))
            add(NavItem("inbox", "消息通知", "✉"))
            add(NavItem("profile", "设置", "◉"))
        }
    }

    fun select(id: String) {
        screen = id
        scope.launch { drawerState.close() }
    }

    ModalNavigationDrawer(
        drawerState = drawerState,
        drawerContent = {
            ModalDrawerSheet(
                modifier = Modifier.width(286.dp),
                drawerContainerColor = Surface,
                drawerContentColor = TextMain,
                drawerShape = RoundedCornerShape(topEnd = 20.dp, bottomEnd = 20.dp)
            ) {
                Column(Modifier.fillMaxSize().padding(horizontal = 12.dp, vertical = 18.dp)) {
                    Column(Modifier.padding(horizontal = 10.dp)) {
                        BrandWordmark(size = 21)
                        Spacer(Modifier.height(5.dp))
                        Text(shortServer(api.baseUrl), color = TextMuted, fontSize = 11.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    }
                    Spacer(Modifier.height(18.dp))
                    Column(
                        Modifier.weight(1f).verticalScroll(rememberScrollState()),
                        verticalArrangement = Arrangement.spacedBy(4.dp)
                    ) {
                        navItems.forEach { item ->
                            DrawerRow(item, active = screen == item.id) { select(item.id) }
                        }
                    }
                    Spacer(Modifier.height(10.dp))
                    Row(
                        Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp)).background(InputBg)
                            .border(1.dp, Border, RoundedCornerShape(12.dp))
                            .clickable { select("profile") }
                            .padding(horizontal = 10.dp, vertical = 9.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        RemoteAvatar(avatar, 30.dp, api.baseUrl, username)
                        Spacer(Modifier.width(9.dp))
                        Column(Modifier.weight(1f)) {
                            Text(username, color = TextMain, fontSize = 13.sp, fontWeight = FontWeight.SemiBold, maxLines = 1, overflow = TextOverflow.Ellipsis)
                            Text(
                                profile.optString("sponsor").ifBlank { if (isAdmin) "管理员" else "成员" },
                                color = TextMuted, fontSize = 10.sp, maxLines = 1, overflow = TextOverflow.Ellipsis
                            )
                        }
                    }
                    Spacer(Modifier.height(8.dp))
                    Text(
                        shortServer(api.baseUrl),
                        color = TextMuted, fontSize = 10.sp,
                        modifier = Modifier.padding(horizontal = 10.dp),
                        maxLines = 1, overflow = TextOverflow.Ellipsis
                    )
                }
            }
        }
    ) {
        Column(Modifier.fillMaxSize().background(Bg)) {
            Row(
                Modifier.fillMaxWidth().padding(horizontal = 10.dp, vertical = 9.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Box(
                    Modifier.size(36.dp).clip(RoundedCornerShape(10.dp)).background(InputBg)
                        .border(1.dp, Border, RoundedCornerShape(10.dp))
                        .clickable { scope.launch { drawerState.open() } },
                    contentAlignment = Alignment.Center
                ) {
                    Text("☰", color = TextMain, fontSize = 18.sp)
                }
                Spacer(Modifier.width(9.dp))
                BrandWordmark(size = 15)
                Spacer(Modifier.weight(1f))
                Box(
                    Modifier.size(36.dp).clip(RoundedCornerShape(10.dp)).background(InputBg)
                        .border(1.dp, Border, RoundedCornerShape(10.dp))
                        .clickable { onToggleTheme() },
                    contentAlignment = Alignment.Center
                ) {
                    Text(
                        if (dark) "☀" else "☾",
                        color = TextMuted,
                        fontSize = 16.sp
                    )
                }
                Spacer(Modifier.width(8.dp))
                Box {
                    Box(
                        Modifier.size(36.dp).clip(RoundedCornerShape(10.dp)).background(InputBg)
                            .border(1.dp, Border, RoundedCornerShape(10.dp))
                            .clickable { screen = "inbox" },
                        contentAlignment = Alignment.Center
                    ) {
                        Icon(
                            painter = painterResource(R.drawable.ic_bell),
                            contentDescription = "消息通知",
                            tint = TextMuted,
                            modifier = Modifier.size(18.dp)
                        )
                    }
                    if (combinedUnread > 0) {
                        Box(
                            Modifier.align(Alignment.TopEnd).padding(top = 1.dp, end = 1.dp)
                                .clip(RoundedCornerShape(9.dp))
                                .background(Danger)
                                .padding(horizontal = 4.dp, vertical = 1.dp)
                        ) {
                            Text(
                                if (combinedUnread > 99) "99+" else combinedUnread.toString(),
                                color = Color.White, fontSize = 9.sp, fontWeight = FontWeight.Bold
                            )
                        }
                    }
                }
                Spacer(Modifier.width(8.dp))
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    modifier = Modifier.clip(RoundedCornerShape(18.dp)).background(Surface)
                        .border(1.dp, Border, RoundedCornerShape(18.dp))
                        .clickable { screen = "profile" }
                        .padding(horizontal = 6.dp, vertical = 4.dp)
                ) {
                    RemoteAvatar(avatar, 24.dp, api.baseUrl, username)
                    Spacer(Modifier.width(6.dp))
                    Text(
                        username, color = TextMain, fontSize = 12.sp,
                        fontWeight = FontWeight.Medium, maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                        modifier = Modifier.widthIn(max = 54.dp)
                    )
                }
            }
            Box(Modifier.fillMaxWidth().height(1.dp).background(Border))
            Box(Modifier.weight(1f).fillMaxWidth()) {
                when (screen) {
                    "home" -> HomeScreen(
                        api = api,
                        onOpenBlog = { id -> blogOpenId = id; screen = "blog" },
                        onOpenInbox = { screen = "inbox" },
                        onOpenSocial = { screen = "social" }
                    )
                    "social" -> SocialScreen(api, me)
                    "blog" -> BlogScreen(
                        api = api,
                        me = me,
                        openPostId = blogOpenId,
                        onOpenHandled = { blogOpenId = null }
                    )
                    "mc" -> McScreen(api)
                    "activities" -> ActivitiesScreen(api, me)
                    "chat" -> ChatScreen(api, me)
                    "federation" -> FederationScreen(api, me) { screen = "chat" }
                    "ops" -> OpsScreen(api, me)
                    "cloud" -> CloudScreen(api)
                    "inbox" -> InboxScreen(
                        api = api,
                        me = me,
                        onOpenBlog = { id -> blogOpenId = id; screen = "blog" },
                        onNavigate = { target -> screen = target },
                        onRefreshBadge = { badgeTick++ }
                    )
                    else -> ProfileScreen(
                        api = api,
                        me = me,
                        onLogout = onLogout,
                        onChangeServer = onChangeServer,
                        onMeUpdated = onMeChanged
                    )
                }
            }
        }
    }
}

@Composable
private fun DrawerRow(item: NavItem, active: Boolean, onClick: () -> Unit) {
    Row(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp))
            .background(if (active) Accent.copy(alpha = 0.14f) else Color.Transparent)
            .border(
                1.dp,
                if (active) Accent.copy(alpha = 0.35f) else Color.Transparent,
                RoundedCornerShape(12.dp)
            )
            .clickable(onClick = onClick)
            .padding(horizontal = 12.dp, vertical = 11.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Text(
            item.icon,
            color = if (active) Accent else TextMuted,
            fontSize = 15.sp,
            modifier = Modifier.width(28.dp)
        )
        Text(
            item.label,
            color = if (active) Accent else TextMain,
            fontSize = 14.sp,
            fontWeight = if (active) FontWeight.SemiBold else FontWeight.Normal
        )
    }
}
