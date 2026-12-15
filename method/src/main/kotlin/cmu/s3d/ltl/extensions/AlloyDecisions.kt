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
        p.counts.forEach { c ->
            when(c.constant(p.B)) {
                true -> Unit
                false -> appendLine("fact { some none }")
                null -> appendLine("fact { (${count(c.a)}) ${c.comparison} ${c.limit} }")
            }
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
        return solveFixedLex(round) { locks,bound ->
            val source = buildString {
                append(base)
                locks.forEachIndexed { i,v -> appendLine("fact { score$i = $v }") }
                if (bound!=null) appendLine("fact { score${bound.level} ${bound.relation} ${bound.value} }")
            }
            round.dir.resolve("query-${round.queries.size}.als").writeText(source)
            val world = CompUtil.parseEverything_fromString(A4Reporter.NOP,source)
            round.deadline.check()
            val sol = TranslateAlloyToKodkod.execute_command(A4Reporter.NOP,world.allReachableSigs,world.allCommands.single(),options)
            if (!sol.satisfiable()) Decision.No else try {
                val read = AlloyRead { e -> sol.eval(CompUtil.parseOneExpression_fromString(world,e)) }
                val witness = decode(read)
                witness.verify(round.k,p.goals.indices.map { read.single("score$it")!!.toInt() })
                Decision.Yes(witness)
            } catch (e: Exception) {
                e.printStackTrace()
                throw Incomplete(Status.VERIFICATION_FAILED,"decode/verification: $e")
            }
        }
    }
}
