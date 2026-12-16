package cmu.s3d.ltl.macro.search

import cmu.s3d.ltl.extensions.*
import cmu.s3d.ltl.macro.dag.*
import cmu.s3d.ltl.macro.fiber.*
import cmu.s3d.ltl.macro.unary.*
import cmu.s3d.ltl.macro.unary.UnaryOperator.*
import cmu.s3d.ltl.samples2ltl.TaskParser
import org.junit.jupiter.api.Test
import kotlin.test.*

class RoundThreeTest {
    private fun compile(body:String) = ProblemCompiler(TaskParser.parseTask(
        "1::0\n---\n0::0\n---\n!,X,F,G,&,|,->,U\n---\n[4]\n---\n\n---\nfact { $body }"),5).compile()

    @Test fun eachDeletionReallyMergesOppositeTruthValuesAtBothLayers() {
        fun contrast(id:String, source:String, a:UnaryWord,b:UnaryWord,omit:(FiberKey<Int>)->FiberKey<Int>) {
            val p=compile(source)
            val plan=p.instantiate(0)
            val q=plan.automaton.literalState("x0")
            val table=FiberTable(plan.automaton,listOf(q),p.B,plan.allowedUnaryOperators,p.observation)
            fun valid(w:UnaryWord):Boolean {
                val nodes=mutableListOf<FormulaNode>(LiteralNode(NodeId("leaf"),"x0"))
                for(op in w.operators.reversed()) nodes.add(UnaryNode(NodeId("n"+nodes.size),op,nodes.last().id))
                return Expanded(p,FormulaDag(nodes.last().id,nodes)).structural(0)
            }
            assertNotEquals(valid(a),valid(b))
            val u=table.replay(q,a)
            val v=table.replay(q,b)
            assertNotEquals(u,v)
            assertEquals(omit(u),omit(v)) // remove exactly the tested coordinate
            val pos=LassoPositions(p.task.positiveExamples.single(),p.B)
            fun sample(key:FiberKey<Int>)=listOf(key.qIn,key.qOut,key.nonEmpty,key.observedCounts,key.first,
                pos.semanticFunctionKey(key.semanticType))
            assertNotEquals(sample(u),sample(v))
            assertEquals(sample(omit(u)),sample(omit(v)))
            val catalog=FiberCatalog(ConstraintStateRegistry(plan),listOf(pos))
            for (key in listOf(u,v)) assertEquals(1,catalog.entries.count { sample(it.key)==sample(key) })
            println("deletion=$id globalCollision=true sampleCollision=true words=$a,$b structural=${valid(a)},${valid(b)}")
        }
        contrast("presence","all t: Neg | root in G",UnaryWord(F),UnaryWord(F,NOT,NOT)) {
            it.copy(observedCounts=emptyList())
        }
        contrast("outer","all t: F | root in F",UnaryWord(G,F),UnaryWord(F,G,F)) { it.copy(first=null) }
        contrast("threshold","all t: F | #(F & childrenAndSelfOf[root]) = 2",UnaryWord(F),UnaryWord(F,F)) {
            it.copy(observedCounts=it.observedCounts.map { n -> minOf(1,n) })
        }
    }

    @Test fun allObservedWordsHaveShortestRepresentatives() {
        val p=compile("all f:F | root in G and #(X & childrenAndSelfOf[root]) <= 1 all g:G | root in X")
        val plan=p.instantiate(0)
        val q=plan.automaton.literalState("x0")
        val table=FiberTable(plan.automaton,listOf(q),p.B,p.unary,p.observation)
        val pos=LassoPositions(p.task.positiveExamples.single(),p.B)
        fun sample(k:FiberKey<Int>)=listOf(k.qIn,k.qOut,k.nonEmpty,k.first,k.observedCounts,pos.semanticFunctionKey(k.semanticType))
        val all=mutableListOf<UnaryWord>()
        fun visit(w:UnaryWord) {
            all.add(w)
            if(w.length<5) for(op in p.unary) visit(w.prepend(op))
        }
        visit(UnaryWord.EMPTY)
        val keys=all.associateWith { w ->
            val counts=p.observation.caps.map { (op,cap) -> minOf(cap,w.count { it==op }) }
            val key=FiberKey(q,UnaryNormalizer.normalize(w),w.length!=0,q,counts,w.operators.firstOrNull())
            assertEquals(key,table.replay(q,w))
            key
        }
        val ordering=compareBy<UnaryWord>({it.length},{it})
        assertEquals(keys.keys.groupBy { keys.getValue(it) }.mapValues { it.value.minWith(ordering) },
            table.entries.mapValues { it.value.word })
        assertEquals(keys.keys.groupBy { sample(keys.getValue(it)) }.mapValues { it.value.minWith(ordering) },
            FiberCatalog(ConstraintStateRegistry(plan),listOf(pos)).entries.associate { sample(it.key) to it.word })
    }

    @Test fun bindingScopeAndRejection() {
        val p=compile("(all item: DAGNode - Literal | (root in F and lone item.~(l+r))) && (all item: X | root in G)")
        assertEquals(listOf(Domain.NonLiteral,Domain.X),p.guards.map { it.domain })
        assertEquals(2,p.guards.map { it.binderId }.distinct().size)
        assertFalse(p.clauses.any { it.rule==Rule.NNF })
        assertEquals(setOf("X"),p.activationLabels)
        for (expr in listOf("all root: Neg | root in F","all a: F | all b: X | root in G",
            "all f: F | root in G root.l in Imply root.l.r in F",
            "all n: Or | no childrenOf[n] & And","all t: Neg | t.l in F"))
            assertFailsWith<Unsupported> { compile(expr) }
    }
}
