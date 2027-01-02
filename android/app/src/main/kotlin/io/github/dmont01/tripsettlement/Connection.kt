package io.github.dmont01.tripsettlement

import java.io.File
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

private const val KEY_LENGTH = 24 // the same as web/access.py, without hyphens

// The key only travels encrypted and inside the user's private network.
private val NETWORK = Regex("""https://[a-z0-9-]+\.[a-z0-9-]+\.ts\.net(:\d{1,5})?""")

// The device itself, which a cable takes to the computer. Only the test version allows it.
private val CABLE = Regex("""http://127\.0\.0\.1:\d{1,5}""")

/** Where the real data is and the key to read it. Both are typed in the app, never in the code. */
@Serializable
data class Connection(val address: String, val key: String?) {
    override fun toString() = "Connection($address)" // the key never ends in a log
}

/** The address ready to use, or null if it is not one where the key can be sent. */
fun cleanAddress(typed: String): String? {
    val text = typed.trim().trimEnd('/').lowercase()
    return (if ("://" in text) text else "https://$text").takeIf { NETWORK.matches(it) || CABLE.matches(it) }
}

/** The key without hyphens or spaces, or null if letters are missing or left over. */
fun cleanKey(typed: String): String? =
    typed.filterNot { it == '-' || it.isWhitespace() }.uppercase()
        .takeIf { key -> key.length == KEY_LENGTH && key.all { it in 'A'..'Z' || it in '0'..'9' } }

/** What was typed, ready to use. By cable, the computer does not ask for a key. */
fun connectionFrom(typedAddress: String, typedKey: String): Connection? {
    val address = cleanAddress(typedAddress) ?: return null
    if (typedKey.isBlank() && CABLE.matches(address)) return Connection(address, key = null)
    return cleanKey(typedKey)?.let { Connection(address, it) }
}

class SavedConnection(folder: File, cipher: FileCipher) {
    private val file = SecretFile(File(folder, "connection"), cipher)

    fun save(connection: Connection) = file.write(Json.encodeToString(connection))

    fun read(): Connection? = try {
        file.read()?.let { Json.decodeFromString<Connection>(it) }
    } catch (_: IllegalArgumentException) { // written by another version of the app
        null
    }

    fun delete() = file.delete()
}
