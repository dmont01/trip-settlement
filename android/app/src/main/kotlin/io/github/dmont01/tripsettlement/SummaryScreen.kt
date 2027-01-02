package io.github.dmont01.tripsettlement

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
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
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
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
import java.time.LocalDate

@Composable
fun SummaryScreen(
    state: SummaryState,
    onRetry: () -> Unit,
    onGrouping: (Grouping) -> Unit,
    onPeriod: (LocalDate) -> Unit,
    onConnection: () -> Unit,
) {
    val (summary, day, savedAt, problem) = state.reading
    Page {
        Column(Modifier.padding(vertical = 8.dp)) {
            Title(stringResource(R.string.summary_title))
            if (summary?.demo == true) Note(stringResource(R.string.demo_notice))
            day?.updatedAt?.let { Note(stringResource(R.string.updated, formatMoment(it))) }
        }
        if (state.loading) Note(stringResource(R.string.loading))
        if (savedAt != null) Note(stringResource(R.string.saved_notice, formatMoment(savedAt)))
        if (problem != null && !state.loading) Problem(stringResource(problem), onRetry)
        day?.report?.let { DayCard(it, day.yesterday) }
        GroupingChoice(state.grouping, onGrouping)
        if (summary != null) {
            PeriodButtons(summary, enabled = !state.loading, onPeriod)
            PeriodName(summary)
            Tiles(summary)
        }
        TextButton(onConnection) { Text(stringResource(R.string.connection)) }
    }
}

/** The background, the orange line and the margins that every screen shares. */
@Composable
fun Page(content: @Composable ColumnScope.() -> Unit) {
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
            content = content,
        )
    }
}

@Composable
fun Title(text: String) {
    Text(
        text = text,
        modifier = Modifier.semantics { heading() },
        color = MaterialTheme.colorScheme.onBackground,
        style = MaterialTheme.typography.headlineMedium,
        fontWeight = FontWeight.SemiBold,
    )
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun GroupingChoice(selected: Grouping, onGrouping: (Grouping) -> Unit) {
    val names = mapOf(Grouping.FORTNIGHT to R.string.fortnight, Grouping.MONTH to R.string.month)
    SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth()) {
        names.entries.forEachIndexed { index, (grouping, name) ->
            SegmentedButton(
                selected = grouping == selected,
                onClick = { onGrouping(grouping) },
                shape = SegmentedButtonDefaults.itemShape(index, names.size),
                colors = SegmentedButtonDefaults.colors(
                    activeContainerColor = MaterialTheme.colorScheme.primary,
                    activeContentColor = MaterialTheme.colorScheme.onPrimary,
                ),
            ) { Text(stringResource(name)) }
        }
    }
}

@Composable
private fun PeriodButtons(summary: Summary, enabled: Boolean, onPeriod: (LocalDate) -> Unit) {
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
        TextButton({ summary.previous?.let(onPeriod) }, enabled = enabled && summary.previous != null) {
            Text("‹ ${stringResource(R.string.earlier)}")
        }
        TextButton({ summary.next?.let(onPeriod) }, enabled = enabled && summary.next != null) {
            Text("${stringResource(R.string.later)} ›")
        }
    }
}

@Composable
fun Note(text: String) {
    Text(text, color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodyMedium)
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
        change = formatChange(summary.changes.net, summary.grouping),
        changeColor = judged(summary.changes.net),
        valueStyle = MaterialTheme.typography.displaySmall,
        valueColor = if (summary.net < 0) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.primary,
    )
    Tile(
        label = stringResource(R.string.gross),
        value = formatPesos(summary.gross),
        change = formatChange(summary.changes.gross, summary.grouping),
        changeColor = judged(summary.changes.gross),
    )
    // More trips usually means more fuel, so a cost change is shown without judging it.
    Tile(
        label = stringResource(R.string.costs),
        value = formatPesos(summary.costs),
        change = formatChange(summary.changes.costs, summary.grouping),
        changeColor = MaterialTheme.colorScheme.onSurfaceVariant,
    )
    val trips = stringResource(R.string.trips)
    Tile(
        label = if (summary.pendingTrips > 0) "$trips · ${formatPending(summary.pendingTrips)}" else trips,
        value = summary.trips.toString(),
        change = formatChange(summary.changes.trips, summary.grouping),
        changeColor = judged(summary.changes.trips),
    )
}

@Composable
private fun PeriodName(summary: Summary) {
    val name = stringResource(if (summary.grouping == Grouping.MONTH) R.string.month else R.string.fortnight)
    Text(
        text = "$name ${formatPeriod(summary.grouping, summary.start, summary.end)}",
        modifier = Modifier.semantics { heading() },
        color = MaterialTheme.colorScheme.onBackground,
        style = MaterialTheme.typography.titleMedium,
    )
}

@Composable
private fun Tile(
    label: String,
    value: String,
    change: String,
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
            Text(change, color = changeColor, style = MaterialTheme.typography.bodyMedium)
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
