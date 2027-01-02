package io.github.dmont01.tripsettlement

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import java.time.LocalDate
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

data class SummaryState(
    val grouping: Grouping = Grouping.FORTNIGHT,
    val reading: Reading = Reading(),
    val loading: Boolean = true,
)

/** Keeps what is on screen while it rotates, and what the user chose to see. */
class SummaryViewModel(private val reader: SummaryReader) : ViewModel() {
    var state by mutableStateOf(SummaryState())
        private set

    private var day: LocalDate? = null // null follows the most recent period
    private var request: Job? = null

    /** Ask again for what is on screen. Also used each time the app comes to the front. */
    fun refresh() {
        request?.cancel() // a newer choice replaces this one
        state = state.copy(loading = true)
        request = viewModelScope.launch {
            if (state.reading.summary == null) {
                val saved = withContext(Dispatchers.IO) { reader.saved(state.grouping) }
                state = state.copy(reading = saved) // something to see while the dashboard answers
            }
            val (grouping, wanted) = state.grouping to day
            val reading = withContext(Dispatchers.IO) { reader.read(grouping, wanted) }
            if (reading.savedAt == null && reading.summary?.next == null) day = null
            state = state.copy(reading = reading, loading = false)
        }
    }

    /** From an old period, stay around the same dates. */
    fun choose(grouping: Grouping) {
        if (grouping == state.grouping) return
        if (day != null) day = state.reading.summary?.end
        state = state.copy(grouping = grouping)
        refresh()
    }

    fun goTo(start: LocalDate) {
        day = start
        refresh()
    }
}
