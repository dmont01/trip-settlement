package io.github.dmont01.tripsettlement

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.lifecycle.compose.LifecycleStartEffect
import androidx.lifecycle.viewmodel.compose.viewModel

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        // This folder never goes to a backup.
        val saved = SavedSummaries(applicationContext.noBackupFilesDir, DeviceCipher())
        setContent {
            val model = viewModel { SummaryViewModel(SummaryReader(DashboardApi(DEMO_ADDRESS), saved)) }
            LifecycleStartEffect(model) {
                model.refresh()
                onStopOrDispose {}
            }
            TripSettlementTheme {
                SummaryScreen(model.state, model::refresh, model::choose, model::goTo)
            }
        }
    }
}
