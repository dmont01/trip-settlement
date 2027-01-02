package io.github.dmont01.tripsettlement

import java.security.GeneralSecurityException
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertThrows
import org.junit.Test

/** Needs a device: the key lives inside Android. */
class DeviceCipherTest {
    private val cipher = DeviceCipher()
    private val text = "net 5047000"

    @Test
    fun whatIsHiddenCanBeReadAgain() {
        val secret = cipher.encrypt(text.encodeToByteArray())
        assertFalse(secret.decodeToString().contains("5047000"))
        assertEquals(text, DeviceCipher().decrypt(secret).decodeToString())
    }

    @Test
    fun aChangedFileIsRejected() {
        val secret = cipher.encrypt(text.encodeToByteArray())
        secret[secret.lastIndex] = (secret.last() + 1).toByte()
        assertThrows(GeneralSecurityException::class.java) { cipher.decrypt(secret) }
    }
}
