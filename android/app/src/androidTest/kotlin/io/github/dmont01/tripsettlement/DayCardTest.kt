package io.github.dmont01.tripsettlement

import androidx.compose.ui.test.assert
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import java.time.LocalDate
import java.time.LocalDateTime
import org.junit.Rule
import org.junit.Test

class DayCardTest {
    @get:Rule
    val compose = createComposeRule()

    private fun vehicle(plate: String, noted: Long?, count: Int?, billed: Long, billedCount: Int, state: TollState) =
        VehicleDay(plate, 1, 120, noted, count, billed, billedCount, state)

    private val report = DayReport(
        LocalDate.of(2026, 12, 31), trips = 4, pending = 0, km = 360, kmMissing = 1, noted = 95_000, billed = 57_000,
        vehicles = listOf(
            vehicle("AAA111", 45_000, 3, 45_000, 3, TollState.COMPARED),
            vehicle("BBB222", 20_000, 1, 12_000, 1, TollState.COMPARED),
            vehicle("CCC333", 30_000, 2, 0, 0, TollState.NO_INVOICES),
            VehicleDay("DDD444", 1, null, null, null, 0, 0, TollState.NONE),
        ),
    )

    private fun show(yesterday: Boolean) = compose.setContent { TripSettlementTheme { DayCard(report, yesterday) } }

    private fun assertRow(plate: String, vararg texts: String) =
        texts.forEach { compose.onNodeWithText(plate).assert(hasText(it)) }

    @Test
    fun eachVehicleShowsBothColumnsAndWhetherTheyAgree() {
        show(yesterday = true)
        compose.onNodeWithText("Ayer · 31 dic 2026").assertIsDisplayed()
        assertRow("AAA111", "3 · $\u00A045.000", "1 viaje · 120\u00A0km", "Coinciden")
        assertRow("BBB222", "1 · $\u00A020.000", "1 · $\u00A012.000", "Distinto valor")
        assertRow("CCC333", "2 · $\u00A030.000", "0 · $\u00A00", "Sin facturas")
        assertRow("DDD444", "1 viaje · Sin dato", "Sin peajes anotados")
        compose.onNodeWithText("Vehículos sin dato del GPS: 1").assertExists()
    }

    @Test
    fun anOlderDayIsNotCalledYesterday() {
        show(yesterday = false)
        compose.onNodeWithText("Último día con viajes · 31 dic 2026").assertIsDisplayed()
    }

    @Test
    fun withoutConnectionItSaysWhenTheDataWasUpdated() {
        val day = DayAnswer(LocalDateTime.of(2027, 1, 1, 15, 3), yesterday = true, report = report)
        compose.setContent {
            TripSettlementTheme {
                SummaryScreen(
                    SummaryState(reading = Reading(day = day, problem = R.string.error_connection), loading = false),
                    onRetry = {}, onGrouping = {}, onPeriod = {}, onConnection = {},
                )
            }
        }
        compose.onNodeWithText("Última actualización de datos: 1 ene 2027, 15:03").assertIsDisplayed()
    }
}
