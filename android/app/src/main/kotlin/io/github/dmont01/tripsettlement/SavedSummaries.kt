package io.github.dmont01.tripsettlement

import java.io.File
import java.time.DateTimeException
import java.time.LocalDateTime
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

@Serializable
private data class SavedFile(val address: String, val savedAt: String, val summary: Summary, val day: DayAnswer)

data class SavedSummary(val savedAt: LocalDateTime, val summary: Summary, val day: DayAnswer)

/**
 * The most recent summary of each grouping, to see it without the dashboard.
 * Each copy knows its dashboard: the demo is never shown as real data, nor the opposite.
 */
class SavedSummaries(private val folder: File, private val cipher: FileCipher, private val address: String) {
    fun save(saved: SavedSummary) {
        val content = SavedFile(address, saved.savedAt.toString(), saved.summary, saved.day)
        file(saved.summary.grouping).write(Json.encodeToString(content))
    }

    fun read(grouping: Grouping): SavedSummary? = try {
        file(grouping).read()
            ?.let { Json.decodeFromString<SavedFile>(it) }
            ?.takeIf { it.address == address }
            ?.let { SavedSummary(LocalDateTime.parse(it.savedAt), it.summary, it.day) }
    } catch (_: IllegalArgumentException) { // written by another version of the app
        null
    } catch (_: DateTimeException) {
        null
    }

    fun clear() = Grouping.entries.forEach { file(it).delete() }

    private fun file(grouping: Grouping) = SecretFile(File(folder, "summary-${grouping.code}"), cipher)
}
