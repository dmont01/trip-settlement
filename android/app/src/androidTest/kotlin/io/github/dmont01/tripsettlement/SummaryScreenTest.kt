package io.github.dmont01.tripsettlement

import androidx.compose.ui.test.assert
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import java.time.LocalDate
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class SummaryScreenTest {
    @get:Rule
    val compose = createComposeRule()

    private val sample = Summary(
        start = LocalDate.of(2026, 11, 16), end = LocalDate.of(2026, 11, 30),
        net = 6_500_000, gross = 12_500_000, costs = 6_000_000, marginPercent = 52,
        trips = 24, pendingTrips = 2,
        changes = Changes(net = 8, gross = 5, costs = 2, trips = -4),
    )

    private fun show(state: SummaryState, onRetry: () -> Unit = {}) =
        compose.setContent { TripSettlementTheme { SummaryScreen(state, onRetry) } }

    /** The tile with this name can be reached and has all these texts. */
    private fun assertTile(name: String, vararg texts: String) {
        val tile = compose.onNodeWithText(name).performScrollTo().assertIsDisplayed()
        texts.forEach { tile.assert(hasText(it)) }
    }

    @Test
    fun eachFigureIsShownWithItsNameAndChange() {
        show(SummaryState.Ready(sample))
        compose.onNodeWithText("Quincena 16–30 nov 2026").assertIsDisplayed()
        compose.onNodeWithText("Datos ficticios de demostración").assertIsDisplayed()
        assertTile("Utilidad neta · margen 52 %", "$\u00A06.500.000", "▲ 8\u00A0% vs. quincena anterior")
        assertTile("Ingresos", "$\u00A012.500.000", "▲ 5\u00A0% vs. quincena anterior")
        assertTile("Costos", "$\u00A06.000.000", "▲ 2\u00A0% vs. quincena anterior")
        assertTile("Viajes · 2 pendientes", "24", "▼ 4\u00A0% vs. quincena anterior")
    }

    @Test
    fun aLossInTheFirstFortnightIsShown() {
        show(SummaryState.Ready(sample.copy(
            net = -350_000, marginPercent = -3, pendingTrips = 0,
            changes = Changes(net = null, gross = null, costs = null, trips = null),
        )))
        assertTile("Utilidad neta · margen -3 %", "-$\u00A0350.000", "Sin quincena anterior")
        assertTile("Viajes", "24", "Sin quincena anterior")
    }

    @Test
    fun aProblemShowsNoFiguresAndCanBeRetried() {
        var retries = 0
        show(SummaryState.Failed(R.string.error_connection)) { retries++ }
        compose.onNodeWithText("No se pudo conectar", substring = true).assertIsDisplayed()
        compose.onNodeWithText("Ingresos").assertDoesNotExist()
        compose.onNodeWithText("Reintentar").performClick()
        assertEquals(1, retries)
    }

    @Test
    fun whileLoadingItSaysSo() {
        show(SummaryState.Loading)
        compose.onNodeWithText("Cargando el resumen…").assertIsDisplayed()
    }
}
