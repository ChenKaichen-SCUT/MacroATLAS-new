package cmu.s3d.ltl.macro.search

import cmu.s3d.ltl.extensions.*
import cmu.s3d.ltl.macro.dag.*
import java.io.File

/** A pure interpretation adapter. No solver or expected truth values in the input. */
object RoundTwoGraphs {
    @JvmStatic fun main(args:Array<String>) {
        val rows=json.readTree(File(args[0]))
        val result=rows.map { row ->
            val p=ProblemCompiler.read(File(row["request"].asText()))
            val g=row["graph"]
            val names=row["bindings"].fields().asSequence().associate { it.value.asInt() to it.key }
            val ids=(0 until g.size()).map { NodeId(names[it] ?: "anon/$it") }
            val graph=FormulaDag(ids.last(),g.mapIndexed { i,n ->
                node(ids[i],n[0].asText(),n.drop(1).map { ids[it.asInt()] })
            })
            val w=Expanded(p,graph)
            mapOf("name" to row["name"].asText(),"structure" to w.structural(p.hi),"sample" to w.samples(),
                "vector" to w.vector,"syntax" to p.syntax,"clauses" to p.analysis()["clauses"])
        }
        File(args[1]).record(result)
    }
}
