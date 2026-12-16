package cmu.s3d.ltl.extensions

import cmu.s3d.ltl.samples2ltl.*
import com.fasterxml.jackson.core.JsonParser
import com.fasterxml.jackson.databind.*
import java.io.File

val json: ObjectMapper = ObjectMapper().enable(JsonParser.Feature.STRICT_DUPLICATE_DETECTION)
    .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS)
fun File.record(data: Any) = json.writerWithDefaultPrettyPrinter().writeValue(this, data)
class Unsupported(message: String): IllegalArgumentException(message)
private val reserved = "abstract all and assert as but check disjoint disj else enum exactly exhaustive exh expect extends soft fact for fun iden iff implies Int int in let lone module none not no softno one open or partition part pred private run seq set sig some maxsome minsome String sum this univ true false".split(" ").toSet()
private val nameToken = Regex("[A-Za-z_][A-Za-z_0-9]*")
private val token = Regex("""\s+|//[^\n]*|--[^\n]*|/\*[\s\S]*?\*/|[A-Za-z_][A-Za-z_0-9]*|[0-9]+|->|&&|<=|>=|[^\s]""")
private fun lex(s: String) = token.findAll(s).filterNot {
    it.value.isBlank() || it.value.startsWith("//") || it.value.startsWith("--") || it.value.startsWith("/*")
}.toList()

internal fun sourceIndices(s:String) = lex(s).mapIndexed { i,t -> t.range.first to i }.toMap()

/** Half-open offsets in the trimmed constraint section. Blocks preserve implicit adjacency. */
data class Syntax(val kind: String, val start: Int, val end: Int,
                  val parts: List<Syntax> = emptyList(), val binder: String? = null,
                  val references: List<String> = emptyList(),
                  @get:com.fasterxml.jackson.annotation.JsonIgnoreProperties("trigger","binder","binderId","domain","reason","unconditional","activationLabel")
                  val atom: Clause? = null,
                  val binderId: Int? = null, val domain: Domain? = null,
                  val fragment: String? = null, val pairs: Set<Item>? = null)
private data class Binding(val id: Int, val name: String, val domain: Domain)

class ProblemCompiler(private val task: Task, private val B: Int) {
    private val ts = lex(task.customConstraints.orEmpty())
    private var cursor = 0
    private val at get() = ts.getOrNull(cursor)?.range?.first ?: task.customConstraints.orEmpty().length
    private val peek get() = ts.getOrNull(cursor)?.value
    private fun invalid(message: String): Nothing = throw IllegalArgumentException("offset $at: $message")
    private fun unsupported(message: String): Nothing = throw Unsupported("offset $at: $message")
    private fun eat(t: String): Boolean {
        if (peek != t) return false
        cursor++
        return true
    }
    private fun expect(t: String) { if (!eat(t)) invalid("expected '$t', got '$peek'") }
    private fun name(): String {
        val n = peek ?: invalid("missing identifier")
        if (n in reserved || !nameToken.matches(n)) invalid("expected identifier, got '$n'")
        cursor++
        return n
    }
    private fun pattern(text: String): Boolean {
        val expected = lex(text)
        if (!expected.indices.all { ts.getOrNull(cursor + it)?.value == expected[it].value }) return false
        cursor += expected.size
        return true
    }
    private fun op(s: String): String {
        if (s !in operators || s in task.excludedOperators) invalid("unknown or excluded operator $s")
        return s
    }
    private fun declared(n: String, kind: String) {
        op(kind)
        if (!n.startsWith(kind) || !Regex("[0-9]+").matches(n.drop(kind.length)))
            invalid("expected a numbered $kind identity, got $n")
    }
    private val hard = linkedMapOf<String,String>()
    private val optional = linkedMapOf<String,String>()
    private val clauses = mutableListOf<Clause>()
    private var old: Set<Item>? = null
    private val weak = mutableSetOf<String>()
    private val fragments = mutableSetOf<String>()
    private val syntax = mutableListOf<Syntax>()
    private val declarations = linkedMapOf<String,Int>()
    private val end get() = ts[cursor-1].range.last+1

    private var nextId = 0
    private val fragmentsAt = linkedMapOf<String,MutableList<Syntax>>()
    private val weakParts = setOf("link","body","left","right","rightAnd","and12")
    private val disjunctions = setOf("left","right","rightAnd")

    // A block alone permits adjacency. A bar consumes an entire conjunction.
    private fun expression(env: Binding? = null): Syntax {
        val parts = mutableListOf(primary(env))
        while (eat("and") || eat("&&")) parts.add(primary(env))
        if (peek=="or" || peek=="||") unsupported("general disjunction")
        if (parts.size>1 && parts.any { it.fragment in disjunctions })
            throw Unsupported("offset ${parts.first().start}: group the complete weakening disjunction")
        return if (parts.size==1) parts.single() else Syntax("and",parts.first().start,end,parts)
    }

    private fun quantified(outer: Binding?, start:Int): Syntax {
        if (outer!=null) unsupported("dependent quantifier outside the fixed weakening block")
        val v = name()
        expect(":")
        if (v in setOf("root","l","r","Literal","DAGNode","childrenOf","childrenAndSelfOf","subDAG") || v in operators)
            throw Unsupported("offset $start: ambiguous captured symbol $v")
        val domain = when {
            pattern("DAGNode - Literal") -> Domain.NonLiteral
            pattern("root.*(l+r)") -> Domain.RootClosure
            pattern("childrenAndSelfOf[root.l.l] + childrenAndSelfOf[root.l.r.l]") -> Domain.ResponseHoles
            pattern("childrenAndSelfOf[root.l]") -> Domain.GlobalBody
            eat("DAGNode") -> Domain.DAGNode
            eat("Literal") -> Domain.Literal
            peek in operators -> Domain.valueOf(op(name()))
            else -> unsupported("unknown domain")
        }
        val env=Binding(nextId++,v,domain)
        val body=if (domain==Domain.Imply && eat("{")) weakening(env) else {
            expect("|")
            expression(env)
        }
        return Syntax("forall",start,end,listOf(body),v,binderId=env.id,domain=domain)
    }

    // This block is a single dependent production. Each inner variable is local.
    private fun weakening(outer:Binding): Syntax {
        val start=ts[cursor-1].range.first
        val x=outer.name
        val formulas=(0..3).map { i ->
            val pos=at
            expect("all")
            val n=name()
            if (n==x || n in operators || n in setOf("root","Literal","DAGNode","childrenOf","childrenAndSelfOf","l","r"))
                unsupported("capture in weakening")
            val dom=listOf("childrenOf[$x]","childrenOf[$x] & Neg",
                "childrenAndSelfOf[$x.l] & Or","childrenAndSelfOf[$x.r] & And")[i]
            val dep=listOf("$n in (Literal + And + Or + Neg)","$n.l in Literal",
                "no childrenOf[$n] & And","no childrenOf[$n] & Or")[i]
            if (!pattern(": $dom | $dep")) unsupported("incomplete dependent weakening rule")
            Syntax("dependent $dom",pos,end,binder=n,binderId=nextId++,references=listOf(x,n))
        }
        if (!eat("}")) unsupported("additional weakening rule")
        return Syntax("weakening",start,end,formulas,x,listOf("Literal","And","Or","Neg"),
            binderId=outer.id,domain=outer.domain,fragment="body")
    }

    private fun primary(env: Binding?): Syntax {
        val start = at
        val index = cursor
        if (peek==null || peek in setOf("}",")","and","&&")) invalid("missing conjunct")
        if (eat("all")) return quantified(env,start)
        fun node(kind:String, rule:Rule?=null, fragment:String?=null, pairs:Set<Item>?=null,
                 atom:Clause?=rule?.let { Clause(it,offset=start,end=end) }): Syntax {
            val refs=ts.subList(index,cursor).map { it.value }.filter { nameToken.matches(it) }
            return Syntax(kind,start,end,binder=env?.name,references=refs,atom=atom?.copy(end=end),
                binderId=env?.id,domain=env?.domain,fragment=fragment,pairs=pairs)
        }
        if (env!=null) {
            val v=env.name
            val d=env.domain
            when {
                d==Domain.RootClosure && pattern("($v.l.*(l+r) & $v.r.*(l+r) & Literal) = none") ->
                    return node("branch intersection",Rule.DISJOINT_AP)
                d in setOf(Domain.DAGNode,Domain.NonLiteral) && pattern("lone $v.~(l+r)") ->
                    return node("parents",if(d==Domain.DAGNode) Rule.NO_REUSE else Rule.NO_REUSE_OP)
                d==Domain.DAGNode && pattern("$v in (Literal + Neg + And + Or)") ->
                    return node("alphabet",fragment="bool")
                d in setOf(Domain.DAGNode,Domain.GlobalBody,Domain.ResponseHoles) &&
                    pattern("$v in (Literal + Neg + And + Or + Imply)") -> return when(d) {
                        Domain.DAGNode -> node("propositional",Rule.PROP)
                        Domain.GlobalBody -> node("G body",fragment="global")
                        else -> node("response holes",fragment="response")
                    }
                d==Domain.Or && pattern("no childrenOf[$v] & And") -> return node("no And",fragment="cnf")
                d==Domain.And && pattern("no childrenOf[$v] & Or") -> return node("no Or",fragment="dnf")
                peek==v && ts.getOrNull(cursor+1)?.value=="." -> {
                    cursor+=2
                    val port=name()
                    if (port !in listOf("l","r") || (d.name in unaryNames && port=="r")) invalid("illegal child role")
                    if (!eat("in")) unsupported("unsupported binding relation")
                    val target=name()
                    if (d==Domain.Neg && target=="Literal") return node("child type",Rule.NNF)
                    return node("unclassified child type")
                }
            }
        }
        if (peek=="(" && ts.getOrNull(cursor+2)?.value!="->") {
            cursor++
            val inner = expression(env)
            expect(")")
            return Syntax("group",start,end,listOf(inner))
        }
        if (env!=null && peek!="root" && peek!="#") unsupported("unsupported quantified atom")
        var parsed: Clause? = null
        fun add(rule: Rule, a: String = "", b: String = "", p: String = "") {
            parsed=Clause(rule, a, b, p, offset = start)
        }
        when {
            pattern("no l & r") -> add(Rule.DISTINCT)
            pattern("root.l in Imply") -> return node("shape",fragment="imp")
            pattern("root.l.r in F") -> return node("shape",fragment="future")
            pattern("Imply0.l = x0 or (Imply0.l in And and Imply0.l.l = x0)") -> return node("or",fragment="left")
            pattern("Imply0.r = x1 or (Imply0.r in Or and Imply0.r.l = x1)") -> return node("or",fragment="right")
            pattern("Imply0.r = And0 or (Imply0.r in Or and Imply0.r.l = And0)") -> return node("or",fragment="rightAnd")
            pattern("(And0->x1 + And0->x2) in subDAG[Imply0.r]") -> return node("edges",fragment="and12")
            pattern("root in") -> add(Rule.ROOT_LABEL, name())
            pattern("root =") -> add(Rule.ROOT, name())
            eat("#") -> {
                if (peek != "(") unsupported("only operator counts on childrenAndSelfOf[root] are supported")
                expect("(")
                val label = name()
                if (!pattern("& childrenAndSelfOf[root])")) unsupported("unsupported count scope")
                val cmp = peek
                if (cmp == null || cmp !in listOf("=","<",">","<=",">=")) invalid("bad count comparator")
                cursor++
                val n = peek ?: invalid("missing threshold")
                if (!n.matches(Regex("[0-9]+"))) invalid("expected a nonnegative decimal threshold")
                cursor++
                val v = (n.trimStart('0').ifEmpty { "0" }.toLongOrNull() ?: Long.MAX_VALUE).coerceAtMost(B.toLong()+1)
                parsed=Clause(Rule.COUNT, label, comparison=cmp, limit=v, offset=start)
            }
            pattern("maxsome[2] subDAG[root] & (") -> {
                val pairs = linkedSetOf<Item>()
                do {
                    val a = name()
                    expect("->")
                    pairs.add(Item(a, name()))
                } while (eat("+"))
                expect(")")
                return node("maxsome",pairs=pairs)
            }
            peek in setOf("all","some","lone","no","one","not","let","or","root","(", "maxsome") ->
                unsupported("unrecognized relation starting at '$peek'")
            else -> {
                val n = name()
                when {
                    eat(".") -> {
                        val role = name()
                        if (role !in setOf("l","r")) invalid("illegal child role $role")
                        if (peek == "." || peek == "in") unsupported("nested child expression")
                        expect("=")
                        add(Rule.DIRECT,n,name(),role)
                    }
                    pattern("in childrenAndSelfOf[root]") || pattern("in root.*(l+r)") -> add(Rule.REACH,n)
                    pattern("in childrenOf[") -> { add(Rule.BELOW,name(),n); expect("]") }
                    peek in setOf("in","=","->") -> unsupported("unrecognized relation after $n")
                    else -> invalid("unexpected clause $n")
                }
            }
        }
        return node(parsed!!.rule.name,atom=parsed)
    }

    private fun lower(t: Syntax, env: Syntax? = null) {
        fun bad(reason: String): Nothing = throw IllegalArgumentException("offset ${t.start}: $reason")
        fun reject(reason: String): Nothing = throw Unsupported("offset ${t.start}: $reason")
        when(t.kind) {
            "forall" -> { lower(t.parts.single(),t); return }
            "block","and","group" -> { t.parts.forEach { lower(it,env) }; return }
        }
        for (n in t.references.filterNot { it==env?.binder }) {
            if (n in operators && n in task.excludedOperators) bad("excluded signature $n")
            if (n.matches(Regex("x[0-9]+")) && n !in task.literals) bad("out of range AP $n")
        }
        if (t.kind=="unclassified child type") {
            val target=t.references.last()
            if (target !in operators && target!=env?.binder && target !in hard && target !in task.literals &&
                target !in setOf("Literal","DAGNode")) bad("undeclared target $target")
            reject("unsupported dependent child type")
        }
        if (t.fragment!=null) {
            if (env!=null && t.fragment in setOf("imp","future")) reject("shape in quantified body")
            if (t.fragment in weakParts) weak.add(t.fragment) else fragments.add(t.fragment)
            fragmentsAt.getOrPut(t.fragment) { mutableListOf() }.add(t)
            return
        }
        if (t.pairs!=null) {
            if (old!=null) bad("multiple legacy objectives")
            old=t.pairs
            return
        }
        val a=requireNotNull(t.atom)
        val closed=a.rule in setOf(Rule.ROOT_LABEL,Rule.COUNT)
        if (closed && a.a !in operators) bad("unknown operator ${a.a}")
        if (env!=null && closed && env.binder in t.references) reject("not a closed test")
        if (env!=null && !closed && a.rule !in setOf(Rule.PROP,Rule.DISJOINT_AP,Rule.NO_REUSE,Rule.NO_REUSE_OP,Rule.NNF))
            reject("unsupported bound predicate")
        val trigger=if (closed && env!=null) env.domain!!.trigger else Trigger.ALWAYS
        clauses.add(a.copy(trigger=trigger,binder=env?.binder,binderId=env?.binderId,domain=env?.domain))
    }

    private fun profile(rule:Rule,key:String) {
        for (src in fragmentsAt.getValue(key))
        clauses.add(Clause(rule,offset=src.start,end=src.end,binderId=src.binderId,binder=src.binder,domain=src.domain))
    }

    private fun program() {
        val source=task.customConstraints.orEmpty()
        val stack=mutableListOf<String>()
        for (t in ts) {
            val pos=t.range.first
            if (t.value=="/" && source.startsWith("/*",pos))
                throw IllegalArgumentException("offset $pos: unclosed comment")
            when(t.value) {
                "(" -> stack.add(")")
                "{" -> stack.add("}")
                "[" -> stack.add("]")
                ")", "}", "]" -> require(stack.removeLastOrNull()==t.value) { "offset $pos: mismatched delimiter" }
            }
        }
        require(stack.isEmpty()) { "offset ${source.length}: expected ${stack.last()}" }
        while (peek != null) {
            when {
                eat("one") -> {
                    val decl=ts[cursor-1].range.first
                    expect("sig")
                    val n = name()
                    expect("extends")
                    val label = name()
                    declarations[n]=decl
                    declared(n,label)
                    if (hard.put(n,label) != null) invalid("duplicate declaration $n")
                    expect("{"); expect("}")
                    if (n=="G0" && pattern("{ l = Imply0 }")) syntax.add(Syntax("signature link",decl,end,fragment="link"))
                }
                eat("fact") -> {
                    val start=ts[cursor-1].range.first
                    expect("{")
                    if (peek == "}") invalid("empty fact")
                    val block=mutableListOf<Syntax>()
                    while (!eat("}")) block.add(expression())
                    syntax.add(Syntax("block",start,end,block))
                }
                peek in setOf("pred","sig","fun","abstract","assert","open") -> unsupported("outside v1")
                else -> invalid("expected declaration or fact, got $peek")
            }
        }
        syntax.forEach { lower(it) }
        val g = clauses.any { it.unconditional && ((it.rule == Rule.ROOT_LABEL && it.a=="G") ||
            (it.rule == Rule.ROOT && hard[it.a]=="G")) }
        if (fragments.any { it in setOf("bool","cnf","dnf") }) {
            if ("bool" !in fragments || !clauses.any { it.rule == Rule.NNF } ||
                fragments.none { it=="cnf" || it=="dnf" }) unsupported("incomplete CNF/DNF shape")
            if ("cnf" in fragments) profile(Rule.CNF,"cnf")
            if ("dnf" in fragments) profile(Rule.DNF,"dnf")
        }
        if ("global" in fragments) profile(Rule.GLOBAL_PROP,"global")
        if ("response" in fragments) profile(Rule.RESPONSE,"response")
        if ("imp" in fragments || "future" in fragments) {
            val hasHoles = clauses.any { it.domain==Domain.ResponseHoles }
            if (!fragments.containsAll(listOf("imp","future")) || (!g && !hasHoles))
                unsupported("incomplete response shape")
            profile(Rule.PATH_L,"imp")
            profile(Rule.PATH_LR,"future")
            // Retain the historical conjunction only under the independently
            // typed root. Neither subset proves its own non-emptiness.
            if (g) profile(Rule.OUTER,"future")
        }
        if (weak.isNotEmpty()) {
            val common = setOf("body","left","link")
            val consequent = weak == common + setOf("rightAnd","and12")
            if ((!consequent && weak != common + "right") || clauses.none { it.rule == Rule.ROOT && it.a=="G0" })
                unsupported("incomplete weakening shape")
            if (hard["Imply0"]!="Imply" || (consequent && hard["And0"]!="And")) invalid("missing weakening identity")
            val origin=fragmentsAt.getValue("link").single()
            clauses.add(Clause(Rule.DIRECT,"G0","Imply0","l",offset=origin.start,end=origin.end))
            if (consequent) fragmentsAt.getValue("and12").forEach {
                clauses.add(Clause(Rule.BELOW,"Imply0","And0",offset=it.start,end=it.end))
            }
            profile(if (consequent) Rule.WEAK_C else Rule.WEAK_A,"body")
        }
        // Frozen Robot declarations were optional outside the root. Only the two
        // historical repair profiles have this exception to hard reachability.
        val ra = setOf("And0->G0","G0->Neg0","Neg0->x2","And0->F0","F0->x0")
        val rr = setOf("And0->F0","F0->x0","And0->F1","F1->x1")
        val edges = old?.map { "${it.source}->${it.target}" }?.toSet()
        if ((edges == ra || edges == rr) && clauses.any { it.rule == Rule.NO_REUSE_OP } &&
            clauses.any { it.rule == Rule.DISTINCT } && clauses.any { it.unconditional && it.rule==Rule.ROOT_LABEL && it.a=="And" } &&
            (edges!=rr || clauses.any { it.rule==Rule.NNF })) {
            for (s in edges.map { it.substringBefore("->") }.toSet()) {
                optional[s] = hard.remove(s) ?: invalid("missing Robot declaration $s")
            }
        }
    }

    private fun goals(raw: JsonNode?): List<Goal> {
        if (raw == null) return listOfNotNull(old?.let { Goal("retain-pairs",items=it) },sizeGoal)
        if (old != null) invalid("mixed legacy and JSON objectives")
        if (!raw.isArray || raw.isEmpty) invalid("expected nonempty objectives")
        val result = raw.map { g ->
            val kind = g.get("kind")?.textValue() ?: invalid("missing goal kind")
            when (kind) {
                "min-size" -> { require(g.size()==1) { "unexpected min-size fields" }; sizeGoal }
                "min-count","max-count" -> {
                    require(g.size()==2) { "invalid count fields" }
                    Goal(kind,op(g.get("op")?.textValue() ?: invalid("missing op")))
                }
                "retain-pairs","retain-ports" -> {
                    val ports = kind=="retain-ports"
                    val items = g.get("items") ?: invalid("missing items")
                    if (!items.isArray || g.size()!=2) invalid("invalid retention fields")
                    val set = items.map { row ->
                        if (!row.isArray || row.size() != (if (ports) 3 else 2) || !row.all { it.isTextual })
                            invalid("invalid old item $row")
                        Item(row[0].asText(),row[row.size()-1].asText(),if (ports) row[1].asText() else "")
                    }.toSet()
                    if (ports && set.groupBy { it.source to it.port }.any { it.value.size>1 })
                        invalid("conflicting old targets")
                    Goal(kind,items=set)
                }
                else -> invalid("unknown goal $kind")
            }
        }
        if (result.last()!=sizeGoal || result.count { it==sizeGoal }!=1) invalid("need exactly one final min-size")
        return result
    }

    fun compile(request: JsonNode? = null): Problem {
        require(B>=1) { "B must be positive" }
        program()
        request?.get("optional")?.let { obj ->
            if (!obj.isObject) invalid("optional must be an object")
            for ((n,v) in obj.fields()) {
                val label = v.textValue() ?: invalid("invalid optional label")
                declared(n,label)
                if (n in hard || n in optional) invalid("duplicate identity $n")
                optional[n] = label
            }
        }
        val reach = mutableSetOf<String>()
        fun ref(s: String, c: Clause) {
            if (s !in hard && s !in task.literals) throw IllegalArgumentException("offset ${c.offset}: unknown or optional hard reference $s")
        }
        val typed = clauses.map { c ->
            when (c.rule) {
                Rule.ROOT, Rule.REACH -> { ref(c.a,c); reach.add(c.a) }
                Rule.BELOW, Rule.DIRECT -> {
                    if (c.a !in hard) invalid("expected declared operator ${c.a}")
                    ref(c.b,c)
                    if (c.rule == Rule.DIRECT) {
                        val unary = hard.getValue(c.a) in unaryNames
                        if (unary && c.port=="r") invalid("unary operator has no right port")
                        return@map c.copy(port=if (unary) "C" else c.port.uppercase())
                    }
                }
                else -> Unit
            }
            c
        }
        val goals = goals(request?.get("objectives"))
        for (g in goals) for (item in g.items) {
            val label = hard[item.source] ?: optional[item.source] ?: invalid("unknown operator source ${item.source}")
            if (item.target !in hard && item.target !in optional && item.target !in task.literals)
                invalid("unknown target ${item.target}")
            if (g.kind=="retain-ports" && item.port !in (if (label in unaryNames) setOf("C") else setOf("L","R")))
                invalid("invalid port $item")
        }
        do {
            val before = reach.size
            typed.filter { it.rule in setOf(Rule.DIRECT,Rule.BELOW) && it.a in reach }.forEach { reach.add(it.b) }
        } while (reach.size != before)
        if (!reach.containsAll(hard.keys)) unsupported("no proof of root reachability for ${hard.keys-reach}")
        return Problem(task,B,hard.toMap(),optional.toMap(),typed,goals,syntax,declarations)
    }

    companion object {
        fun read(file: File): Problem {
            val r = json.readTree(file.readBytes().decodeToString(throwOnInvalidSequence=true)) ?: throw IllegalArgumentException("empty request")
            require(r.isObject && r.fieldNames().asSequence().all { it in setOf("schema","trace","B","optional","objectives") } &&
                r.path("schema").isInt && r["schema"].asInt()==1 && r.path("B").isInt && r.path("trace").isTextual) {
                "invalid request schema or extra fields"
            }
            val trace = file.absoluteFile.parentFile.resolve(r["trace"].asText())
            require(trace.isFile) { "missing trace $trace" }
            val text = trace.readBytes().decodeToString(throwOnInvalidSequence=true)
            val parts = text.split("---",limit=6)
            require(parts.size>=4 && parts[3].trim().matches(Regex("""\[[0-9]+]|[0-9]+"""))) { "invalid trace sections/bound" }
            for (section in parts.take(2)) for (line in section.lines().filterNot { it.isBlank() }) {
                require(line.substringBefore("::").split(';',',').all { it.trim() in setOf("0","1") }) {
                    "expected a sample of bits"
                }
            }
            for (section in parts.take(2)) for (line in section.lines().filter { it.isNotBlank() }) {
                val states=line.substringBefore("::").split(';')
                val idx=line.substringAfter("::","").substringBefore('[').trim()
                require(idx.isEmpty() || (idx.matches(Regex("[0-9]+")) && idx.toInt() in 0..states.size)) { "invalid loop start" }
            }
            val alphabet = parts[2].split(",").map { it.trim() }
            require(alphabet.distinct().size==alphabet.size) { "duplicate operator" }
            val task = try { TaskParser.parseTask(text) } catch (e: Exception) {
                throw IllegalArgumentException("invalid trace: ${e.message}",e)
            }
            val B = r["B"].asInt()
            require(B.toLong()==task.maxNumOfOP.toLong()+task.literals.size) { "inconsistent B" }
            return ProblemCompiler(task,B).compile(r)
        }
    }
}
