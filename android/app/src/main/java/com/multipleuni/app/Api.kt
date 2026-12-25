package com.multipleuni.app

import android.content.SharedPreferences
import org.json.JSONArray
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

    var themeDark: Boolean
        get() = prefs.getBoolean("theme_dark", true)
        set(value) {
            prefs.edit().putBoolean("theme_dark", value).apply()
        }

    var cookie: String
        get() = prefs.getString("cookie", "") ?: ""
        private set(value) {
            prefs.edit().putString("cookie", value).apply()
            ImageAuth.cookie = value
        }

    init {
        ImageAuth.cookie = prefs.getString("cookie", "") ?: ""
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
        conn.setRequestProperty("X-MU-Client", "android")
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

    /** 原样上传字节，附带 Content-Type 与 URL 编码后的 X-Filename。 */
    fun uploadRaw(path: String, data: ByteArray, mime: String, filename: String): JSONObject {
        val conn = open(path, "POST")
        try {
            conn.doOutput = true
            conn.setRequestProperty("Content-Type", mime.ifBlank { "application/octet-stream" })
            conn.setRequestProperty("X-Filename", URLEncoder.encode(filename.ifBlank { "file" }, "UTF-8"))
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

    fun register(username: String, email: String, password: String): JSONObject =
        post(
            "/register",
            JSONObject()
                .put("via", "email")
                .put("username", username)
                .put("email", email)
                .put("password", password)
                .put("agree", true)
        )

    fun me(): JSONObject = get("/api/me")

    fun sidebar(): JSONObject = get("/api/sidebar")

    fun uploadAvatar(data: ByteArray, filename: String, mime: String): JSONObject =
        uploadRaw("/settings/avatar", data, mime, filename)

    // ---------------- 社交动态 ----------------

    fun socialFeed(): JSONObject = get("/social-api/feed")

    fun socialUpload(data: ByteArray, filename: String, mime: String): JSONObject =
        uploadRaw("/social-api/upload", data, mime, filename)

    fun socialPost(md: String, media: List<JSONObject> = emptyList()): JSONObject {
        val body = JSONObject().put("md", md)
        if (media.isNotEmpty()) {
            val arr = JSONArray()
            media.forEach { arr.put(it) }
            body.put("media", arr)
        }
        return post("/social-api/post", body)
    }

    fun socialLike(id: Long): JSONObject =
        post("/social-api/like", JSONObject().put("id", id))

    fun socialComment(id: Long, md: String, replyTo: Long? = null): JSONObject {
        val body = JSONObject().put("id", id).put("md", md)
        if (replyTo != null && replyTo > 0) body.put("reply_to", replyTo)
        return post("/social-api/comment", body)
    }

    fun socialCommentDelete(id: Long, cid: Long): JSONObject =
        post("/social-api/comment-delete", JSONObject().put("id", id).put("cid", cid))

    fun socialFollow(uid: Long, follow: Boolean): JSONObject =
        post("/social-api/follow", JSONObject().put("uid", uid).put("follow", follow))

    fun socialDelete(id: Long): JSONObject =
        post("/social-api/delete", JSONObject().put("id", id))

    // ---------------- 博客 ----------------

    fun blogList(): JSONObject = get("/blog-api/list")

    fun blogFavorites(): JSONObject = get("/blog-api/favorites")

    fun blogGet(id: Long): JSONObject = get("/blog-api/get?id=$id")

    fun blogUpload(data: ByteArray, filename: String, mime: String): JSONObject =
        uploadRaw("/blog-api/upload", data, mime, filename)

    fun blogSave(id: Long?, title: String, md: String, media: List<JSONObject>? = null): JSONObject {
        val body = JSONObject().put("title", title).put("md", md)
        if (id != null && id > 0) body.put("id", id)
        if (media != null) {
            val arr = JSONArray()
            media.forEach { arr.put(it) }
            body.put("media", arr)
        }
        return post("/blog-api/save", body)
    }

    fun blogDelete(id: Long): JSONObject =
        post("/blog-api/delete", JSONObject().put("id", id))

    fun blogLike(id: Long): JSONObject =
        post("/blog-api/like", JSONObject().put("id", id))

    fun blogFavorite(id: Long): JSONObject =
        post("/blog-api/favorite", JSONObject().put("id", id))

    fun blogComment(id: Long, md: String, replyTo: Long? = null): JSONObject {
        val body = JSONObject().put("id", id).put("md", md)
        if (replyTo != null && replyTo > 0) body.put("reply_to", replyTo)
        return post("/blog-api/comment", body)
    }

    fun blogCommentDelete(id: Long, cid: Long): JSONObject =
        post("/blog-api/comment-delete", JSONObject().put("id", id).put("cid", cid))

    fun blogShare(id: Long): JSONObject =
        post("/blog-api/share", JSONObject().put("id", id))

    // ---------------- MC 服务器 ----------------

    fun mcStatus(): JSONObject = get("/MC-Server-api/status")

    // ---------------- 活动 / 摄影大赛 ----------------

    fun activitiesList(): JSONObject = get("/activities-api/list")

    fun contestList(): JSONObject = get("/contest-api/list")

    fun contestVote(id: Long): JSONObject =
        post("/contest-api/vote", JSONObject().put("id", id))

    fun contestUpload(aid: Long, title: String, data: ByteArray, filename: String, mime: String): JSONObject =
        uploadRaw("/contest-api/upload?aid=$aid&title=${enc(title)}", data, mime, filename)

    fun contestDelete(id: Long): JSONObject =
        post("/contest-api/delete", JSONObject().put("id", id))

    // ---------------- 消息 ----------------

    fun notifyList(): JSONObject = get("/notify-api/list")

    fun notifyUnread(): JSONObject = get("/notify-api/unread")

    fun notifyRead(id: Long? = null): JSONObject {
        val body = JSONObject()
        if (id != null) body.put("id", id)
        return post("/notify-api/read", body)
    }

    fun notifyDelete(id: Long): JSONObject =
        post("/notify-api/delete", JSONObject().put("id", id))

    // ---------------- 私信 ----------------

    fun dmThreads(): JSONObject = get("/dm-api/threads")

    fun dmThread(peer: Long, after: Long = 0L): JSONObject =
        get("/dm-api/thread?id=$peer&after=$after")

    fun dmSend(to: Long, text: String): JSONObject =
        post("/dm-api/send", JSONObject().put("to", to).put("text", text))

    fun dmRead(uid: Long): JSONObject =
        post("/dm-api/read", JSONObject().put("uid", uid))

    // ---------------- 聊天室 ----------------

    fun chatMessages(since: Long): JSONObject = get("/chat-api/messages?since=$since")

    fun chatMembers(): JSONObject = get("/chat-api/members")

    fun sendChat(text: String): JSONObject =
        post("/chat-api/send", JSONObject().put("text", text).put("type", "text"))

    fun chatSend(text: String, type: String, file: JSONObject? = null): JSONObject {
        val body = JSONObject().put("text", text).put("type", type)
        if (file != null) body.put("file", file)
        return post("/chat-api/send", body)
    }

    fun chatUpload(data: ByteArray, filename: String, mime: String): JSONObject =
        uploadRaw("/chat-api/upload", data, mime, filename)

    fun chatAi(): JSONObject = post("/chat-api/ai", JSONObject())

    fun chatDelete(id: Long): JSONObject =
        post("/chat-api/delete", JSONObject().put("id", id))

    // ---------------- 运维 / 反馈 ----------------

    fun opsStatus(): JSONObject = get("/ops-api/status")

    fun opsRequest(text: String): JSONObject =
        post("/ops-api/request", JSONObject().put("text", text))

    fun opsApprove(id: Long): JSONObject =
        post("/ops-api/approve", JSONObject().put("id", id))

    fun opsReject(id: Long): JSONObject =
        post("/ops-api/reject", JSONObject().put("id", id))

    fun opsExecAction(action: String): JSONObject =
        post("/ops-api/exec", JSONObject().put("action", action))

    fun opsExecCommand(command: String): JSONObject =
        post("/ops-api/exec", JSONObject().put("command", command))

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
