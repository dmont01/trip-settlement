package io.github.dmont01.tripsettlement

import androidx.compose.ui.test.assert
import androidx.compose.ui.test.assertIsDisplayed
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

class DayCardTest {
    @get:Rule
    val compose = createComposeRule()

    private fun vehicle(
        plate: String, noted: Long?, count: Int?, billed: Long, billedCount: Int, state: TollState, fuel: FuelDay? = null,
    ) = VehicleDay(plate, 1, 120, noted, count, billed, billedCount, state, fuel)

    private val report = DayReport(
        LocalDate.of(2026, 12, 31), trips = 4, pending = 0, km = 360, kmMissing = 1, noted = 95_000, billed = 57_000,
        fuelNoted = 250_000, fuelBilled = 340_000, fuelWithoutPlate = 1,
        vehicles = listOf(
            vehicle("AAA111", 45_000, 3, 45_000, 3, TollState.COMPARED,
                FuelDay(150_000, 13.5, 150_000, 13.5, FuelState.SAME)),
            vehicle("BBB222", 20_000, 1, 12_000, 1, TollState.COMPARED,
                FuelDay(100_000, 9.0, null, null, FuelState.NO_INVOICE)),
            vehicle("CCC333", 30_000, 2, 0, 0, TollState.NO_INVOICES,
                FuelDay(null, null, 190_000, 17.1, FuelState.NOT_NOTED)),
            VehicleDay("DDD444", 1, null, null, null, 0, 0, TollState.NONE, fuel = null),
        ),
    )

    private fun assertRow(plate: String, vararg texts: String) {
        val row = compose.onNodeWithText(plate).performScrollTo()
        texts.forEach { row.assert(hasText(it)) }
    }

    private fun home(yesterday: Boolean, problem: Int? = null, onOpen: (Screen) -> Unit = {}) = compose.setContent {
        val day = DayAnswer(LocalDateTime.of(2027, 1, 1, 15, 3), yesterday, report)
        TripSettlementTheme {
            HomeScreen(SummaryState(reading = Reading(day = day, problem = problem), loading = false), {}, onOpen)
        }
    }

    @Test
    fun eachVehicleShowsTollsAndFuelAndWhetherTheyAgree() {
        home(yesterday = true)
        compose.onNodeWithText("Ayer · 31 dic 2026").assertIsDisplayed()
        assertRow("AAA111", "1 viaje · 120\u00A0km", "3 peajes", "$\u00A045.000", "Coinciden", "$\u00A0150.000", "13,5\u00A0gal")
        assertRow("BBB222", "$\u00A012.000", "Distinto valor", "$\u00A0100.000", "Sin dato", "Sin factura")
        assertRow("CCC333", "0 peajes", "Sin facturas", "$\u00A0190.000", "Sin anotar")
        assertRow("DDD444", "1 viaje · Sin dato", "Sin peajes anotados", "Sin tanqueo registrado")
        assertRow("Total tanqueo")
        compose.onNodeWithText("$\u00A0340.000").assertExists()
        compose.onNodeWithText("Vehículos sin dato del GPS: 1").assertExists()
        compose.onNodeWithText("Facturas de combustible sin placa: 1").assertExists()
    }

    @Test
    fun anOlderDayIsNotCalledYesterday() {
        home(yesterday = false)
        compose.onNodeWithText("Último día con viajes · 31 dic 2026").assertIsDisplayed()
    }

    @Test
    fun withoutConnectionItSaysWhenTheDataWasUpdated() {
        home(yesterday = true, problem = R.string.error_connection)
        compose.onNodeWithText("Última actualización de datos: 1 ene 2027, 15:03").assertIsDisplayed()
    }

    @Test
    fun theButtonsOpenTheOtherSections() {
        val opened = mutableListOf<Screen>()
        home(yesterday = true, onOpen = opened::add)
        listOf("Ver más registros de días anteriores", "Ver el resumen por quincena o mes", "Conexión").forEach {
            compose.onNodeWithText(it).performScrollTo().performClick()
        }
        assertEquals(listOf(Screen.RECORDS, Screen.SUMMARY, Screen.CONNECTION), opened)
    }
}
