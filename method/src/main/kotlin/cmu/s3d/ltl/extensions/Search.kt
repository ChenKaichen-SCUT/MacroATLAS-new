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
class Round(val p: Problem, val k: Int, val dir: File, val deadline: Deadline) {
    val info = linkedMapOf<String,Any>("B" to p.B,"b" to k,"costScope" to p.B,"slotCount" to p.B)
    val queries = mutableListOf<Map<String,Any?>>()
    init { dir.mkdirs() }
    fun query(data: Map<String,Any?>) {
        queries.add(data)
        dir.resolve("queries.jsonl").appendText(json.writeValueAsString(data)+"\n")
    }
}
typealias ResultMap = Map<String,Any?>

/** Exact decisions only. Non-decisions propagate by exception, including after a feasible probe. */
object Search {
    fun run(p: Problem, mode: String, requested: Int?, dir: File, deadline: Deadline,
            solve: (Round) -> Fixed): ResultMap {
        require(mode in setOf("adaptive","full","fixed") && (mode=="fixed") == (requested!=null) &&
            (requested==null || requested>=0)) { "inconsistent search strategy and b" }
        val rounds = mutableListOf<ResultMap>()
        var previous: List<Int>? = null
        var k = when (mode) { "adaptive" -> 0; "fixed" -> minOf(p.hi,requested!!); else -> p.hi }
        while (true) {
            val start = System.nanoTime()
            val r = Round(p,k,dir.resolve("round-$k"),deadline)
            var diag: String? = null
            val fixed = try {
                deadline.check()
                val answer = solve(r)
                deadline.check()
                if (answer.status in listOf(Status.OPTIMAL,Status.UNSAT)) {
                    val w = answer.witness
                    if (previous!=null && (w==null || p.compare(w.vector,previous)>0))
                        throw Incomplete(Status.ERROR,"nonmonotone at b=$k: $previous -> ${w?.vector}")
                    w?.verify(k,w.vector)
                    deadline.check()
                }
                answer
            } catch (e: Incomplete) {
                diag = e.message; Fixed(e.status)
            } catch (e: Exception) {
                e.printStackTrace()
                diag = e.toString(); Fixed(Status.ERROR)
            }
            val w = fixed.witness
            val prefix = w?.vector?.dropLast(1)
            val certificate = when {
                fixed.status !in setOf(Status.OPTIMAL, Status.UNSAT) -> null
                mode=="fixed" -> "FIXED"
                k==p.hi -> "EXHAUSTED"
                w!=null && w.dag.size().toLong()<=k.toLong()+2 &&
                    prefix==p.goals.dropLast(1).map { it.optimistic(p.B) } ->
                    if (prefix.isNullOrEmpty()) "SIZE_BOUND" else "PREFIX_BOUND"
                else -> "CONTINUE"
            }
            val summary = r.info + mapOf("status" to fixed.status.name,"objective" to w?.vector,
                "certificate" to certificate,"elapsedMs" to (System.nanoTime()-start)/1000000,
                "solverCalls" to r.queries.size,"binaryUsed" to w?.binaryUsed,"diagnostic" to diag,
                "evidence" to "round-$k/result.json")
            val details = summary + (w?.output() ?: mapOf("dag" to null,"bindings" to emptyMap<String,Int>(),"verified" to false))
            r.dir.resolve("result.json").record(details + mapOf("levels" to fixed.proof))
            rounds.add(summary)
            if (certificate!="CONTINUE") return details + mapOf("rounds" to rounds,
                "domain" to if (mode=="fixed") "FIXED" else "FULL_B","requestedBinaries" to requested,
                "levels" to fixed.proof)
            previous = w?.vector
            k++ // All limits are inclusive. k < hi <= B-1.
        }
    }
}

data class Bound(val level: Int, val relation: String, val value: Int)
sealed class Decision {
    object No: Decision()
    data class Yes(val witness: Expanded): Decision()
}

/** The whole B domain stays available during every priority. */
fun solveFixedLex(r: Round, decide: (List<Int>, Bound?) -> Decision): Fixed {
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
        r.query(mapOf("locks" to locked.toList(),"probe" to bound,"status" to if (w==null) "UNSAT" else "SAT",
            "objective" to w?.vector, "witness" to w?.output()))
        return w
    }
    var best = ask(null) ?: return Fixed(Status.UNSAT)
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
        locked.add(lo)
    }
    best.verify(r.k,locked)
    return Fixed(Status.OPTIMAL,best,proof)
}
