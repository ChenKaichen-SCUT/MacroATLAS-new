package cmu.s3d.ltl.macro.search

import cmu.s3d.ltl.LassoTrace
import cmu.s3d.ltl.State
import cmu.s3d.ltl.experiment.ArtifactVerifier
import cmu.s3d.ltl.experiment.MatchedAtlasLearner
import cmu.s3d.ltl.learning.AlloyMaxBase
import cmu.s3d.ltl.macro.analysis.MacroEligibilityAnalyzer
import cmu.s3d.ltl.macro.constraint.*
import cmu.s3d.ltl.macro.dag.*
import cmu.s3d.ltl.macro.kernel.*
import cmu.s3d.ltl.samples2ltl.Task
import cmu.s3d.ltl.samples2ltl.TaskParser
import org.junit.jupiter.api.Test
import java.io.File
import java.util.Random
import kotlin.test.*

class StrongUntilTest {
    private val pinned = """
        one sig Until0 extends Until {}
        fact { root = Until0 }
        fact { Until0.l = x0 }
        fact { Until0.r = x1 }
    """.trimIndent()

    private fun task(pos: String, neg: String, ops: String = "U", facts: String = "") =
        TaskParser.parseTask("$pos\n---\n$neg\n---\n$ops\n---\n[3]\n---\n\n---\n$facts")

    // The same parsed file, ordered DAG domain, B, b, and repair priorities
    // feed all three solvers. Never enter AUTO or the unrestricted learner.
    private fun compare(name: String, input: Task, size: Int, binaries: Int): MacroSolveResult {
        val recognized = assertIs<MacroTaskAnalysis.Supported>(
            RecognizedConstraintAnalyzer.analyze(input, binaries, size), name)
        fun <Q : Any> run(plan: MacroConstraintPlan<Q>): MacroSolveResult {
            assertTrue(BinaryOperator.UNTIL in plan.allowedBinaryOperators)
            val pos = input.positiveExamples
            val neg = input.negativeExamples
            val expected = TinyReferenceEnumerator.optimum(plan, pos, neg)
            val explicit = MatchedAtlasLearner(input, plan, AlloyMaxBase.defaultAlloyOptions())
                .solve(File("target/strong-until/$name"))
            val macro = MacroLearner(plan, pos, neg).solve()
            assertEquals("MACRO", macro.metadata["solverMode"])
            assertEquals("ATLAS_B", explicit.metadata["solverMode"])
            for (result in listOf(explicit, macro)) {
                val where = "$name B=$size b=$binaries " + result.metadata["solverMode"]
                assertEquals(if (expected == null) "UNSAT" else "OPTIMAL", result.metadata["solverStatus"], where)
                assertEquals(expected?.size, result.dag?.size(), where)
                if (result.dag != null) {
                    val dag = assertNotNull(result.dag)
                    val kept = if (result === macro) assertNotNull(result.assignment).keptEdges
                               else result.metadata.getValue("objectivePrimary") as Int
                    assertEquals(assertNotNull(expected).kept, kept, where)
                    assertTrue(dag.nodes.values.count { it is BinaryNode } <= binaries, where)
                    assertTrue(pos.all { WitnessLassoOracle.evaluate(dag, it)[0] }, where)
                    assertTrue(neg.none { WitnessLassoOracle.evaluate(dag, it)[0] }, where)
                } else assertNull(result.assignment, where)
            }
            return macro
        }
        return run(recognized.plan)
    }

    private fun lassos(maxLength: Int) = sequence {
        for (n in 1..maxLength) for (loop in 0 until n) for (bits in 0 until (1 shl (2*n))) {
            val states = List(n) { i -> State(mapOf("x0" to (bits and (1 shl (2*i)) != 0),
                "x1" to (bits and (2 shl (2*i)) != 0))) }
            yield(LassoTrace(states.take(loop), states.drop(loop)))
        }
    }

    @Test fun exactWitnessVectorsSurviveNestedSharedAnchorsAndUnaryCompression() {
        val b = TestDags()
        val p = b.atom("x0")
        val q = b.atom("x1")
        val inner = b.binary(BinaryOperator.UNTIL, p, q)
        val innerDag = b.dag(inner)
        val outer = b.binary(BinaryOperator.UNTIL, b.chain("FF",inner), b.chain("GG!",inner))
        val outerDag = b.dag(outer)
        val dag = b.dag(b.chain("XX",outer))
        val raw = AnchorExtractor.extract(MacroEligibilityAnalyzer(NnfAutomaton()).analyze(dag))
        val macro = FiberMacroCanonicalizer.canonicalize(raw)
        val reduced = assertNotNull(MacroRoundTripVerifier.verify(dag,macro).canonicalDag)
        assertEquals(2, macro.statistics.b)
        assertEquals(setOf(p,q,inner,outer), macro.actualAnchors.keys)
        assertEquals(2, reduced.indegree(inner))
        assertEquals(dag.size()-2, reduced.size())
        var traces = 0
        for (trace in lassos(4)) {
            val values = ConcreteLassoEvaluator.values(reduced,trace)
            for (sub in listOf(innerDag,outerDag,dag)) {
                val target = if (sub === dag) reduced.root else sub.root
                assertContentEquals(WitnessLassoOracle.evaluate(sub,trace), values.getValue(target))
            }
            assertEquals(ArtifactVerifier.evaluate(dag,trace), values.getValue(reduced.root)[0])
            traces++
        }
        assertEquals(1252, traces)
    }

    @Test fun strongUntilIsOrderedAndCannotSelfJustify() {
        val now = task("0,1::0", "1,0::0", facts=pinned)
        assertEquals("U(x0,x1)", compare("now",now,3,1).formula)
        assertNull(compare("never",task("1,0::0","",facts=pinned),3,1).dag)
        assertNull(compare("broken-left",task("1,0;0,0;0,1::1","",facts=pinned),3,1).dag)
        assertNull(compare("swapped",task("1,0::0","0,1::0",facts=pinned),3,1).dag)
        val delayed = task("1,0;1,0;0,1::1\n0,1::0","1,0::0\n0,0;0,1::1",facts=pinned)
        assertNull(compare("small-size",delayed,2,1).dag)
        assertNull(compare("small-binary",delayed,3,0).dag)
        assertEquals("U(x0,x1)",compare("ordered",delayed,3,1).formula)
        val repeated = task("1::0","0::0",facts="fact { root in Until }")
        val result = compare("twoNodes",repeated,2,1)
        assertEquals("U(x0,x0)",result.formula)
        assertEquals(2,result.metadata["smallFormulaBound"])
        assertNull(compare("twoNodes-b0",repeated,2,0).dag)
    }

    @Test fun explicitAndMacroAgreeOnEntireShortLassoTruthTable() {
        val b = TestDags()
        val target = b.dag(b.binary(BinaryOperator.UNTIL,b.atom("x0"),b.atom("x1")))
        val (pos,neg) = lassos(3).partition { WitnessLassoOracle.evaluate(target,it)[0] }
        assertEquals(228, pos.size + neg.size)
        val all = task("0,1::0","",facts=pinned).copy(positiveExamples=pos,negativeExamples=neg)
        assertEquals("U(x0,x1)", compare("allLassos",all,3,1).formula)
    }

    @Test fun prefixWraparoundAndTwoNonemptyPorts() {
        val wrap = pinned.replace("root = Until0","root = X0") +
            " one sig X0 extends X {} fact { X0.l = Until0 }"
        // At the last position of the short trace the only witness is across the loop boundary.
        val short = task("0,1;1,0::0\n0,0;1,0;0,1::1","0,1;1,0::1\n1,0::0","U,X",wrap)
        assertEquals("X(U(x0,x1))",compare("wrap",short,4,1).formula)
        val b = TestDags()
        val target = b.dag(b.binary(BinaryOperator.UNTIL,b.chain("X",b.atom("x0")),b.chain("X",b.atom("x1"))))
        val (pos,neg) = lassos(2).partition { WitnessLassoOracle.evaluate(target,it)[0] }
        val both = task("0,1::0","","U,X","fact { root in Until }")
            .copy(positiveExamples=pos,negativeExamples=neg)
        val solution = compare("bothPorts",both,5,1)
        assertEquals("U(X(x0),X(x1))",solution.formula)
        assertEquals(3,solution.metadata["activeAnchorCount"])
        assertEquals(1,solution.metadata["maxRepresentativeLength"])
    }

    @Test fun nestedUntilAndSharingRespectBothBounds() {
        val nested = pinned.replace("Until0.r = x1", "Until0.r = Until1") +
            " one sig Until1 extends Until {} fact { Until1.l = x1 } fact { Until1.r = x2 }"
        val input = task("1,0,0;0,1,0;0,0,1::1","1,0,0;0,1,0::1\n0,0,0;0,0,1::0",facts=nested)
        assertNull(compare("nested-b1",input,5,1).dag)
        assertEquals("U(x0,U(x1,x2))",compare("nested",input,5,2).formula)
        val shared = pinned.replace("root = Until0","root = Until9") +
            " one sig Until9 extends Until {} fact { Until9.l = Until0 } fact { Until9.r = Until0 }"
        val pair = task("1,0;0,1::1","1,0::0",facts=shared)
        val dag = assertNotNull(compare("shared",pair,4,2).dag)
        assertEquals(2,dag.indegree(NodeId("Until0")))
        assertEquals(4,dag.size())
        assertNull(compare("shared-small",pair,3,2).dag)
    }

    @Test fun repairCountsDistinctDirectPairsAndOptimizesTheSecondaryCost() {
        val repair = """
            one sig Until0 extends Until {}
            fact { root = Until0 }
            fact { x0 in childrenAndSelfOf[root] }
            fact { x1 in childrenAndSelfOf[root] }
            fact { maxsome[2] subDAG[root] & (Until0->x0 + Until0->x1) }
        """.trimIndent()
        val all = task("1,0;0,1::1\n0,1::0","1,0::0","X,U",repair)
        val partial = task("0,0;1,1::1\n0,1::0","1,0;0,1::1\n1,0::0","X,U",repair)
        val none = partial.copy(customConstraints=repair.replace("Until0->x0 + Until0->x1","Until0->x0"))
        for ((kept, input) in listOf(2 to all,1 to partial,0 to none)) {
            val result = compare("repair-$kept",input,4,1)
            assertEquals(kept,assertNotNull(result.assignment).keptEdges)
            assertEquals(if (kept==2) 3 else 4, result.dag?.size())
        }
        val repeat = task("1::0","0::0",facts=repair.replace("x1","x0"))
        assertEquals(1,compare("samePair",repeat,2,1).assignment?.keptEdges)
    }

    @Test fun originalInputsKeepTheirOwnAlphabetAndBounds() {
        val rows = File("datasets/benchmark/manifest.csv").readLines().drop(1)
        var enabled = 0
        for (row in rows) {
            val (path, _, _, size, binaries) = row.split(',')
            val input = TaskParser.parseTask(File("datasets/original/$path").readText())
            val plan = assertIs<MacroTaskAnalysis.Supported>(
                RecognizedConstraintAnalyzer.analyze(input, binaries.toInt()), path).plan
            assertEquals(size.toInt(), plan.nodeBudget, path)
            assertEquals(binaries.toInt(), plan.binaryBudget, path)
            assertEquals("Until" !in input.excludedOperators, BinaryOperator.UNTIL in plan.allowedBinaryOperators, path)
            if (BinaryOperator.UNTIL in plan.allowedBinaryOperators) enabled++
        }
        assertEquals(623, rows.size)
        assertEquals(525, enabled)
    }

    @Test fun namedUntilRespectsExplicitExclusionsAndSyntacticProfiles() {
        val full = "!,X,F,G,&,|,->,U"
        val now = task("0,1::0","1,0::0", full, pinned)
        for (invalid in listOf(now.copy(excludedOperators=listOf("Until")),
            now.copy(customConstraints=pinned.replace("extends Until","extends And")),
            now.copy(customConstraints="$pinned fact { some Until }"))) {
            assertIs<MacroTaskAnalysis.Unsupported>(RecognizedConstraintAnalyzer.analyze(invalid,1))
        }
        // The ATLAS NNF predicate restricts the operand of Neg, not binary roots.
        val nnf = now.copy(customConstraints="$pinned fact { "+RecognizedConstraintAnalyzer.NNF+" }")
        assertEquals("U(x0,x1)",compare("nnf",nnf,3,1).formula)
        val profiles = listOf(RecognizedConstraintAnalyzer.PROPOSITIONAL, RecognizedConstraintAnalyzer.CNF,
            RecognizedConstraintAnalyzer.DNF, RecognizedConstraintAnalyzer.GLOBAL_PROP, RecognizedConstraintAnalyzer.RESPONSE)
        for ((i, profile) in profiles.withIndex()) {
            val restricted = now.copy(customConstraints="$pinned fact { $profile }")
            assertNull(compare("restricted-$i",restricted,3,1).dag)
        }
    }

    @Test fun absentRepairNamesDoNotConsumeTheReachableBudget() {
        val robot = TaskParser.parseTask(File("datasets/original/robot/RRtrace/order2.trace").readText())
        val input = task("0,1,1::0","0,1,0::0\n0,0,1::0","!,G,F,&,U",robot.customConstraints!!)
        val result = compare("optional",input,3,1)
        assertEquals(3,result.dag?.size())
        assertEquals(0,result.assignment?.keptEdges)
    }

    @Test fun mixedAlphabetsAndBoundsMatchExhaustiveOrderedDags() {
        val rng = Random(21267)
        val traces = lassos(3).toList()
        var sat = 0
        repeat(36) { i ->
            val facts = when (i%4) {
                0 -> "fact { root in Until }"
                1 -> "fact { all n: Neg | n.l in Literal }"
                2 -> "fact { no l & r }"
                else -> "fact { root in Until }"
            }
            val ops = listOf("X,U","!,U,->","G,U,|","!,X,F,G,&,|,->,U")[i%4]
            fun sample() = List(2) { traces[rng.nextInt(traces.size)] }
            val input = task("1,0::0","",ops,facts).copy(positiveExamples=sample(),negativeExamples=sample())
            if (compare("seed-$i",input,2+(i/3)%3,i%3).dag != null) sat++
        }
        assertTrue(sat in 1..35)
        println("Strong Until seed=21267 tasks=36 SAT=$sat UNSAT=${36-sat}")
    }
}
