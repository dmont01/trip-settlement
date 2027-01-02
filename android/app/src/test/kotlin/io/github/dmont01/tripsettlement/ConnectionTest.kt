package io.github.dmont01.tripsettlement

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

/** Enough to see that nothing is written as it is. DeviceCipherTest checks the real one. */
object Backwards : FileCipher {
    override fun encrypt(plain: ByteArray) = plain.reversedArray()
    override fun decrypt(secret: ByteArray) = secret.reversedArray()
}

class ConnectionTest {
    @get:Rule
    val folder = TemporaryFolder()

    @Test
    fun theAddressCanBeTypedWithoutHttps() {
        val address = "https://computer.example-net.ts.net"
        listOf("computer.example-net.ts.net", " $address/ ", "Computer.Example-Net.ts.net").forEach {
            assertEquals(address, cleanAddress(it))
        }
        assertEquals("$address:8443", cleanAddress("$address:8443"))
        assertEquals("http://127.0.0.1:8002", cleanAddress("http://127.0.0.1:8002"))
    }

    @Test
    fun theKeyIsNeverSentUnprotectedOrToAnotherPlace() {
        listOf(
            "", "http://computer.example.ts.net", "https://example.com", "192.168.1.5:8000",
            "https://computer.example.ts.net.example.com", "https://a@computer.example.ts.net",
            "https://example.com/computer.example.ts.net", "http://127.0.0.1.example.com:80",
        ).forEach { assertNull(it, cleanAddress(it)) }
    }

    @Test
    fun theKeyIsCheckedBeforeSendingIt() {
        assertEquals("ABCDEFGHJKLMNPQRSTUVWXYZ", cleanKey(" abcd-efgh-jklm-npqr-stuv-wxyz\n"))
        listOf("", "ABCD", "ABCD-EFGH-JKLM-NPQR-STUV-WXYZ-2", "ABCD-EFGH-JKLM-NPQR-STUV-WXYÑ").forEach {
            assertNull(it, cleanKey(it))
        }
    }

    @Test
    fun onlyTheCableWorksWithoutAKey() {
        val cable = "http://127.0.0.1:8000"
        val key = "ABCDEFGHJKLMNPQRSTUVWXYZ"
        assertEquals(Connection(cable, null), connectionFrom(cable, " "))
        assertEquals(Connection(cable, key), connectionFrom(cable, key))
        assertNull(connectionFrom(cable, "ABCD")) // typed by mistake
        assertNull(connectionFrom("computer.example.ts.net", ""))
        assertEquals(Connection("https://computer.example.ts.net", key), connectionFrom("computer.example.ts.net", key))
    }

    @Test
    fun theConnectionIsKeptHiddenUntilItIsDeleted() {
        val saved = SavedConnection(folder.root, Backwards)
        assertNull(saved.read())
        val key = "ABCDEFGHJKLMNPQRSTUVWXYZ"
        val connection = Connection("https://computer.example.ts.net", key)
        saved.save(connection)
        assertEquals(connection, saved.read())
        assertFalse(folder.root.listFiles()!!.single().readText().contains(key))
        assertFalse(connection.toString().contains(key))
        saved.delete()
        assertNull(saved.read())
    }
}
