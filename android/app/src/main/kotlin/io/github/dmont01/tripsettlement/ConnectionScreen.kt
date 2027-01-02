package io.github.dmont01.tripsettlement

import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.input.KeyboardType

/** Where the user types the address and the key. The saved key is never shown again. */
@Composable
fun ConnectionScreen(address: String?, onConnect: (Connection?) -> Unit, onBack: () -> Unit) {
    var typedAddress by rememberSaveable { mutableStateOf(address.orEmpty()) }
    var typedKey by remember { mutableStateOf("") } // not kept if Android closes the app
    var checked by rememberSaveable { mutableStateOf(false) }
    val goodAddress = cleanAddress(typedAddress)
    val connection = connectionFrom(typedAddress, typedKey)
    val badKey = if (goodAddress == null) cleanKey(typedKey) == null else connection == null
    Page {
        Title(stringResource(R.string.connection))
        Note(if (address == null) stringResource(R.string.connection_demo) else stringResource(R.string.connection_real, address))
        Note(stringResource(R.string.connection_help))
        Field(R.string.address, typedAddress, KeyboardType.Uri, R.string.address_problem.takeIf { checked && goodAddress == null }) {
            typedAddress = it
        }
        // The password keyboard does not learn what is typed. It stays visible: it is long to type blindly.
        Field(R.string.key, typedKey, KeyboardType.Password, R.string.key_problem.takeIf { checked && badKey }) {
            typedKey = it
        }
        Button({
            checked = true
            if (connection != null) onConnect(connection)
        }) { Text(stringResource(R.string.connect)) }
        if (address != null) TextButton({ onConnect(null) }) { Text(stringResource(R.string.disconnect)) }
        TextButton(onBack) { Text(stringResource(R.string.back)) }
    }
}

@Composable
private fun Field(label: Int, value: String, keyboard: KeyboardType, problem: Int?, onChange: (String) -> Unit) {
    OutlinedTextField(
        value = value,
        onValueChange = onChange,
        modifier = Modifier.fillMaxWidth(),
        label = { Text(stringResource(label)) },
        supportingText = problem?.let { { Text(stringResource(it)) } },
        isError = problem != null,
        singleLine = true,
        keyboardOptions = KeyboardOptions(autoCorrectEnabled = false, keyboardType = keyboard),
    )
}
