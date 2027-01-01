package io.github.dmont01.tripsettlement

import java.time.LocalDate
import kotlin.math.abs

private val MONTHS = listOf("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")
private const val NO_BREAK_SPACE = '\u00A0' // keeps the sign and the number on the same line

/** Colombian pesos written by hand, so every Android version shows the same as the web. */
fun formatPesos(amount: Long): String {
    val digits = abs(amount).toString().reversed().chunked(3).joinToString(".").reversed()
    return "${if (amount < 0) "-" else ""}$$NO_BREAK_SPACE$digits"
}

fun formatPeriod(start: LocalDate, end: LocalDate): String =
    "${start.dayOfMonth}–${end.dayOfMonth} ${MONTHS[start.monthValue - 1]} ${start.year}"

fun formatChange(percent: Int?): String = when {
    percent == null -> "Sin quincena anterior"
    percent == 0 -> "Igual que la quincena anterior"
    else -> "${if (percent > 0) "▲" else "▼"} ${abs(percent)}$NO_BREAK_SPACE% vs. quincena anterior"
}

fun formatPending(count: Int): String = "$count ${if (count == 1) "pendiente" else "pendientes"}"
