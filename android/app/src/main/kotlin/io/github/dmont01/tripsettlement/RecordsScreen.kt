package io.github.dmont01.tripsettlement

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.DatePickerDefaults
import androidx.compose.material3.DatePickerDialog
import androidx.compose.material3.DateRangePicker
import androidx.compose.material3.DateRangePickerState
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilterChipDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneOffset
import java.util.Locale

private val SHORTCUTS = listOf(7, 15, 30) // days, today included

/** The records of earlier days, by dates, by vehicle, or only those whose tolls do not match. */
@Composable
fun RecordsScreen(
    state: RecordsState?,
    onSearch: (RecordsFilter) -> Unit,
    onBack: () -> Unit,
    today: LocalDate = LocalDate.now(),
) {
    LaunchedEffect(Unit) { onSearch(state?.filter ?: lastDays(SHORTCUTS.first(), today)) }
    Page {
        BackButton(onBack)
        Title(stringResource(R.string.records_title))
        if (state == null) return@Page
        Filters(state, today, onSearch)
        Note(stringResource(R.string.range, formatDay(state.filter.start), formatDay(state.filter.end)))
        if (state.loading) Note(stringResource(R.string.loading))
        val (records, problem) = state.reading
        if (problem != null) Problem(stringResource(problem)) { onSearch(state.filter) }
        if (records?.days?.isEmpty() == true) Note(stringResource(R.string.no_records))
        records?.days?.forEach { DayCard(it, formatDay(it.day)) }
    }
}

private fun lastDays(count: Int, today: LocalDate) = RecordsFilter(today.minusDays(count - 1L), today)

@Composable
private fun Filters(state: RecordsState, today: LocalDate, onSearch: (RecordsFilter) -> Unit) {
    val filter = state.filter
    var choosing by remember { mutableStateOf(false) }
    val shortcut = SHORTCUTS.find { count -> lastDays(count, today).let { it.start == filter.start && it.end == filter.end } }
    FlowRow(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        SHORTCUTS.forEach { count ->
            Choice(stringResource(R.string.last_days, count), shortcut == count) {
                val dates = lastDays(count, today)
                onSearch(filter.copy(start = dates.start, end = dates.end))
            }
        }
        Choice(stringResource(R.string.choose_dates), shortcut == null) { choosing = true }
    }
    FlowRow(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        Choice(stringResource(R.string.all_vehicles), filter.plate == null) { onSearch(filter.copy(plate = null)) }
        state.plates.forEach { plate -> Choice(plate, filter.plate == plate) { onSearch(filter.copy(plate = plate)) } }
    }
    Choice(stringResource(R.string.only_mismatched), filter.onlyMismatched) {
        onSearch(filter.copy(onlyMismatched = !filter.onlyMismatched))
    }
    if (choosing) Dates(filter, onCancel = { choosing = false }) { start, end ->
        choosing = false
        onSearch(filter.copy(start = start, end = end))
    }
}

@Composable
private fun Choice(text: String, selected: Boolean, onClick: () -> Unit) {
    FilterChip(
        selected, onClick, { Text(text) },
        colors = FilterChipDefaults.filterChipColors(
            selectedContainerColor = MaterialTheme.colorScheme.primary,
            selectedLabelColor = MaterialTheme.colorScheme.onPrimary,
        ),
    )
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun Dates(filter: RecordsFilter, onCancel: () -> Unit, onChoose: (LocalDate, LocalDate) -> Unit) {
    val scheme = MaterialTheme.colorScheme
    val colors = DatePickerDefaults.colors(
        containerColor = scheme.surface,
        dayInSelectionRangeContainerColor = scheme.outlineVariant,
        dayInSelectionRangeContentColor = scheme.onSurface,
    )
    // In Spanish like the rest of the app, whatever the language of the phone.
    val picker = remember {
        DateRangePickerState(Locale.forLanguageTag("es-CO"), filter.start.toMillis(), filter.end.toMillis())
    }
    DatePickerDialog(
        onDismissRequest = onCancel,
        confirmButton = {
            val start = picker.selectedStartDateMillis
            TextButton(
                { if (start != null) onChoose(start.toDate(), (picker.selectedEndDateMillis ?: start).toDate()) },
                enabled = start != null,
            ) { Text(stringResource(R.string.accept)) }
        },
        dismissButton = { TextButton(onCancel) { Text(stringResource(R.string.cancel)) } },
        colors = colors,
    ) {
        DateRangePicker(
            picker, Modifier.weight(1f), colors = colors, showModeToggle = false,
            title = { Text(stringResource(R.string.choose_dates), Modifier.padding(start = 24.dp, top = 20.dp)) },
            headline = {
                val start = picker.selectedStartDateMillis
                val end = picker.selectedEndDateMillis ?: start
                Text(
                    if (start == null || end == null) "" else stringResource(
                        R.string.range, formatDay(start.toDate()), formatDay(end.toDate())),
                    Modifier.padding(start = 24.dp, bottom = 12.dp), style = MaterialTheme.typography.titleMedium)
            },
        )
    }
}

// The calendar works with the first moment of each day in UTC.
private fun LocalDate.toMillis() = atStartOfDay(ZoneOffset.UTC).toInstant().toEpochMilli()
private fun Long.toDate(): LocalDate = Instant.ofEpochMilli(this).atZone(ZoneOffset.UTC).toLocalDate()
