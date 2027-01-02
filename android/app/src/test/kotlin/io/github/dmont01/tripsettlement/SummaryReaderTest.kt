package io.github.dmont01.tripsettlement

import java.io.File
import java.io.IOException
import java.time.LocalDate
import java.time.LocalDateTime
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

/** The answers in resources are the demo's. tests/test_android_contract.py keeps them equal. */
class SummaryReaderTest {
    @get:Rule
    val folder = TemporaryFolder()

    private fun file(name: String) = javaClass.getResource("/$name.json")!!.readText()

    private val answers = mutableMapOf(
        "/api/source" to file("source"),
        "/api/day" to file("day"),
        "/api/periods?by=fortnight" to file("periods-fortnight"),
        "/api/periods?by=month" to file("periods-month"),
        "/api/periods/2026-12-01/summary?by=fortnight" to file("summary-fortnight"),
        "/api/periods/2026-12-01/summary?by=month" to file("summary-month"),
    )
    private val asked = mutableListOf<String>()
    private var connected = true
    private val savedAt = LocalDateTime.of(2027, 1, 1, 19, 45)
    private var now = savedAt

    private var keyAccepted = true

    private fun readerOf(address: String, key: String?): SummaryReader {
        val api = DashboardApi(address, key, onlyDemo = key == null) { url ->
            val path = url.removePrefix(address)
            asked += path
            if (!connected) throw IOException()
            if (!keyAccepted) throw WrongKeyException()
            answers[path] ?: error("Not saved: $path")
        }
        return SummaryReader(api, SavedSummaries(folder.root, Backwards, address)) { now }
    }

    private val reader by lazy { readerOf("http://demo", key = null) } // the folder does not exist yet
    private val real by lazy { readerOf("https://real", key = "KEY") }

    private fun anyPeriod(start: String) {
        answers["/api/periods/$start/summary?by=fortnight"] = file("summary-fortnight")
        answers["/api/periods/$start/summary?by=month"] = file("summary-month")
    }

    private val lastDay = DayAnswer(
        updatedAt = null, yesterday = false,
        report = DayReport(
            LocalDate.of(2026, 12, 15), trips = 1, pending = 1, km = null, kmMissing = 1, noted = null, billed = 0,
            fuelNoted = null, fuelBilled = null, fuelWithoutPlate = 0,
            vehicles = listOf(VehicleDay("DEMO-03", 1, null, null, null, 0, 0, TollState.NONE, fuel = null)),
        ),
    )

    private val december = Summary(
        demo = true,
        grouping = Grouping.FORTNIGHT,
        start = LocalDate.of(2026, 12, 1), end = LocalDate.of(2026, 12, 15),
        previous = LocalDate.of(2026, 11, 16), next = null,
        net = 5_047_000, gross = 9_640_000, costs = 4_593_000, marginPercent = 52,
        trips = 18, pendingTrips = 4,
        changes = Changes(net = -50, gross = -50, costs = -49, trips = -47),
    )

    @Test
    fun theLastPeriodIsReadWithoutChangingAnyFigure() {
        assertEquals(Reading(december, lastDay), reader.read(Grouping.FORTNIGHT, null))
        val month = december.copy(
            grouping = Grouping.MONTH, end = LocalDate.of(2026, 12, 31), previous = LocalDate.of(2026, 11, 1),
            changes = Changes(net = -70, gross = -70, costs = -70, trips = -70),
        )
        assertEquals(Reading(month, lastDay), reader.read(Grouping.MONTH, null))
    }

    @Test
    fun aDayOpensThePeriodThatContainsIt() {
        listOf("2026-11-16", "2026-11-01", "2026-09-01").forEach(::anyPeriod)
        fun start(grouping: Grouping, day: LocalDate) = reader.read(grouping, day).summary!!.start
        assertEquals(LocalDate.of(2026, 11, 16), start(Grouping.FORTNIGHT, LocalDate.of(2026, 11, 30)))
        assertEquals(LocalDate.of(2026, 11, 1), start(Grouping.FORTNIGHT, LocalDate.of(2026, 11, 1)))
        assertEquals(LocalDate.of(2026, 11, 1), start(Grouping.MONTH, LocalDate.of(2026, 11, 30)))
        val first = reader.read(Grouping.FORTNIGHT, LocalDate.of(2020, 1, 1)).summary!!
        assertEquals(LocalDate.of(2026, 9, 1), first.start)
        assertNull(first.previous)
        assertEquals(LocalDate.of(2026, 9, 16), first.next)
    }

    @Test
    fun withoutConnectionTheLastSummaryIsShownWithItsDate() {
        reader.read(Grouping.FORTNIGHT, null)
        connected = false
        val copy = december.copy(previous = null) // there is nowhere to go without the dashboard
        assertEquals(Reading(copy, lastDay, savedAt, R.string.error_connection), reader.read(Grouping.FORTNIGHT, null))
        // The month was never read, so there is nothing to show: not even the figures of the fortnight.
        assertEquals(Reading(problem = R.string.error_connection), reader.read(Grouping.MONTH, null))
    }

    @Test
    fun anOldPeriodDoesNotReplaceTheSavedSummary() {
        anyPeriod("2026-11-16")
        reader.read(Grouping.FORTNIGHT, null)
        reader.read(Grouping.FORTNIGHT, LocalDate.of(2026, 11, 16))
        assertEquals(LocalDate.of(2026, 12, 1), reader.saved(Grouping.FORTNIGHT).summary!!.start)
    }

    @Test
    fun aDamagedCopyIsIgnored() {
        reader.read(Grouping.FORTNIGHT, null)
        folder.root.listFiles()!!.forEach { it.writeText("x") }
        assertEquals(Reading(), reader.saved(Grouping.FORTNIGHT))
    }

    @Test
    fun theFiguresAreNotWrittenInPlainText() {
        reader.read(Grouping.FORTNIGHT, null)
        val files = folder.root.listFiles()!!.map(File::readText)
        assertEquals(1, files.size)
        assertFalse(files.single().contains("5047000"))
    }

    @Test
    fun withoutAConnectionRealDataIsNeverAskedFor() {
        answers["/api/source"] = """{"demo": false}"""
        assertEquals(Reading(problem = R.string.error_not_demo), reader.read(Grouping.FORTNIGHT, null))
        assertEquals(listOf("/api/source"), asked)
    }

    @Test
    fun withTheKeyRealDataIsReadAndNotCalledDemo() {
        answers["/api/source"] = """{"demo": false}"""
        assertEquals(Reading(december.copy(demo = false), lastDay), real.read(Grouping.FORTNIGHT, null))
    }

    @Test
    fun theCopyOfOneDashboardIsNeverShownAsTheOther() {
        reader.read(Grouping.FORTNIGHT, null) // the demo
        connected = false
        assertEquals(Reading(problem = R.string.error_connection), real.read(Grouping.FORTNIGHT, null))
    }

    @Test
    fun aRejectedKeyErasesTheSavedFigures() {
        Grouping.entries.forEach { real.read(it, null) }
        assertEquals(2, folder.root.listFiles()!!.size)
        keyAccepted = false
        assertEquals(Reading(problem = R.string.error_key), real.read(Grouping.FORTNIGHT, null))
        assertEquals(0, folder.root.listFiles()!!.size)
    }

    @Test
    fun theMomentOfTheLastUpdateIsKeptWithoutConnection() {
        answers["/api/day"] = """{"updated_at": "2027-01-01T15:03:00", "yesterday": true, "report": null}"""
        reader.read(Grouping.FORTNIGHT, null)
        connected = false
        val day = reader.read(Grouping.FORTNIGHT, null).day
        assertEquals(DayAnswer(LocalDateTime.of(2027, 1, 1, 15, 3), yesterday = true, report = null), day)
        now = savedAt.plusDays(1) // the same copy, opened the next day
        assertEquals(false, reader.read(Grouping.FORTNIGHT, null).day!!.yesterday)
    }

    private val week = RecordsFilter(LocalDate.of(2026, 12, 9), LocalDate.of(2026, 12, 12))

    @Test
    fun theRecordsAreReadDayByDay() {
        answers["/api/days?start=2026-12-09&end=2026-12-12&mismatched=false"] = file("days")
        val records = reader.records(week).records!!
        assertEquals(listOf("DEMO-01", "DEMO-02", "DEMO-03", "DEMO-04"), records.plates)
        assertEquals(listOf(12, 11, 10, 9), records.days.map { it.day.dayOfMonth })
        assertEquals(
            FuelDay(710_713, 64.3, null, null, FuelState.NO_INVOICE),
            records.days.first().vehicles.first().fuel,
        )
    }

    @Test
    fun theFiltersTravelInTheQuestion() {
        answers["/api/days?start=2026-12-09&end=2026-12-12&plate=A+%261&mismatched=true"] = file("days")
        assertNull(reader.records(week.copy(plate = "A &1", onlyMismatched = true)).problem)
    }

    @Test
    fun theRecordsAreNotKeptAndFollowTheSameRules() {
        connected = false
        assertEquals(RecordsReading(problem = R.string.error_connection), reader.records(week))
        connected = true
        answers["/api/source"] = """{"demo": false}"""
        asked.clear()
        assertEquals(RecordsReading(problem = R.string.error_not_demo), reader.records(week))
        assertEquals(listOf("/api/source"), asked)
    }

    @Test
    fun eachProblemHasItsMessage() {
        // A missing figure is a problem, never a zero.
        answers["/api/periods/2026-12-01/summary?by=fortnight"] = """{"margin": 52}"""
        assertEquals(Reading(problem = R.string.error_answer), reader.read(Grouping.FORTNIGHT, null))
        answers["/api/periods?by=fortnight"] = "[]"
        assertEquals(Reading(problem = R.string.error_no_trips), reader.read(Grouping.FORTNIGHT, null))
    }
}
