package io.github.dmont01.tripsettlement

import java.time.LocalDate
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
    fun aPeriodShowsItsDaysMonthAndYear() {
        assertEquals("16–31 dic 2026", formatPeriod(LocalDate.of(2026, 12, 16), LocalDate.of(2026, 12, 31)))
    }

    @Test
    fun aChangeSaysItsDirectionInWords() {
        assertEquals("▲ 8\u00A0% vs. quincena anterior", formatChange(8))
        assertEquals("▼ 4\u00A0% vs. quincena anterior", formatChange(-4))
        assertEquals("Igual que la quincena anterior", formatChange(0))
        assertEquals("Sin quincena anterior", formatChange(null))
    }

    @Test
    fun pendingTripsUseSingularAndPlural() {
        assertEquals("1 pendiente", formatPending(1))
        assertEquals("2 pendientes", formatPending(2))
    }
}
