package io.github.dmont01.tripsettlement

import androidx.annotation.StringRes
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import java.io.IOException
import java.time.DateTimeException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlinx.serialization.SerializationException

sealed interface SummaryState {
    data object Loading : SummaryState
    data class Ready(val summary: Summary) : SummaryState
    data class Failed(@param:StringRes val message: Int) : SummaryState
}

/** Keeps the summary while the screen rotates, and asks for it again when the user wants. */
class SummaryViewModel(private val load: () -> Summary) : ViewModel() {
    var state: SummaryState by mutableStateOf(SummaryState.Loading)
        private set

    init {
        refresh()
    }

    fun refresh() {
        state = SummaryState.Loading
        viewModelScope.launch {
            state = withContext(Dispatchers.IO) { stateOf(load) }
        }
    }
}

/** Every known problem becomes a message: no figure is shown unless all of it was read. */
fun stateOf(load: () -> Summary): SummaryState = try {
    SummaryState.Ready(load())
} catch (_: NotDemoException) {
    SummaryState.Failed(R.string.error_not_demo)
} catch (_: NoTripsException) {
    SummaryState.Failed(R.string.error_no_trips)
} catch (_: IOException) {
    SummaryState.Failed(R.string.error_connection)
} catch (_: SerializationException) {
    SummaryState.Failed(R.string.error_answer)
} catch (_: DateTimeException) {
    SummaryState.Failed(R.string.error_answer)
}
