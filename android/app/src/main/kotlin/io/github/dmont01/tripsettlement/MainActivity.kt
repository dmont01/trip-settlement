package io.github.dmont01.tripsettlement

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.lifecycle.compose.LifecycleStartEffect
import androidx.lifecycle.viewmodel.compose.viewModel
import java.io.File

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        val folder = applicationContext.noBackupFilesDir // never goes to a backup
        setContent {
            val model = viewModel { summaryModel(folder, DeviceCipher()) }
            var connecting by rememberSaveable { mutableStateOf(false) }
            LifecycleStartEffect(model) {
                model.refresh()
                onStopOrDispose {}
            }
            TripSettlementTheme {
                if (connecting) {
                    BackHandler { connecting = false }
                    ConnectionScreen(
                        address = model.state.address,
                        onConnect = { model.connect(it); connecting = false },
                        onBack = { connecting = false },
                    )
                } else {
                    SummaryScreen(model.state, model::refresh, model::choose, model::goTo) { connecting = true }
                }
            }
        }
    }
}

/** With a saved connection, the real dashboard. Without it, the demo. */
private fun summaryModel(folder: File, cipher: FileCipher) =
    SummaryViewModel(SavedConnection(folder, cipher)) { connection ->
        val address = connection?.address ?: DEMO_ADDRESS
        SummaryReader(
            DashboardApi(address, connection?.key, onlyDemo = connection == null),
            SavedSummaries(folder, cipher, address),
            // Without a key it goes by cable, so Tailscale has nothing to do with the problem.
            if (connection?.key == null) R.string.error_connection else R.string.error_connection_real,
        )
    }
