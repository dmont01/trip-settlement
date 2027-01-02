package io.github.dmont01.tripsettlement

import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import java.time.LocalDate
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

/** The demo has its own port, so it is never confused with the dashboard of real data. */
const val DEMO_ADDRESS = "http://127.0.0.1:8001"

/** The dashboard answered with real data, but the app was only looking for the demo. */
class NotDemoException : Exception()

/** The dashboard does not accept the key: it is wrong or was replaced. */
class WrongKeyException : Exception()

class NoTripsException : Exception()

/** Reads the dashboard. It only asks: this app never presses the buttons that change data. */
class DashboardApi(
    private val address: String,
    private val key: String? = null,
    private val onlyDemo: Boolean = true, // until the user connects to the real data
    private val get: (String) -> String = { httpGet(it, key) },
) {
    private val json = Json { ignoreUnknownKeys = true } // the web uses more fields than the app

    /**
     * The period that contains `day`, or the most recent one without a day.
     * Blocks while it waits for the network.
     */
    fun summary(grouping: Grouping, day: LocalDate? = null): Summary {
        val demo = checkSource()
        val periods = read<List<PeriodAnswer>>("/api/periods?by=${grouping.code}") // oldest first
        if (periods.isEmpty()) throw NoTripsException()
        val starts = periods.map { LocalDate.parse(it.start) }
        val index = if (day == null) starts.lastIndex else starts.indexOfLast { it <= day }.coerceAtLeast(0)
        val answer = read<SummaryAnswer>("/api/periods/${starts[index]}/summary?by=${grouping.code}")
        return Summary(
            demo = demo,
            grouping = grouping,
            start = starts[index],
            end = LocalDate.parse(periods[index].end),
            previous = starts.getOrNull(index - 1),
            next = starts.getOrNull(index + 1),
            net = answer.totals.net,
            gross = answer.totals.gross,
            costs = answer.totals.costs,
            marginPercent = answer.margin,
            trips = answer.totals.trips,
            pendingTrips = answer.totals.pending,
            changes = answer.changes,
        )
    }

    /** Nothing else is asked for until it is known whose data it is. */
    private fun checkSource(): Boolean {
        val demo = read<SourceAnswer>("/api/source").demo
        if (!demo && onlyDemo) throw NotDemoException()
        return demo
    }

    fun records(filter: RecordsFilter): Records {
        checkSource()
        val plate = filter.plate?.let { "&plate=" + URLEncoder.encode(it, "UTF-8") }.orEmpty()
        return read("/api/days?start=${filter.start}&end=${filter.end}$plate&mismatched=${filter.onlyMismatched}")
    }

    /** Yesterday or, without trips, the last day that has them. */
    fun day(): DayAnswer = read("/api/day")

    private inline fun <reified T> read(path: String): T = json.decodeFromString(get(address + path))
}

@Serializable
private data class SourceAnswer(val demo: Boolean)

@Serializable
private data class PeriodAnswer(val start: String, val end: String)

@Serializable
private data class SummaryAnswer(val totals: TotalsAnswer, val margin: Int, val changes: Changes)

@Serializable
private data class TotalsAnswer(val net: Long, val gross: Long, val costs: Long, val trips: Int, val pending: Int)

private fun httpGet(url: String, key: String?): String {
    val connection = URL(url).openConnection() as HttpURLConnection
    try {
        connection.connectTimeout = 5_000
        connection.readTimeout = 10_000
        connection.useCaches = false
        connection.instanceFollowRedirects = false // the key never goes to another address
        if (key != null) connection.setRequestProperty("Authorization", "Bearer $key")
        when (val code = connection.responseCode) {
            HttpURLConnection.HTTP_OK -> Unit
            HttpURLConnection.HTTP_UNAUTHORIZED -> throw WrongKeyException()
            else -> throw IOException("The dashboard answered $code")
        }
        return connection.inputStream.bufferedReader().use { it.readText() }
    } finally {
        connection.disconnect()
    }
}
