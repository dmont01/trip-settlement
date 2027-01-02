package io.github.dmont01.tripsettlement

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.lifecycle.viewmodel.compose.viewModel

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            val model = viewModel { SummaryViewModel(DashboardApi(DEMO_ADDRESS)::latestSummary) }
            TripSettlementTheme { SummaryScreen(model.state, onRetry = model::refresh) }
        }
    }
}
