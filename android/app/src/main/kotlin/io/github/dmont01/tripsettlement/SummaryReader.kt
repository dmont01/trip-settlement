package io.github.dmont01.tripsettlement

import androidx.annotation.StringRes
import java.io.IOException
import java.time.DateTimeException
import java.time.LocalDate
import java.time.LocalDateTime
import kotlinx.serialization.SerializationException

/** What could be read. With `savedAt`, the figures are the copy saved at that moment. */
data class Reading(
    val summary: Summary? = null,
    val day: DayAnswer? = null,
    val savedAt: LocalDateTime? = null,
    @param:StringRes val problem: Int? = null,
)

/** Asks the dashboard and, if it cannot connect, uses the saved copy. */
class SummaryReader(
    private val api: DashboardApi,
    private val saved: SavedSummaries,
    @param:StringRes private val noConnection: Int = R.string.error_connection,
    private val now: () -> LocalDateTime = LocalDateTime::now,
) {
    fun saved(grouping: Grouping): Reading = saved.read(grouping).toReading()

    fun forget() = saved.clear()

    /** Every known problem becomes a message: no figure is shown unless all of it was read. */
    fun read(grouping: Grouping, day: LocalDate?): Reading = try {
        val summary = api.summary(grouping, day)
        val lastDay = api.day()
        // Only the most recent period is kept: looking at an old one does not replace it.
        if (summary.next == null) saved.save(SavedSummary(now(), summary, lastDay))
        Reading(summary, lastDay)
    } catch (_: IOException) {
        saved(grouping).copy(problem = noConnection)
    } catch (_: WrongKeyException) {
        forget() // after replacing the key, a lost phone stops showing figures
        Reading(problem = R.string.error_key)
    } catch (_: NotDemoException) {
        Reading(problem = R.string.error_not_demo)
    } catch (_: NoTripsException) {
        Reading(problem = R.string.error_no_trips)
    } catch (_: SerializationException) {
        Reading(problem = R.string.error_answer)
    } catch (_: DateTimeException) {
        Reading(problem = R.string.error_answer)
    }

    private fun SavedSummary?.toReading(): Reading {
        if (this == null) return Reading()
        val sameDay = savedAt.toLocalDate() == now().toLocalDate()
        return Reading(
            summary.copy(previous = null, next = null), // without the dashboard there is no other period
            day.copy(yesterday = day.yesterday && sameDay), // the yesterday of an old copy is not yesterday
            savedAt,
        )
    }
}
