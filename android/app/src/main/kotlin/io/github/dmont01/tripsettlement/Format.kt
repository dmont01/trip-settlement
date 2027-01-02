package io.github.dmont01.tripsettlement

import java.time.LocalDate
import java.time.LocalDateTime
import kotlin.math.abs

private val MONTHS = listOf("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")
private const val NO_BREAK_SPACE = '\u00A0' // keeps the sign and the number on the same line

/** Colombian pesos written by hand, so every Android version shows the same as the web. */
fun formatPesos(amount: Long): String = "${if (amount < 0) "-" else ""}$$NO_BREAK_SPACE${formatNumber(abs(amount))}"

private fun formatNumber(number: Long) = number.toString().reversed().chunked(3).joinToString(".").reversed()

fun formatPeriod(grouping: Grouping, start: LocalDate, end: LocalDate): String {
    val month = "${MONTHS[start.monthValue - 1]} ${start.year}"
    return if (grouping == Grouping.MONTH) month else "${start.dayOfMonth}–${end.dayOfMonth} $month"
}

fun formatChange(percent: Int?, grouping: Grouping): String {
    val (article, previous) = when (grouping) {
        Grouping.FORTNIGHT -> "la" to "quincena anterior"
        Grouping.MONTH -> "el" to "mes anterior"
    }
    return when {
        percent == null -> "Sin $previous"
        percent == 0 -> "Igual que $article $previous"
        else -> "${if (percent > 0) "▲" else "▼"} ${abs(percent)}$NO_BREAK_SPACE% vs. $previous"
    }
}

fun formatPending(count: Int): String = "$count ${if (count == 1) "pendiente" else "pendientes"}"

fun formatDay(day: LocalDate): String = "${day.dayOfMonth} ${MONTHS[day.monthValue - 1]} ${day.year}"

fun formatTrips(count: Int): String = "$count ${if (count == 1) "viaje" else "viajes"}"

/** Without writing it down, it is not zero. */
fun formatAmount(amount: Long?): String = if (amount == null) "Sin dato" else formatPesos(amount)

fun formatTollCount(count: Int): String = "$count ${if (count == 1) "peaje" else "peajes"}"

fun formatGallons(gallons: Double): String = "${gallons.toString().replace('.', ',')}${NO_BREAK_SPACE}gal"

fun formatKm(km: Int?): String = if (km == null) "Sin dato" else "${formatNumber(km.toLong())}${NO_BREAK_SPACE}km"

fun formatMoment(moment: LocalDateTime): String =
    "%d %s %d, %02d:%02d".format(
        moment.dayOfMonth, MONTHS[moment.monthValue - 1], moment.year, moment.hour, moment.minute)
