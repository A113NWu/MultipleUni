package com.multipleuni.app

import android.content.SharedPreferences
import org.json.JSONObject
import java.io.InputStream
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder

class ApiError(val code: Int, override val message: String) : Exception(message)

/**
 * MultipleUni 原生客户端 API。
 * 使用 Cookie 会话（portal_sess），与网页端共享同一套服务端接口。
 */
class ApiClient(private val prefs: SharedPreferences) {

    var baseUrl: String
        get() = prefs.getString("base_url", "") ?: ""
        set(value) {
            prefs.edit().putString("base_url", normalize(value)).apply()
        }

    var cookie: String
        get() = prefs.getString("cookie", "") ?: ""
        private set(value) {
            prefs.edit().putString("cookie", value).apply()
        }

    fun normalize(raw: String): String {
        var u = raw.trim()
        if (u.isEmpty()) return ""
        if (!u.startsWith("http://") && !u.startsWith("https://")) u = "http://$u"
        return u.trimEnd('/')
    }

    fun clearSession() {
        cookie = ""
    }

    private fun open(path: String, method: String): HttpURLConnection {
        val conn = URL(baseUrl + path).openConnection() as HttpURLConnection
        conn.requestMethod = method
        conn.connectTimeout = 15000
        conn.readTimeout = 45000
        conn.instanceFollowRedirects = false
        conn.setRequestProperty("Accept", "application/json")
        if (cookie.isNotEmpty()) conn.setRequestProperty("Cookie", cookie)
        return conn
    }

    private fun captureCookie(conn: HttpURLConnection) {
        for ((key, values) in conn.headerFields) {
            if (key == null || !key.equals("Set-Cookie", ignoreCase = true)) continue
            for (value in values) {
                val first = value.split(";").firstOrNull()?.trim() ?: continue
                if (first.startsWith("portal_sess=")) cookie = first
            }
        }
    }

    private fun read(conn: HttpURLConnection): JSONObject {
        captureCookie(conn)
        val code = conn.responseCode
        val text = try {
            val stream = if (code in 200..299) conn.inputStream else conn.errorStream
            stream?.bufferedReader()?.use { it.readText() } ?: ""
        } catch (_: Exception) {
            ""
        }
        val body = try {
            JSONObject(text.ifBlank { "{}" })
        } catch (_: Exception) {
            JSONObject()
        }
        if (code !in 200..299) {
            throw ApiError(code, body.optString("error", "请求失败（$code）"))
        }
        return body
    }

    fun get(path: String): JSONObject {
        val conn = open(path, "GET")
        try {
            return read(conn)
        } finally {
            conn.disconnect()
        }
    }

    fun post(path: String, body: JSONObject): JSONObject {
        val conn = open(path, "POST")
        try {
            val raw = body.toString().toByteArray(Charsets.UTF_8)
            conn.doOutput = true
            conn.setRequestProperty("Content-Type", "application/json; charset=utf-8")
            conn.setFixedLengthStreamingMode(raw.size)
            conn.outputStream.use { it.write(raw) }
            return read(conn)
        } finally {
            conn.disconnect()
        }
    }

    fun postBytes(path: String, data: ByteArray): JSONObject {
        val conn = open(path, "POST")
        try {
            conn.doOutput = true
            conn.setRequestProperty("Content-Type", "application/octet-stream")
            conn.setFixedLengthStreamingMode(data.size)
            conn.outputStream.use { it.write(data) }
            return read(conn)
        } finally {
            conn.disconnect()
        }
    }

    // ---------------- 账号 ----------------

    fun login(identifier: String, password: String): JSONObject =
        post("/login", JSONObject().put("identifier", identifier).put("password", password))

    fun me(): JSONObject = get("/api/me")

    // ---------------- 社交动态 ----------------

    fun socialFeed(): JSONObject = get("/social-api/feed")

    fun socialPost(md: String): JSONObject =
        post("/social-api/post", JSONObject().put("md", md))

    fun socialLike(id: Long): JSONObject =
        post("/social-api/like", JSONObject().put("id", id))

    // ---------------- 博客 ----------------

    fun blogList(): JSONObject = get("/blog-api/list")

    fun blogGet(id: Long): JSONObject = get("/blog-api/get?id=$id")

    fun blogSave(title: String, md: String): JSONObject =
        post("/blog-api/save", JSONObject().put("title", title).put("md", md))

    fun blogDelete(id: Long): JSONObject =
        post("/blog-api/delete", JSONObject().put("id", id))

    // ---------------- 消息 ----------------

    fun notifyList(): JSONObject = get("/notify-api/list")

    fun notifyUnread(): JSONObject = get("/notify-api/unread")

    fun notifyRead(id: Long? = null): JSONObject {
        val body = JSONObject()
        if (id != null) body.put("id", id)
        return post("/notify-api/read", body)
    }

    // ---------------- 聊天室 ----------------

    fun chatMessages(since: Long): JSONObject = get("/chat-api/messages?since=$since")

    fun sendChat(text: String): JSONObject =
        post("/chat-api/send", JSONObject().put("text", text).put("type", "text"))

    // ---------------- 网盘 ----------------

    fun cloudList(path: String): JSONObject = get("/cloud-api/list?path=${enc(path)}")

    fun cloudMkdir(path: String, name: String): JSONObject =
        post("/cloud-api/mkdir", JSONObject().put("path", path).put("name", name))

    fun cloudDelete(path: String): JSONObject =
        post("/cloud-api/delete", JSONObject().put("path", path))

    fun cloudRename(path: String, name: String): JSONObject =
        post("/cloud-api/rename", JSONObject().put("path", path).put("name", name))

    fun cloudUpload(dir: String, name: String, bytes: ByteArray): JSONObject =
        postBytes("/cloud-api/upload?dir=${enc(dir)}&name=${enc(name)}", bytes)

    fun cloudUpload(dir: String, name: String, stream: InputStream, length: Long): JSONObject {
        if (length <= 0) {
            return stream.use { cloudUpload(dir, name, it.readBytes()) }
        }
        val conn = open("/cloud-api/upload?dir=${enc(dir)}&name=${enc(name)}", "POST")
        try {
            conn.doOutput = true
            conn.setRequestProperty("Content-Type", "application/octet-stream")
            conn.setFixedLengthStreamingMode(length)
            stream.use { input ->
                conn.outputStream.use { output -> input.copyTo(output, 64 * 1024) }
            }
            return read(conn)
        } finally {
            conn.disconnect()
        }
    }

    fun downloadUrl(relative: String): String = baseUrl + relative

    // ---------------- 联邦 ----------------

    fun fedStatus(): JSONObject = get("/federation-api/status")

    fun fedInvite(): JSONObject = post("/federation-api/invite", JSONObject())

    fun fedJoin(token: String): JSONObject =
        post("/federation-api/join", JSONObject().put("token", token))

    fun fedSync(): JSONObject = post("/federation-api/sync", JSONObject())

    fun fedDeletePeer(id: String): JSONObject =
        post("/federation-api/peer-delete", JSONObject().put("id", id))

    // ---------------- 联邦共享存储 ----------------

    fun fedShared(): JSONObject = get("/federation-api/shared")

    fun uploadShared(name: String, bytes: ByteArray): JSONObject {
        val conn = open("/federation-api/shared-upload", "POST")
        try {
            conn.doOutput = true
            conn.setRequestProperty("Content-Type", "application/octet-stream")
            conn.setRequestProperty("X-Filename", URLEncoder.encode(name, "UTF-8"))
            conn.setFixedLengthStreamingMode(bytes.size)
            conn.outputStream.use { it.write(bytes) }
            return read(conn)
        } finally {
            conn.disconnect()
        }
    }

    fun downloadTo(path: String, read: (InputStream) -> Unit) {
        val conn = open(path, "GET")
        try {
            val code = conn.responseCode
            if (code !in 200..299) throw ApiError(code, "下载失败（$code）")
            conn.inputStream.use(read)
        } finally {
            conn.disconnect()
        }
    }

    companion object {
        fun enc(value: String): String = URLEncoder.encode(value, "UTF-8")
    }
}
