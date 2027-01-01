package io.github.dmont01.tripsettlement

import androidx.compose.ui.test.assert
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performScrollTo
import org.junit.Rule
import org.junit.Test

class SummaryScreenTest {
    @get:Rule
    val compose = createComposeRule()

    private fun show(summary: Summary) =
        compose.setContent { TripSettlementTheme { SummaryScreen(summary) } }

    /** The tile with this name can be reached and has all these texts. */
    private fun assertTile(name: String, vararg texts: String) {
        val tile = compose.onNodeWithText(name).performScrollTo().assertIsDisplayed()
        texts.forEach { tile.assert(hasText(it)) }
    }

    @Test
    fun eachFigureIsShownWithItsNameAndChange() {
        show(sampleSummary)
        compose.onNodeWithText("Quincena 16–30 nov 2026").assertIsDisplayed()
        assertTile("Utilidad neta · margen 52 %", "$\u00A06.500.000", "▲ 8\u00A0% vs. quincena anterior")
        assertTile("Ingresos", "$\u00A012.500.000", "▲ 5\u00A0% vs. quincena anterior")
        assertTile("Costos", "$\u00A06.000.000", "▲ 2\u00A0% vs. quincena anterior")
        assertTile("Viajes · 2 pendientes", "24", "▼ 4\u00A0% vs. quincena anterior")
    }

    @Test
    fun aLossInTheFirstFortnightIsShown() {
        show(sampleSummary.copy(
            net = -350_000, marginPercent = -3, pendingTrips = 0,
            changes = Changes(net = null, gross = null, costs = null, trips = null),
        ))
        assertTile("Utilidad neta · margen -3 %", "-$\u00A0350.000", "Sin quincena anterior")
        assertTile("Viajes", "24", "Sin quincena anterior")
    }
}
