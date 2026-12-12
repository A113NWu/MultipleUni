package com.multipleuni.app

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.ClickableText
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.TextUnit
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/** 简易 Markdown 块：标题/段落/列表/引用/代码。 */
private data class MdBlock(
    val text: AnnotatedString,
    val size: TextUnit,
    val weight: FontWeight = FontWeight.Normal,
    val code: Boolean = false,
    val muted: Boolean = false,
    val image: String? = null
)

private val IMAGE_RE = Regex("""!\[([^\]]*)]\(([^)\s]+)\)""")

private val INLINE_RE = Regex(
    """!\[[^\]]*]\([^)\s]+\)""" + "|" +
        """\[[^\]]+]\([^)\s]+\)""" + "|" +
        """https?://[^\s<>)]+""" + "|" +
        """\*\*[^*]+\*\*""" + "|" +
        """__[^_]+__""" + "|" +
        """~~[^~]+~~""" + "|" +
        """`[^`]+`""" + "|" +
        """\*[^*]+\*"""
)

private fun inline(text: String): AnnotatedString = buildAnnotatedString {
    var index = 0
    for (match in INLINE_RE.findAll(text)) {
        if (match.range.first > index) append(text.substring(index, match.range.first))
        val token = match.value
        when {
            token.startsWith("![") -> {
                val alt = token.substring(2, token.indexOf(']'))
                val url = token.substringAfter("](", "").substringBeforeLast(")")
                if (url.isNotEmpty()) {
                    pushStringAnnotation("URL", url)
                    withStyle(SpanStyle(color = Accent)) {
                        append(if (alt.isBlank()) "🖼 图片" else "🖼 $alt")
                    }
                    pop()
                } else append(token)
            }
            token.startsWith("[") -> {
                val label = token.substring(1, token.indexOf(']'))
                val url = token.substringAfter("](", "").substringBeforeLast(")")
                if (url.isNotEmpty()) {
                    pushStringAnnotation("URL", url)
                    withStyle(SpanStyle(color = Accent)) { append(label) }
                    pop()
                } else append(token)
            }
            token.startsWith("http") -> {
                pushStringAnnotation("URL", token)
                withStyle(SpanStyle(color = Accent)) { append(token) }
                pop()
            }
            token.startsWith("**") -> withStyle(SpanStyle(fontWeight = FontWeight.Bold)) {
                append(token.removeSurrounding("**"))
            }
            token.startsWith("__") -> withStyle(SpanStyle(fontStyle = FontStyle.Italic)) {
                append(token.removeSurrounding("__"))
            }
            token.startsWith("~~") -> withStyle(
                SpanStyle(textDecoration = TextDecoration.LineThrough, color = TextMuted)
            ) { append(token.removeSurrounding("~~")) }
            token.startsWith("`") -> withStyle(
                SpanStyle(fontFamily = FontFamily.Monospace, background = InputBg, color = TextMain)
            ) { append(token.removeSurrounding("`")) }
            token.startsWith("*") -> withStyle(SpanStyle(fontStyle = FontStyle.Italic)) {
                append(token.removeSurrounding("*"))
            }
            else -> append(token)
        }
        index = match.range.last + 1
    }
    if (index < text.length) append(text.substring(index))
}

private fun parseMarkdown(source: String): List<MdBlock> {
    val blocks = mutableListOf<MdBlock>()
    val paragraph = StringBuilder()
    val code = StringBuilder()
    var inCode = false

    fun flushParagraph() {
        if (paragraph.isNotEmpty()) {
            val raw = paragraph.toString()
            var last = 0
            for (match in IMAGE_RE.findAll(raw)) {
                val before = raw.substring(last, match.range.first).trim()
                if (before.isNotEmpty()) blocks.add(MdBlock(inline(before), 14.sp))
                blocks.add(MdBlock(AnnotatedString(""), 14.sp, image = match.groupValues[2]))
                last = match.range.last + 1
            }
            val rest = raw.substring(last).trim()
            if (rest.isNotEmpty()) blocks.add(MdBlock(inline(rest), 14.sp))
            paragraph.clear()
        }
    }

    source.replace("\r\n", "\n").split("\n").forEach { raw ->
        val line = raw.trimEnd()
        if (line.trimStart().startsWith("```")) {
            if (inCode) {
                blocks.add(MdBlock(AnnotatedString(code.toString()), 12.5.sp, code = true))
                code.clear()
            } else {
                flushParagraph()
            }
            inCode = !inCode
            return@forEach
        }
        if (inCode) {
            code.append(line).append('\n')
            return@forEach
        }
        if (line.isBlank()) {
            flushParagraph()
            return@forEach
        }
        val heading = Regex("""^(#{1,6})\s+(.*)$""").find(line)
        if (heading != null) {
            flushParagraph()
            val level = heading.groupValues[1].length
            val size = when (level) {
                1 -> 22.sp
                2 -> 19.sp
                3 -> 17.sp
                else -> 15.sp
            }
            blocks.add(MdBlock(inline(heading.groupValues[2]), size, FontWeight.Bold))
            return@forEach
        }
        val bullet = Regex("""^\s*[-*]\s+(.*)$""").find(line)
        if (bullet != null) {
            flushParagraph()
            blocks.add(MdBlock(inline("• " + bullet.groupValues[1]), 14.sp))
            return@forEach
        }
        val ordered = Regex("""^\s*\d+\.\s+(.*)$""").find(line)
        if (ordered != null) {
            flushParagraph()
            blocks.add(MdBlock(inline(line.trim()), 14.sp))
            return@forEach
        }
        if (line.trimStart().startsWith(">")) {
            flushParagraph()
            blocks.add(MdBlock(inline(line.trimStart().removePrefix(">").trim()), 13.5.sp, muted = true))
            return@forEach
        }
        if (paragraph.isNotEmpty()) paragraph.append(' ')
        paragraph.append(line.trim())
    }
    flushParagraph()
    if (code.isNotEmpty()) blocks.add(MdBlock(AnnotatedString(code.toString()), 12.5.sp, code = true))
    return blocks
}

/** 渲染 Markdown；链接可点击，图片以可点击标签呈现。 */
@Composable
fun MarkdownText(
    md: String,
    modifier: Modifier = Modifier,
    color: Color = TextMain,
    baseSize: TextUnit = 14.sp,
    baseUrl: String = ""
) {
    val blocks = remember(md) { parseMarkdown(md) }
    val uriHandler = LocalUriHandler.current
    Column(modifier) {
        blocks.forEach { block ->
            val image = block.image
            if (image != null) {
                RemoteImage(image, baseUrl = baseUrl)
            } else if (block.code) {
                Text(
                    block.text.text.trimEnd(),
                    color = Color(0xFFB9C0D4),
                    fontFamily = FontFamily.Monospace,
                    fontSize = block.size,
                    modifier = Modifier.fillMaxWidth()
                        .clip(RoundedCornerShape(8.dp))
                        .background(InputBg)
                        .padding(10.dp)
                )
            } else {
                ClickableText(
                    text = block.text,
                    style = TextStyle(
                        color = if (block.muted) TextMuted else color,
                        fontSize = if (block.size == 14.sp) baseSize else block.size,
                        fontWeight = block.weight,
                        lineHeight = (block.size.value * 1.55f).sp
                    ),
                    onClick = { offset ->
                        block.text.getStringAnnotations("URL", offset, offset).firstOrNull()?.let {
                            try {
                                uriHandler.openUri(it.item)
                            } catch (_: Exception) {
                            }
                        }
                    },
                    modifier = Modifier.fillMaxWidth()
                )
            }
            Spacer(Modifier.height(5.dp))
        }
    }
}
