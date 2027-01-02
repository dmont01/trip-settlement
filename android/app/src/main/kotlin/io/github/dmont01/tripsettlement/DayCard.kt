package io.github.dmont01.tripsettlement

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp

/** Trips, kilometers, and the tolls written next to those billed, one row per vehicle. */
@Composable
fun DayCard(report: DayReport, yesterday: Boolean) {
    Surface(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(12.dp),
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
    ) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Text(
                text = stringResource(if (yesterday) R.string.yesterday else R.string.last_day, formatDay(report.day)),
                modifier = Modifier.semantics { heading() },
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.SemiBold,
            )
            Row(Modifier.fillMaxWidth()) {
                val trips = stringResource(R.string.trips)
                Figure(
                    if (report.pending > 0) "$trips · ${formatPending(report.pending)}" else trips,
                    report.trips.toString(), Modifier.weight(1f))
                Figure(stringResource(R.string.kilometers), formatKm(report.km), Modifier.weight(1f))
            }
            if (report.km != null && report.kmMissing > 0) Note(stringResource(R.string.km_missing, report.kmMissing))
            Columns(
                stringResource(R.string.vehicle), stringResource(R.string.tolls_noted),
                stringResource(R.string.tolls_billed), MaterialTheme.colorScheme.onSurfaceVariant)
            report.vehicles.forEach { vehicle ->
                HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
                Column(Modifier.semantics(mergeDescendants = true) {}) {
                    Columns(
                        vehicle.plate, formatTolls(vehicle.notedCount, vehicle.noted),
                        formatTolls(vehicle.billedCount, vehicle.billed))
                    val (words, color) = comparison(vehicle)
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        Note("${formatTrips(vehicle.trips)} · ${formatKm(vehicle.km)}")
                        Text(
                            words, Modifier.weight(1f), color,
                            style = MaterialTheme.typography.bodyMedium, textAlign = TextAlign.End)
                    }
                }
            }
            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
            Columns(
                stringResource(R.string.total), formatTolls(null, report.noted),
                formatTolls(null, report.billed), weight = FontWeight.SemiBold)
        }
    }
}

@Composable
private fun Figure(label: String, value: String, modifier: Modifier) {
    Column(modifier.semantics(mergeDescendants = true) {}) {
        Note(label)
        Text(value, style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.SemiBold)
    }
}

@Composable
private fun Columns(
    first: String, noted: String, billed: String,
    color: Color = MaterialTheme.colorScheme.onSurface, weight: FontWeight? = null,
) {
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        val style = MaterialTheme.typography.bodyMedium
        Text(first, Modifier.weight(0.8f), color, style = style, fontWeight = weight)
        Text(noted, Modifier.weight(1f), color, style = style, fontWeight = weight, textAlign = TextAlign.End)
        Text(billed, Modifier.weight(1f), color, style = style, fontWeight = weight, textAlign = TextAlign.End)
    }
}

/** Red only for what needs a review. An invoice can arrive later, so its absence is not an error yet. */
@Composable
private fun comparison(vehicle: VehicleDay): Pair<String, Color> {
    val good = MaterialTheme.colorScheme.tertiary
    val bad = MaterialTheme.colorScheme.error
    val neutral = MaterialTheme.colorScheme.onSurfaceVariant
    val (words, color) = when {
        vehicle.noted == null -> R.string.tolls_not_noted to neutral
        vehicle.state == TollState.COMPARED && vehicle.noted == vehicle.billed -> R.string.tolls_same to good
        vehicle.state == TollState.COMPARED -> R.string.tolls_different to bad
        vehicle.state == TollState.FEWER -> R.string.tolls_fewer to neutral
        vehicle.state == TollState.MORE -> R.string.tolls_more to bad
        vehicle.state == TollState.NO_INVOICES -> R.string.tolls_no_invoices to neutral
        vehicle.state == TollState.NOT_NOTED -> R.string.tolls_not_noted to bad
        else -> R.string.tolls_none to neutral
    }
    return stringResource(words) to color
}
