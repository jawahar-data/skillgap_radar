package com.skillgapradar.ai.core.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CloudOff
import androidx.compose.material.icons.filled.ErrorOutline
import androidx.compose.material.icons.filled.Inbox
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.skillgapradar.ai.core.theme.*

val EditorialShape = RoundedCornerShape(2.dp)

fun initialsFrom(name: String?): String {
    val parts = name.orEmpty().replace(Regex("[^a-zA-Z0-9\\s]"), "").trim().split(Regex("\\s+")).filter { it.isNotBlank() }
    return when {
        parts.isEmpty() -> "?"
        parts.size == 1 -> parts[0].take(2).uppercase()
        else -> (parts[0].take(1) + parts[1].take(1)).uppercase()
    }
}

@Composable
fun EditorialCard(
    modifier: Modifier = Modifier,
    containerColor: Color = MaterialTheme.colorScheme.surface,
    borderColor: Color = MaterialTheme.colorScheme.outline,
    contentPadding: Dp = 18.dp,
    content: @Composable ColumnScope.() -> Unit
) {
    Surface(
        modifier = modifier.fillMaxWidth(),
        shape = EditorialShape,
        color = containerColor,
        border = BorderStroke(1.dp, borderColor)
    ) {
        Column(modifier = Modifier.padding(contentPadding), content = content)
    }
}

@Composable
fun EditorialTag(
    text: String,
    containerColor: Color = MaterialTheme.colorScheme.surfaceVariant,
    contentColor: Color = MaterialTheme.colorScheme.onSurface,
    borderColor: Color = MaterialTheme.colorScheme.outline
) {
    Box(
        modifier = Modifier
            .background(containerColor, EditorialShape)
            .border(1.dp, borderColor, EditorialShape)
            .padding(horizontal = 8.dp, vertical = 4.dp)
    ) {
        Text(
            text = text.uppercase(),
            style = MaterialTheme.typography.labelMedium,
            color = contentColor,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis
        )
    }
}

@Composable
fun EditorialPrimaryButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    containerColor: Color = MaterialTheme.colorScheme.primary,
    contentColor: Color = MaterialTheme.colorScheme.onPrimary
) {
    Button(
        onClick = onClick,
        modifier = modifier.heightIn(min = 46.dp),
        enabled = enabled,
        shape = EditorialShape,
        colors = ButtonDefaults.buttonColors(containerColor = containerColor, contentColor = contentColor)
    ) {
        Text(text.uppercase(), style = MaterialTheme.typography.labelLarge, maxLines = 1)
    }
}

@Composable
fun EditorialOutlineButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    borderColor: Color = MaterialTheme.colorScheme.primary,
    contentColor: Color = MaterialTheme.colorScheme.primary
) {
    OutlinedButton(
        onClick = onClick,
        modifier = modifier.heightIn(min = 44.dp),
        enabled = enabled,
        shape = EditorialShape,
        border = BorderStroke(1.dp, borderColor),
        colors = ButtonDefaults.outlinedButtonColors(contentColor = contentColor)
    ) {
        Text(text.uppercase(), style = MaterialTheme.typography.labelLarge, maxLines = 1)
    }
}

@Composable
fun InitialsBadge(name: String, size: Dp = 42.dp, inverted: Boolean = false) {
    val bg = if (inverted) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.surface
    val fg = if (inverted) MaterialTheme.colorScheme.onPrimary else MaterialTheme.colorScheme.onSurface
    Box(
        modifier = Modifier
            .size(size)
            .clip(if (inverted) CircleShape else EditorialShape)
            .background(bg)
            .border(1.dp, if (inverted) Color.Transparent else MaterialTheme.colorScheme.outline, if (inverted) CircleShape else EditorialShape),
        contentAlignment = Alignment.Center
    ) {
        Text(
            text = initialsFrom(name),
            fontWeight = FontWeight.Black,
            fontSize = (size.value * 0.34f).sp,
            color = fg
        )
    }
}

@Composable
fun InlineAlertBox(message: String, isError: Boolean = true, modifier: Modifier = Modifier) {
    val bg = if (isError) Color(0xFFFDF2F2) else Color(0xFFFAF6EF)
    val accent = if (isError) EditorialCrimson else EditorialGold
    val textColor = if (isError) Color(0xFF7F1D1D) else ObsidianInk
    Row(
        modifier = modifier
            .fillMaxWidth()
            .background(bg, EditorialShape)
            .border(1.dp, accent.copy(alpha = 0.35f), EditorialShape)
            .padding(12.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Box(
            modifier = Modifier
                .width(3.dp)
                .heightIn(min = 18.dp)
                .background(accent)
        )
        Spacer(Modifier.width(10.dp))
        Text(message, style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.SemiBold, color = textColor)
    }
}

@Composable
fun SectionEyebrow(text: String, color: Color = EditorialGold) {
    Text(
        text = text.uppercase(),
        style = MaterialTheme.typography.labelMedium,
        color = color,
        letterSpacing = 1.6.sp
    )
}

@Composable
fun EditorialProgressBar(progress: Float, color: Color = MaterialTheme.colorScheme.primary) {
    Box(
        modifier = Modifier
            .fillMaxWidth()
            .height(6.dp)
            .background(MaterialTheme.colorScheme.surfaceVariant)
    ) {
        Box(
            modifier = Modifier
                .fillMaxWidth(progress.coerceIn(0f, 1f))
                .height(6.dp)
                .background(color)
        )
    }
}

@Composable
fun PremiumLockBanner(
    title: String,
    subtitle: String,
    onUpgradeClick: () -> Unit
) {
    EditorialCard(
        containerColor = MaterialTheme.colorScheme.surfaceVariant,
        borderColor = MaterialTheme.colorScheme.outline
    ) {
        Column(
            modifier = Modifier.fillMaxWidth().padding(vertical = 12.dp),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Icon(Icons.Default.Lock, contentDescription = "Premium", tint = MaterialTheme.colorScheme.onSurface, modifier = Modifier.size(30.dp))
            Spacer(Modifier.height(10.dp))
            Text(title, style = MaterialTheme.typography.titleLarge)
            Spacer(Modifier.height(6.dp))
            Text(subtitle, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Spacer(Modifier.height(16.dp))
            EditorialPrimaryButton("View Subscription Plans", onClick = onUpgradeClick)
        }
    }
}

@Composable
fun LoadingStateCard(message: String = "Loading…") {
    Box(Modifier.fillMaxWidth().padding(32.dp), contentAlignment = Alignment.Center) {
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
            CircularProgressIndicator(color = MaterialTheme.colorScheme.primary, strokeWidth = 2.dp)
            Spacer(Modifier.height(12.dp))
            Text(message, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

@Composable
fun EmptyStateCard(title: String, message: String, actionLabel: String? = null, onAction: (() -> Unit)? = null) {
    EditorialCard(containerColor = MaterialTheme.colorScheme.surfaceVariant) {
        Column(Modifier.fillMaxWidth().padding(vertical = 14.dp), horizontalAlignment = Alignment.CenterHorizontally) {
            Icon(Icons.Default.Inbox, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.size(34.dp))
            Spacer(Modifier.height(8.dp))
            Text(title, style = MaterialTheme.typography.titleLarge)
            Spacer(Modifier.height(4.dp))
            Text(message, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            if (actionLabel != null && onAction != null) {
                Spacer(Modifier.height(14.dp))
                EditorialPrimaryButton(actionLabel, onClick = onAction)
            }
        }
    }
}

@Composable
fun ErrorStateCard(message: String, onRetry: (() -> Unit)? = null) {
    EditorialCard(borderColor = EditorialCrimson, containerColor = Color(0xFFFDF2F2)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Icon(Icons.Default.ErrorOutline, contentDescription = "Error", tint = EditorialCrimson)
            Spacer(Modifier.width(8.dp))
            Text("Could not load", style = MaterialTheme.typography.titleMedium, color = EditorialCrimson)
        }
        Spacer(Modifier.height(4.dp))
        Text(message, style = MaterialTheme.typography.bodyMedium, color = Color(0xFF7F1D1D))
        if (onRetry != null) {
            Spacer(Modifier.height(10.dp))
            EditorialOutlineButton("Retry", onClick = onRetry, borderColor = EditorialCrimson, contentColor = EditorialCrimson)
        }
    }
}

@Composable
fun OfflineBanner() {
    Row(
        Modifier
            .fillMaxWidth()
            .background(Color(0xFFFAF6EF))
            .border(1.dp, EditorialGold.copy(alpha = 0.4f))
            .padding(horizontal = 14.dp, vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Icon(Icons.Default.CloudOff, contentDescription = "Offline", tint = EditorialGold, modifier = Modifier.size(16.dp))
        Spacer(Modifier.width(8.dp))
        Text("Offline mode — showing cached listings.", style = MaterialTheme.typography.bodyMedium, color = ObsidianInk)
    }
}
