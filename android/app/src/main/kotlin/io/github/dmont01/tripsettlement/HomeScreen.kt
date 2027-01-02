package io.github.dmont01.tripsettlement

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp

/** What happened yesterday and the way to everything else. */
@Composable
fun HomeScreen(state: SummaryState, onRetry: () -> Unit, onOpen: (Screen) -> Unit) {
    val (summary, day) = state.reading
    Page {
        Column(Modifier.padding(vertical = 8.dp)) {
            Title(stringResource(R.string.summary_title))
            if (summary?.demo == true) Note(stringResource(R.string.demo_notice))
            day?.updatedAt?.let { Note(stringResource(R.string.updated, formatMoment(it))) }
        }
        Progress(state, onRetry)
        day?.report?.let {
            DayCard(it, stringResource(if (day.yesterday) R.string.yesterday else R.string.last_day, formatDay(it.day)))
        }
        Button({ onOpen(Screen.RECORDS) }, Modifier.fillMaxWidth()) { Text(stringResource(R.string.see_records)) }
        OutlinedButton(
            { onOpen(Screen.SUMMARY) }, Modifier.fillMaxWidth(),
            colors = ButtonDefaults.outlinedButtonColors(contentColor = MaterialTheme.colorScheme.primary),
        ) { Text(stringResource(R.string.see_summary)) }
        TextButton({ onOpen(Screen.CONNECTION) }) { Text(stringResource(R.string.connection)) }
    }
}
