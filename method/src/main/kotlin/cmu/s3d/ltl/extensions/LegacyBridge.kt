package cmu.s3d.ltl.extensions

import cmu.s3d.ltl.experiment.MatchedDecisions
import cmu.s3d.ltl.macro.search.*
import java.io.File
import java.nio.file.Files

/** Compatibility adapters never infer a decision from the absence of a DAG. */
object LegacyBridge {
    fun model(p: Problem, engine: String, b: Int, scope: Int = p.B): String {
        require(scope in 1..p.B)
        val r = Round(p,b,Files.createTempDirectory("macro-model").toFile(),Deadline(Long.MAX_VALUE))
        val decision = if (engine=="atlas-b") MatchedDecisions(r) else MacroDecisions(r,true)
        return decision.decisionModel() + "\nfact { score${p.goals.lastIndex} <= $scope }\n"
    }

    fun solve(p: Problem, engine: String, b: Int?, mode: String, directory: File?, sample: Boolean,
              printModel: Boolean = false, reuse:String?=null, stop:String?=null,
              deadline:Deadline=Deadline(Long.MAX_VALUE)): MacroSolveResult {
        require(if(mode=="guided") engine=="macro" else reuse==null && stop==null)
        val options=SearchOptions(reuse ?: if(mode=="guided") "both" else "off",
            stop ?: if(mode=="guided") "enhanced" else "classic",sample,
            if(engine=="tiny") "ENUMERATION" else "ALLOY_DECISION")
        val session=MacroSession(p,sample)
        val dir = directory ?: Files.createTempDirectory("macro-bounded").toFile()
        val started = System.nanoTime()
        dir.mkdirs()
        var answer: Fixed? = null
        var assignment: MacroAssignment? = null
        val result = Search.run(p,mode,b,dir,deadline,options) { r ->
            val solver = if (engine=="macro") MacroDecisions(r,sample,session) else null
            val fixed = when {
                solver!=null -> solver.solve()
                engine=="atlas-b" -> MatchedDecisions(r).solve()
                engine=="tiny" -> OrderedEnumeration(r).solve()
                else -> error("Unknown engine $engine")
            }
            if (printModel) r.dir.resolve("query-0.als").takeIf { it.exists() }?.let { println(it.readText()) }
            answer = fixed
            assignment = solver?.assignment
            fixed
        }
        val status = result.getValue("status").toString()
        val data = result+mapOf("engine" to engine,"search" to mode,"fallback" to false,"solverStatus" to status)
        dir.resolve("result.json").record(data)
        dir.resolve("observations.json").record(p.analysis())
        if (status!="OPTIMAL" && status!="UNSAT") throw Incomplete(Status.valueOf(status),result["diagnostic"].toString())
        val w = answer?.witness
        val summary = linkedMapOf<String,Any>(
            "solverMode" to engine.uppercase().replace('-','_'),"solverStatus" to status,
            "domain" to result["domain"]!!,"certificate" to result["certificate"]!!,"fallbackUsed" to false,
            "objectiveKind" to p.goals.joinToString(",") { it.kind },
            "objectivePrimary" to (w?.vector?.takeIf { it.size>1 }?.first() ?: 0),
            "objectiveSecondary" to (w?.dag?.size() ?: 0),
            "objectiveValue" to (w?.vector?.toString() ?: "none"),"binaryBudget" to (result["b"] ?: "STATIC"),
            "requestedBinaries" to (b ?: "AUTO"),
            "nodeBudget" to p.B,"binaryNodeCount" to (w?.binaryUsed ?: 0),"expandedNodeCount" to (w?.dag?.size() ?: 0),
            "strategy" to (result["strategy"] ?: "EXHAUSTIVE"),"solverSec" to (System.nanoTime()-started)/1e9)
        val out = MacroSolveResult(w?.dag,assignment,summary)
        dir.resolve("solver-summary.json").record(summary)
        dir.resolve("verification.json").record(mapOf("status" to if(status=="OPTIMAL") "PASSED" else "NOT_APPLICABLE_UNSAT"))
        dir.resolve("reconstructed_formula.txt").writeText(out.formula+"\n")
        return out
    }
}
