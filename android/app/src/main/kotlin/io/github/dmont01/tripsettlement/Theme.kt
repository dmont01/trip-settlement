package io.github.dmont01.tripsettlement

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

// The same colors as web/static/style.css. Change both together.

/** Only for decoration: too light for text on white. */
val BrandOrange = Color(0xFFFA7D2C)

private val LightColors = lightColorScheme(
    primary = Color(0xFF1F3A5F),
    onPrimary = Color.White,
    background = Color(0xFFF9F9F9),
    onBackground = Color(0xFF191919),
    surface = Color.White,
    onSurface = Color(0xFF191919),
    onSurfaceVariant = Color(0xFF666666),
    outlineVariant = Color(0xFFE7E7E7),
    tertiary = Color(0xFF006C10), // good news
    error = Color(0xFFB32425), // bad news
)

private val DarkColors = darkColorScheme(
    primary = Color(0xFF7FABDF),
    onPrimary = Color(0xFF0B0B0B),
    background = Color(0xFF0B0B0B),
    onBackground = Color(0xFFEFEFEF),
    surface = Color(0xFF191919),
    onSurface = Color(0xFFEFEFEF),
    onSurfaceVariant = Color(0xFF9C9C9C),
    outlineVariant = Color(0xFF303030),
    tertiary = Color(0xFF53C556),
    error = Color(0xFFF08A8A),
)

@Composable
fun TripSettlementTheme(dark: Boolean = isSystemInDarkTheme(), content: @Composable () -> Unit) {
    MaterialTheme(colorScheme = if (dark) DarkColors else LightColors, content = content)
}
