package com.multipleuni.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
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
import androidx.compose.material3.Button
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
import androidx.compose.ui.graphics.Color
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
        setContent {
            MultipleUniTheme {
                AppRoot(api)
            }
        }
    }
}

@Composable
fun AppRoot(api: ApiClient) {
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
            }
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
fun SetupScreen(onSave: (String) -> Unit) {
    var url by remember { mutableStateOf("") }
    Column(
        Modifier.fillMaxSize().background(Bg).verticalScroll(rememberScrollState())
            .padding(horizontal = 26.dp, vertical = 56.dp)
    ) {
        Text("MultipleUni", color = TextMain, fontSize = 30.sp, fontWeight = FontWeight.Bold)
        Spacer(Modifier.height(6.dp))
        Text(
            "去中心化联邦 · 独立网盘 · 独立聊天室",
            color = TextMuted, fontSize = 13.sp
        )
        Spacer(Modifier.height(34.dp))
        Text("连接你的服务器", color = TextMain, fontSize = 20.sp, fontWeight = FontWeight.SemiBold)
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
        Button(
            onClick = { onSave(url) },
            modifier = Modifier.fillMaxWidth().height(50.dp)
        ) {
            Text("进入", fontSize = 16.sp, fontWeight = FontWeight.Bold)
        }
        Spacer(Modifier.height(20.dp))
        Text(
            "每台服务器都有自己的网盘和聊天室；通过邀请可以加入联邦大厅，与其他服务器互联。",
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
    var identifier by remember { mutableStateOf("") }
    var password by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf(initialError) }
    val scope = rememberCoroutineScope()

    fun submit() {
        if (busy) return
        if (identifier.isBlank() || password.isEmpty()) {
            error = "请输入账号和密码"
            return
        }
        busy = true
        error = ""
        scope.launch {
            try {
                val user = withContext(Dispatchers.IO) {
                    api.login(identifier.trim(), password)
                    api.me()
                }
                onLoggedIn(user)
            } catch (e: Exception) {
                error = e.message ?: "登录失败"
            } finally {
                busy = false
            }
        }
    }

    Column(
        Modifier.fillMaxSize().background(Bg).verticalScroll(rememberScrollState())
            .padding(horizontal = 26.dp, vertical = 56.dp)
    ) {
        Text("MultipleUni", color = TextMain, fontSize = 28.sp, fontWeight = FontWeight.Bold)
        Spacer(Modifier.height(6.dp))
        Text(serverUrl, color = TextMuted, fontSize = 12.sp)
        Spacer(Modifier.height(36.dp))
        Text("登录", color = TextMain, fontSize = 22.sp, fontWeight = FontWeight.SemiBold)
        Spacer(Modifier.height(18.dp))
        OutlinedTextField(
            value = identifier,
            onValueChange = { identifier = it },
            label = { Text("账号 / 邮箱 / 手机号") },
            singleLine = true,
            keyboardOptions = KeyboardOptions(imeAction = ImeAction.Next),
            modifier = Modifier.fillMaxWidth()
        )
        Spacer(Modifier.height(12.dp))
        OutlinedTextField(
            value = password,
            onValueChange = { password = it },
            label = { Text("密码") },
            singleLine = true,
            visualTransformation = PasswordVisualTransformation(),
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password, imeAction = ImeAction.Done),
            modifier = Modifier.fillMaxWidth()
        )
        if (error.isNotBlank()) {
            Spacer(Modifier.height(12.dp))
            Text(error, color = Color(0xFFFF8A8A), fontSize = 13.sp)
        }
        Spacer(Modifier.height(20.dp))
        Button(
            onClick = { submit() },
            enabled = !busy,
            modifier = Modifier.fillMaxWidth().height(50.dp)
        ) {
            if (busy) {
                CircularProgressIndicator(color = Bg, modifier = Modifier.width(22.dp).height(22.dp))
            } else {
                Text("登录", fontSize = 16.sp, fontWeight = FontWeight.Bold)
            }
        }
        Spacer(Modifier.height(10.dp))
        TextButton(onClick = onChangeServer, modifier = Modifier.fillMaxWidth()) {
            Text("切换服务器地址", color = TextMuted)
        }
        Spacer(Modifier.height(26.dp))
        Text(
            "首次使用？请先在网页端注册账号，或让服务器管理员创建。",
            color = TextMuted, fontSize = 12.sp, textAlign = TextAlign.Center,
            modifier = Modifier.fillMaxWidth()
        )
    }
}
