package io.github.dmont01.tripsettlement

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsSelected
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import java.time.LocalDate
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class RecordsScreenTest {
    @get:Rule
    val compose = createComposeRule()

    private val today = LocalDate.of(2026, 12, 31)
    private val week = RecordsFilter(LocalDate.of(2026, 12, 25), today)
    private val searches = mutableListOf<RecordsFilter>()

    private fun show(state: RecordsState?) = compose.setContent {
        TripSettlementTheme { RecordsScreen(state, searches::add, onBack = {}, today) }
    }

    private fun ready(filter: RecordsFilter = week, vararg days: DayReport) =
        RecordsState(filter, listOf("AAA111", "BBB222"), RecordsReading(Records(listOf("AAA111", "BBB222"), days.toList())), false)

    private fun day(number: Int) = DayReport(
        LocalDate.of(2026, 12, number), 1, 0, 10, 0, 0, 0, null, null, 0,
        listOf(VehicleDay("CCC333", 1, 10, 0, 0, 0, 0, TollState.NONE, null)),
    )

    @Test
    fun itOpensWithTheLastSevenDays() {
        show(null)
        compose.waitForIdle()
        assertEquals(listOf(week), searches)
    }

    @Test
    fun eachDayHasItsCard() {
        show(ready(week, day(30), day(28)))
        compose.onNodeWithText("7 días").assertIsSelected()
        compose.onNodeWithText("Del 25 dic 2026 al 31 dic 2026").assertIsDisplayed()
        listOf("30 dic 2026", "28 dic 2026").forEach { compose.onNodeWithText(it).performScrollTo().assertIsDisplayed() }
    }

    @Test
    fun eachFilterKeepsTheOthers() {
        show(ready(week.copy(plate = "AAA111")))
        compose.waitForIdle()
        searches.clear()
        compose.onNodeWithText("30 días").performClick()
        compose.onNodeWithText("BBB222").performClick()
        compose.onNodeWithText("Todos").performClick()
        compose.onNodeWithText("Solo peajes que no coinciden").performClick()
        assertEquals(
            listOf(
                RecordsFilter(LocalDate.of(2026, 12, 2), today, "AAA111"),
                week.copy(plate = "BBB222"), week, week.copy(plate = "AAA111", onlyMismatched = true),
            ),
            searches,
        )
    }

    @Test
    fun theCalendarKeepsTheDatesItShows() {
        show(ready())
        compose.waitForIdle()
        searches.clear()
        compose.onNodeWithText("Elegir fechas").performClick()
        compose.onNodeWithText("Aceptar").performClick()
        assertEquals(listOf(week), searches) // no day is lost to the time zone
    }

    @Test
    fun withoutResultsItSaysSo() {
        show(ready())
        compose.onNodeWithText("No hay registros con estos filtros.").assertIsDisplayed()
    }
}
