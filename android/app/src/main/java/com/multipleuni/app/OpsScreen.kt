package com.multipleuni.app

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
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
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject

private data class OpsAction(val key: String, val label: String, val sensitive: Boolean = false)

private val OPS_ACTIONS = listOf(
    OpsAction("health", "健康检查"),
    OpsAction("disk", "查看磁盘"),
    OpsAction("memory", "查看内存"),
    OpsAction("wake", "唤醒服务"),
    OpsAction("cleanup_logs", "清理日志"),
    OpsAction("sync_federation", "同步联邦"),
    OpsAction("restart_portal", "重启门户", sensitive = true),
    OpsAction("restart_humanaize", "重启 Humanaize", sensitive = true),
    OpsAction("restart_llama", "重启 llama", sensitive = true)
)

@Composable
fun OpsScreen(api: ApiClient, me: JSONObject) {
    val scope = rememberCoroutineScope()
    val profile = me.optJSONObject("user") ?: me
    val myUid = profile.optLong("id", 0L)
    val isAdmin = profile.optBoolean("is_admin")

    var state by remember { mutableStateOf<JSONObject?>(null) }
    var loading by remember { mutableStateOf(true) }
    var error by remember { mutableStateOf("") }
    var reload by remember { mutableStateOf(0) }
    var requestText by remember { mutableStateOf("") }
    var submitting by remember { mutableStateOf(false) }
    var submitNotice by remember { mutableStateOf("") }
    var commandInput by remember { mutableStateOf("") }
    var busyAction by remember { mutableStateOf("") }
    var busyCommand by remember { mutableStateOf(false) }
    var approvalBusyId by remember { mutableStateOf(0L) }
    var execResult by remember { mutableStateOf("") }

    LaunchedEffect(reload) {
        loading = true
        try {
            state = withContext(Dispatchers.IO) { api.opsStatus() }
            error = ""
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            error = e.message ?: "状态加载失败"
        } finally {
            loading = false
        }
    }

    fun submitRequest() {
        val text = requestText.trim()
        if (text.isEmpty() || submitting) return
        submitting = true
        submitNotice = ""
        error = ""
        scope.launch {
            try {
                val res = withContext(Dispatchers.IO) { api.opsRequest(text) }
                if (res.optBoolean("ok")) {
                    submitNotice = res.optString("reply").ifBlank { "已提交" }
                    requestText = ""
                    reload++
                } else {
                    submitNotice = res.optString("error", "提交失败")
                }
            } catch (e: Exception) {
                error = e.message ?: "提交失败"
            } finally {
                submitting = false
            }
        }
    }

    fun execAction(action: String) {
        if (busyAction.isNotBlank() || busyCommand) return
        busyAction = action
        execResult = ""
        error = ""
        scope.launch {
            try {
                val res = withContext(Dispatchers.IO) { api.opsExecAction(action) }
                execResult = formatExecResult(res)
                reload++
            } catch (e: Exception) {
                error = e.message ?: "执行失败"
            } finally {
                busyAction = ""
            }
        }
    }

    fun execCommand() {
        val cmd = commandInput.trim()
        if (cmd.isEmpty() || busyCommand || busyAction.isNotBlank()) return
        busyCommand = true
        execResult = ""
        error = ""
        scope.launch {
            try {
                val res = withContext(Dispatchers.IO) { api.opsExecCommand(cmd) }
                execResult = formatExecResult(res)
                commandInput = ""
                reload++
            } catch (e: Exception) {
                error = e.message ?: "执行失败"
            } finally {
                busyCommand = false
            }
        }
    }

    fun handleApproval(id: Long, approve: Boolean) {
        if (approvalBusyId != 0L) return
        approvalBusyId = id
        error = ""
        scope.launch {
            try {
                val res = withContext(Dispatchers.IO) {
                    if (approve) api.opsApprove(id) else api.opsReject(id)
                }
                execResult = if (approve) {
                    "已批准 #$id" + res.optString("output").let { if (it.isNotBlank()) "\n" + it.take(3000) else "" }
                } else {
                    "已拒绝 #$id"
                }
                reload++
            } catch (e: Exception) {
                error = e.message ?: "操作失败"
            } finally {
                approvalBusyId = 0L
            }
        }
    }

    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState())
            .padding(horizontal = 14.dp, vertical = 10.dp)
    ) {
        ScreenHeader(
            if (isAdmin) "运维" else "反馈",
            if (isAdmin) "服务器健康、审批与运维控制台" else "提交问题或建议，Aize 会记录并回复"
        ) {
            TextButton(onClick = { reload++ }) {
                Text("刷新", color = TextMuted, fontSize = 12.sp)
            }
        }
        ErrorLine(error)
        if (loading && state == null) {
            LoadingBox()
        }
        val s = state

        if (isAdmin && s != null) {
            val health = s.optJSONObject("health")
            CardBox(padding = 14.dp) {
                Text("服务器健康", color = TextMain, fontSize = 14.sp, fontWeight = FontWeight.SemiBold)
                Spacer(Modifier.height(8.dp))
                if (health == null) {
                    Text("暂无健康数据", color = TextMuted, fontSize = 12.sp)
                } else {
                    Row(
                        Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                        horizontalArrangement = Arrangement.spacedBy(6.dp)
                    ) {
                        listOf(
                            "Portal" to health.optBoolean("portal"),
                            "云盘" to health.optBoolean("cloud"),
                            "llama" to health.optBoolean("llama"),
                            "Humanaize" to health.optBoolean("humanaize")
                        ).forEach { (name, ok) ->
                            StatePill("$name ${if (ok) "正常" else "异常"}", if (ok) Ok else Danger)
                        }
                    }
                    val disk = health.optJSONObject("disk")
                    if (disk != null && disk.length() > 0) {
                        Spacer(Modifier.height(8.dp))
                        Text(
                            "磁盘：已用 ${fmtBytes(disk.optLong("used", 0L))} / ${fmtBytes(disk.optLong("total", 0L))}" +
                                " · 剩余 ${fmtBytes(disk.optLong("free", 0L))}（${disk.optDouble("percent", 0.0)}%）",
                            color = TextMuted, fontSize = 12.sp
                        )
                    }
                    val memory = health.optJSONObject("memory")
                    if (memory != null && memory.length() > 0) {
                        Spacer(Modifier.height(4.dp))
                        Text(
                            "内存：占用 ${memory.optDouble("percent", 0.0)}%" +
                                " · 可用 ${fmtBytes(memory.optLong("available", 0L))}" +
                                " / ${fmtBytes(memory.optLong("total", 0L))}",
                            color = TextMuted, fontSize = 12.sp
                        )
                    }
                    Spacer(Modifier.height(4.dp))
                    Text(
                        "待审批 ${health.optInt("pending_approvals", 0)} · 未处理需求 ${health.optInt("open_requests", 0)}",
                        color = TextMuted, fontSize = 12.sp
                    )
                }
            }
            Spacer(Modifier.height(12.dp))

            CardBox(padding = 14.dp) {
                Text("快捷操作", color = TextMain, fontSize = 14.sp, fontWeight = FontWeight.SemiBold)
                Spacer(Modifier.height(8.dp))
                OPS_ACTIONS.chunked(2).forEach { rowItems ->
                    Row(
                        Modifier.fillMaxWidth().padding(vertical = 4.dp),
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        rowItems.forEach { action ->
                            AppOutlinedButton(
                                text = if (busyAction == action.key) "执行中…" else action.label,
                                onClick = { execAction(action.key) },
                                enabled = busyAction.isBlank() && !busyCommand,
                                contentColor = if (action.sensitive) Danger else TextMain,
                                modifier = Modifier.weight(1f)
                            )
                        }
                        repeat(2 - rowItems.size) { Spacer(Modifier.weight(1f)) }
                    }
                }
                Spacer(Modifier.height(8.dp))
                OutlinedTextField(
                    value = commandInput,
                    onValueChange = { commandInput = it },
                    label = { Text("自定义命令") },
                    placeholder = { Text("例如 uptime / df -h / systemctl --user status …") },
                    modifier = Modifier.fillMaxWidth(),
                    maxLines = 3
                )
                Spacer(Modifier.height(8.dp))
                AppButton(
                    text = if (busyCommand) "执行中…" else "执行命令",
                    onClick = { execCommand() },
                    enabled = commandInput.isNotBlank() && !busyCommand && busyAction.isBlank(),
                    loading = busyCommand
                )
                if (execResult.isNotBlank()) {
                    Spacer(Modifier.height(10.dp))
                    Text(
                        execResult,
                        color = TextMain, fontSize = 12.sp,
                        fontFamily = FontFamily.Monospace, lineHeight = 18.sp,
                        modifier = Modifier.fillMaxWidth().clip(RoundedCornerShape(10.dp))
                            .background(InputBg).border(1.dp, Border, RoundedCornerShape(10.dp))
                            .padding(10.dp)
                    )
                }
            }
            Spacer(Modifier.height(12.dp))

            val approvals = jsonArray(s, "approvals")
            CardBox(padding = 14.dp) {
                Text(
                    "待审批（${approvals.size}）",
                    color = TextMain, fontSize = 14.sp, fontWeight = FontWeight.SemiBold
                )
                Spacer(Modifier.height(6.dp))
                if (approvals.isEmpty()) {
                    Text("没有待审批的操作。", color = TextMuted, fontSize = 12.sp)
                }
                approvals.forEach { a ->
                    val aid = a.optLong("id", 0L)
                    Column(
                        Modifier.fillMaxWidth().padding(vertical = 5.dp)
                            .clip(RoundedCornerShape(10.dp)).background(InputBg)
                            .border(1.dp, Border, RoundedCornerShape(10.dp))
                            .padding(10.dp)
                    ) {
                        val action = a.optString("action")
                        val command = a.optString("command")
                        Text(
                            "#$aid " + (action.ifBlank { command }.ifBlank { "操作" }),
                            color = TextMain, fontSize = 13.sp, fontWeight = FontWeight.SemiBold
                        )
                        if (action.isNotBlank() && command.isNotBlank()) {
                            Text(command, color = TextMuted, fontSize = 11.sp, fontFamily = FontFamily.Monospace)
                        }
                        val reason = a.optString("reason")
                        if (reason.isNotBlank()) {
                            Text("原因：$reason", color = TextMuted, fontSize = 11.sp)
                        }
                        Text(
                            a.optString("requester") + " · " + dateTimeText(a.optLong("created", 0L)),
                            color = TextMuted, fontSize = 10.sp
                        )
                        Spacer(Modifier.height(6.dp))
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            AppOutlinedButton(
                                text = "批准",
                                onClick = { handleApproval(aid, true) },
                                enabled = approvalBusyId == 0L,
                                contentColor = Ok
                            )
                            AppOutlinedButton(
                                text = "拒绝",
                                onClick = { handleApproval(aid, false) },
                                enabled = approvalBusyId == 0L,
                                contentColor = Danger
                            )
                        }
                    }
                }
            }
            Spacer(Modifier.height(12.dp))
        }

        CardBox(padding = 14.dp) {
            Text(
                if (isAdmin) "提交需求 / 反馈" else "提交反馈",
                color = TextMain, fontSize = 14.sp, fontWeight = FontWeight.SemiBold
            )
            Spacer(Modifier.height(4.dp))
            Text(
                "描述遇到的问题或想要的功能，Aize 会记录并回复。",
                color = TextMuted, fontSize = 12.sp
            )
            Spacer(Modifier.height(8.dp))
            OutlinedTextField(
                value = requestText,
                onValueChange = { requestText = it },
                placeholder = { Text("例如：检查服务器状态、磁盘空间、需要重启服务…", fontSize = 12.sp) },
                modifier = Modifier.fillMaxWidth(),
                maxLines = 5
            )
            NoticeLine(submitNotice)
            Spacer(Modifier.height(8.dp))
            AppButton(
                text = if (submitting) "提交中…" else "提交",
                onClick = { submitRequest() },
                enabled = requestText.isNotBlank() && !submitting,
                loading = submitting
            )
        }
        Spacer(Modifier.height(12.dp))

        val requests = jsonArray(s, "requests").filter {
            isAdmin || it.optLong("uid", 0L) == myUid
        }
        CardBox(padding = 14.dp) {
            Text(
                if (isAdmin) "需求与反馈（${requests.size}）" else "我的反馈（${requests.size}）",
                color = TextMain, fontSize = 14.sp, fontWeight = FontWeight.SemiBold
            )
            Spacer(Modifier.height(6.dp))
            if (requests.isEmpty()) {
                Text("还没有提交过反馈。", color = TextMuted, fontSize = 12.sp)
            }
            requests.forEach { r ->
                val replied = r.optString("status") == "replied"
                Column(
                    Modifier.fillMaxWidth().padding(vertical = 5.dp)
                        .clip(RoundedCornerShape(10.dp)).background(InputBg)
                        .border(1.dp, Border, RoundedCornerShape(10.dp))
                        .padding(10.dp)
                ) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        if (isAdmin) {
                            Text(
                                r.optString("name", "成员") + " · ",
                                color = Accent, fontSize = 12.sp, fontWeight = FontWeight.SemiBold
                            )
                        }
                        StatePill(if (replied) "已回复" else "待处理", if (replied) Ok else Warn)
                        Spacer(Modifier.weight(1f))
                        Text(dateTimeText(r.optLong("created", 0L)), color = TextMuted, fontSize = 10.sp)
                    }
                    Spacer(Modifier.height(4.dp))
                    Text(r.optString("text"), color = TextMain, fontSize = 13.sp)
                    val reply = r.optString("reply")
                    if (reply.isNotBlank()) {
                        Spacer(Modifier.height(6.dp))
                        Text(
                            reply,
                            color = TextMuted, fontSize = 12.sp,
                            modifier = Modifier.fillMaxWidth().clip(RoundedCornerShape(8.dp))
                                .background(Surface).padding(8.dp)
                        )
                    }
                }
            }
        }

        if (isAdmin && s != null) {
            val logs = jsonArray(s, "log")
            if (logs.isNotEmpty()) {
                Spacer(Modifier.height(12.dp))
                CardBox(padding = 14.dp) {
                    Text("运行日志", color = TextMain, fontSize = 14.sp, fontWeight = FontWeight.SemiBold)
                    Spacer(Modifier.height(6.dp))
                    logs.forEach { line ->
                        val kind = line.optString("kind")
                        val color = when (kind) {
                            "ok" -> Ok
                            "err" -> Danger
                            "approval" -> Warn
                            else -> Accent
                        }
                        Row(Modifier.fillMaxWidth().padding(vertical = 2.dp)) {
                            Text(
                                timeText(line.optLong("ts", 0L)),
                                color = TextMuted, fontSize = 10.sp, fontFamily = FontFamily.Monospace,
                                modifier = Modifier.width(42.dp)
                            )
                            Spacer(Modifier.width(6.dp))
                            Text(
                                line.optString("text"),
                                color = color, fontSize = 11.sp, lineHeight = 16.sp,
                                modifier = Modifier.weight(1f)
                            )
                        }
                    }
                }
            }
        }
        Spacer(Modifier.height(20.dp))
    }
}

private fun formatExecResult(res: JSONObject): String {
    val sb = StringBuilder()
    when (res.optString("status")) {
        "done" -> sb.append("执行完成")
        "pending" -> sb.append("已提交管理员审批")
        "" -> {}
        else -> sb.append(res.optString("status"))
    }
    if (res.has("ok")) {
        if (sb.isNotEmpty()) sb.append(" · ")
        sb.append(if (res.optBoolean("ok")) "成功" else "失败")
    }
    val message = res.optString("message")
    if (message.isNotBlank()) {
        if (sb.isNotEmpty()) sb.append("\n")
        sb.append(message)
    }
    val output = res.optString("output")
    if (output.isNotBlank()) {
        if (sb.isNotEmpty()) sb.append("\n")
        sb.append(output.take(4000))
    }
    val err = res.optString("error")
    if (err.isNotBlank()) {
        if (sb.isNotEmpty()) sb.append("\n")
        sb.append(err)
    }
    return sb.toString().trim().ifBlank { "已完成" }
}
