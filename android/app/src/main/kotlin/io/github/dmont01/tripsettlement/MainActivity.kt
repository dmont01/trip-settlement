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

enum class Screen { HOME, RECORDS, SUMMARY, CONNECTION }

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        val folder = applicationContext.noBackupFilesDir // never goes to a backup
        setContent {
            val model = viewModel { summaryModel(folder, DeviceCipher()) }
            var screen by rememberSaveable { mutableStateOf(Screen.HOME) }
            LifecycleStartEffect(model) {
                model.refresh()
                onStopOrDispose {}
            }
            TripSettlementTheme {
                val goHome = { screen = Screen.HOME }
                BackHandler(enabled = screen != Screen.HOME, goHome)
                when (screen) {
                    Screen.HOME -> HomeScreen(model.state, model::refresh) { screen = it }
                    Screen.RECORDS -> RecordsScreen(model.records, model::search, goHome)
                    Screen.SUMMARY -> SummaryScreen(model.state, model::refresh, model::choose, model::goTo, goHome)
                    Screen.CONNECTION -> ConnectionScreen(
                        address = model.state.address,
                        onConnect = { model.connect(it); goHome() },
                        onBack = goHome,
                    )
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
