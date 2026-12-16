package cmu.s3d.ltl.extensions

import cmu.s3d.ltl.macro.dag.*

/** Stream all topologically numbered DAGs. The AP prefix is in fixed order
 * (any DAG admits this ordering). No hash consing, profile or semantic pruning. */
class OrderedEnumeration(private val r: Round) {
    private val p = r.p
    private val labels = mutableListOf<String>()
    private val args = mutableListOf<List<Int>>()
    private val parents = IntArray(p.B)
    private val names = p.names.keys.toList()
    private val binding = arrayOfNulls<String>(p.B)
    private var best: Expanded? = null
    private var graphs = 0L
    private var assignments = 0L

    private fun assign(j: Int) {
        r.deadline.check()
        if (j<names.size) {
            val key = names[j]
            if (key in p.optional) assign(j+1)
            for (i in labels.indices) if (binding[i]==null && labels[i]==p.names[key]) {
                binding[i] = key
                assign(j+1)
                binding[i] = null
            }
            return
        }
        assignments++
        val ids = labels.indices.map { NodeId(binding[it] ?: "anon/$it") }
        val dag = FormulaDag(ids.last(),labels.indices.map { i -> node(ids[i],labels[i],args[i].map { ids[it] }) })
        val w = Expanded(p,dag)
        if (w.feasible(r.k) && (best==null || p.compare(w.vector,best!!.vector)<0)) best=w
    }
    private fun append(op: String, children: List<Int>, used: Int) {
        labels.add(op)
        args.add(children)
        for (i in children) parents[i]++
        generate(used)
        for (i in children) parents[i]--
        labels.removeAt(labels.lastIndex)
        args.removeAt(args.lastIndex)
    }
    private fun generate(used: Int) {
        r.deadline.check()
        val n = labels.size
        // A new binary node can reduce the number of components with no
        // incoming reference by at most one. Unary nodes cannot reduce it.
        val roots = labels.indices.count { parents[it]==0 }
        if (roots>1+minOf(r.k-used,p.B-n)) return
        if (roots==1 && p.counts.all { c -> c.admits(labels.count { it==c.a }) }) {
            graphs++
            assign(0)
        }
        if (n>=p.B) return
        if (labels.last() in p.task.literals) {
            for (s in p.task.literals.drop(p.task.literals.indexOf(labels.last())+1)) append(s,emptyList(),used)
        }
        for (o in p.unary) for (i in 0 until n) append(o.atlasName,listOf(i),used)
        if (used<r.k) for (o in p.binary) for (i in 0 until n) for (j in 0 until n)
            append(o.atlasName,listOf(i,j),used+1)
    }
    fun solve(): Fixed {
        r.info["backend"] = "Kotlin ordered DAG enumeration"
        var complete=false
        val w=r.dispatch(mapOf("kind" to "ENUMERATION","locks" to emptyList<Int>()),{
            for (s in p.task.literals) append(s,emptyList(),0)
            complete=true
            best
        },{ if (it==null) "UNSAT" else "SAT" },{ it },{
            mapOf("complete" to complete,"connectedCountCompatibleDags" to graphs,"bindings" to assignments)
        }) ?: return Fixed(Status.UNSAT)
        r.info["graphs"]=graphs
        r.info["bindingsTried"]=assignments
        return Fixed(Status.OPTIMAL,w,p.goals.mapIndexed { i,g ->
            mapOf("level" to i,"goal" to g,"locked" to w.vector[i],"exclusion" to "EXHAUSTIVE",
                "previous" to w.vector.take(i),"direction" to if(g.maximize) "MAX" else "MIN",
                "range" to listOf(if (g==sizeGoal) 1 else 0,g.upper(p.B)))
        })
    }
}
