package io.github.dmont01.tripsettlement

import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import java.security.GeneralSecurityException
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

private const val STORE = "AndroidKeyStore"
private const val KEY_NAME = "saved-summaries"
private const val IV_BYTES = 12
private const val TAG_BITS = 128

/** AES-GCM with a key that Android creates and keeps: not even the app can read it or copy it. */
class DeviceCipher : FileCipher {
    override fun encrypt(plain: ByteArray): ByteArray {
        val aes = aes().apply { init(Cipher.ENCRYPT_MODE, key()) }
        return aes.iv + aes.doFinal(plain)
    }

    override fun decrypt(secret: ByteArray): ByteArray {
        if (secret.size <= IV_BYTES) throw GeneralSecurityException("Incomplete file")
        val iv = GCMParameterSpec(TAG_BITS, secret, 0, IV_BYTES)
        val aes = aes().apply { init(Cipher.DECRYPT_MODE, key(), iv) }
        return aes.doFinal(secret, IV_BYTES, secret.size - IV_BYTES)
    }

    private fun aes() = Cipher.getInstance("AES/GCM/NoPadding")

    private fun key(): SecretKey {
        val store = KeyStore.getInstance(STORE).apply { load(null) }
        (store.getKey(KEY_NAME, null) as SecretKey?)?.let { return it }
        val purposes = KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT
        val rules = KeyGenParameterSpec.Builder(KEY_NAME, purposes)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
            .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
            .setKeySize(256)
            .build()
        return KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, STORE).run {
            init(rules)
            generateKey()
        }
    }
}
