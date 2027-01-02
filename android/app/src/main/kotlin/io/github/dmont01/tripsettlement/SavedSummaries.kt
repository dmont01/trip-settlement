package io.github.dmont01.tripsettlement

import java.io.File
import java.io.IOException
import java.security.GeneralSecurityException
import java.security.ProviderException
import java.time.DateTimeException
import java.time.LocalDateTime
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

@Serializable
private data class SavedFile(val savedAt: String, val summary: Summary)

data class SavedSummary(val savedAt: LocalDateTime, val summary: Summary)

/** Hides the figures before they are written in the device. */
interface FileCipher {
    fun encrypt(plain: ByteArray): ByteArray
    fun decrypt(secret: ByteArray): ByteArray
}

/**
 * The most recent summary of each grouping, to see it without the dashboard.
 * It is only a copy: if it cannot be written or read, the app works without it.
 */
class SavedSummaries(private val folder: File, private val cipher: FileCipher) {
    fun save(saved: SavedSummary) {
        val text = Json.encodeToString(SavedFile(saved.savedAt.toString(), saved.summary))
        ignoringFailures {
            // Written apart and then renamed, so a sudden stop never leaves half a file.
            val draft = File(folder, "draft")
            draft.writeBytes(cipher.encrypt(text.encodeToByteArray()))
            if (!draft.renameTo(file(saved.summary.grouping))) draft.delete()
        }
    }

    fun read(grouping: Grouping): SavedSummary? = ignoringFailures {
        val file = file(grouping)
        if (!file.exists()) return null
        val saved = Json.decodeFromString<SavedFile>(cipher.decrypt(file.readBytes()).decodeToString())
        SavedSummary(LocalDateTime.parse(saved.savedAt), saved.summary)
    }

    private fun file(grouping: Grouping) = File(folder, "summary-${grouping.code}")

    private inline fun <T> ignoringFailures(action: () -> T): T? = try {
        action()
    } catch (_: IOException) {
        null
    } catch (_: GeneralSecurityException) {
        null
    } catch (_: ProviderException) { // the key store of the device failed
        null
    } catch (_: IllegalArgumentException) { // written by another version of the app
        null
    } catch (_: DateTimeException) {
        null
    }
}
