package com.multipleuni.app

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight

private var darkState by mutableStateOf(true)

fun setThemeDark(dark: Boolean) {
    darkState = dark
}

val Bg: Color get() = if (darkState) Color(0xFF0E0E10) else Color(0xFFF4F5F8)
val Surface: Color get() = if (darkState) Color(0xFF161619) else Color(0xFFFFFFFF)
val InputBg: Color get() = if (darkState) Color(0xFF1D1D21) else Color(0xFFEEF0F5)
val Border: Color get() = if (darkState) Color(0xFF2A2A2F) else Color(0xFFDFE2EA)
val BorderStrong: Color get() = if (darkState) Color(0xFF35353B) else Color(0xFFC9CEDA)
val Accent: Color get() = if (darkState) Color(0xFFA9B4FF) else Color(0xFF5566E8)
val AccentDeep: Color get() = if (darkState) Color(0xFF7D8CF0) else Color(0xFF3F4FD0)
val TextMain: Color get() = if (darkState) Color(0xFFECECEF) else Color(0xFF1C1E24)
val TextMuted: Color get() = if (darkState) Color(0xFF98989F) else Color(0xFF646A76)
val Danger: Color get() = if (darkState) Color(0xFFF2685E) else Color(0xFFCF4B42)
val Ok: Color get() = if (darkState) Color(0xFF63D2A5) else Color(0xFF14936C)
val Warn: Color get() = if (darkState) Color(0xFFFFB86B) else Color(0xFFB46A00)
val ErrorText: Color get() = if (darkState) Color(0xFFFF8A8A) else Color(0xFFCF4B42)
val OnAccent: Color get() = if (darkState) Color(0xFF141420) else Color(0xFFFFFFFF)
val ReplyText: Color get() = if (darkState) Color(0xFF9FC7FF) else Color(0xFF3A63B8)

val OrbitronFamily = FontFamily(
    Font(R.font.orbitron, FontWeight.ExtraBold)
)

@Composable
fun MultipleUniTheme(dark: Boolean, content: @Composable () -> Unit) {
    val colors = if (dark) {
        darkColorScheme(
            primary = Color(0xFFA9B4FF),
            onPrimary = Color(0xFF141420),
            secondary = Color(0xFF7D8CF0),
            onSecondary = Color(0xFF141420),
            background = Color(0xFF0E0E10),
            onBackground = Color(0xFFECECEF),
            surface = Color(0xFF161619),
            onSurface = Color(0xFFECECEF),
            surfaceVariant = Color(0xFF1D1D21),
            onSurfaceVariant = Color(0xFF98989F),
            outline = Color(0xFF35353B),
            error = Color(0xFFF2685E),
        )
    } else {
        lightColorScheme(
            primary = Color(0xFF5566E8),
            onPrimary = Color(0xFFFFFFFF),
            secondary = Color(0xFF3F4FD0),
            onSecondary = Color(0xFFFFFFFF),
            background = Color(0xFFF4F5F8),
            onBackground = Color(0xFF1C1E24),
            surface = Color(0xFFFFFFFF),
            onSurface = Color(0xFF1C1E24),
            surfaceVariant = Color(0xFFEEF0F5),
            onSurfaceVariant = Color(0xFF646A76),
            outline = Color(0xFFC9CEDA),
            error = Color(0xFFCF4B42),
        )
    }
    MaterialTheme(colorScheme = colors, content = content)
}
