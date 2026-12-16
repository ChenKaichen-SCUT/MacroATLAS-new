package cmu.s3d.ltl.extensions

import java.io.File

enum class Status { OPTIMAL, UNSAT, UNSUPPORTED, INVALID_INPUT, TIMEOUT, UNKNOWN, ERROR, VERIFICATION_FAILED }
class Incomplete(val status: Status, detail: String): RuntimeException(detail) {
    init { require(status !in listOf(Status.OPTIMAL,Status.UNSAT)) }
}
class Deadline(private val millis: Long, private val now: () -> Long = System::nanoTime) {
    private val start = now()
    fun check() {
        if ((now()-start)/1000000 >= millis || Thread.currentThread().isInterrupted)
            throw Incomplete(Status.TIMEOUT,"request deadline expired")
    }
}
data class Fixed(val status: Status, val witness: Expanded? = null, val proof: List<Any> = emptyList()) {
    init { require((status == Status.OPTIMAL) == (witness != null)) }
}
typealias ResultMap = Map<String,Any?>

class SearchOptions(val reuse: String="off", val stopRule: String="classic",
                    val sample: Boolean=true, val unit: String="ALLOY_DECISION",
                    val hook: (String)->Unit = {}) {
    fun validate(mode:String) {
        require(reuse in setOf("off","both","delta","catalog") && stopRule in setOf("enhanced","classic"))
        require(mode=="guided" || reuse=="off" && stopRule=="classic")
    }
}
class RequestState(val options: SearchOptions) {
    var calls=0
    var builds=0
    var hits=0
    var deltas=0
    var prepareNanos=0L
    var previous: Expanded?=null
    var origin:Int?=null
    fun stats()=mapOf("catalogBuilds" to builds,"catalogHits" to hits,"deltaProbes" to deltas,
                      "prepareNanos" to prepareNanos)
}
class Round(val p: Problem, val k: Int, val dir: File, val deadline: Deadline,
            val state: RequestState=RequestState(SearchOptions())) {
    val info = linkedMapOf<String,Any>("B" to p.B,"b" to k,"costScope" to p.B,"slotCount" to p.B,
        "callUnit" to state.options.unit,"backend" to "not entered")
    var calls=0
        private set
    var solverNs=0L
        private set
    var verifyNs=0L
        private set
    init { dir.mkdirs() }
    fun <T> verified(f:()->T):T {
        val begin=System.nanoTime()
        try { return f() } finally { verifyNs+=System.nanoTime()-begin }
    }
    private fun log(name:String,data:ResultMap) {
        dir.resolve("$name.jsonl").appendText(json.writeValueAsString(data)+"\n")
    }

    /** Compilation and model persistence precede this boundary. Each dispatch
     * has one final ledger row even on UNKNOWN, interruption or failed decoding. */
    fun <T> dispatch(meta:ResultMap, invoke:()->T, raw:(T)->String, decode:(T)->Expanded?,
                     counters:()->ResultMap = { emptyMap() }):Expanded? {
        val row=meta.toMutableMap()
        row.putAll(mapOf("callId" to state.calls+1,"b" to k,"status" to "ERROR","objective" to null,"witness" to null))
        state.options.hook("before_dispatch")
        deadline.check()
        log("events",row+("event" to "START"))
        calls++
        state.calls++
        if (row["kind"]=="DELTA") state.deltas++
        try {
            val begin=System.nanoTime()
            val answer=try { invoke() } finally { solverNs+=System.nanoTime()-begin }
            row["backendStatus"]=raw(answer)
            log("events",row+("event" to "RETURN"))
            if (row["kind"]=="DELTA") state.options.hook("delta")
            val w=verified {
                if (row["backendStatus"]=="SAT") state.options.hook("before_decode")
                decode(answer)
            }
            row["objective"]=w?.vector
            row["witness"]=w?.output()
            row["status"]=row["backendStatus"]
            return w
        } catch(e: Exception) {
            row["status"]=(e as? Incomplete)?.status?.name ?: "ERROR"
            row["diagnostic"]=e.toString()
            throw e
        } finally {
            log("queries",row+counters())
        }
    }
}

fun aggregate(rounds:List<ResultMap>,unit:String,totalMs:Long):ResultMap {
    fun sum(key:String)=rounds.sumOf { (it.getValue(key) as Number).toLong() }
    return mapOf("metricsVersion" to 2,"metricsComplete" to true,"callUnit" to unit,"rounds" to rounds,
        "totalSolverCalls" to sum("solverCalls"),"solverCalls" to sum("solverCalls"),
        "lastRoundSolverCalls" to (rounds.lastOrNull()?.get("solverCalls") ?: 0),
        "lastRoundElapsedMs" to (rounds.lastOrNull()?.get("elapsedMs") ?: 0),
        "sumRoundElapsedMs" to sum("elapsedMs"),"elapsedMs" to sum("elapsedMs"),"totalMs" to totalMs,
        "compileMs" to sum("compileMs"),"verifyMs" to sum("verifyMs"),"solverMs" to sum("solverMs"))
}

object Search {
    fun run(p: Problem, mode: String, requested: Int?, dir: File, deadline: Deadline,
            options: SearchOptions=SearchOptions(), solve: (Round) -> Fixed): ResultMap {
        val begin=System.nanoTime()
        require(mode in setOf("adaptive","full","fixed","guided") && (mode=="fixed") == (requested!=null) &&
            (requested==null || requested>=0)) { "inconsistent search strategy and b" }
        options.validate(mode)
        dir.mkdirs()
        val state=RequestState(options)
        val rounds=mutableListOf<ResultMap>()
        val plan=if (mode=="guided") BinaryBoundAnalyzer.derive(p) else null
        val enhanced=options.stopRule=="enhanced"
        val extrema=p.goals.dropLast(1).map { plan?.extreme(p,it,enhanced) ?: it.optimistic(p.B).toLong() }
        val directions=p.goals.map { if(it.maximize) "MAX" else "MIN" }
        fun residual(k:Int)=plan?.residual(k,enhanced) ?: k+2L
        fun finish(answer:ResultMap):ResultMap {
            val guided=if (plan==null) emptyMap() else mapOf("binaryPlan" to plan,"reuseStats" to state.stats(),
                "reuse" to options.reuse,"stopRule" to options.stopRule,"representation" to "MACRO",
                "sampleQuotient" to if(options.sample) "on" else "off")
            val out=answer+guided+mapOf("search" to mode,"domain" to if(mode=="fixed") "FIXED" else "FULL_B",
                "requestedBinaries" to requested)
            if (plan!=null && out["certificate"]!=null) {
                val last=out["b"] as? Int
                dir.resolve("bound-proof.json").record(mapOf("K0" to p.hi,"binaryPlan" to plan,
                    "lastB" to last,"stopRule" to options.stopRule,"certificate" to out["certificate"],
                    "directions" to directions,"extrema" to extrema,"residual" to last?.let { residual(it) },
                    "objective" to out["objective"],"rounds" to rounds.map {
                        mapOf("b" to it["b"],"proof" to it["evidence"],"queries" to "round-${it["b"]}/queries.jsonl")
                    }))
            }
            return out+aggregate(rounds,options.unit,(System.nanoTime()-begin)/1000000)
        }
        val absent=mapOf("dag" to null,"bindings" to emptyMap<String,Int>(),"verified" to false,"objective" to null)
        val analysis=if (plan==null) p.analysis() else p.analysis()+("binaryPlan" to plan)
        dir.resolve("analysis.json").record(analysis)
        if (plan?.infeasible==true) {
            deadline.check()
            return finish(absent+mapOf("status" to "UNSAT","B" to p.B,"b" to null,"levels" to emptyList<Any>(),
                "backend" to "STATIC","certificate" to "STATIC_UNSAT"))
        }
        val end=plan?.kMax?.toInt() ?: p.hi
        var k=when(mode) { "adaptive" -> 0; "fixed" -> minOf(p.hi,requested!!); "guided" -> plan!!.kMin.toInt(); else -> p.hi }
        while (true) {
            val start=System.nanoTime()
            val r=Round(p,k,dir.resolve("round-$k"),deadline,state)
            var diag:String?=null
            val fixed=try {
                deadline.check()
                if (rounds.size==1) options.hook("second_round")
                val answer=solve(r)
                deadline.check()
                if (answer.status in listOf(Status.OPTIMAL,Status.UNSAT)) {
                    val w=answer.witness
                    val previous=state.previous
                    if (previous!=null && (w==null || p.compare(w.vector,previous.vector)>0))
                        throw Incomplete(Status.ERROR,"nonmonotone at b=$k: ${previous.vector} -> ${w?.vector}")
                    r.verified { w?.verify(k,w.vector) }
                    deadline.check()
                }
                answer
            } catch (e:Incomplete) {
                diag=e.message; Fixed(e.status)
            } catch (e:Exception) {
                e.printStackTrace()
                diag=e.toString(); Fixed(Status.ERROR)
            }
            val w=fixed.witness
            val prefix=w?.vector?.dropLast(1)?.map { it.toLong() }
            val certificate=when {
                fixed.status !in setOf(Status.OPTIMAL, Status.UNSAT) -> null
                mode=="fixed" -> "FIXED"
                k==end -> if (plan==null) "EXHAUSTED" else "GUIDED_EXHAUSTED"
                w!=null && w.dag.size().toLong()<=residual(k) && prefix==extrema ->
                    (if(plan!=null) "GUIDED_" else "")+(if(extrema.isEmpty()) "SIZE_BOUND" else "PREFIX_BOUND")
                else -> "CONTINUE"
            }
            val elapsed=(System.nanoTime()-start)/1000000
            val solver=r.solverNs/1000000
            val verify=r.verifyNs/1000000
            if (w!==state.previous) state.origin=k
            val summary=r.info+mapOf("status" to fixed.status.name,"objective" to w?.vector,
                "certificate" to certificate,"elapsedMs" to elapsed,"solverMs" to solver,"verifyMs" to verify,
                "compileMs" to elapsed-solver-verify,"solverCalls" to r.calls,"binaryUsed" to w?.binaryUsed,
                "diagnostic" to diag,"originB" to state.origin?.takeIf { w!=null },
                "evidence" to "round-$k/result.json")
            val details=summary+(w?.output() ?: absent)+("levels" to fixed.proof)
            r.dir.resolve("result.json").record(details)
            rounds.add(summary)
            if (certificate!="CONTINUE") return finish(details)
            state.previous=w
            k++
        }
    }
}

data class Bound(val level: Int, val relation: String, val value: Int)
sealed class Decision {
    object No: Decision()
    data class Yes(val witness: Expanded): Decision()
}

/** The whole B domain stays available during every priority. */
fun solveFixedLex(r: Round, initialWitness: Expanded?=null, decide: (List<Int>, Bound?) -> Decision): Fixed {
    val locked = mutableListOf<Int>()
    val proof = mutableListOf<Any>()
    fun ask(bound: Bound?): Expanded? {
        r.deadline.check()
        val result = decide(locked.toList(),bound)
        r.deadline.check()
        val w = (result as? Decision.Yes)?.witness
        check(w==null || w.vector.take(locked.size)==locked)
        if (w!=null && bound!=null) {
            val x = w.vector[bound.level]
            check(if (bound.relation==">=") x>=bound.value else x<=bound.value)
        }
        return w
    }
    var best = initialWitness ?: ask(null) ?: return Fixed(Status.UNSAT)
    for ((i,g) in r.p.goals.withIndex()) {
        val initial = if (g==sizeGoal) 1 else 0
        val upper = g.upper(r.p.B)
        var lo = if (g.maximize) best.vector[i] else initial
        var hi = if (g.maximize) upper else best.vector[i]
        val relation = if(g.maximize) ">=" else "<="
        val excluded = mutableSetOf<Int>()
        while (lo<hi) {
            val mid = lo + ((hi.toLong()-lo+if (g.maximize) 1 else 0)/2).toInt()
            val candidate = ask(Bound(i,relation,mid))
            if (candidate == null) {
                excluded.add(mid)
                if (g.maximize) hi=mid-1 else lo=mid+1
            } else {
                best = candidate
                if (g.maximize) lo=best.vector[i] else hi=best.vector[i]
            }
        }
        check(best.vector[i]==lo)
        val edge = if (g.maximize) upper else initial
        val better = if (g.maximize) lo+1 else lo-1
        check(lo==edge || better in excluded)
        proof.add(mapOf("level" to i,"goal" to g,"direction" to if (g.maximize) "MAX" else "MIN",
            "range" to listOf(initial,upper),"locked" to lo,"previous" to locked.toList(),
            "exclusion" to if (lo==edge) "RANGE" else "UNSAT $relation $better"))
        r.state.options.hook("before_lock")
        locked.add(lo)
    }
    r.verified { best.verify(r.k,locked) }
    return Fixed(Status.OPTIMAL,best,proof)
}
