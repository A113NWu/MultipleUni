package com.multipleuni.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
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
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CircularProgressIndicator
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
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject

class MainActivity : ComponentActivity() {
    private lateinit var api: ApiClient

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        api = ApiClient(getSharedPreferences("multipleuni", MODE_PRIVATE))
        setThemeDark(api.themeDark)
        setContent {
            var dark by remember { mutableStateOf(api.themeDark) }
            LaunchedEffect(dark) { setThemeDark(dark) }
            MultipleUniTheme(dark) {
                AppRoot(
                    api = api,
                    dark = dark,
                    onToggleTheme = {
                        val next = !dark
                        dark = next
                        api.themeDark = next
                        setThemeDark(next)
                    }
                )
            }
        }
    }
}

@Composable
fun AppRoot(api: ApiClient, dark: Boolean, onToggleTheme: () -> Unit) {
    var serverUrl by remember { mutableStateOf(api.baseUrl) }
    var me by remember { mutableStateOf<JSONObject?>(null) }
    var booting by remember { mutableStateOf(serverUrl.isNotBlank()) }
    var bootError by remember { mutableStateOf("") }

    LaunchedEffect(serverUrl) {
        if (serverUrl.isBlank()) {
            booting = false
            me = null
            return@LaunchedEffect
        }
        booting = true
        bootError = ""
        try {
            me = withContext(Dispatchers.IO) { api.me() }
        } catch (e: Exception) {
            me = null
            if (e !is ApiError || e.code != 401) {
                bootError = e.message ?: "无法连接服务器"
            }
        } finally {
            booting = false
        }
    }

    when {
        serverUrl.isBlank() -> SetupScreen { url ->
            api.baseUrl = url
            serverUrl = api.baseUrl
        }

        booting -> LoadingScreen()

        me == null -> LoginScreen(
            api = api,
            serverUrl = serverUrl,
            initialError = bootError,
            onLoggedIn = { me = it },
            onChangeServer = {
                api.clearSession()
                api.baseUrl = ""
                serverUrl = ""
            }
        )

        else -> MainScreen(
            api = api,
            me = me!!,
            onLogout = {
                api.clearSession()
                me = null
            },
            onChangeServer = { url ->
                api.clearSession()
                api.baseUrl = url
                me = null
                serverUrl = api.baseUrl
            },
            onMeChanged = { me = it },
            dark = dark,
            onToggleTheme = onToggleTheme
        )
    }
}

@Composable
fun LoadingScreen() {
    Box(
        Modifier.fillMaxSize().background(Bg),
        contentAlignment = Alignment.Center
    ) {
        CircularProgressIndicator(color = Accent)
    }
}

@Composable
fun BrandWordmark(size: Int = 26, modifier: Modifier = Modifier) {
    Text(
        "MultipleUni",
        color = TextMain,
        fontFamily = OrbitronFamily,
        fontWeight = FontWeight.ExtraBold,
        fontSize = size.sp,
        modifier = modifier
    )
}

@Composable
fun SetupScreen(onSave: (String) -> Unit) {
    var url by remember { mutableStateOf("") }
    Column(
        Modifier.fillMaxSize().background(Bg).verticalScroll(rememberScrollState())
            .padding(horizontal = 22.dp, vertical = 56.dp)
    ) {
        BrandWordmark(size = 28)
        Spacer(Modifier.height(8.dp))
        Text(
            "去中心化联邦 · 独立网盘 · 独立聊天室",
            color = TextMuted, fontSize = 13.sp
        )
        Spacer(Modifier.height(34.dp))
        CardBox(padding = 18.dp) {
            Text("连接你的服务器", color = TextMain, fontSize = 19.sp, fontWeight = FontWeight.Bold)
            Spacer(Modifier.height(8.dp))
            Text(
                "输入任意一台已部署 MultipleUni 的服务器地址，例如 http://192.168.1.10:8081",
                color = TextMuted, fontSize = 13.sp
            )
            Spacer(Modifier.height(18.dp))
            OutlinedTextField(
                value = url,
                onValueChange = { url = it },
                label = { Text("服务器地址") },
                singleLine = true,
                placeholder = { Text("http://192.168.1.10:8081") },
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri, imeAction = ImeAction.Done),
                modifier = Modifier.fillMaxWidth()
            )
            Spacer(Modifier.height(18.dp))
            AppButton(
                text = "进入",
                onClick = { onSave(url) },
                modifier = Modifier.fillMaxWidth()
            )
        }
        Spacer(Modifier.height(20.dp))
        Text(
            "每台服务器都有自己的网盘；通过邀请可以加入联邦，与其他服务器共享聊天室消息。",
            color = TextMuted, fontSize = 12.sp
        )
    }
}

@Composable
fun LoginScreen(
    api: ApiClient,
    serverUrl: String,
    initialError: String,
    onLoggedIn: (JSONObject) -> Unit,
    onChangeServer: () -> Unit
) {
    var mode by remember { mutableStateOf("login") }
    var identifier by remember { mutableStateOf("") }
    var password by remember { mutableStateOf("") }
    var username by remember { mutableStateOf("") }
    var email by remember { mutableStateOf("") }
    var agree by remember { mutableStateOf(false) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf(initialError) }
    var notice by remember { mutableStateOf("") }
    val scope = rememberCoroutineScope()
    val isRegister = mode == "register"

    fun submit() {
        if (busy) return
        error = ""
        notice = ""
        if (!isRegister) {
            if (identifier.isBlank() || password.isEmpty()) {
                error = "请输入账号和密码"
                return
            }
        } else {
            if (username.trim().length !in 2..16) {
                error = "用户名称需 2–16 个字"
                return
            }
            if (email.isBlank() || !email.contains("@")) {
                error = "请填写有效的邮箱"
                return
            }
            if (password.length < 6) {
                error = "密码至少 6 位"
                return
            }
            if (!agree) {
                error = "请先阅读并同意用户协议"
                return
            }
        }
        busy = true
        scope.launch {
            try {
                if (!isRegister) {
                    val user = withContext(Dispatchers.IO) {
                        api.login(identifier.trim(), password)
                        api.me()
                    }
                    onLoggedIn(user)
                } else {
                    val res = withContext(Dispatchers.IO) {
                        api.register(username.trim(), email.trim(), password)
                    }
                    if (res.optBoolean("pending")) {
                        notice = res.optString("message")
                            .ifBlank { "注册申请已提交，等待邮箱验证或管理员审核通过后即可登录。" }
                        identifier = username.trim()
                        password = ""
                        mode = "login"
                    } else {
                        try {
                            val user = withContext(Dispatchers.IO) { api.me() }
                            onLoggedIn(user)
                        } catch (e: ApiError) {
                            if (e.code == 401) {
                                notice = "注册成功，请登录。"
                                identifier = username.trim()
                                password = ""
                                mode = "login"
                            } else {
                                throw e
                            }
                        }
                    }
                }
            } catch (e: Exception) {
                error = e.message ?: if (isRegister) "注册失败" else "登录失败"
            } finally {
                busy = false
            }
        }
    }

    Column(
        Modifier.fillMaxSize().background(Bg).verticalScroll(rememberScrollState())
            .padding(horizontal = 22.dp, vertical = 52.dp)
    ) {
        BrandWordmark(size = 26)
        Spacer(Modifier.height(8.dp))
        Text(shortServer(serverUrl), color = TextMuted, fontSize = 12.sp)
        Spacer(Modifier.height(28.dp))
        CardBox(padding = 18.dp) {
            Text(
                if (isRegister) "创建账号" else "登录",
                color = TextMain, fontSize = 20.sp, fontWeight = FontWeight.Bold
            )
            Spacer(Modifier.height(4.dp))
            Text(
                if (isRegister) "注册后可能需要邮箱验证或管理员审核" else "使用账号、邮箱或手机号登录",
                color = TextMuted, fontSize = 12.sp
            )
            Spacer(Modifier.height(16.dp))
            if (isRegister) {
                OutlinedTextField(
                    value = username,
                    onValueChange = { username = it },
                    label = { Text("用户名（2–16 个字）") },
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(imeAction = ImeAction.Next),
                    modifier = Modifier.fillMaxWidth()
                )
                Spacer(Modifier.height(10.dp))
                OutlinedTextField(
                    value = email,
                    onValueChange = { email = it },
                    label = { Text("邮箱") },
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email, imeAction = ImeAction.Next),
                    modifier = Modifier.fillMaxWidth()
                )
            } else {
                OutlinedTextField(
                    value = identifier,
                    onValueChange = { identifier = it },
                    label = { Text("账号 / 邮箱 / 手机号") },
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(imeAction = ImeAction.Next),
                    modifier = Modifier.fillMaxWidth()
                )
            }
            Spacer(Modifier.height(10.dp))
            OutlinedTextField(
                value = password,
                onValueChange = { password = it },
                label = { Text(if (isRegister) "密码（至少 6 位）" else "密码") },
                singleLine = true,
                visualTransformation = PasswordVisualTransformation(),
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password, imeAction = ImeAction.Done),
                modifier = Modifier.fillMaxWidth()
            )
            if (isRegister) {
                Spacer(Modifier.height(8.dp))
                Row(
                    Modifier.fillMaxWidth().clickable { agree = !agree },
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Checkbox(checked = agree, onCheckedChange = { agree = it })
                    Text("我已阅读并同意用户协议", color = TextMuted, fontSize = 12.sp)
                }
            }
            if (error.isNotBlank()) {
                Spacer(Modifier.height(8.dp))
                Text(error, color = Danger, fontSize = 13.sp)
            }
            if (notice.isNotBlank()) {
                Spacer(Modifier.height(8.dp))
                Text(notice, color = Ok, fontSize = 13.sp)
            }
            Spacer(Modifier.height(18.dp))
            AppButton(
                text = if (busy) "请稍候…" else if (isRegister) "注册" else "登录",
                onClick = { submit() },
                enabled = !busy,
                loading = busy,
                modifier = Modifier.fillMaxWidth()
            )
            Spacer(Modifier.height(4.dp))
            TextButton(
                onClick = {
                    mode = if (isRegister) "login" else "register"
                    error = ""
                },
                modifier = Modifier.fillMaxWidth()
            ) {
                Text(
                    if (isRegister) "已有账号？返回登录" else "还没有账号？立即注册",
                    color = Accent, fontSize = 13.sp
                )
            }
        }
        Spacer(Modifier.height(8.dp))
        TextButton(onClick = onChangeServer, modifier = Modifier.fillMaxWidth()) {
            Text("切换服务器地址", color = TextMuted)
        }
        Spacer(Modifier.height(18.dp))
        Text(
            "首次使用可在网页端或上方注册账号。",
            color = TextMuted, fontSize = 12.sp, textAlign = TextAlign.Center,
            modifier = Modifier.fillMaxWidth()
        )
    }
}
