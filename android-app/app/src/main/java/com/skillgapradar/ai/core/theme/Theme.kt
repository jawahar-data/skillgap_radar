package com.skillgapradar.ai.core.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp

// Editorial L'Oreal Careers-inspired White & Obsidian Black palette
val PureWhite = Color(0xFFFFFFFF)
val StoneSurface = Color(0xFFF5F4F2)
val StoneAlt = Color(0xFFECEAE6)
val ObsidianInk = Color(0xFF0A0A0A)
val InkSoft = Color(0xFF4A4A4A)
val MutedGrey = Color(0xFF767676)
val HairlineLight = Color(0xFFE4E2DD)

val EditorialCrimson = Color(0xFFC8102E)
val EditorialGold = Color(0xFF8C6F3E)
val StatusVerifiedGreen = Color(0xFF0F766E)
val StatusImproveAmber = Color(0xFFB45309)
val StatusCriticalRed = Color(0xFFC8102E)
val StatusOptionalSlate = Color(0xFF64748B)

private val LightColors = lightColorScheme(
    primary = ObsidianInk,
    onPrimary = PureWhite,
    secondary = EditorialGold,
    onSecondary = PureWhite,
    tertiary = StatusVerifiedGreen,
    background = PureWhite,
    onBackground = ObsidianInk,
    surface = PureWhite,
    onSurface = ObsidianInk,
    surfaceVariant = StoneSurface,
    onSurfaceVariant = InkSoft,
    error = EditorialCrimson,
    onError = PureWhite,
    outline = HairlineLight
)

private val DarkColors = darkColorScheme(
    primary = PureWhite,
    onPrimary = ObsidianInk,
    secondary = EditorialGold,
    onSecondary = PureWhite,
    tertiary = Color(0xFF2DD4BF),
    background = Color(0xFF0B0B0C),
    onBackground = Color(0xFFF5F4F2),
    surface = Color(0xFF141416),
    onSurface = Color(0xFFF5F4F2),
    surfaceVariant = Color(0xFF1F1F23),
    onSurfaceVariant = Color(0xFFB3B3B8),
    error = Color(0xFFEF4444),
    onError = Color.White,
    outline = Color(0xFF2F2F36)
)

private val AppTypography = Typography(
    displaySmall = TextStyle(fontSize = 30.sp, fontWeight = FontWeight.Black, lineHeight = 34.sp, letterSpacing = (-0.6).sp),
    headlineLarge = TextStyle(fontSize = 26.sp, fontWeight = FontWeight.Black, lineHeight = 30.sp, letterSpacing = (-0.4).sp),
    headlineMedium = TextStyle(fontSize = 21.sp, fontWeight = FontWeight.ExtraBold, lineHeight = 26.sp, letterSpacing = (-0.2).sp),
    titleLarge = TextStyle(fontSize = 17.sp, fontWeight = FontWeight.Bold, lineHeight = 23.sp),
    titleMedium = TextStyle(fontSize = 15.sp, fontWeight = FontWeight.Bold, lineHeight = 20.sp),
    bodyLarge = TextStyle(fontSize = 14.sp, lineHeight = 21.sp),
    bodyMedium = TextStyle(fontSize = 13.sp, lineHeight = 19.sp),
    labelLarge = TextStyle(fontSize = 12.sp, fontWeight = FontWeight.Bold, letterSpacing = 0.8.sp),
    labelMedium = TextStyle(fontSize = 10.sp, fontWeight = FontWeight.Bold, letterSpacing = 1.0.sp)
)

@Composable
fun SkillGapRadarTheme(
    darkTheme: Boolean = false,
    content: @Composable () -> Unit
) {
    MaterialTheme(
        colorScheme = if (darkTheme) DarkColors else LightColors,
        typography = AppTypography,
        content = content
    )
}
