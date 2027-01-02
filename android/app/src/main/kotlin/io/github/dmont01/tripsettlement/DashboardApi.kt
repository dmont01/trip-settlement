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

    /** The most recent fortnight. Blocks while it waits for the network. */
    fun latestSummary(): Summary {
        if (!read<SourceAnswer>("/api/source").demo) throw NotDemoException()
        val period = read<List<PeriodAnswer>>("/api/periods").lastOrNull() ?: throw NoTripsException()
        return read<SummaryAnswer>("/api/periods/${period.start}/summary").toSummary(period)
    }

    private inline fun <reified T> read(path: String): T = json.decodeFromString(get(address + path))
}

@Serializable
private data class SourceAnswer(val demo: Boolean)

@Serializable
private data class PeriodAnswer(val start: String, val end: String)

@Serializable
private data class SummaryAnswer(val totals: TotalsAnswer, val margin: Int, val changes: ChangesAnswer) {
    fun toSummary(period: PeriodAnswer) = Summary(
        start = LocalDate.parse(period.start),
        end = LocalDate.parse(period.end),
        net = totals.net,
        gross = totals.gross,
        costs = totals.costs,
        marginPercent = margin,
        trips = totals.trips,
        pendingTrips = totals.pending,
        changes = Changes(changes.net, changes.gross, changes.costs, changes.trips),
    )
}

@Serializable
private data class TotalsAnswer(val net: Long, val gross: Long, val costs: Long, val trips: Int, val pending: Int)

@Serializable
private data class ChangesAnswer(val net: Int?, val gross: Int?, val costs: Int?, val trips: Int?)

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
