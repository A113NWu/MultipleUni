package com.multipleuni.app

import android.graphics.BitmapFactory
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.produceState
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.net.HttpURLConnection
import java.net.URL

/** 简单的内存图片缓存，避免滚动时重复下载。 */
private val imageCache = object : LinkedHashMap<String, ImageBitmap>(32, 0.75f, true) {
    override fun removeEldestEntry(eldest: MutableMap.MutableEntry<String, ImageBitmap>?) = size > 24
}

/** 图片请求携带的会话 Cookie（聊天室附件等需要登录的图片接口）。 */
object ImageAuth {
    @Volatile
    var cookie: String = ""
}

/** 把 /blog-file/x 这类相对地址补成完整地址。 */
fun resolveMediaUrl(url: String, baseUrl: String): String {
    val u = url.trim()
    if (u.startsWith("http://") || u.startsWith("https://") || u.startsWith("data:")) return u
    if (baseUrl.isBlank()) return u
    return if (u.startsWith("/")) baseUrl.trimEnd('/') + u else baseUrl.trimEnd('/') + "/" + u
}

private suspend fun loadImage(url: String): ImageBitmap? = withContext(Dispatchers.IO) {
    synchronized(imageCache) { imageCache[url] }?.let { return@withContext it }
    try {
        val conn = URL(url).openConnection() as HttpURLConnection
        conn.connectTimeout = 10000
        conn.readTimeout = 20000
        conn.setRequestProperty("Accept", "image/*")
        if (ImageAuth.cookie.isNotEmpty() && url.contains("/chat-file/")) {
            conn.setRequestProperty("Cookie", ImageAuth.cookie)
        }
        val bytes = conn.inputStream.use { it.readBytes() }
        conn.disconnect()
        if (bytes.isEmpty()) return@withContext null
        val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeByteArray(bytes, 0, bytes.size, bounds)
        var sample = 1
        while (bounds.outWidth > 0 && bounds.outWidth / sample > 1600) sample *= 2
        val opts = BitmapFactory.Options().apply { inSampleSize = sample }
        val bitmap = BitmapFactory.decodeByteArray(bytes, 0, bytes.size, opts)
            ?: return@withContext null
        val image = bitmap.asImageBitmap()
        synchronized(imageCache) { imageCache[url] = image }
        image
    } catch (_: Exception) {
        null
    } catch (_: OutOfMemoryError) {
        null
    }
}

@Composable
fun rememberRemoteBitmap(url: String): ImageBitmap? {
    val state = produceState<ImageBitmap?>(initialValue = null, key1 = url) {
        if (url.isNotBlank()) value = loadImage(url)
    }
    return state.value
}

/** Markdown 内嵌图片：按原始比例铺满宽度。 */
@Composable
fun RemoteImage(url: String, modifier: Modifier = Modifier, baseUrl: String = "") {
    val full = resolveMediaUrl(url, baseUrl)
    val image = rememberRemoteBitmap(full)
    when {
        image != null -> Image(
            bitmap = image,
            contentDescription = null,
            contentScale = ContentScale.FillWidth,
            modifier = modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(10.dp))
                .aspectRatio(image.width.toFloat() / image.height.coerceAtLeast(1))
        )
        else -> Box(
            modifier.fillMaxWidth().height(96.dp)
                .clip(RoundedCornerShape(10.dp)).background(InputBg),
            contentAlignment = Alignment.Center
        ) {
            Text("图片加载中…", color = TextMuted, fontSize = 11.sp)
        }
    }
}

/** 圆形头像；没有头像地址时显示用户名首字母。 */
@Composable
fun RemoteAvatar(url: String, size: Dp, baseUrl: String, fallback: String) {
    val full = if (url.isBlank()) "" else {
        val name = url.substringAfterLast('/')
        resolveMediaUrl("/avatar/" + android.net.Uri.encode(name), baseUrl)
    }
    val bitmap = rememberRemoteBitmap(full)
    val image = bitmap
    if (image != null) {
        Image(
            bitmap = image,
            contentDescription = null,
            contentScale = ContentScale.Crop,
            modifier = Modifier.size(size).clip(CircleShape)
        )
    } else {
        Box(
            Modifier.size(size).clip(CircleShape).background(Accent),
            contentAlignment = Alignment.Center
        ) {
            Text(fallback.take(1).uppercase(), color = androidx.compose.ui.graphics.Color(0xFF141420), fontSize = 12.sp)
        }
    }
}
