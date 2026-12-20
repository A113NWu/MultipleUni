package com.multipleuni.app

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight

val Bg = Color(0xFF0E0E10)
val Surface = Color(0xFF161619)
val InputBg = Color(0xFF1D1D21)
val Border = Color(0xFF2A2A2F)
val BorderStrong = Color(0xFF35353B)
val Accent = Color(0xFFA9B4FF)
val AccentDeep = Color(0xFF7D8CF0)
val TextMain = Color(0xFFECECEF)
val TextMuted = Color(0xFF98989F)
val Danger = Color(0xFFF2685E)
val Ok = Color(0xFF63D2A5)
val Warn = Color(0xFFFFB86B)
val ErrorText = Color(0xFFFF8A8A)
val OnAccent = Color(0xFF141420)

val OrbitronFamily = FontFamily(
    Font(R.font.orbitron, FontWeight.ExtraBold)
)

private val DarkColors = darkColorScheme(
    primary = Accent,
    onPrimary = OnAccent,
    secondary = AccentDeep,
    onSecondary = OnAccent,
    background = Bg,
    onBackground = TextMain,
    surface = Surface,
    onSurface = TextMain,
    surfaceVariant = InputBg,
    onSurfaceVariant = TextMuted,
    outline = BorderStrong,
    error = Danger,
)

@Composable
fun MultipleUniTheme(content: @Composable () -> Unit) {
    MaterialTheme(colorScheme = DarkColors, content = content)
}
