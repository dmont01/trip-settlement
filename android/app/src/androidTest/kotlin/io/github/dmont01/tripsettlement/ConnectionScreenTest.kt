package io.github.dmont01.tripsettlement

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performTextInput
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class ConnectionScreenTest {
    @get:Rule
    val compose = createComposeRule()

    private val asked = mutableListOf<Connection?>()

    private fun show(address: String?) = compose.setContent {
        TripSettlementTheme { ConnectionScreen(address, onConnect = { asked += it }, onBack = {}) }
    }

    private fun press(text: String) = compose.onNodeWithText(text).performScrollTo().performClick()

    @Test
    fun itConnectsOnlyWithAGoodAddressAndKey() {
        show(address = null)
        compose.onNodeWithText("Ahora ves la demo", substring = true).assertIsDisplayed()
        press("Conectar")
        compose.onNodeWithText("Debe ser como", substring = true).assertExists()
        compose.onNodeWithText("Debe tener 24", substring = true).assertExists()
        assertEquals(emptyList<Connection?>(), asked)
        compose.onNodeWithText("Dirección").performTextInput("computer.example.ts.net")
        compose.onNodeWithText("Clave de acceso").performTextInput("abcd-efgh-jklm-npqr-stuv-wxyz")
        press("Conectar")
        assertEquals(listOf(Connection("https://computer.example.ts.net", "ABCDEFGHJKLMNPQRSTUVWXYZ")), asked.toList())
    }

    @Test
    fun theKeyCanBeErased() {
        show(address = "https://computer.example.ts.net")
        compose.onNodeWithText("Conectada a https://computer.example.ts.net").assertIsDisplayed()
        press("Borrar la clave y volver a la demo")
        assertEquals(listOf<Connection?>(null), asked.toList())
    }
}
