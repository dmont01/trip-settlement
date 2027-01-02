package io.github.dmont01.tripsettlement

import java.time.LocalDate
import java.time.LocalDateTime
import kotlinx.serialization.KSerializer
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.descriptors.PrimitiveKind
import kotlinx.serialization.descriptors.PrimitiveSerialDescriptor
import kotlinx.serialization.encoding.Decoder
import kotlinx.serialization.encoding.Encoder

/** The last day with trips, as the server sends it. */
@Serializable
data class DayAnswer(
    /** When the dashboard last read the sheet. Null in the demo, which does not change. */
    @Serializable(MomentAsText::class) @SerialName("updated_at") val updatedAt: LocalDateTime?,
    val yesterday: Boolean,
    val report: DayReport?, // null if there are no trips
)

/** Null figures are unknown, never zero. Money in whole pesos. */
@Serializable
data class DayReport(
    @Serializable(DateAsText::class) val day: LocalDate,
    val trips: Int,
    val pending: Int,
    val km: Int?,
    @SerialName("km_missing") val kmMissing: Int,
    val noted: Long?,
    val billed: Long,
    val vehicles: List<VehicleDay>,
)

@Serializable
data class VehicleDay(
    val plate: String,
    val trips: Int,
    val km: Int?,
    val noted: Long?,
    @SerialName("noted_passes") val notedCount: Int?,
    val billed: Long,
    @SerialName("passes") val billedCount: Int,
    val state: TollState,
)

/** The server compares the tolls; the app only says it in words. */
@Serializable
enum class TollState {
    @SerialName("compared") COMPARED, // the same number on both sides, or the number was not written
    @SerialName("fewer") FEWER,
    @SerialName("more") MORE,
    @SerialName("no_invoices") NO_INVOICES,
    @SerialName("no_trip") NOT_NOTED,
    @SerialName("none") NONE,
}

object MomentAsText : KSerializer<LocalDateTime> {
    override val descriptor = PrimitiveSerialDescriptor("LocalDateTime", PrimitiveKind.STRING)
    override fun serialize(encoder: Encoder, value: LocalDateTime) = encoder.encodeString(value.toString())
    override fun deserialize(decoder: Decoder): LocalDateTime = LocalDateTime.parse(decoder.decodeString())
}
