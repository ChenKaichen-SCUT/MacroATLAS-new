package cmu.s3d.ltl.extensions

import cmu.s3d.ltl.learning.AlloyMaxBase
import edu.mit.csail.sdg.alloy4.A4Reporter
import edu.mit.csail.sdg.parser.CompUtil
import edu.mit.csail.sdg.translator.*

class AlloyRead(private val read: (String)->Any) {
    fun int(e: String) = read(e).toString().toInt()
    fun tuples(e: String): List<List<String>> = (read(e) as A4TupleSet).map { tuple ->
        (0 until tuple.arity()).map { tuple.atom(it).substringAfterLast('/') }
    }
    fun single(e: String) = tuples(e).singleOrNull()?.single()
}

/** Backend-independent integer locks. No soft facts are present in these decision models. */
abstract class AlloyDecisions(val round: Round) {
    val p = round.p
    protected abstract fun model(): String
    protected abstract fun count(op: String): String
    protected open fun rootIs(op: String) = "root in $op"
    protected abstract fun present(c: Clause): String
    protected abstract fun size(): String
    protected abstract fun hit(item: Item): String
    protected abstract fun decode(solution: AlloyRead): Expanded

    protected fun bits(max: Int): Int {
        val width = 2 + (31 - Integer.numberOfLeadingZeros(max.coerceAtLeast(1)))
        if (width>30) throw Unsupported("cardinality exceeds the Alloy integer range")
        return width
    }
    protected val maxScore = p.goals.maxOf { it.upper(p.B) }
    private fun extra() = buildString {
        val tokens = p.goals.maxOf { it.items.size }
        if (tokens>0) {
            appendLine("abstract sig Mark {}")
            appendLine("one sig ${(0 until tokens).joinToString { "M$it" }} extends Mark {}")
        }
        p.observedCounts.filter { it.unconditional }.forEach { c ->
            when(c.constant(p.B)) {
                true -> Unit
                false -> appendLine("fact { some none }")
                null -> appendLine("fact { (${count(c.a)}) ${c.comparison} ${c.limit} }")
            }
        }
        for (c in p.guards) {
            val rhs = if (c.rule==Rule.ROOT_LABEL) rootIs(c.a) else when(c.constant(p.B)) {
                true -> "no none"
                false -> "some none"
                null -> "(${count(c.a)}) ${c.comparison} ${c.limit}"
            }
            appendLine("fact { (${present(c)}) implies ($rhs) }")
        }
        p.goals.forEachIndexed { i,g ->
            val expr = when (g.kind) {
                "min-size" -> size()
                "min-count","max-count" -> count(g.op)
                else -> if (g.items.isEmpty()) "0" else g.items.mapIndexed { j,item ->
                    "((${hit(item)}) => M$j else none)"
                }.joinToString(" + ","#(",")")
            }
            appendLine("fun score$i: Int { $expr }")
        }
    }

    fun decisionModel(): String = model() + "\n" + extra()

    fun solve(): Fixed {
        round.info["backend"] = "AlloyMax-1.0.3/SAT4J"
        round.info["strategy"] = "EXACT_LEX_DECISIONS"
        val base = decisionModel()
        val options = AlloyMaxBase.defaultAlloyOptions().apply { solver=A4Options.SatSolver.SAT4J }
        fun decide(locks:List<Int>, bound:Bound?, prior:Expanded?=null):Expanded? {
            val a=round.k-1
            val source=buildString {
                append(base)
                locks.forEachIndexed { i,v -> appendLine("fact { score$i = $v }") }
                if (bound!=null) appendLine("fact { score${bound.level} ${bound.relation} ${bound.value} }")
                if (prior!=null) {
                    check(locks.isEmpty() && bound==null)
                    val better=p.goals.indices.joinToString(" or ") { i ->
                        val prefix=(0 until i).map { j -> "score$j = ${prior.vector[j]}" }
                        val sign=if (p.goals[i].maximize) ">" else "<"
                        (prefix+"score$i $sign ${prior.vector[i]}").joinToString(" and ","(",")")
                    }
                    appendLine("fact { #(lab.bin) > $a and ($better) }")
                }
            }
            val name="query-${round.calls}.als"
            round.dir.resolve(name).writeText(source)
            val world=CompUtil.parseEverything_fromString(A4Reporter.NOP,source)
            val command=world.allCommands.single()
            val sigs=world.allReachableSigs
            val meta=mapOf("locks" to locks,"probe" to bound,"model" to name) +
                if (prior==null) mapOf("kind" to "DECISION")
                else mapOf("kind" to "DELTA","previousB" to a,"incumbent" to prior.vector)
            return round.dispatch(meta,{
                TranslateAlloyToKodkod.execute_command(A4Reporter.NOP,sigs,command,options)
            },{ if(it.satisfiable()) "SAT" else "UNSAT" },{ sol ->
                if (!sol.satisfiable()) null else try {
                    val read=AlloyRead { e -> sol.eval(CompUtil.parseOneExpression_fromString(world,e)) }
                    val w=decode(read)
                    w.verify(round.k,p.goals.indices.map { read.single("score$it")!!.toInt() })
                    check(w.vector.take(locks.size)==locks)
                    if (bound!=null) {
                        val value=w.vector[bound.level]
                        check(if(bound.relation==">=") value>=bound.value else value<=bound.value)
                    }
                    if (prior!=null) check(w.binaryUsed>a && p.compare(w.vector,prior.vector)<0)
                    w
                } catch (e:Exception) {
                    throw Incomplete(Status.VERIFICATION_FAILED,"decode/verification: $e")
                }
            })
        }
        val old=round.state.previous?.takeIf { round.state.options.reuse in setOf("delta","both") }
        val seed=if (old==null) null else {
            val next=decide(emptyList(),null,old)
            round.deadline.check()
            if (next==null) {
                round.verified { old.verify(round.k,old.vector) }
                return Fixed(Status.OPTIMAL,old,listOf(mapOf("kind" to "DELTA_EXCLUSION",
                    "priorProof" to "round-${round.k-1}/result.json","originB" to round.state.origin,
                    "exclusion" to "round-${round.k}/query-0.als","incumbent" to old.vector)))
            }
            next
        }
        // Only the verified seed survives. Every new lock is proved in D_b.
        return solveFixedLex(round,seed) { locks,bound ->
            decide(locks,bound)?.let { Decision.Yes(it) } ?: Decision.No
        }
    }
}
