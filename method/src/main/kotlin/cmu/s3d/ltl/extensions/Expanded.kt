package cmu.s3d.ltl.extensions

import cmu.s3d.ltl.macro.dag.*
import cmu.s3d.ltl.macro.search.ConcreteLassoEvaluator

/** No carrier, slot, state or fiber appears in this interpretation. */
class Expanded(val p: Problem, val dag: FormulaDag) {
    private val root = dag.root
    private val nodes = dag.nodes
    private val aps = nodes.values.filterIsInstance<LiteralNode>().associate { it.proposition to it.id }
    private val ids = aps + p.names.keys.mapNotNull { s -> NodeId(s).takeIf { it in nodes }?.let { s to it } }.toMap()
    val counts = nodes.values.groupingBy { it.op() }.eachCount()
    val binaryUsed = nodes.values.count { it is BinaryNode }
    private fun below(start: NodeId): Set<NodeId> {
        val found = mutableSetOf<NodeId>()
        val queue = java.util.ArrayDeque(dag.children(start))
        while (queue.isNotEmpty()) {
            val n = queue.remove()
            if (found.add(n)) queue.addAll(dag.children(n))
        }
        return found
    }
    private fun at(id: NodeId?, vararg ports: Int): NodeId? {
        var n = id
        for (i in ports) n = n?.let { dag.children(it).getOrNull(i) }
        return n
    }
    private fun op(n: NodeId?) = n?.let { nodes[it]?.op() }
    private fun prop(n: NodeId?, booleanOnly: Boolean = false): Boolean {
        if (n==null) return false
        return (below(n)+n).all {
            op(it) in p.task.literals || op(it) in setOf("Neg","And","Or") || (!booleanOnly && op(it)=="Imply")
        }
    }
    private fun normal(n: NodeId, outer: String, inner: String) =
        (below(n)+n).all { op(it)!=outer || below(it).none { child -> op(child)==inner } }
    private fun nnf() = nodes.values.filterIsInstance<UnaryNode>().all {
        it.op()!="Neg" || nodes[it.child] is LiteralNode
    }
    private fun weak(consequent: Boolean): Boolean {
        val i = at(root,0) ?: return false
        val a = at(i,0) ?: return false
        val b = at(i,1) ?: return false
        val target = ids[if (consequent) "And0" else "x1"] ?: return false
        return op(root)=="G" && op(i)=="Imply" && prop(a,true) && prop(b,true) && nnf() &&
            normal(a,"Or","And") && normal(b,"And","Or") &&
            (op(a)=="x0" || op(a)=="And" && op(at(a,0))=="x0") &&
            (b==target || op(b)=="Or" && at(b,0)==target) &&
            (!consequent || dag.children(target).map { op(it) }.toSet()==setOf("x1","x2"))
    }
    private fun subtree(n:NodeId?) = if (n==null) emptySet() else below(n)+n
    private val holes by lazy { subtree(at(root,0,0)) + subtree(at(root,0,1,0)) }
    private fun propositional(n:NodeId) = op(n) in p.task.literals || op(n) in setOf("Neg","And","Or","Imply")
    private fun accepts(c: Clause): Boolean = when (c.rule) {
        Rule.ROOT_LABEL -> op(root)==c.a
        Rule.ROOT -> ids[c.a]==root
        Rule.REACH -> c.a in ids
        Rule.DIRECT -> ids[c.b]!=null && at(ids[c.a],if (c.port=="R") 1 else 0)==ids[c.b]
        Rule.BELOW -> ids[c.a]?.let { ids[c.b] in below(it) } ?: false
        Rule.DISTINCT -> nodes.values.filterIsInstance<BinaryNode>().none { it.left==it.right }
        Rule.NO_REUSE, Rule.NO_REUSE_OP -> nodes.all { (id,n) ->
            (c.rule==Rule.NO_REUSE_OP && n is LiteralNode) || dag.parents(id).size<=1
        }
        Rule.DISJOINT_AP -> nodes.values.filterIsInstance<BinaryNode>().all {
            (below(it.left)+it.left).intersect(below(it.right)+it.right).none { id -> nodes[id] is LiteralNode }
        }
        Rule.COUNT -> c.admits(counts[c.a] ?: 0)
        Rule.NNF -> nnf()
        Rule.PROP -> prop(root)
        Rule.CNF -> prop(root,true) && nnf() && normal(root,"Or","And")
        Rule.DNF -> prop(root,true) && nnf() && normal(root,"And","Or")
        Rule.GLOBAL_PROP -> subtree(at(root,0)).all(::propositional)
        Rule.RESPONSE -> holes.all(::propositional)
        Rule.PATH_L -> op(at(root,0)) in setOf(null,"Imply")
        Rule.PATH_LR -> op(at(root,0,1)) in setOf(null,"F")
        Rule.OUTER -> op(root)=="G" && op(at(root,0))=="Imply" && op(at(root,0,1))=="F"
        Rule.WEAK_A, Rule.WEAK_C -> weak(c.rule==Rule.WEAK_C)
    }
    fun feasible(k: Int) = structural(k) && samples()
    fun structural(k: Int): Boolean {
        if (dag.size()>p.B || binaryUsed>k || aps.size!=nodes.values.count { it is LiteralNode }) return false
        if (nodes.values.any { when (it) {
                is LiteralNode -> it.proposition !in p.task.literals
                is UnaryNode -> it.operator !in p.unary
                is BinaryNode -> it.operator !in p.binary
            } }) return false
        if (p.hard.keys.any { it !in ids } || p.names.any { (s,label) -> s in ids && op(ids[s])!=label }) return false
        return p.clauses.all { c ->
            val active = when(c.trigger) {
                Trigger.ALWAYS -> true
                Trigger.NON_LITERAL -> nodes.values.any { it !is LiteralNode }
                Trigger.LEFT -> at(root,0)!=null
                Trigger.HOLES -> holes.isNotEmpty()
                Trigger.LABEL -> c.activationLabel in counts
            }
            !active || accepts(c)
        }
    }
    fun samples() =
            p.task.positiveExamples.all { ConcreteLassoEvaluator.values(dag,it).getValue(root)[0] } &&
            p.task.negativeExamples.none { ConcreteLassoEvaluator.values(dag,it).getValue(root)[0] }
    private fun hit(item: Item): Boolean {
        val u = ids[item.source] ?: return false
        val v = ids[item.target] ?: return false
        return when(item.port) {
            "" -> v in dag.children(u)
            "R" -> at(u,1)==v
            "L","C" -> at(u,0)==v
            else -> false
        }
    }
    val vector: List<Int> by lazy { p.goals.map { g -> when(g.kind) {
        "min-size" -> dag.size()
        "min-count","max-count" -> counts[g.op] ?: 0
        else -> g.items.count(::hit)
    } } }
    fun verify(k: Int, reported: List<Int>) {
        if (!feasible(k)) throw Incomplete(Status.VERIFICATION_FAILED,"Expanded witness violates the task at b=$k")
        if (reported!=vector) throw Incomplete(Status.VERIFICATION_FAILED,"Reported objective $reported differs from expanded $vector")
    }
    fun output(): Map<String,Any> {
        val order = dag.postOrder()
        val idx = order.withIndex().associate { it.value to it.index }
        return mapOf("dag" to order.map { id ->
            mapOf("op" to dag.node(id).op(), "args" to dag.children(id).map { idx.getValue(it) })
        }, "bindings" to ids.filterKeys { it in p.names }.mapValues { idx.getValue(it.value) },
            "binaryUsed" to binaryUsed, "counts" to counts, "verified" to true,
            "hits" to p.goals.map { g -> g.items.map { mapOf("item" to it, "hit" to hit(it)) } })
    }
}
