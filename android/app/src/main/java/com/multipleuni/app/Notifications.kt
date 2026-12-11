package com.multipleuni.app

import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat

private const val CHANNEL_ID = "activity"

fun ensureNotifyChannel(ctx: Context) {
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
        val manager = ctx.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        if (manager.getNotificationChannel(CHANNEL_ID) == null) {
            val channel = NotificationChannel(
                CHANNEL_ID, "互动消息", NotificationManager.IMPORTANCE_DEFAULT
            ).apply { description = "点赞、评论和关注提醒" }
            manager.createNotificationChannel(channel)
        }
    }
}

fun showActivityNotification(ctx: Context, id: Int, title: String, text: String) {
    ensureNotifyChannel(ctx)
    val notification = NotificationCompat.Builder(ctx, CHANNEL_ID)
        .setSmallIcon(android.R.drawable.ic_dialog_info)
        .setContentTitle(title)
        .setContentText(text)
        .setStyle(NotificationCompat.BigTextStyle().bigText(text))
        .setAutoCancel(true)
        .setPriority(NotificationCompat.PRIORITY_DEFAULT)
        .build()
    try {
        NotificationManagerCompat.from(ctx).notify(id, notification)
    } catch (_: SecurityException) {
    }
}
