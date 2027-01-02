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
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp

/** One day: trips, kilometers, and the tolls and fuel written next to those billed, per vehicle. */
@Composable
fun DayCard(report: DayReport, title: String) {
    Surface(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(12.dp),
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
    ) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Text(
                text = title,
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
            if (report.fuelWithoutPlate > 0) Note(stringResource(R.string.fuel_without_plate, report.fuelWithoutPlate))
            Columns("", stringResource(R.string.noted), stringResource(R.string.billed), MaterialTheme.colorScheme.onSurfaceVariant)
            report.vehicles.forEach { Vehicle(it) }
            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
            Columns(
                stringResource(R.string.total_tolls), formatAmount(report.noted),
                formatPesos(report.billed), weight = FontWeight.SemiBold)
            if (report.fuelNoted != null || report.fuelBilled != null) Columns(
                stringResource(R.string.total_fuel), formatAmount(report.fuelNoted),
                formatAmount(report.fuelBilled), weight = FontWeight.SemiBold)
        }
    }
}

@Composable
private fun Vehicle(vehicle: VehicleDay) {
    HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
    // One single item for screen readers: the vehicle with all its figures.
    Column(Modifier.semantics(mergeDescendants = true) {}, verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Row(
            Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(vehicle.plate, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.SemiBold)
            Note("${formatTrips(vehicle.trips)} · ${formatKm(vehicle.km)}")
        }
        if (vehicle.state == TollState.NONE && vehicle.noted != null) {
            Note(stringResource(R.string.tolls_none))
        } else {
            Columns(stringResource(R.string.tolls), formatAmount(vehicle.noted), formatPesos(vehicle.billed))
            Details(tollWords(vehicle), vehicle.notedCount?.let(::formatTollCount), formatTollCount(vehicle.billedCount))
        }
        val fuel = vehicle.fuel
        if (fuel == null) {
            Note(stringResource(R.string.fuel_none))
        } else {
            Columns(stringResource(R.string.fuel), formatAmount(fuel.noted), formatAmount(fuel.billed))
            Details(fuelWords(fuel.state), fuel.notedGallons?.let(::formatGallons), fuel.billedGallons?.let(::formatGallons))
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
) = Cells(first, color, noted, billed, color, weight)

/** Under the money: whether it agrees, and how many tolls or gallons. */
@Composable
private fun Details(words: Pair<Int, Judgement>, noted: String?, billed: String?) {
    val neutral = MaterialTheme.colorScheme.onSurfaceVariant
    val color = when (words.second) {
        Judgement.GOOD -> MaterialTheme.colorScheme.tertiary
        Judgement.REVIEW -> MaterialTheme.colorScheme.error
        Judgement.WAIT -> neutral
    }
    Cells(stringResource(words.first), color, noted.orEmpty(), billed.orEmpty(), neutral, null)
}

@Composable
private fun Cells(first: String, firstColor: Color, noted: String, billed: String, color: Color, weight: FontWeight?) {
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        val style = MaterialTheme.typography.bodyMedium
        Text(first, Modifier.weight(1.1f), firstColor, style = style, fontWeight = weight)
        Text(noted, Modifier.weight(1f), color, style = style, fontWeight = weight, textAlign = TextAlign.End)
        Text(billed, Modifier.weight(1f), color, style = style, fontWeight = weight, textAlign = TextAlign.End)
    }
}

/** An invoice can arrive later and a note can be written later: that is waiting, not an error. */
private enum class Judgement { GOOD, WAIT, REVIEW }

private fun tollWords(vehicle: VehicleDay): Pair<Int, Judgement> = when {
    vehicle.noted == null -> R.string.tolls_not_noted to Judgement.WAIT
    vehicle.state == TollState.COMPARED && vehicle.noted == vehicle.billed -> R.string.same to Judgement.GOOD
    vehicle.state == TollState.COMPARED -> R.string.different to Judgement.REVIEW
    vehicle.state == TollState.FEWER -> R.string.tolls_fewer to Judgement.WAIT
    vehicle.state == TollState.MORE -> R.string.tolls_more to Judgement.REVIEW
    vehicle.state == TollState.NO_INVOICES -> R.string.tolls_no_invoices to Judgement.WAIT
    vehicle.state == TollState.NOT_NOTED -> R.string.tolls_not_noted to Judgement.REVIEW
    else -> R.string.tolls_none to Judgement.WAIT
}

private fun fuelWords(state: FuelState): Pair<Int, Judgement> = when (state) {
    FuelState.SAME -> R.string.same to Judgement.GOOD
    FuelState.DIFFERENT -> R.string.different to Judgement.REVIEW
    FuelState.NO_INVOICE -> R.string.fuel_no_invoice to Judgement.WAIT
    FuelState.NOT_NOTED -> R.string.fuel_not_noted to Judgement.WAIT
}
