package io.github.dmont01.tripsettlement

import java.time.LocalDate

/** Results of one fortnight. The server calculates them; the app only shows them. Whole pesos. */
data class Summary(
    val start: LocalDate,
    val end: LocalDate,
    val net: Long,
    val gross: Long,
    val costs: Long,
    val marginPercent: Int,
    val trips: Int,
    val pendingTrips: Int,
    val changes: Changes,
)

/** Percent change from the previous fortnight. Null when there is nothing to compare with. */
data class Changes(val net: Int?, val gross: Int?, val costs: Int?, val trips: Int?)

/** Invented figures, used until the app is connected to the dashboard. */
val sampleSummary = Summary(
    start = LocalDate.of(2026, 11, 16),
    end = LocalDate.of(2026, 11, 30),
    net = 6_500_000,
    gross = 12_500_000,
    costs = 6_000_000,
    marginPercent = 52,
    trips = 24,
    pendingTrips = 2,
    changes = Changes(net = 8, gross = 5, costs = 2, trips = -4),
)
