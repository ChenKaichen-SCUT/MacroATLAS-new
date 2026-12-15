package cmu.s3d.ltl.extensions

import cmu.s3d.ltl.experiment.MatchedDecisions
import cmu.s3d.ltl.macro.search.MacroDecisions
import com.fasterxml.jackson.core.JsonProcessingException
import java.io.File
import kotlin.system.exitProcess

object ExtensionSolver {
    fun solve(p: Problem, engine: String, mode: String, b: Int?, sample: Boolean,
              output: File, deadline: Deadline): ResultMap {
        require(engine in setOf("macro","atlas-b","tiny") && (!sample || engine=="macro"))
        output.mkdirs()
        output.resolve("analysis.json").record(p.analysis())
        return Search.run(p,mode,b,output,deadline) { r ->
            when(engine) {
                "macro" -> MacroDecisions(r,sample).solve()
                "atlas-b" -> MatchedDecisions(r).solve()
                else -> OrderedEnumeration(r).solve()
            }
        }
    }
}

object ExtensionMain {
    @JvmStatic fun main(args: Array<String>) {
        val (request,engine,mode,rawB,quotient,timeout,out) = args.toList().let {
            Arguments(it[0],it[1],it[2],it[3],it[4],it[5],it[6])
        }
        val deadline = Deadline(timeout.toLong())
        val dir = File(out).apply { mkdirs() }
        fun failure(status: Status, e: Exception) = mapOf("status" to status.name,
            "diagnostic" to (e.message ?: e.toString()),"dag" to null,"objective" to null,"bindings" to emptyMap<String,Int>())
        var parsing = true
        val result = try {
            val p = ProblemCompiler.read(File(request))
            val b = rawB.takeUnless { it=="-" }?.toInt()
            parsing = false
            ExtensionSolver.solve(p,engine,mode,b,quotient=="on",dir,deadline)
        } catch (e: Unsupported) { failure(Status.UNSUPPORTED,e) }
        catch (e: Incomplete) { failure(e.status,e) }
        catch (e: Exception) {
            e.printStackTrace()
            failure(if (parsing && (e is IllegalArgumentException || e is JsonProcessingException))
                Status.INVALID_INPUT else Status.ERROR,e)
        }
        dir.resolve("engine.json").record(result)
        if (result["status"] !in setOf("OPTIMAL","UNSAT","UNSUPPORTED","INVALID_INPUT")) exitProcess(1)
    }
    private data class Arguments(val request:String,val engine:String,val search:String,val b:String,
                                 val sample:String,val timeout:String,val path:String)
}
