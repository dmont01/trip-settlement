package io.github.dmont01.tripsettlement

import java.time.LocalDate
import java.time.LocalDateTime
import org.junit.Assert.assertEquals
import org.junit.Test

class FormatTest {
    @Test
    fun pesosUseDotsAndKeepTheSign() {
        assertEquals("$\u00A00", formatPesos(0))
        assertEquals("$\u00A0999", formatPesos(999))
        assertEquals("$\u00A01.000", formatPesos(1_000))
        assertEquals("$\u00A012.500.000", formatPesos(12_500_000))
        assertEquals("-$\u00A0350.000", formatPesos(-350_000))
    }

    @Test
    fun aFortnightShowsItsDaysAndAMonthDoesNot() {
        val end = LocalDate.of(2026, 12, 31)
        assertEquals("16–31 dic 2026", formatPeriod(Grouping.FORTNIGHT, LocalDate.of(2026, 12, 16), end))
        assertEquals("dic 2026", formatPeriod(Grouping.MONTH, LocalDate.of(2026, 12, 1), end))
    }

    @Test
    fun aChangeSaysItsDirectionInWords() {
        assertEquals("▲ 8\u00A0% vs. quincena anterior", formatChange(8, Grouping.FORTNIGHT))
        assertEquals("▼ 4\u00A0% vs. mes anterior", formatChange(-4, Grouping.MONTH))
        assertEquals("Igual que la quincena anterior", formatChange(0, Grouping.FORTNIGHT))
        assertEquals("Igual que el mes anterior", formatChange(0, Grouping.MONTH))
        assertEquals("Sin mes anterior", formatChange(null, Grouping.MONTH))
    }

    @Test
    fun pendingTripsUseSingularAndPlural() {
        assertEquals("1 pendiente", formatPending(1))
        assertEquals("2 pendientes", formatPending(2))
    }

    @Test
    fun whatIsUnknownIsNeverShownAsZero() {
        assertEquals("Sin dato", formatKm(null))
        assertEquals("1.234\u00A0km", formatKm(1_234))
        assertEquals("Sin dato", formatAmount(null))
        assertEquals("$\u00A00", formatAmount(0))
    }

    @Test
    fun tollsAndGallonsSayWhatTheyCount() {
        assertEquals("1 peaje", formatTollCount(1))
        assertEquals("3 peajes", formatTollCount(3))
        assertEquals("13,5\u00A0gal", formatGallons(13.5))
    }

    @Test
    fun aMomentShowsDateAndTime() {
        assertEquals("1 ene 2027, 07:05", formatMoment(LocalDateTime.of(2027, 1, 1, 7, 5)))
    }
}
