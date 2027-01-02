package io.github.dmont01.tripsettlement

import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.time.LocalDate
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

/** The demo has its own port, so it is never confused with the dashboard of real data. */
const val DEMO_ADDRESS = "http://127.0.0.1:8001"

/** The dashboard answered, but with real data, and there is no secure access yet. */
class NotDemoException : Exception()

class NoTripsException : Exception()

/** Reads the dashboard. It only asks: this app never presses the buttons that change data. */
class DashboardApi(private val address: String, private val get: (String) -> String = ::httpGet) {
    private val json = Json { ignoreUnknownKeys = true } // the web uses more fields than the app

    /**
     * The period that contains `day`, or the most recent one without a day.
     * Blocks while it waits for the network.
     */
    fun summary(grouping: Grouping, day: LocalDate? = null): Summary {
        if (!read<SourceAnswer>("/api/source").demo) throw NotDemoException()
        val periods = read<List<PeriodAnswer>>("/api/periods?by=${grouping.code}") // oldest first
        if (periods.isEmpty()) throw NoTripsException()
        val starts = periods.map { LocalDate.parse(it.start) }
        val index = if (day == null) starts.lastIndex else starts.indexOfLast { it <= day }.coerceAtLeast(0)
        val answer = read<SummaryAnswer>("/api/periods/${starts[index]}/summary?by=${grouping.code}")
        return Summary(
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

private fun httpGet(url: String): String {
    val connection = URL(url).openConnection() as HttpURLConnection
    try {
        connection.connectTimeout = 5_000
        connection.readTimeout = 10_000
        connection.useCaches = false
        if (connection.responseCode != HttpURLConnection.HTTP_OK) {
            throw IOException("The dashboard answered ${connection.responseCode}")
        }
        return connection.inputStream.bufferedReader().use { it.readText() }
    } finally {
        connection.disconnect()
    }
}
