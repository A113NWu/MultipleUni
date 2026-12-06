package com.multipleuni.app

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

val Bg = Color(0xFF0E0E10)
val Surface = Color(0xFF161619)
val InputBg = Color(0xFF1D1D21)
val Border = Color(0xFF35353B)
val Accent = Color(0xFFA9B4FF)
val TextMain = Color(0xFFECECEF)
val TextMuted = Color(0xFF98989F)
val Ok = Color(0xFF65D98B)
val Warn = Color(0xFFFFB86B)

private val DarkColors = darkColorScheme(
    primary = Accent,
    onPrimary = Color(0xFF141420),
    secondary = Color(0xFFB78BFF),
    onSecondary = Color(0xFF141420),
    background = Bg,
    onBackground = TextMain,
    surface = Surface,
    onSurface = TextMain,
    surfaceVariant = InputBg,
    onSurfaceVariant = TextMuted,
    outline = Border,
    error = Color(0xFFFF8A8A),
)

@Composable
fun MultipleUniTheme(content: @Composable () -> Unit) {
    MaterialTheme(colorScheme = DarkColors, content = content)
}
