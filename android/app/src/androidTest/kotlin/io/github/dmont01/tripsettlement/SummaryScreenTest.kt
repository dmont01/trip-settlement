package io.github.dmont01.tripsettlement

import androidx.compose.ui.test.assert
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.assertIsSelected
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import java.time.LocalDate
import java.time.LocalDateTime
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class SummaryScreenTest {
    @get:Rule
    val compose = createComposeRule()

    private val sample = Summary(
        demo = true,
        grouping = Grouping.FORTNIGHT,
        start = LocalDate.of(2026, 11, 16), end = LocalDate.of(2026, 11, 30),
        previous = LocalDate.of(2026, 11, 1), next = null,
        net = 6_500_000, gross = 12_500_000, costs = 6_000_000, marginPercent = 52,
        trips = 24, pendingTrips = 2,
        changes = Changes(net = 8, gross = 5, costs = 2, trips = -4),
    )

    private val pressed = mutableListOf<Any>()

    private fun show(reading: Reading, grouping: Grouping = Grouping.FORTNIGHT, loading: Boolean = false) =
        compose.setContent {
            TripSettlementTheme {
                SummaryScreen(
                    SummaryState(grouping, reading, loading),
                    onRetry = { pressed += "retry" }, onGrouping = { pressed += it }, onPeriod = { pressed += it },
                    onConnection = { pressed += "connection" },
                )
            }
        }

    /** The tile with this name can be reached and has all these texts. */
    private fun assertTile(name: String, vararg texts: String) {
        val tile = compose.onNodeWithText(name).performScrollTo().assertIsDisplayed()
        texts.forEach { tile.assert(hasText(it)) }
    }

    @Test
    fun eachFigureIsShownWithItsNameAndChange() {
        show(Reading(sample))
        compose.onNodeWithText("Quincena 16–30 nov 2026").assertIsDisplayed()
        compose.onNodeWithText("Datos ficticios de demostración").assertIsDisplayed()
        assertTile("Utilidad neta · margen 52 %", "$\u00A06.500.000", "▲ 8\u00A0% vs. quincena anterior")
        assertTile("Ingresos", "$\u00A012.500.000", "▲ 5\u00A0% vs. quincena anterior")
        assertTile("Costos", "$\u00A06.000.000", "▲ 2\u00A0% vs. quincena anterior")
        assertTile("Viajes · 2 pendientes", "24", "▼ 4\u00A0% vs. quincena anterior")
    }

    @Test
    fun aLossInTheFirstFortnightIsShown() {
        show(Reading(sample.copy(
            net = -350_000, marginPercent = -3, pendingTrips = 0,
            changes = Changes(net = null, gross = null, costs = null, trips = null),
        )))
        assertTile("Utilidad neta · margen -3 %", "-$\u00A0350.000", "Sin quincena anterior")
        assertTile("Viajes", "24", "Sin quincena anterior")
    }

    @Test
    fun onlyTheDemoSaysItsDataIsFictional() {
        show(Reading(sample.copy(demo = false)))
        compose.onNodeWithText("Quincena 16–30 nov 2026").assertIsDisplayed()
        compose.onNodeWithText("Datos ficticios", substring = true).assertDoesNotExist()
    }

    @Test
    fun aMonthIsNamedAsAMonth() {
        show(Reading(sample.copy(grouping = Grouping.MONTH, start = LocalDate.of(2026, 11, 1))), Grouping.MONTH)
        compose.onNodeWithText("Mes nov 2026").assertIsDisplayed()
        assertTile("Ingresos", "▲ 5\u00A0% vs. mes anterior")
    }

    @Test
    fun theUserCanChooseAnotherPeriod() {
        show(Reading(sample))
        compose.onNodeWithText("Quincena").assertIsSelected()
        compose.onNodeWithText("Mes").performClick()
        compose.onNodeWithText("‹ Anterior").performClick()
        compose.onNodeWithText("Siguiente ›").assertIsNotEnabled() // it is the most recent one
        assertEquals(listOf(Grouping.MONTH, LocalDate.of(2026, 11, 1)), pressed)
    }

    @Test
    fun aSavedSummarySaysItsDateAndWhyItIsShown() {
        show(Reading(sample, savedAt = LocalDateTime.of(2027, 1, 1, 19, 45), problem = R.string.error_connection))
        compose.onNodeWithText("Resumen guardado el 1 ene 2027, 19:45. Puede haber cambiado.").assertIsDisplayed()
        compose.onNodeWithText("No se pudo conectar", substring = true).assertIsDisplayed()
        assertTile("Ingresos", "$\u00A012.500.000")
    }

    @Test
    fun aProblemShowsNoFiguresAndCanBeRetried() {
        show(Reading(problem = R.string.error_connection))
        compose.onNodeWithText("No se pudo conectar", substring = true).assertIsDisplayed()
        compose.onNodeWithText("Ingresos").assertDoesNotExist()
        compose.onNodeWithText("Reintentar").performClick()
        assertEquals(listOf("retry"), pressed)
    }

    @Test
    fun whileLoadingItSaysSo() {
        show(Reading(), loading = true)
        compose.onNodeWithText("Cargando el resumen…").assertIsDisplayed()
    }
}
