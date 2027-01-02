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
    val address: String? = null, // of the real dashboard; null with the demo
)

data class RecordsState(
    val filter: RecordsFilter,
    val plates: List<String> = emptyList(), // kept while another search runs
    val reading: RecordsReading = RecordsReading(),
    val loading: Boolean = true,
)

/** Keeps what is on screen while it rotates, and what the user chose to see. */
class SummaryViewModel(
    private val connection: SavedConnection,
    private val readerFor: (Connection?) -> SummaryReader,
) : ViewModel() {
    var state by mutableStateOf(SummaryState())
        private set

    var records by mutableStateOf<RecordsState?>(null) // null until the user opens them
        private set

    private var reader: SummaryReader? = null
    private var search: Job? = null
    private var day: LocalDate? = null // null follows the most recent period
    private var request: Job? = null

    /** Ask again for what is on screen. Also used each time the app comes to the front. */
    fun refresh() {
        request?.cancel() // a newer choice replaces this one
        state = state.copy(loading = true)
        request = viewModelScope.launch {
            val reader = reader ?: open()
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

    fun search(filter: RecordsFilter) {
        search?.cancel()
        records = RecordsState(filter, records?.plates.orEmpty())
        search = viewModelScope.launch {
            val reader = reader ?: open()
            val reading = withContext(Dispatchers.IO) { reader.records(filter) }
            records = records?.copy(
                plates = reading.records?.plates ?: records?.plates.orEmpty(), reading = reading, loading = false)
        }
    }

    /** Without a connection, forget the address, the key and the saved figures: back to the demo. */
    fun connect(new: Connection?) {
        // Done before anything else, so a refresh in the middle cannot lose the key.
        reader?.forget()
        if (new == null) connection.delete() else connection.save(new)
        reader = readerFor(new)
        day = null
        search?.cancel()
        records = null
        state = SummaryState(state.grouping, address = new?.address) // no figures of the other dashboard
        refresh()
    }

    private suspend fun open(): SummaryReader {
        val saved = withContext(Dispatchers.IO) { connection.read() }
        state = state.copy(address = saved?.address)
        return readerFor(saved).also { reader = it }
    }
}
