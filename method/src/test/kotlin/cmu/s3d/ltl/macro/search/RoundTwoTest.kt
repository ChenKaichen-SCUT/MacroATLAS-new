package cmu.s3d.ltl.macro.search

import cmu.s3d.ltl.extensions.*
import cmu.s3d.ltl.samples2ltl.TaskParser
import cmu.s3d.ltl.macro.unary.*
import cmu.s3d.ltl.macro.unary.UnaryOperator.*
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import java.io.File
import kotlin.test.*

class RoundTwoTest {
    @TempDir lateinit var work: File
    private fun task(fact: String, B:Int=1, ops:String="!,F", pos:String="1::0", neg:String="0::0", raw:String="{}"): Problem {
        val t = TaskParser.parseTask("$pos\n---\n$neg\n---\n$ops\n---\n[${B-1}]\n---\n\n---\n$fact")
        return ProblemCompiler(t,B).compile(json.readTree(raw))
    }
    @Test fun emptyNegScope() {
        for ((i,body) in listOf("all n: Neg | n.l in Literal and root in F",
            "all n: Neg | n.l in Literal } fact { root in F",
            "(all v: Neg | v.l in Literal) && root in F",
            "all v: Neg | (v.l in Literal /* } */ && (root in F))").withIndex()) {
            val answer = ExtensionSolver.solve(task("fact { $body }"),"macro","full",null,true,
                work.resolve("scope$i"),Deadline(90000))
            assertEquals(if (i==0 || i==3) "OPTIMAL" else "UNSAT", answer["status"].toString())
        }
    }

    @Test fun quotientMustObserveFirstAndThresholdEvenOnConstantSamples() {
        val fact="fact { all z: Neg | z.l in Literal and root in F and #(F & childrenAndSelfOf[root]) = 2 }"
        val p=task(fact,5,"!,F,G","0::0","1::0")
        assertEquals(mapOf(NOT to 1,F to 3),p.observation.caps)
        assertTrue(p.counts.isEmpty())
        val plan=p.instantiate(0)
        val q=plan.automaton.literalState("x0")
        val table=cmu.s3d.ltl.macro.fiber.FiberTable(plan.automaton,listOf(q),5,plan.allowedUnaryOperators,p.observation)
        for (enabled in listOf(true,false)) {
            val c=MacroCompilationContext(plan,p.task.positiveExamples,p.task.negativeExamples,enabled)
            fun find(vararg ops: UnaryOperator):Int {
                val key=table.replay(q,UnaryWord(*ops))
                return c.catalog.entries.first { e ->
                    e.key.copy(semanticType=key.semanticType)==key &&
                    c.positions.all { it.semanticFunctionKey(e.key.semanticType)==it.semanticFunctionKey(key.semanticType) }
                }.id
            }
            // Singleton lassos collapse G and F. A leading F, the Neg bit
            // and one vs two F nodes are nevertheless independently observable.
            assertNotEquals(find(F,G,NOT),find(G,F,NOT))
            assertNotEquals(find(F,NOT),find(F,F,NOT))
            assertNotEquals(find(F),find(F,NOT,NOT))
            assertEquals(listOf(4),ExtensionSolver.solve(p,"macro","full",null,enabled,
                work.resolve("q-$enabled"),Deadline(90000))["objective"])
        }
    }

    @Test fun cacheBelongsToOneRequestAndOnlyViewsDependOnB() {
        val tasks=listOf(task("",4,"!,F,U"),task("",4,"!,F,U","0::0","1::0"),
            task("",5,"!,F,U"),task("fact { #(F & childrenAndSelfOf[root]) = 2 }",4,"!,F,U"),
            task("",4,"!,F,U","0,1::0","1,0::0"),
            task("",4,"!,F,U",raw="""{"objectives":[{"kind":"max-count","op":"F"},{"kind":"min-size"}]}"""))
        val summaries=mutableSetOf<Any?>()
        for (on in listOf(true,false)) for ((i,p) in tasks.withIndex()) {
            val state=RequestState(SearchOptions("catalog",sample=on))
            fun round(k:Int,a:Problem=p)=Round(a,k,work.resolve("cache-$on-$i-$k"),Deadline(10000),state)
            val owner=MacroSession(p,on)
            val first=round(0)
            val a=owner.view(first)
            val b=owner.view(round(2))
            assertSame(a.data,b.data)
            assertNotSame(a.plan,b.plan)
            assertEquals(2,b.plan.binaryBudget)
            assertTrue(a.plan.anchorSlotBudget < b.plan.anchorSlotBudget)
            assertEquals(1,state.hits)
            assertEquals(1,state.builds)
            assertTrue(summaries.add(first.info["catalogSha256"]))
            assertNotSame(a.data,MacroSession(p,on).view(round(0)).data)
            assertFailsWith<IllegalArgumentException> { owner.view(round(0,tasks[(i+1)%tasks.size])) }
        }
    }

    @Test fun faultsAreChargedAtBackendEntryAndCannotCertify() {
        val p=task("fact { root in And }",4,"&",raw="""{"objectives":[{"kind":"max-count","op":"And"},{"kind":"min-size"}]}""")
        for (stage in listOf("before_dispatch","before_decode","second_round","before_lock","delta")) {
            val dir=work.resolve(stage)
            val r=ExtensionSolver.solve(p,"macro","guided",null,true,dir,Deadline(120000)) {
                if(it==stage) throw Incomplete(if(it=="before_decode") Status.VERIFICATION_FAILED else Status.UNKNOWN,stage)
            }
            assertEquals(if(stage=="before_decode") "VERIFICATION_FAILED" else "UNKNOWN",r["status"])
            for (key in listOf("dag","objective","certificate")) assertNull(r[key])
            assertEquals(false,r["verified"])
            val records=dir.walk().filter { it.name=="queries.jsonl" }.flatMap { it.readLines().asSequence() }
                .map { json.readTree(it) }.sortedBy { it["callId"].asInt() }.toList()
            assertEquals(records.size.toLong(),r["totalSolverCalls"])
            assertEquals((1..records.size).toList(),records.map { it["callId"].asInt() })
            assertEquals(stage=="before_dispatch",records.isEmpty())
            if (stage=="before_decode") assertEquals("SAT",records.single()["backendStatus"].asText())
            if (stage=="delta") assertEquals("DELTA",records.last()["kind"].asText())
            if (stage=="second_round") assertEquals(2,(r["rounds"] as List<*>).size)
            println("fault=$stage calls=${records.size} outcome=${r["status"]} certificate=${r["certificate"]}")
            val root=System.getenv("ROUND2_FAULTS") ?: continue
            dir.resolve("result.json").record(r)
            check(dir.copyRecursively(File(root,"jvm-$stage")))
        }
    }
}
