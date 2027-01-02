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
