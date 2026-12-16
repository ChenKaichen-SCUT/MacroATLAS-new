package cmu.s3d.ltl.extensions

import cmu.s3d.ltl.macro.constraint.*
import cmu.s3d.ltl.macro.dag.*
import cmu.s3d.ltl.macro.fiber.CountObservation
import cmu.s3d.ltl.macro.kernel.PortKind
import cmu.s3d.ltl.macro.search.*
import cmu.s3d.ltl.macro.unary.UnaryOperator
import cmu.s3d.ltl.samples2ltl.Task

val unaryNames = UnaryOperator.values().map { it.atlasName }
val binaryNames = BinaryOperator.values().map { it.atlasName }
val operators = unaryNames + binaryNames
fun FormulaNode.op() = when (this) {
    is LiteralNode -> proposition
    is UnaryNode -> operator.atlasName
    is BinaryNode -> operator.atlasName
}
fun node(id: NodeId, label: String, args: List<NodeId>): FormulaNode = when (label) {
    in unaryNames -> UnaryNode(id, UnaryOperator.fromAtlas(label), args.single())
    in binaryNames -> BinaryNode(id, BinaryOperator.fromAtlas(label), args[0], args[1])
    else -> LiteralNode(id, label)
}

enum class Rule {
    ROOT_LABEL, ROOT, DIRECT, BELOW, REACH, DISTINCT, NO_REUSE, NO_REUSE_OP, NNF,
    COUNT, PROP, CNF, DNF, GLOBAL_PROP, RESPONSE, OUTER, DISJOINT_AP, WEAK_A, WEAK_C
}
data class Clause(val rule: Rule, val a: String = "", val b: String = "", val port: String = "",
                  val comparison: String = "", val limit: Long = 0, val offset: Int = 0, val end: Int = offset,
                  val guard: Boolean = false, val binder: String? = null) {
    fun admits(n: Int) = when (comparison) {
        "=" -> n.toLong() == limit
        ">" -> n > limit
        ">=" -> n >= limit
        "<" -> n < limit
        "<=" -> n <= limit
        else -> error("Unknown comparison")
    }
    fun constant(bound: Int): Boolean? = when {
        limit > bound -> admits(0)
        comparison == "<" && limit == 0L -> false
        comparison == ">=" && limit == 0L -> true
        comparison == ">" && limit == bound.toLong() -> false
        comparison == "<=" && limit == bound.toLong() -> true
        else -> null
    }
}
data class Item(val source: String, val target: String, val port: String = "")
data class Goal(val kind: String, val op: String = "", val items: Set<Item> = emptySet()) {
    val maximize get() = kind.startsWith("retain-") || kind == "max-count"
    fun upper(B: Int) = if (kind.startsWith("retain-")) items.size else B
    fun optimistic(B: Int) = if (maximize) upper(B) else 0
}
val sizeGoal = Goal("min-size")

/** No binary budget or solver state in this IR. Names are only materialized when active. */
class Problem(val task: Task, val B: Int, val hard: Map<String,String>, val optional: Map<String,String>,
              val clauses: List<Clause>, val goals: List<Goal>, val syntax: List<Syntax> = emptyList(),
              val declarations: Map<String,Int> = emptyMap()) {
    val names = hard + optional
    val unary = UnaryOperator.LEXICAL_ORDER.filter { it.atlasName !in task.excludedOperators }
    val binary = BinaryOperator.values().filter { it.atlasName !in task.excludedOperators }
    val hi = if (binary.isEmpty()) 0 else B-1
    val guards = clauses.filter { it.guard }
    val observedCounts = clauses.filter { it.rule == Rule.COUNT }
    val counts = observedCounts.filterNot { it.guard }
    val observation = CountObservation(unary.mapNotNull { op ->
        val cap = if (goals.any { it.op == op.atlasName }) B else observedCounts
            .filter { it.a == op.atlasName && it.constant(B) == null }
            .maxOfOrNull { minOf(B.toLong(), it.limit + 1).toInt() } ?: 0
        val needed = if (guards.isNotEmpty() && op.atlasName=="Neg") maxOf(cap,1) else cap
        if (needed == 0) null else op to needed
    }.toMap(), guards.any { it.rule==Rule.ROOT_LABEL })
    fun compare(x: List<Int>, y: List<Int>): Int {
        require(x.size == goals.size && y.size == goals.size)
        for (i in goals.indices) if (x[i] != y[i])
            return if (goals[i].maximize) y[i].compareTo(x[i]) else x[i].compareTo(y[i])
        return 0
    }
    private val automaton by lazy {
        val profiles = clauses.filterNot { it.guard }.mapNotNull { c -> when(c.rule) {
            Rule.ROOT_LABEL -> RootOperatorAutomaton(c.a)
            Rule.NNF -> NnfAutomaton()
            Rule.PROP -> PropositionalAutomaton()
            Rule.CNF -> CnfAutomaton()
            Rule.DNF -> DnfAutomaton()
            Rule.GLOBAL_PROP -> FixedTemplateAutomaton()
            Rule.RESPONSE -> FixedTemplateAutomaton(true)
            Rule.OUTER -> ResponseOuterShapeAutomaton()
            Rule.WEAK_C, Rule.WEAK_A -> WeakeningTemplateAutomaton(c.rule == Rule.WEAK_C)
            else -> null
        } }
        MinimizedConstraintAutomaton(ProductConstraintAutomaton(profiles), task.literals, unary, binary)
    }
    fun instantiate(k: Int): MacroConstraintPlan<Int> {
        require(k in 0..hi)
        val required = hard.keys.toMutableSet()
        val identities = names.toMutableMap()
        fun protect(s: String, force: Boolean = true): NodeId {
            if (s in task.literals) identities[s] = s
            if (force) required.add(s)
            return NodeId(s)
        }
        goals.flatMap { it.items }.forEach { protect(it.source,false); protect(it.target,false) }
        val relations = clauses.mapNotNull { c -> when (c.rule) {
            Rule.ROOT -> MacroIdentityConstraint.NamedRoot(protect(c.a))
            Rule.REACH -> { protect(c.a); null }
            Rule.DIRECT -> MacroIdentityConstraint.NamedDirectChild(protect(c.a),
                when (c.port) { "C" -> PortKind.CHILD; "L" -> PortKind.LEFT; else -> PortKind.RIGHT }, protect(c.b))
            Rule.BELOW -> MacroIdentityConstraint.NamedReachability(protect(c.a), protect(c.b))
            Rule.DISTINCT -> MacroIdentityConstraint.LeftNotEqualRight
            Rule.DISJOINT_AP -> MacroIdentityConstraint.NoSharedLiteralBranches
            Rule.NO_REUSE, Rule.NO_REUSE_OP -> MacroIdentityConstraint.NoDAGReuse(c.rule == Rule.NO_REUSE_OP)
            else -> null
        } }
        val slots = identities.map { (name, op) ->
            ProtectedIdentity(NodeId(name), when(op) {
                in task.literals -> MacroLabel.Literal(op)
                in unaryNames -> MacroLabel.Unary(UnaryOperator.fromAtlas(op))
                else -> MacroLabel.Binary(BinaryOperator.fromAtlas(op))
            })
        }
        return MacroConstraintPlan(automaton, task.literals, B, k, unary, binary, slots, relations,
            uniqueLiteralIdentities = true, requiredProtectedIdentities = required.map(::NodeId),
            observation = observation, extension = this)
    }
    fun analysis() = mapOf("B" to B, "bMax" to hi, "AP" to task.literals, "hard" to hard, "optional" to optional,
        "unary" to unary, "binary" to binary, "goals" to goals, "caps" to observation.caps.mapKeys { it.key.atlasName },
        "syntax" to syntax, "observeFirst" to observation.observeFirst,
        "guards" to guards.map { mapOf("when" to "#Neg > 0","then" to it,"by" to "universal over Neg with closed conjunct") },
        "clauses" to clauses.map { c -> mapOf("clause" to c, "encoding" to if (c.guard) "nonempty Neg implies expanded root/count" else when (c.rule) {
            Rule.COUNT -> "active anchors + private chains (including root)"
            Rule.DIRECT, Rule.ROOT -> "protected endpoints + empty port"
            Rule.DISTINCT, Rule.NO_REUSE, Rule.NO_REUSE_OP -> "port ownership"
            Rule.REACH, Rule.BELOW, Rule.DISJOINT_AP -> "reachable skeleton"
            Rule.WEAK_C -> "tree automaton + protected And0"
            else -> "tree automaton"
        }) })
}
