package cmu.s3d.ltl.extensions

import cmu.s3d.ltl.experiment.MatchedDecisions
import cmu.s3d.ltl.macro.search.MacroDecisions
import cmu.s3d.ltl.macro.search.MacroSession
import com.fasterxml.jackson.core.JsonProcessingException
import java.io.File
import kotlin.system.exitProcess

object ExtensionSolver {
    fun solve(p: Problem, engine: String, mode: String, b: Int?, sample: Boolean,
              output: File, deadline: Deadline, reuse:String?=null, stop:String?=null,
              hook:(String)->Unit={}): ResultMap {
        require(if(mode=="guided") engine=="macro" else reuse==null && stop==null)
        val opts=SearchOptions(reuse ?: if (mode=="guided") "both" else "off",
            stop ?: if (mode=="guided") "enhanced" else "classic",sample,
            if(engine=="tiny") "ENUMERATION" else "ALLOY_DECISION",hook)
        val session=MacroSession(p,sample)
        require(engine in setOf("macro","atlas-b","tiny") && (!sample || engine=="macro"))
        output.mkdirs()
        return Search.run(p,mode,b,output,deadline,opts) { r ->
            when(engine) {
                "macro" -> MacroDecisions(r,sample,session).solve()
                "atlas-b" -> MatchedDecisions(r).solve()
                else -> OrderedEnumeration(r).solve()
            }
        }
    }
}

object ExtensionMain {
    @JvmStatic fun main(args: Array<String>) {
        cmu.s3d.ltl.extensions.ReleaseEntry.dispatch(args)
        val (request,engine,mode,rawB,quotient,timeout,out) = args.toList().let {
            Arguments(it[0],it[1],it[2],it[3],it[4],it[5],it[6])
        }
        val started=System.nanoTime()
        val deadline = Deadline(timeout.toLong())
        val dir = File(out).apply { mkdirs() }
        fun failure(status: Status, e: Exception) = mapOf("status" to status.name,
            "diagnostic" to (e.message ?: e.toString()),"dag" to null,"objective" to null,"bindings" to emptyMap<String,Int>())
        var parsing = true
        val result = try {
            val p = ProblemCompiler.read(File(request))
            val b = rawB.takeUnless { it=="-" }?.toInt()
            require(args.size in 7..9 && quotient in setOf("on","off") && (engine=="macro" || quotient=="off"))
            require(if (mode=="guided") engine=="macro" && b==null else args.size==7)
            parsing = false
            ExtensionSolver.solve(p,engine,mode,b,quotient=="on",dir,deadline,args.getOrNull(7),args.getOrNull(8))
        } catch (e: Unsupported) { failure(Status.UNSUPPORTED,e) }
        catch (e: Incomplete) { failure(e.status,e) }
        catch (e: Exception) {
            e.printStackTrace()
            failure(if (parsing && (e is IllegalArgumentException || e is JsonProcessingException))
                Status.INVALID_INPUT else Status.ERROR,e)
        }
        val unit=if(engine=="tiny") "ENUMERATION" else "ALLOY_DECISION"
        dir.resolve("engine.json").record(aggregate(emptyList(),unit,0)+mapOf("certificate" to null,"verified" to false)+
            result+("totalMs" to (System.nanoTime()-started)/1000000))
        if (result["status"] !in setOf("OPTIMAL","UNSAT","UNSUPPORTED","INVALID_INPUT")) exitProcess(1)
    }
    private data class Arguments(val request:String,val engine:String,val search:String,val b:String,
                                 val sample:String,val timeout:String,val path:String)
}
