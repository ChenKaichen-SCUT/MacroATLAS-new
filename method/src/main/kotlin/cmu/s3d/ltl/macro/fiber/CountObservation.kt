package cmu.s3d.ltl.macro.fiber

import cmu.s3d.ltl.macro.unary.UnaryOperator
import java.util.Collections

/** One coordinate per observed unary operator, in the same order in every layer. */
class CountObservation(caps: Map<UnaryOperator, Int> = emptyMap(), val observeFirst: Boolean = false) {
    val caps = Collections.unmodifiableMap(caps.toSortedMap())
    private val ops = this.caps.keys.toList()
    val zero: List<Int> = Collections.unmodifiableList(List(ops.size) { 0 })
    init { require(caps.values.all { it > 0 }) }

    fun prefix(op: UnaryOperator, counts: List<Int>): List<Int> {
        val index = ops.indexOf(op)
        if (index < 0 || counts[index] >= caps.getValue(op)) return counts
        return Collections.unmodifiableList(counts.toMutableList().also { it[index]++ })
    }
}
