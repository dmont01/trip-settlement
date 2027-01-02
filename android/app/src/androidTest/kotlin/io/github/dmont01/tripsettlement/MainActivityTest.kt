package io.github.dmont01.tripsettlement

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.v2.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithText
import org.junit.Rule
import org.junit.Test

class MainActivityTest {
    @get:Rule
    val compose = createAndroidComposeRule<MainActivity>()

    /** The title is there with or without a dashboard to connect to. */
    @Test
    fun theAppOpensOnTheSummary() {
        compose.onNodeWithText("Resultado de viajes").assertIsDisplayed()
    }
}
