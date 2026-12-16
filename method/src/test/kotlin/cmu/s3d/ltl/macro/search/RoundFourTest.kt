package cmu.s3d.ltl.macro.search

import cmu.s3d.ltl.extensions.*
import cmu.s3d.ltl.macro.constraint.BinaryOperator
import cmu.s3d.ltl.macro.fiber.*
import cmu.s3d.ltl.macro.unary.*
import cmu.s3d.ltl.macro.unary.UnaryOperator.*
import cmu.s3d.ltl.samples2ltl.TaskParser
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import java.io.File
import kotlin.test.*

class RoundFourTest {
    @TempDir lateinit var work:File
    private val holes="childrenAndSelfOf[root.l.l] + childrenAndSelfOf[root.l.r.l]"
    private val body="childrenAndSelfOf[root.l]"
    private val prop="v in (Literal + Neg + And + Or + Imply)"
    private fun problem(text:String,ops:String="!,X,F,G,&,|,->,U",goal:String?=null) =
        ProblemCompiler(TaskParser.parseTask("1::0\n---\n0::0\n---\n$ops\n---\n[3]\n---\n\n---\nfact { $text }"),4)
            .compile(goal?.let { json.readTree(it) })

    @Test fun observationDeletionAndRepresentativeCoverage() {
        fun checkKeys(p:Problem,first:UnaryWord,second:UnaryWord,bit:String) {
            val plan=p.instantiate(1)
            val registry=ConstraintStateRegistry(plan)
            val table=FiberTable(plan.automaton,registry.states,4,p.unary,p.observation)
            val pos=LassoPositions(p.task.positiveExamples.single(),4)
            val q=plan.automaton.literalState("x0")
            val a=table.replay(q,first)
            val b=table.replay(q,second)
            assertNotEquals(bit in plan.automaton.output(a.qOut),bit in plan.automaton.output(b.qOut))
            fun project(key:FiberKey<Int>,sample:Boolean,erase:Boolean) = listOf(
                key.qIn, if(erase) null else key.qOut, key.first,key.nonEmpty,key.observedCounts,
                if(sample) pos.semanticFunctionKey(key.semanticType) else key.semanticType)
            for(sample in listOf(false,true)) {
                assertNotEquals(project(a,sample,false),project(b,sample,false))
                assertEquals(project(a,sample,true),project(b,sample,true))
                val catalog=FiberCatalog(registry,if(sample) listOf(pos) else emptyList())
                val best=mutableMapOf<List<Any?>,UnaryWord>()
                for(input in registry.states) {
                    fun enumerate(w:UnaryWord) {
                        val k=project(table.replay(input,w),sample,false)
                        val prev=best[k]
                        if(prev==null || prev.length>w.length || prev.length==w.length && w<prev) best[k]=w
                        if(w.length<4) p.unary.forEach { enumerate(w.prepend(it)) }
                    }
                    enumerate(UnaryWord.EMPTY)
                }
                assertEquals(best,catalog.entries.associate { project(it.key,sample,false) to it.word })
                println("projection=$bit sample=$sample collision=true minimal=${best.size}")
            }
        }
        checkKeys(problem("all v: $holes | #(F & childrenAndSelfOf[root]) = 0"),UnaryWord(F),UnaryWord(F,F),"d")
        checkKeys(problem("all v: $holes | $prop"),UnaryWord(G,F),UnaryWord(G,F,F),"h")
    }

    @Test fun rightHoleAndOrderedPorts() {
        val p=problem("all v: $holes | $prop")
        val a=p.instantiate(1).automaton
        val x=a.literalState("x0")
        fun right(op:UnaryOperator)=a.unaryState(G,a.binaryState(BinaryOperator.IMPLIES,x,
            a.unaryState(F,a.unaryState(op,x))))
        val bad=a.output(right(G))
        val good=a.output(right(NOT))
        assertFalse("h" in bad)
        assertTrue("h" in good)
        assertEquals(good-"h",bad-"h")
        val t=problem("all v: $holes | root in G").instantiate(1).automaton
        val leaf=t.literalState("x0")
        val f=t.unaryState(F,leaf)
        assertTrue("d" in t.output(t.binaryState(BinaryOperator.UNTIL,f,leaf)))
        assertFalse("d" in t.output(t.binaryState(BinaryOperator.UNTIL,leaf,f)))
        println("right hole deletion conflates D07/D08. Ordered Until separates d.")
    }

    @Test fun typedRouteAndRootedActivation() {
        val p=problem("all v: $body | $prop")
        val a=assertIs<MacroTaskAnalysis.Supported>(RecognizedConstraintAnalyzer.analyze(p.task,1))
        assertNotNull(a.plan.extension)
        assertFalse("A:GlobalBody" in p.necessary)
        val proof=problem("root in G root.l in Imply root.l.r in F all v: $holes | root in G")
        assertTrue("A:ResponseHoles" in proof.necessary)
        val d=proof.derivations.associateBy { it.id }
        d.values.forEach { step -> step.parents.forEach { assertTrue(d.getValue(it).layer<step.layer) } }
        assertFalse("A:ResponseHoles" in problem("root in G all v: $holes | root in G").necessary)
        assertTrue("A:GlobalBody" in problem("root in F all v: $body | root in G").necessary)
    }

    @Test fun interruptsAndIsolation() {
        val p=problem("all v: $body | root in F","F,U",
            """{"objectives":[{"kind":"max-count","op":"Until"},{"kind":"min-size"}]}""")
        val q=problem("all v: $holes | root in F","F,U")
        val dir=System.getenv("ROUND4_FAULTS")?.let { File(it) } ?: work
        assertFailsWith<IllegalArgumentException> {
            MacroSession(p,true).view(Round(q,0,dir.resolve("foreign"),Deadline(10000)))
        }
        for(stage in listOf("delta","before_decode","before_lock","before_dispatch")) {
            val dst=dir.resolve(stage)
            val out=ExtensionSolver.solve(p,"macro","guided",null,true,dst,Deadline(60000)) {
                if(it==stage) when(stage) {
                    "before_dispatch" -> throw Incomplete(Status.TIMEOUT,stage)
                    "before_decode" -> throw Incomplete(Status.VERIFICATION_FAILED,stage)
                    "before_lock" -> throw IllegalStateException("injected backend failure")
                    else -> throw Incomplete(Status.UNKNOWN,stage)
                }
            }
            assertEquals(mapOf("delta" to "UNKNOWN","before_lock" to "ERROR",
                "before_dispatch" to "TIMEOUT","before_decode" to "VERIFICATION_FAILED")[stage],out["status"])
            assertNull(out["certificate"])
            assertNull(out["objective"])
            assertNull(out["dag"])
            assertFalse(dst.resolve("bound-proof.json").exists())
            dst.resolve("result.json").record(out)
        }
    }
}
