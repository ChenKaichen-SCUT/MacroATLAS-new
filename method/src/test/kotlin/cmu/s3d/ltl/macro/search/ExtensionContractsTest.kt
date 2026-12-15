package cmu.s3d.ltl.macro.search

import cmu.s3d.ltl.extensions.*
import cmu.s3d.ltl.macro.dag.*
import cmu.s3d.ltl.macro.fiber.*
import cmu.s3d.ltl.macro.unary.*
import cmu.s3d.ltl.macro.unary.UnaryOperator.*
import cmu.s3d.ltl.samples2ltl.TaskParser
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import java.io.File
import kotlin.test.*

class ExtensionContractsTest {
    @TempDir lateinit var work: File
    private fun problem(hard: String="", ops: String="!,X,F,G,U", n: Int=6,
                        pos: String="1::0", neg: String="0::0", raw: String="{}"): Problem {
        val task = TaskParser.parseTask("$pos\n---\n$neg\n---\n$ops\n---\n[${n-1}]\n---\n\n---\n$hard")
        return ProblemCompiler(task,n).compile(json.readTree(raw))
    }
    private fun count(op: String, cmp: String, n: Any) = "#($op & childrenAndSelfOf[root]) $cmp $n"
    private val eqF = count("F","=",2)
    private val maxF = """{"objectives":[{"kind":"max-count","op":"F"},{"kind":"min-size"}]}"""
    private fun solve(p: Problem, tag: String, engine: String="macro", sample: Boolean=engine=="macro") =
        ExtensionSolver.solve(p,engine,"full",null,sample,work.resolve(tag),Deadline(120000))

    @Test fun globalBfsMatchesEveryWordThroughFiveAndAllOuterTransitions() {
        val contexts = listOf(problem(),problem("fact { $eqF }"),problem("fact { $eqF }",raw=maxF),
            problem("fact { $eqF and ${count("G","<",3)} }"))
        assertEquals(listOf(emptyMap(), mapOf(F to 3), mapOf(F to 6), mapOf(F to 3,G to 4)),
            contexts.map { it.observation.caps })
        var words = listOf(UnaryWord.EMPTY)
        val all = words.toMutableList()
        repeat(5) {
            words = words.flatMap { word -> UnaryOperator.values().map { word.prepend(it) } }
            all += words
        }
        assertEquals(1365,all.size)
        for (p in contexts) for (extra in listOf("","fact { root in F }")) {
            val base = p.task.copy(customConstraints=p.task.customConstraints.orEmpty()+" "+extra)
            val plan = Problem(base,p.B,p.hard,p.optional,
                p.clauses + if(extra=="") emptyList() else listOf(Clause(Rule.ROOT_LABEL,"F")),p.goals).instantiate(1)
            val states = ConstraintStateRegistry(plan).states
            val table = FiberTable(plan.automaton,states,5,plan.allowedUnaryOperators,plan.observation)
            val expected = mutableMapOf<FiberKey<Int>,UnaryWord>()
            for (q in states) for (word in all) {
                val key = table.replay(q,word)
                val counts = plan.observation.caps.map { (op,cap) -> minOf(cap,word.count { it==op }) }
                assertEquals(counts,key.observedCounts)
                val prev = expected[key]
                if (prev!=null) for (op in plan.allowedUnaryOperators) {
                    assertEquals(table.replay(q,prev.prepend(op)),table.replay(q,word.prepend(op)))
                }
                if (prev==null || word.length<prev.length || word.length==prev.length && word<prev) expected[key]=word
            }
            assertEquals(expected,table.entries.mapValues { it.value.word })
        }
    }

    @Test fun sampleQuotientDependsOnAllPositionsShapesEmptinessAndCounts() {
        val plain = problem(ops="F,G")
        val prefix = problem(ops="F,G",pos="0;1::1")
        val hard = problem("fact { $eqF }",ops="F,G")
        val goal = problem(ops="F,G",raw=maxF)
        fun catalog(p: Problem, on: Boolean) = MacroCompilationContext(p.instantiate(0),p.task.positiveExamples,
            p.task.negativeExamples,on).catalog
        repeat(3) {
            val one = catalog(plain,true)
            assertEquals(2,one.entries.size)
            assertTrue(one.unquotientedSize>one.entries.size)
            assertEquals(one.unquotientedSize,catalog(plain,false).entries.size)
            for (p in listOf(hard,prefix,goal)) {
                val words = catalog(p,true).entries.map { it.word.toString() }
                assertTrue("F" in words && "G" in words)
            }
            assertTrue("FF" in catalog(hard,true).entries.map { it.word.toString() })
            assertTrue("FFFFFF" in catalog(goal,true).entries.map { it.word.toString() })
        }
        val pos = LassoPositions(prefix.task.positiveExamples.single(),6)
        fun sem(op: UnaryOperator) = UnaryNormalizer.normalize(UnaryWord(op))
        assertTrue(pos.evaluate(sem(F),booleanArrayOf(false,true))[0])
        assertFalse(pos.evaluate(sem(G),booleanArrayOf(false,true))[0])
        val three = LassoPositions(problem(ops="X",pos="0;0;1::2").task.positiveExamples.single(),4)
        val input = booleanArrayOf(false,false,true)
        val shifted = three.evaluate(sem(X),input)
        assertEquals(input[0],shifted[0])
        assertNotEquals(input[1],shifted[1])
        assertNotEquals(three.semanticFunctionKey(sem(X)),three.semanticFunctionKey(SemanticType.IDENTITY))
        assertEquals(setOf("","!!"),catalog(problem(ops="!"),true).entries
            .filter { it.key.semanticType==SemanticType.IDENTITY }.map { it.word.toString() }.toSet())
        val absent = MacroCompilationContext(plain.instantiate(0), emptyList(),emptyList(),true).catalog
        assertEquals(absent.unquotientedSize,absent.entries.size)
    }

    @Test fun allOperatorComparatorBoundariesAndUnboundedLiterals() {
        val B = 3
        for (op in operators) for (cmp in listOf("=","<=",">=","<",">")) for (n in listOf(0,1,B,B+1)) {
            val task = problem("fact { ${count(op,cmp,n)} }","!,X,F,G,U,&,|,->",B)
            val c = task.counts.single()
            for (actual in 0..B) {
                val expected = when(cmp) {
                    "=" -> actual==n
                    "<=" -> actual<=n
                    ">=" -> actual>=n
                    "<" -> actual<n
                    else -> actual>n
                }
                assertEquals(expected,c.admits(actual))
                c.constant(B)?.let { assertEquals(expected,it) }
            }
        }
        val big = "9".repeat(500)
        for ((i,cmp) in listOf("=","<",">","<=",">=").withIndex()) {
            val task = problem("fact { ${count("F",cmp,big)} }","F",3)
            assertEquals(if (cmp in listOf("<","<=")) "OPTIMAL" else "UNSAT",solve(task,"big$i")["status"])
        }
    }

    @Test fun compositionAndAllInputReferencesAreChecked() {
        val variants = listOf(
            "one sig Until0 extends Until {} fact { root = Until0 and x0 in childrenOf[Until0] && $eqF }",
            "fact { $eqF /* local */ } -- reorder\nfact { x0 in childrenOf[Until9] root = Until9 }\none sig Until9 extends Until {}",
            "one sig Until12 extends Until{} fact{ $eqF\n root=Until12 // comment\n x0 in childrenOf[Until12] }")
        for ((j,text) in variants.withIndex()) {
            val p = problem(text,"F,U",4)
            val r = solve(p,"rewrite$j")
            assertEquals(listOf(4),r["objective"])
            assertEquals(r["objective"], TinyReferenceEnumerator.optimum(p,p.hi,work.resolve("ref$j"))?.vector)
        }
        for (text in listOf("fact { root in F some Unknown }", "one sig F0 extends F {}",
            "fact { x2 in childrenAndSelfOf[root] }","fact { root in G all n: Neg | n.l in Literal }",
            "one sig F0 extends F {} one sig F0 extends F {} fact { root=F0 }",
            "fact { root in G x8 in root.*(l+r) }", "fact { root in F and }",
            "fact { root in F and all n: F | some n.l and n.l in F }")) {
            assertFailsWith<IllegalArgumentException>(text) { problem(text,"F,G,U") }
        }
        assertFailsWith<IllegalArgumentException> { problem("fact { root = F0 }",raw="""{"optional":{"F0":"F"}}""") }
        assertFailsWith<IllegalArgumentException> { problem(raw="""{"objectives":[{"kind":"min-size"},{"kind":"min-size"}]}""") }
        val validContradiction = problem("fact { root in F root in G }","F,G",3)
        assertEquals("UNSAT",solve(validContradiction,"contradiction")["status"])
    }

    @Test fun twoPrivateChainsAndSharedNamedUnaryHaveDifferentAccounting() {
        val two = problem("fact { root in And no l & r $eqF ${count("And","=",1)} }","F,&",4)
        val shared = problem("""one sig And0 extends And {} one sig F12 extends F {}
            fact { root=And0 And0.l=F12 And0.r=F12 F12.l=x0 all n:DAGNode|lone n.~(l+r)
            ${count("F","=",1)} }""","F,&",4)
        for ((j,p) in listOf(two,shared).withIndex()) {
            for (engine in listOf("macro","atlas-b","tiny")) {
                val r = solve(p,"chains$j-$engine",engine)
                assertEquals(listOf(4-j),r["objective"])
            }
        }
        // NNF forces two distinct, private uses of the same Neg fiber into x0.
        val parallel = problem("fact { root in And no l & r all n: Neg | n.l in Literal } "+
            "fact { ${count("Neg","=",2)} }","!,&",4,pos="0::0",neg="1::0")
        for (engine in listOf("macro","atlas-b","tiny")) {
            val r = solve(parallel,"private-$engine",engine)
            assertEquals(listOf(4),r["objective"])
            assertEquals(2,(r["counts"] as Map<*,*>)["Neg"])
        }
        val triple = problem("fact { ${count("F",">=",3)} }","F",4)
        assertEquals(listOf(4),solve(triple,"root-prefix")["objective"])
    }

    @Test fun secondRoundAndHigherPriorityFailuresAreNeverProofs() {
        val p = ProblemCompiler.read(File("examples/extensions/C15.json"))
        val timeout = Search.run(p,"adaptive",null,work.resolve("timeout"),Deadline(60000)) { r ->
            if (r.k==1) throw Incomplete(Status.TIMEOUT,"fault at b=1")
            OrderedEnumeration(r).solve()
        }
        assertEquals("TIMEOUT",timeout["status"])
        assertNull(timeout["certificate"])
        val witness = OrderedEnumeration(Round(p,1,work.resolve("partial"),Deadline(60000))).solve().witness!!
        for (fault in listOf(Status.UNKNOWN,Status.VERIFICATION_FAILED,Status.TIMEOUT)) {
            val r = Search.run(p,"adaptive",null,work.resolve(fault.name),Deadline(60000)) { rr ->
                if (rr.k==0) Fixed(Status.UNSAT)
                else if (fault==Status.TIMEOUT && rr.k==1) Fixed(Status.OPTIMAL,witness)
                else solveFixedLex(rr) { _,bound ->
                    if (fault==Status.UNKNOWN && bound==null) Decision.Yes(witness)
                    else throw Incomplete(fault,if (bound!=null) "higher-priority probe" else "aborted decode or later round")
                }
            }
            assertEquals(fault.name,r["status"])
            assertNull(r["certificate"])
            assertNull(r["objective"])
        }
        val bad = Search.run(p,"adaptive",null,work.resolve("nonmono"),Deadline(60000)) { r ->
            if (r.k==1) Fixed(Status.OPTIMAL,witness) else Fixed(Status.UNSAT)
        }
        assertEquals("ERROR",bad["status"])
        var time = 0L
        val clock = Deadline(10) { time }
        val expired = Search.run(p,"adaptive",null,work.resolve("spent"),clock) {
            time+=6000000L
            OrderedEnumeration(it).solve()
        }
        assertEquals("TIMEOUT",expired["status"])
    }

    @Test fun tamperedOrderedWitnessAndClaimsFailClosed() {
        val p = ProblemCompiler.read(File("examples/extensions/C02.json"))
        val w = OrderedEnumeration(Round(p,2,work.resolve("baseline"),Deadline(60000))).solve().witness!!
        val root = w.dag.node(w.dag.root) as BinaryNode
        fun altered(replacement: BinaryNode): Expanded {
            val nodes = w.dag.nodes.values.filter { it!=root }+replacement
            return Expanded(p,FormulaDag(replacement.id,nodes))
        }
        assertFails { altered(root.copy(left=root.right,right=root.left)).verify(2,w.vector) }
        assertFails { altered(root.copy(id=NodeId("Until77"))).verify(2,w.vector) }
        assertFails { w.verify(2,w.vector.map { it+1 }) }
    }

    @Test fun originalAndAdaptedPlansParseWithoutSolving() {
        val rows=File("datasets/benchmark/manifest.csv").readLines().drop(1)
        assertEquals(623,rows.size)
        for (line in rows) for (suite in listOf("benchmark","original")) {
            val fields=line.split(',')
            val path=File("datasets/$suite/${fields[0]}")
            val task=TaskParser.parseTask(path.readText())
            val p=RecognizedConstraintAnalyzer.compile(task)
            assertEquals(fields[3].toInt(),p.B,path.path)
            assertIs<MacroTaskAnalysis.Supported>(RecognizedConstraintAnalyzer.analyze(task,fields[4].toInt()),path.path)
        }
    }
}
