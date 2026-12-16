package cmu.s3d.ltl.extensions

import com.fasterxml.jackson.annotation.JsonProperty

/** Bounds on *real reachable objects*, never on available protected slots. */
data class BinaryPlan(
    val leafMin: Long, val unaryMin: Long, val binaryMin: Long,
    @get:JsonProperty("kMin") val kMin: Long, @get:JsonProperty("kMax") val kMax: Long,
    val lower: Map<String,Long>, val upper: Map<String,Long>, val requiredAP: List<String>,
    val derivation: List<ResultMap>, val conflicts: List<String>
) {
    val infeasible = conflicts.isNotEmpty()
    fun residual(b: Int, enhanced: Boolean) = if (enhanced) b+1L+leafMin+unaryMin else b+2L
    fun extreme(p: Problem, g: Goal, enhanced: Boolean): Long = when {
        !enhanced || g.op.isEmpty() -> g.optimistic(p.B).toLong()
        g.maximize -> upper.getValue(g.op)
        else -> lower.getValue(g.op)
    }
}

object BinaryBoundAnalyzer {
    fun derive(p: Problem): BinaryPlan {
        val B=p.B.toLong()
        val ops=operators.filterNot { it in p.task.excludedOperators }
        val low=ops.associateWith { 0L }.toMutableMap()
        val high=ops.associateWith { B }.toMutableMap()
        val log=mutableListOf<ResultMap>()
        fun tighten(o:String, lo:Long, hi:Long, reason:String, refs: List<Int>) {
            low[o]=maxOf(low.getValue(o),minOf(B+1,lo))
            high[o]=minOf(high.getValue(o),hi)
            log.add(mapOf("rule" to reason,"offsets" to refs,"operator" to o,"candidate" to listOf(lo,hi),
                "intersection" to listOf(low[o],high[o])))
        }
        for ((op,names) in p.hard.keys.groupBy { p.hard.getValue(it) })
            tighten(op,names.size.toLong(),B,"distinct reachable $names",names.mapNotNull { p.declarations[it] })
        // All hard declarations have a reachability proof at type checking.
        // Propagate only from root obligations, retaining the dependency edges.
        val reached=linkedSetOf<String>()
        val edges=mutableListOf<Clause>()
        fun requireName(s:String, c:Clause, parent:String?=null) {
            if (reached.add(s)) log.add(mapOf("required" to s,"from" to parent,"rule" to c.rule,
                "offset" to c.offset,"end" to c.end))
        }
        for (c in p.clauses) {
            // The schema-one flat language exposes its conservative arithmetic
            // interval. Preserve it. Subtree programs also use proved lifts.
            if (c.rule in setOf(Rule.ROOT_LABEL,Rule.COUNT) &&
                (!p.requiredTest(c) || (!c.unconditional && p.demand.isEmpty()))) continue
            if (c.binderId!=null && c.rule in setOf(Rule.ROOT_LABEL,Rule.COUNT))
                log.add(mapOf("domain" to c.domain,"binding" to c.binderId,"proof" to c.reason,"uses" to "C:${p.origin(c)}","offset" to c.offset))
            when(c.rule) {
                Rule.ROOT_LABEL -> tighten(c.a,1,B,"root label",listOf(c.offset))
                Rule.REACH,Rule.ROOT -> requireName(c.a,c)
                Rule.DIRECT,Rule.BELOW -> edges.add(c)
                Rule.COUNT -> {
                    val lo=when(c.comparison) { "=",">=" -> c.limit; ">" -> c.limit+1; else -> 0L }
                    val hi=when(c.comparison) { "=","<=" -> c.limit; "<" -> c.limit-1; else -> B }
                    tighten(c.a,lo,hi,"count ${c.comparison} ${c.limit}",listOf(c.offset))
                }
                else -> Unit
            }
        }
        do {
            val n=reached.size
            for (c in edges) if (c.a in reached) requireName(c.b,c,c.a)
        } while (n!=reached.size)
        check(reached.containsAll(p.hard.keys))
        val aps=reached.intersect(p.task.literals.toSet()).sorted()
        val L=maxOf(1L,aps.size.toLong())
        val U=p.unary.sumOf { low.getValue(it.atlasName) }
        val D=p.binary.sumOf { low.getValue(it.atlasName) }
        val min=maxOf(L-1,D)
        val cap=p.binary.sumOf { high.getValue(it.atlasName) }
        val max=minOf(p.hi.toLong(),B-L-U,cap)
        log.add(mapOf("rule" to "ports and disjoint labels","maxOf" to listOf(L-1,D),
            "minOf" to listOf(p.hi,B-L-U,cap)))
        val bad=ops.filter { low.getValue(it)>high.getValue(it) } + if (min>max) listOf("binary interval") else emptyList()
        return BinaryPlan(L,U,D,min,max,low,high,aps,log,bad)
    }
}
