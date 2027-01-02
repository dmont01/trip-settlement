package io.github.dmont01.tripsettlement

import java.io.File
import java.io.IOException
import java.security.GeneralSecurityException
import java.security.ProviderException

/** Hides the text before it is written in the device. */
interface FileCipher {
    fun encrypt(plain: ByteArray): ByteArray
    fun decrypt(secret: ByteArray): ByteArray
}

/** One encrypted file. If it cannot be written or read, the app works as if it did not exist. */
class SecretFile(private val file: File, private val cipher: FileCipher) {
    fun write(text: String) {
        ignoringFailures {
            // Written apart, sent to the disk and then renamed: if the phone turns off suddenly,
            // the old file or the new one is there, never an empty one.
            val draft = File(file.path + ".draft")
            val secret = cipher.encrypt(text.encodeToByteArray())
            draft.outputStream().use {
                it.write(secret)
                it.fd.sync()
            }
            if (!draft.renameTo(file)) draft.delete()
        }
    }

    fun read(): String? = ignoringFailures {
        if (file.exists()) cipher.decrypt(file.readBytes()).decodeToString() else null
    }

    fun delete() {
        file.delete()
    }

    private inline fun <T> ignoringFailures(action: () -> T): T? = try {
        action()
    } catch (_: IOException) {
        null
    } catch (_: GeneralSecurityException) {
        null
    } catch (_: ProviderException) { // the key store of the device failed
        null
    }
}
