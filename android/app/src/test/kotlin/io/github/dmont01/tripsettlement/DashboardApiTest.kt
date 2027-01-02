package io.github.dmont01.tripsettlement

import java.io.IOException
import java.time.LocalDate
import org.junit.Assert.assertEquals
import org.junit.Test

/** The answers in resources are the demo's. tests/test_android_contract.py keeps them equal. */
class DashboardApiTest {
    private fun saved(name: String) = javaClass.getResource("/$name")!!.readText()

    private val answers = mapOf(
        "http://demo/api/source" to saved("source.json"),
        "http://demo/api/periods" to saved("periods.json"),
        "http://demo/api/periods/2026-12-01/summary" to saved("summary.json"),
    )

    private fun stateWith(changed: Map<String, String> = emptyMap()) =
        stateOf(DashboardApi("http://demo") { url -> (answers + changed).getValue(url) }::latestSummary)

    @Test
    fun theLastFortnightIsReadWithoutChangingAnyFigure() {
        val expected = Summary(
            start = LocalDate.of(2026, 12, 1), end = LocalDate.of(2026, 12, 15),
            net = 5_047_000, gross = 9_640_000, costs = 4_593_000, marginPercent = 52,
            trips = 18, pendingTrips = 4,
            changes = Changes(net = -50, gross = -50, costs = -49, trips = -47),
        )
        assertEquals(SummaryState.Ready(expected), stateWith())
    }

    @Test
    fun aFirstFortnightHasNothingToCompareWith() {
        val first = """{"totals": {"net": -5, "gross": 0, "costs": 5, "trips": 1, "pending": 0}, "margin": 0,
            "changes": {"net": null, "gross": null, "costs": null, "trips": null}}"""
        val state = stateWith(mapOf("http://demo/api/periods/2026-12-01/summary" to first)) as SummaryState.Ready
        assertEquals(Changes(null, null, null, null), state.summary.changes)
        assertEquals(-5L, state.summary.net)
    }

    @Test
    fun realDataIsNeverAskedFor() {
        val asked = mutableListOf<String>()
        val api = DashboardApi("http://demo") { url -> asked += url; """{"demo": false}""" }
        assertEquals(SummaryState.Failed(R.string.error_not_demo), stateOf(api::latestSummary))
        assertEquals(listOf("http://demo/api/source"), asked)
    }

    @Test
    fun eachProblemHasItsMessage() {
        val noTrips = stateWith(mapOf("http://demo/api/periods" to "[]"))
        assertEquals(SummaryState.Failed(R.string.error_no_trips), noTrips)
        // A missing figure is a problem, never a zero.
        val incomplete = stateWith(mapOf("http://demo/api/periods/2026-12-01/summary" to """{"margin": 52}"""))
        assertEquals(SummaryState.Failed(R.string.error_answer), incomplete)
        val off = stateOf(DashboardApi("http://demo") { throw IOException() }::latestSummary)
        assertEquals(SummaryState.Failed(R.string.error_connection), off)
    }
}
