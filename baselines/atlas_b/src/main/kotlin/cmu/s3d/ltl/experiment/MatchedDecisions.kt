package cmu.s3d.ltl.experiment

import cmu.s3d.ltl.extensions.*
import cmu.s3d.ltl.macro.dag.*

/** Explicit ATLAS-B decisions. All hard clauses and scores use l,r and reachable objects. */
class MatchedDecisions(r: Round): AlloyDecisions(r) {
    private val nameIndices = p.names.keys.withIndex().associate { it.value to it.index }
    private fun ref(s: String) = nameIndices[s]?.let { "(Binding.id$it)" } ?: s
    override fun count(op: String) = "#(reach & $op)"
    override fun present(c: Clause) = when(c.trigger) {
        Trigger.NON_LITERAL -> "some (reach - Literal)"
        Trigger.LEFT -> "some childrenAndSelfOf[root.l]"
        Trigger.HOLES -> "some (childrenAndSelfOf[root.l.l] + childrenAndSelfOf[root.l.r.l])"
        Trigger.LABEL -> "some (reach & ${c.activationLabel})"
        Trigger.ALWAYS -> error("unconditional rule")
    }
    override fun size() = "#reach"
    override fun hit(item: Item): String {
        val u = ref(item.source)
        val v = ref(item.target)
        val rel = when(item.port) { "" -> "(l+r)"; "R" -> "r"; else -> "l" }
        return "some $u and some $v and $u + $v in reach and $v in $u.$rel"
    }
    private fun rule(c: Clause): String = when(c.rule) {
        Rule.ROOT_LABEL -> "root in ${c.a}"
        Rule.ROOT -> "root = ${ref(c.a)}"
        Rule.REACH -> "${ref(c.a)} in reach"
        Rule.DIRECT -> "${ref(c.a)}.${if (c.port=="R") "r" else "l"} = ${ref(c.b)}"
        Rule.BELOW -> "${ref(c.b)} in childrenOf[${ref(c.a)}]"
        Rule.NO_REUSE,Rule.NO_REUSE_OP ->
            "all n: ${if (c.rule==Rule.NO_REUSE) "reach" else "reach - Literal"} | lone n.~(l+r)"
        Rule.DISTINCT -> "no l & r"
        Rule.DISJOINT_AP -> "all n: reach | no n.l.*(l+r) & n.r.*(l+r) & Literal"
        Rule.NNF -> "all n: Neg | n.l in Literal"
        Rule.PROP -> "reach in Literal+Neg+And+Or+Imply"
        Rule.CNF,Rule.DNF -> {
            val (u,v) = if (c.rule==Rule.CNF) "Or" to "And" else "And" to "Or"
            "reach in Literal+Neg+And+Or\nall n: $u | no childrenOf[n] & $v"
        }
        Rule.GLOBAL_PROP -> "childrenAndSelfOf[root.l] in Literal+Neg+And+Or+Imply"
        Rule.PATH_L -> "root.l in Imply"
        Rule.PATH_LR -> "root.l.r in F"
        Rule.OUTER -> "root in G\nroot.l in Imply\nroot.l.r in F"
        Rule.RESPONSE -> "(childrenAndSelfOf[root.l.l] + childrenAndSelfOf[root.l.r.l]) in Literal+Neg+And+Or+Imply"
        Rule.WEAK_A,Rule.WEAK_C -> {
            val i = ref("Imply0")
            val target = if (c.rule==Rule.WEAK_C) ref("And0") else "x1"
            """
                childrenOf[$i] in Literal + Neg + And + Or
                all n: Neg | n.l in Literal
                all n: childrenAndSelfOf[$i.l] & Or | no childrenOf[n] & And
                all n: childrenAndSelfOf[$i.r] & And | no childrenOf[n] & Or
                $i.l=x0 or ($i.l in And and $i.l.l=x0)
                $i.r=$target or ($i.r in Or and $i.r.l=$target)
                ${if (c.rule==Rule.WEAK_C) "$target.(l+r) = x1+x2" else ""}
            """.trimIndent()
        }
        Rule.COUNT -> "" // Exact cardinalities and locks use count().
    }

    override fun model(): String {
        val scope = Math.addExact(p.B,p.task.literals.size)
        round.info["representation"] = "ATLAS_B"
        round.info["slotCount"] = scope
        val base = p.task.copy(customConstraints=null).buildLearner(minimized=false).generateAlloyModel()
            .replace(Regex("(?m)^(\\s*)next =\\s*$"), "$1ordering/next = none->none")
            .replace("i.(next+lasso)", "i.((next :> seqRange) + lasso)")
            .replace("for %d DAGNode","for $scope DAGNode, ${bits(maxOf(scope,maxScore))} Int")
        return buildString {
            appendLine(base)
            appendLine("fun reach: set DAGNode { childrenAndSelfOf[root] }")
            if (nameIndices.isNotEmpty()) {
                appendLine("one sig Binding { ${nameIndices.entries.joinToString { (s,j) ->
                    "id$j: ${if (s in p.hard) "one" else "lone"} ${p.names.getValue(s)}"
                }} }")
                for ((s,i) in nameIndices) {
                    appendLine("fact { ${ref(s)} in reach }")
                    for ((t,j) in nameIndices) if (j<i && p.names[s]==p.names[t])
                        appendLine("fact { no ${ref(s)} & ${ref(t)} }")
                }
            }
            appendLine("fact { DAGNode = reach + Literal\n#reach <= ${p.B} }")
            if (p.binary.isNotEmpty())
                appendLine("fact { #(reach & (${p.binary.joinToString(" + ") { it.atlasName }})) <= ${round.k} }")
            for (c in p.clauses) if (c.unconditional && c.rule!=Rule.COUNT) appendLine("fact { ${rule(c)} }")
        }
    }

    override fun decode(solution: AlloyRead): Expanded {
        val names = nameIndices.keys.mapNotNull { s -> solution.single(ref(s))?.let { it to s } }.toMap()
        val left = solution.tuples("l").associate { it[0] to it[1] }
        val right = solution.tuples("r").associate { it[0] to it[1] }
        val root = solution.single("root")!!
        fun id(atom: String) = NodeId(names[atom] ?: atom)
        val nodes = solution.tuples("reach").map { (atom) ->
            node(id(atom),atom.substringBefore('$'),listOfNotNull(left[atom],right[atom]).map(::id))
        }
        return Expanded(p,FormulaDag(id(root),nodes))
    }
}
