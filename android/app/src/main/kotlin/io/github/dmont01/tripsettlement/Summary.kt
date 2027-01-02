package io.github.dmont01.tripsettlement

import java.time.LocalDate
import kotlinx.serialization.KSerializer
import kotlinx.serialization.Serializable
import kotlinx.serialization.descriptors.PrimitiveKind
import kotlinx.serialization.descriptors.PrimitiveSerialDescriptor
import kotlinx.serialization.encoding.Decoder
import kotlinx.serialization.encoding.Encoder

/** How the trips are grouped. The code is the word that the server uses. */
enum class Grouping(val code: String) { FORTNIGHT("fortnight"), MONTH("month") }

/** Results of one period. The server calculates them; the app only shows them. Whole pesos. */
@Serializable
data class Summary(
    val demo: Boolean, // fictional figures
    val grouping: Grouping,
    @Serializable(DateAsText::class) val start: LocalDate,
    @Serializable(DateAsText::class) val end: LocalDate,
    @Serializable(DateAsText::class) val previous: LocalDate?, // start of the period before, if any
    @Serializable(DateAsText::class) val next: LocalDate?, // null in the most recent period
    val net: Long,
    val gross: Long,
    val costs: Long,
    val marginPercent: Int,
    val trips: Int,
    val pendingTrips: Int,
    val changes: Changes,
)

/** Percent change from the previous period. Null when there is nothing to compare with. */
@Serializable
data class Changes(val net: Int?, val gross: Int?, val costs: Int?, val trips: Int?)

object DateAsText : KSerializer<LocalDate> {
    override val descriptor = PrimitiveSerialDescriptor("LocalDate", PrimitiveKind.STRING)
    override fun serialize(encoder: Encoder, value: LocalDate) = encoder.encodeString(value.toString())
    override fun deserialize(decoder: Decoder): LocalDate = LocalDate.parse(decoder.decodeString())
}
