package com.multipleuni.app

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.provider.OpenableColumns
import android.widget.Toast
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import org.json.JSONArray
import org.json.JSONObject
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

@Composable
fun AppButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    loading: Boolean = false
) {
    Button(
        onClick = onClick,
        enabled = enabled && !loading,
        modifier = modifier.height(44.dp),
        shape = RoundedCornerShape(12.dp),
        colors = ButtonDefaults.buttonColors(
            containerColor = Accent,
            contentColor = OnAccent,
            disabledContainerColor = Accent.copy(alpha = 0.35f),
            disabledContentColor = OnAccent.copy(alpha = 0.65f)
        ),
        contentPadding = PaddingValues(horizontal = 16.dp, vertical = 0.dp)
    ) {
        if (loading) {
            CircularProgressIndicator(
                color = OnAccent,
                strokeWidth = 2.dp,
                modifier = Modifier.size(18.dp)
            )
        } else {
            Text(text, fontSize = 13.sp, fontWeight = FontWeight.SemiBold, maxLines = 1)
        }
    }
}

@Composable
fun AppOutlinedButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    contentColor: Color = TextMain
) {
    OutlinedButton(
        onClick = onClick,
        enabled = enabled,
        modifier = modifier.height(44.dp),
        shape = RoundedCornerShape(12.dp),
        border = BorderStroke(1.dp, if (enabled) BorderStrong else Border),
        colors = ButtonDefaults.outlinedButtonColors(
            contentColor = contentColor,
            disabledContentColor = TextMuted
        ),
        contentPadding = PaddingValues(horizontal = 14.dp, vertical = 0.dp)
    ) {
        Text(text, fontSize = 13.sp, fontWeight = FontWeight.Medium, maxLines = 1)
    }
}

@Composable
fun CardBox(
    modifier: Modifier = Modifier,
    padding: Dp = 14.dp,
    onClick: (() -> Unit)? = null,
    content: @Composable ColumnScope.() -> Unit
) {
    var base = modifier.fillMaxWidth()
        .clip(RoundedCornerShape(14.dp))
        .background(Surface)
        .border(1.dp, Border, RoundedCornerShape(14.dp))
    if (onClick != null) base = base.clickable(onClick = onClick)
    Column(base.padding(padding), content = content)
}

@Composable
fun ScreenHeader(
    title: String,
    subtitle: String? = null,
    trailing: @Composable RowScope.() -> Unit = {}
) {
    Row(
        Modifier.fillMaxWidth().padding(bottom = 10.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Column(Modifier.weight(1f)) {
            Text(title, color = TextMain, fontSize = 21.sp, fontWeight = FontWeight.Bold, maxLines = 1, overflow = TextOverflow.Ellipsis)
            if (!subtitle.isNullOrBlank()) {
                Spacer(Modifier.height(2.dp))
                Text(subtitle, color = TextMuted, fontSize = 12.sp)
            }
        }
        Row(verticalAlignment = Alignment.CenterVertically, content = trailing)
    }
}

@Composable
fun ErrorLine(text: String, modifier: Modifier = Modifier) {
    if (text.isNotBlank()) {
        Text(text, color = Danger, fontSize = 12.sp, modifier = modifier.padding(vertical = 4.dp))
    }
}

@Composable
fun NoticeLine(text: String, modifier: Modifier = Modifier) {
    if (text.isNotBlank()) {
        Text(text, color = Ok, fontSize = 12.sp, modifier = modifier.padding(vertical = 4.dp))
    }
}

@Composable
fun StatePill(text: String, color: Color) {
    Box(
        Modifier.clip(RoundedCornerShape(999.dp))
            .background(color.copy(alpha = 0.14f))
            .border(1.dp, color.copy(alpha = 0.4f), RoundedCornerShape(999.dp))
            .padding(horizontal = 8.dp, vertical = 3.dp)
    ) {
        Text(text, color = color, fontSize = 10.sp, fontWeight = FontWeight.SemiBold)
    }
}

@Composable
fun TabPill(text: String, active: Boolean, onClick: () -> Unit) {
    Box(
        Modifier.clip(RoundedCornerShape(999.dp))
            .background(if (active) Accent else InputBg)
            .border(1.dp, if (active) Accent else BorderStrong, RoundedCornerShape(999.dp))
            .clickable(onClick = onClick)
            .padding(horizontal = 14.dp, vertical = 7.dp)
    ) {
        Text(
            text,
            color = if (active) OnAccent else TextMuted,
            fontSize = 12.sp,
            fontWeight = if (active) FontWeight.Bold else FontWeight.Medium
        )
    }
}

@Composable
fun LoadingBox(modifier: Modifier = Modifier) {
    Box(modifier.fillMaxWidth().padding(24.dp), contentAlignment = Alignment.Center) {
        CircularProgressIndicator(color = Accent, strokeWidth = 2.5.dp, modifier = Modifier.size(28.dp))
    }
}

@Composable
fun EmptyHint(text: String) {
    Text(text, color = TextMuted, fontSize = 12.sp, modifier = Modifier.padding(vertical = 8.dp))
}

@Composable
fun MediaList(media: JSONArray?, baseUrl: String, modifier: Modifier = Modifier) {
    if (media == null || media.length() == 0) return
    val context = LocalContext.current
    Column(modifier) {
        for (i in 0 until media.length()) {
            val item = media.optJSONObject(i) ?: continue
            val url = item.optString("url")
            if (url.isBlank()) continue
            val name = item.optString("name", "文件")
            val mime = item.optString("mime")
            val kind = item.optString("kind")
            val isImage = kind == "image" || mime.startsWith("image/") ||
                url.matches(Regex(""".*\.(png|jpe?g|webp|gif)(\?.*)?$""", RegexOption.IGNORE_CASE))
            if (isImage) {
                RemoteImage(url, baseUrl = baseUrl)
                Spacer(Modifier.height(6.dp))
            } else {
                Row(
                    Modifier.fillMaxWidth().clip(RoundedCornerShape(10.dp)).background(InputBg)
                        .border(1.dp, Border, RoundedCornerShape(10.dp))
                        .clickable { openExternal(context, resolveMediaUrl(url, baseUrl)) }
                        .padding(horizontal = 10.dp, vertical = 8.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text("📄", fontSize = 15.sp)
                    Spacer(Modifier.width(8.dp))
                    Text(
                        name, color = TextMain, fontSize = 12.sp,
                        maxLines = 1, overflow = TextOverflow.Ellipsis,
                        modifier = Modifier.weight(1f)
                    )
                    Text(fmtBytes(item.optLong("size", 0L)), color = TextMuted, fontSize = 10.sp)
                }
                Spacer(Modifier.height(6.dp))
            }
        }
    }
}

fun openExternal(context: Context, url: String) {
    if (url.isBlank()) return
    try {
        context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
    } catch (_: Exception) {
        Toast.makeText(context, "没有可打开该链接的应用", Toast.LENGTH_SHORT).show()
    }
}

fun jsonArray(obj: JSONObject?, key: String): List<JSONObject> {
    val arr = obj?.optJSONArray(key) ?: return emptyList()
    val out = ArrayList<JSONObject>(arr.length())
    for (i in 0 until arr.length()) arr.optJSONObject(i)?.let { out.add(it) }
    return out
}

fun jsonArrayToList(arr: JSONArray?): List<JSONObject> {
    if (arr == null) return emptyList()
    val out = ArrayList<JSONObject>(arr.length())
    for (i in 0 until arr.length()) arr.optJSONObject(i)?.let { out.add(it) }
    return out
}

fun timeText(ts: Long): String {
    if (ts <= 0) return ""
    return SimpleDateFormat("HH:mm", Locale.getDefault()).format(Date(ts * 1000))
}

fun dateTimeText(ts: Long): String {
    if (ts <= 0) return ""
    return SimpleDateFormat("yyyy-MM-dd HH:mm", Locale.getDefault()).format(Date(ts * 1000))
}

fun shortServer(url: String): String =
    url.removePrefix("https://").removePrefix("http://").trimEnd('/')

fun fmtBytes(value: Long): String {
    var n = value.toDouble()
    for (unit in listOf("B", "KB", "MB", "GB")) {
        if (n < 1024 || unit == "GB") {
            return if (unit == "B" || unit == "KB") "${n.toInt()} $unit"
            else String.format(Locale.US, "%.1f %s", n, unit)
        }
        n /= 1024
    }
    return "$value B"
}

fun quotaText(quota: JSONObject?): String {
    if (quota == null) return "容量未知"
    val used = quota.optLong("used", 0L)
    val limit = quota.optLong("limit", 0L)
    return if (limit <= 0) "已用 ${fmtBytes(used)}" else "已用 ${fmtBytes(used)} / ${fmtBytes(limit)}"
}

fun parentPath(path: String): String {
    val idx = path.trimEnd('/').lastIndexOf('/')
    return if (idx <= 0) "/" else path.trimEnd('/').substring(0, idx)
}

fun displayName(context: Context, uri: Uri): String {
    var name = "upload.bin"
    context.contentResolver.query(uri, null, null, null, null)?.use { cursor ->
        val idx = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME)
        if (idx >= 0 && cursor.moveToFirst()) name = cursor.getString(idx) ?: name
    }
    return name
}

fun displaySize(context: Context, uri: Uri): Long {
    context.contentResolver.query(uri, arrayOf(OpenableColumns.SIZE), null, null, null)?.use { cursor ->
        val idx = cursor.getColumnIndex(OpenableColumns.SIZE)
        if (idx >= 0 && cursor.moveToFirst() && !cursor.isNull(idx)) return cursor.getLong(idx)
    }
    return -1L
}

fun mimeOf(context: Context, uri: Uri, name: String? = null): String {
    val direct = context.contentResolver.getType(uri)
    if (!direct.isNullOrBlank()) return direct
    val n = (name ?: displayName(context, uri)).lowercase(Locale.ROOT)
    return when {
        n.endsWith(".png") -> "image/png"
        n.endsWith(".jpg") || n.endsWith(".jpeg") -> "image/jpeg"
        n.endsWith(".gif") -> "image/gif"
        n.endsWith(".webp") -> "image/webp"
        n.endsWith(".pdf") -> "application/pdf"
        n.endsWith(".txt") || n.endsWith(".md") -> "text/plain"
        else -> "application/octet-stream"
    }
}

fun readUriBytes(context: Context, uri: Uri): ByteArray {
    return context.contentResolver.openInputStream(uri)?.use { it.readBytes() }
        ?: throw IllegalStateException("无法读取文件")
}

fun saveDownload(
    context: Context,
    name: String,
    input: java.io.InputStream
): String? {
    val safe = name.substringAfterLast('/').ifBlank { "download.bin" }
    return try {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            val values = android.content.ContentValues().apply {
                put(android.provider.MediaStore.MediaColumns.DISPLAY_NAME, safe)
                put(android.provider.MediaStore.MediaColumns.MIME_TYPE, "application/octet-stream")
                put(
                    android.provider.MediaStore.MediaColumns.RELATIVE_PATH,
                    android.os.Environment.DIRECTORY_DOWNLOADS
                )
                put(android.provider.MediaStore.MediaColumns.IS_PENDING, 1)
            }
            val uri = context.contentResolver
                .insert(android.provider.MediaStore.Downloads.EXTERNAL_CONTENT_URI, values) ?: return null
            context.contentResolver.openOutputStream(uri)?.use { out -> input.copyTo(out) } ?: return null
            values.clear()
            values.put(android.provider.MediaStore.MediaColumns.IS_PENDING, 0)
            context.contentResolver.update(uri, values, null, null)
            "下载/" + safe
        } else {
            val dir = context.getExternalFilesDir(android.os.Environment.DIRECTORY_DOWNLOADS)
                ?: context.filesDir
            if (!dir.exists()) dir.mkdirs()
            val file = java.io.File(dir, safe)
            file.outputStream().use { out -> input.copyTo(out) }
            file.absolutePath
        }
    } catch (_: Exception) {
        null
    }
}
