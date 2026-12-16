package cmu.s3d.ltl.macro.search

import cmu.s3d.ltl.extensions.*
import cmu.s3d.ltl.macro.dag.NodeId

/** The owner cannot change between views. Digest is evidence, never a cache key. */
class MacroSession(private val owner:Problem,private val sample:Boolean) {
    private var prepared:PreparedMacroData<Int>?=null
    private var digest=""
    fun view(r:Round):MacroCompilationContext<Int> {
        require(r.p===owner)
        val plan=owner.instantiate(r.k)
        val cache=r.state.options.reuse in setOf("both","catalog")
        val data=prepared?.also { r.state.hits++ } ?: run {
            val start=System.nanoTime()
            val value=PreparedMacroData(plan,owner.task.positiveExamples,owner.task.negativeExamples,sample)
            r.state.builds++
            r.state.prepareNanos+=System.nanoTime()-start
            val md=java.security.MessageDigest.getInstance("SHA-256")
            md.update(json.writeValueAsBytes(listOf(owner.analysis(),sample,
                value.positions.map { listOf(it.loopStart,it.trace.getTrace().map { row ->
                    owner.task.literals.map { row.values[it] == true }
                }) },value.positives.size)))
            value.catalog.entries.forEach { md.update(it.toString().toByteArray()) }
            digest=md.digest().joinToString("") { "%02x".format(it) }
            if (cache) prepared=value
            value
        }
        r.info["catalogSha256"]=digest
        return MacroCompilationContext(plan,data)
    }
}

/** Lexicographic, full-cost-scope macro decisions using the native skeleton and edge encoding. */
class MacroDecisions(r: Round, sample: Boolean, session:MacroSession=MacroSession(r.p,sample)): AlloyDecisions(r) {
    var assignment: MacroAssignment? = null
        private set
    private val context = session.view(r)
    private val plan = context.plan
    private val builder = MacroAlloyModelBuilder(context)
    private val observed = (p.observedCounts.filter { it.constant(p.B)==null }.map { it.a } +
        p.activationLabels + p.goals.map { it.op }.filter { it.isNotEmpty() }).distinct()

    private fun slot(s: String) = plan.protectedIdentities.indexOfFirst { it.id==NodeId(s) }.also { check(it>=0) }
    override fun hit(item: Item): String {
        val src = slot(item.source)
        val dst = slot(item.target)
        val roles = when(item.port) {
            "" -> if (p.names.getValue(item.source) in unaryNames) listOf("C") else listOf("L","D")
            "R" -> listOf("D")
            else -> listOf(item.port)
        }
        val hit = roles.joinToString(" or ") { "($it$src.target = A$dst and $it$src.fiber not in nonempty)" }
        return "A$src in active and A$dst in active and ($hit)"
    }
    override fun count(op: String) = "#(Tags.of$op)"
    override fun rootIs(op: String): String {
        val nonempty = builder.fibers.filter { it.key.first?.atlasName==op }
            .joinToString(" + ") { "E${it.id}" }.ifEmpty { "none" }
        val label = plan.labels.indexOfFirst { when(it) {
            is MacroLabel.Unary -> it.operator.atlasName==op
            is MacroLabel.Binary -> it.operator.atlasName==op
            else -> false
        } }
        check(label>=0)
        return "R.fiber in ($nonempty) or (R.fiber not in nonempty and R.target.lab=T$label)"
    }
    private val colors = context.registry.states.map { plan.automaton.output(it) }
    private fun member(bit:String):String {
        check(bit in p.demand)
        val states=colors.indices.filter { bit in colors[it] }.joinToString(" + ") { "Q$it" }.ifEmpty { "none" }
        return "R.fiber.qo in ($states)"
    }
    override fun present(c: Clause) = when(c.trigger) {
        Trigger.NON_LITERAL -> "(R.fiber in nonempty) or (R.target.lab not in lit)"
        Trigger.LEFT -> member("a")
        Trigger.HOLES -> member("d")
        Trigger.LABEL -> "some (Tags.of${c.activationLabel})"
        Trigger.ALWAYS -> error("unconditional rule")
    }
    override fun size() = "#(Carrier.cost)"

    override fun model(): String = buildString {
        round.info.putAll(mapOf("slotCount" to builder.k,"globalFibers" to context.catalog.unquotientedSize,
            "sampleFibers" to context.catalog.entries.size,"encodedFibers" to builder.fibers.size,
            "shapes" to builder.traceShapes.size,"sampleQuotient" to if (context.sampleQuotient) "on" else "off",
            "constraintStates" to context.registry.states.size,"representation" to "MACRO"))
        round.dir.resolve("fibers.txt").writeText(context.catalog.entries.joinToString("\n"))
        append(builder.buildCore(minimumIntegerRange=maxScore))
        for (bit in p.demand-setOf("a","d")) appendLine("fact { ${member(bit)} }")
        val registry=context.registry
        val states=registry.states.indices
        val transitions=plan.labels.associate { label ->
            when (label) {
                is MacroLabel.Literal -> label.proposition to listOf(registry.literalTransition(label.proposition))
                is MacroLabel.Unary -> label.operator.atlasName to states.map { registry.unaryTransition(label.operator,it) }
                is MacroLabel.Binary -> label.operator.atlasName to states.flatMap { l ->
                    states.map { r -> registry.binaryTransition(label.operator,l,r) }
                }
            }
        }
        round.dir.resolve("machine.json").record(mapOf(
            "labels" to transitions.keys, "transitions" to transitions, "colors" to colors,
            "accepting" to states.filter { plan.automaton.isAccepting(registry.states[it]) },
            "catalog" to context.catalog.entries.map { listOf(it.id,it.qIn,it.qOut,it.word.map { o -> o.atlasName }) },
            "fibers" to builder.fibers.map { listOf(it.id,it.qIn,it.qOut,it.word.map { o -> o.atlasName }) }))
        if (observed.isNotEmpty()) {
            appendLine("one sig Tags { ${observed.joinToString { "of$it: set Unit" }} }")
            for ((i,op) in observed.withIndex()) {
                for (other in observed.take(i)) appendLine("fact { no (Tags.of$op & Tags.of$other) }")
                val label = plan.labels.indexOfFirst { when(it) {
                    is MacroLabel.Unary -> it.operator.atlasName==op
                    is MacroLabel.Binary -> it.operator.atlasName==op
                    else -> false
                } }
                check(label>=0)
                // Tag disjoint, already-allocated size units per carrier. Counts are
                // exact for the chosen representative even when its key is saturated.
                appendLine("fact {")
                appendLine("Tags.of$op in Carrier.cost")
                appendLine("Anchor.cost & Tags.of$op = (lab.T$label).cost")
                if (op in binaryNames) appendLine("no Port.cost & Tags.of$op") else {
                    for ((n,group) in builder.fibers.groupBy { f -> f.word.count { it.atlasName==op } }) {
                        val set = group.joinToString(" + ") { "E${it.id}" }
                        appendLine("all e: used | e.fiber in ($set) implies #(e.cost & Tags.of$op) = $n")
                    }
                }
                appendLine("}")
            }
        }
        if (p.clauses.any { it.rule==Rule.WEAK_C }) {
            val i = slot("Imply0")
            val a = slot("And0")
            // The profile proves the right child is either And12 or Or(And12,_).
            // Distinct And12 copies must still respect the declared identity.
            val or = plan.labels.indexOfFirst { it is MacroLabel.Binary && it.operator.atlasName=="Or" }
            appendLine("fact { D$i.target=A$a or (D$i.target.lab=T$or and left[D$i.target].target=A$a) }")
        }
    }
    override fun decode(solution: AlloyRead): Expanded {
        fun index(atom: String) = atom.substringBefore('$').drop(1).toInt()
        val anchors = (0 until builder.k).mapNotNull { i ->
            solution.single("A$i.lab")?.let { i to AnchorAssignment(index(it),index(solution.single("A$i.state")!!)) }
        }.toMap()
        val ports = builder.portNames.mapNotNull { s ->
            solution.single("$s.target")?.let { s to PortAssignment(index(it),index(solution.single("$s.fiber")!!)) }
        }.toMap()
        val a = MacroAssignment(anchors,ports,solution.int(size()),0,
            context.positions.indices.flatMap { i -> solution.tuples("av$i").map {
                index(it[0]) to builder.offsets[i]+index(it[1])
            } }.toSet(),context.positions.indices.flatMap { i -> solution.tuples("ev$i").map {
                it[0].substringBefore('$') to builder.offsets[i]+index(it[1])
            } }.toSet())
        round.dir.resolve("assignment-${round.calls-1}.txt").writeText(a.toString())
        assignment = a
        val decoded = MacroAssignmentDecoder.decode(context,a)
        return Expanded(p,FinalSolutionVerifier.verify(context,a,decoded))
    }
}
