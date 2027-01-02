package io.github.dmont01.tripsettlement

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp

@Composable
fun SummaryScreen(state: SummaryState, onRetry: () -> Unit) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(MaterialTheme.colorScheme.background)
            .safeDrawingPadding(),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Box(Modifier.fillMaxWidth().height(4.dp).background(BrandOrange))
        Column(
            modifier = Modifier
                .verticalScroll(rememberScrollState())
                .widthIn(max = 600.dp)
                .fillMaxWidth()
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Header((state as? SummaryState.Ready)?.summary)
            when (state) {
                SummaryState.Loading -> Text(
                    text = stringResource(R.string.loading),
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                is SummaryState.Failed -> Problem(stringResource(state.message), onRetry)
                is SummaryState.Ready -> Tiles(state.summary)
            }
        }
    }
}

@Composable
private fun Problem(message: String, onRetry: () -> Unit) {
    Text(
        text = message,
        modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite }, // read aloud when it appears
        color = MaterialTheme.colorScheme.error,
    )
    Button(onRetry) { Text(stringResource(R.string.retry)) }
}

@Composable
private fun Tiles(summary: Summary) {
    Tile(
        label = stringResource(R.string.net_with_margin, summary.marginPercent),
        value = formatPesos(summary.net),
        change = summary.changes.net,
        changeColor = judged(summary.changes.net),
        valueStyle = MaterialTheme.typography.displaySmall,
        valueColor = if (summary.net < 0) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.primary,
    )
    Tile(
        label = stringResource(R.string.gross),
        value = formatPesos(summary.gross),
        change = summary.changes.gross,
        changeColor = judged(summary.changes.gross),
    )
    // More trips usually means more fuel, so a cost change is shown without judging it.
    Tile(
        label = stringResource(R.string.costs),
        value = formatPesos(summary.costs),
        change = summary.changes.costs,
        changeColor = MaterialTheme.colorScheme.onSurfaceVariant,
    )
    val trips = stringResource(R.string.trips)
    Tile(
        label = if (summary.pendingTrips > 0) "$trips · ${formatPending(summary.pendingTrips)}" else trips,
        value = summary.trips.toString(),
        change = summary.changes.trips,
        changeColor = judged(summary.changes.trips),
    )
}

@Composable
private fun Header(summary: Summary?) {
    Column(Modifier.padding(vertical = 8.dp)) {
        Text(
            text = stringResource(R.string.summary_title),
            modifier = Modifier.semantics { heading() },
            color = MaterialTheme.colorScheme.onBackground,
            style = MaterialTheme.typography.headlineMedium,
            fontWeight = FontWeight.SemiBold,
        )
        if (summary != null) {
            Text(
                text = stringResource(R.string.fortnight, formatPeriod(summary.start, summary.end)),
                color = MaterialTheme.colorScheme.onBackground,
                style = MaterialTheme.typography.titleMedium,
            )
            Text(
                text = stringResource(R.string.demo_notice),
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                style = MaterialTheme.typography.bodyMedium,
            )
        }
    }
}

@Composable
private fun Tile(
    label: String,
    value: String,
    change: Int?,
    changeColor: Color,
    valueStyle: TextStyle = MaterialTheme.typography.headlineSmall,
    valueColor: Color = MaterialTheme.colorScheme.onSurface,
) {
    Surface(
        // One single item for screen readers: name, value and change together.
        modifier = Modifier.fillMaxWidth().semantics(mergeDescendants = true) {},
        shape = RoundedCornerShape(12.dp),
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
    ) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text(label, color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodyMedium)
            Text(value, color = valueColor, style = valueStyle, fontWeight = FontWeight.SemiBold)
            Text(formatChange(change), color = changeColor, style = MaterialTheme.typography.bodyMedium)
        }
    }
}

/** Green when it goes up, red when it goes down, gray when there is no change to show. */
@Composable
private fun judged(change: Int?): Color = when {
    change == null || change == 0 -> MaterialTheme.colorScheme.onSurfaceVariant
    change > 0 -> MaterialTheme.colorScheme.tertiary
    else -> MaterialTheme.colorScheme.error
}
