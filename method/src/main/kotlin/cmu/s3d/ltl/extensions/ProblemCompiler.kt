package cmu.s3d.ltl.extensions

import cmu.s3d.ltl.samples2ltl.*
import cmu.s3d.ltl.macro.search.RecognizedConstraintAnalyzer as Legacy
import com.fasterxml.jackson.core.JsonParser
import com.fasterxml.jackson.databind.*
import java.io.File

val json: ObjectMapper = ObjectMapper().enable(JsonParser.Feature.STRICT_DUPLICATE_DETECTION)
    .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS)
fun File.record(data: Any) = json.writerWithDefaultPrettyPrinter().writeValue(this, data)
class Unsupported(message: String): IllegalArgumentException(message)
private val nameToken = Regex("[A-Za-z_][A-Za-z_0-9]*")
private val token = Regex("""\s+|//[^\n]*|--[^\n]*|/\*[\s\S]*?\*/|[A-Za-z_][A-Za-z_0-9]*|[0-9]+|->|&&|<=|>=|[^\s]""")
private fun lex(s: String) = token.findAll(s).filterNot {
    it.value.isBlank() || it.value.startsWith("//") || it.value.startsWith("--") || it.value.startsWith("/*")
}.toList()

/** Half-open offsets in the trimmed constraint section. Blocks preserve implicit adjacency. */
data class Syntax(val kind: String, val start: Int, val end: Int,
                  val parts: List<Syntax> = emptyList(), val binder: String? = null,
                  val references: List<String> = emptyList(), val atom: Clause? = null)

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
        if (!nameToken.matches(n)) invalid("expected identifier, got '$n'")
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

    // An explicit conjunction belongs to the innermost unparenthesized quantifier.
    // Juxtaposition is a production of a block only.
    private fun expression(env: List<String>): Syntax {
        val parts = mutableListOf(primary(env))
        while (eat("and") || eat("&&")) parts.add(primary(env))
        if (peek=="or" || peek=="||") unsupported("general disjunction")
        return if (parts.size==1) parts.single() else Syntax("and",parts.first().start,end,parts)
    }
    private fun primary(env: List<String>): Syntax {
        val start = at
        if (peek==null || peek in setOf("}",")","and","&&")) invalid("missing conjunct")
        if (peek=="(" && ts.getOrNull(cursor+2)?.value!="->") {
            cursor++
            val inner = expression(env)
            expect(")")
            return Syntax("group",start,end,listOf(inner))
        }
        if (peek=="all" && ts.getOrNull(cursor+2)?.value==":" && ts.getOrNull(cursor+3)?.value=="Neg" &&
            ts.getOrNull(cursor+4)?.value=="|") {
            cursor++
            val v = name()
            cursor+=3
            val body = expression(env+v)
            return Syntax("forall Neg",start,end,listOf(body),v)
        }
        if (env.isNotEmpty()) {
            if (peek in env && ts.getOrNull(cursor+1)?.value==".") {
                val v = name()
                expect(".")
                val port=name()
                if (port!="l") invalid("Neg has only l")
                expect("in")
                val target=name()
                return Syntax("child type",start,end,binder=v,references=listOf(v,target))
            }
            if (peek!="root" && peek!="#") unsupported("unsupported quantified atom")
        }
        val index = cursor
        val atom = clause()
        val refs = ts.subList(index,cursor).map { it.value }.filter { nameToken.matches(it) }
        return Syntax(atom?.rule?.name ?: "profile",start,end,references=refs,atom=atom?.copy(end=end))
    }
    private fun lower(t: Syntax, env: List<String>) {
        fun bad(reason: String): Nothing = throw IllegalArgumentException("offset ${t.start}: $reason")
        fun reject(reason: String): Nothing = throw Unsupported("offset ${t.start}: $reason")
        when (t.kind) {
            "forall Neg" -> {
                if ("Neg" in task.excludedOperators) bad("excluded signature Neg")
                if (env.isNotEmpty()) reject("nested quantifier outside supported profiles")
                val before = clauses.size
                lower(t.parts.single(),env+t.binder!!)
                if (clauses.drop(before).none { it.rule==Rule.NNF }) reject("missing bound Literal restriction")
            }
            "block","and","group" -> t.parts.forEach { lower(it,env) }
            else -> {
                for (n in t.references.filterNot { it in env }) {
                    if (n in operators && n in task.excludedOperators) bad("excluded signature $n")
                    if (n.matches(Regex("x[0-9]+")) && n !in task.literals) bad("out of range AP $n")
                }
                if (t.kind=="child type") {
                    val target=t.references.last()
                    if (target!="Literal" || target in env) {
                        if (target !in operators && target !in env && target !in hard && target !in task.literals &&
                            target!="DAGNode") bad("undeclared target $target")
                        reject("extra relation on bound variable ${t.binder}")
                    }
                    clauses.add(Clause(Rule.NNF,offset=t.start,end=t.end,binder=t.binder))
                } else if (t.atom!=null) {
                    val a=t.atom
                    if (env.isNotEmpty() && (a.rule !in setOf(Rule.ROOT_LABEL,Rule.COUNT) ||
                        t.references.any { it in env })) reject("conjunct depends on a bound variable or has unsupported shape")
                    if (a.rule in setOf(Rule.ROOT_LABEL,Rule.COUNT) && a.a !in operators) bad("unknown operator ${a.a}")
                    clauses.add(a.copy(guard=env.isNotEmpty(),binder=env.lastOrNull()))
                } else if (env.isNotEmpty()) reject("legacy template in quantified body")
            }
        }
    }
    private fun clause(): Clause? {
        var parsed: Clause? = null
        val start = at
        fun add(rule: Rule, a: String = "", b: String = "", p: String = "") {
            parsed=Clause(rule, a, b, p, offset = start)
        }
        when {
            pattern("all n: DAGNode | lone n.~(l+r)") -> add(Rule.NO_REUSE)
            pattern("all n: DAGNode - Literal | lone n.~(l+r)") -> add(Rule.NO_REUSE_OP)
            pattern("no l & r") -> add(Rule.DISTINCT)
            pattern(Legacy.PROPOSITIONAL) -> add(Rule.PROP)
            pattern("all n: DAGNode | n in (Literal + Neg + And + Or)") -> fragments.add("bool")
            pattern("all n: Or | no childrenOf[n] & And") -> fragments.add("cnf")
            pattern("all n: And | no childrenOf[n] & Or") -> fragments.add("dnf")
            pattern(Legacy.GLOBAL_PROP.substringAfter('\n')) -> fragments.add("global")
            pattern(Legacy.RESPONSE.substringAfterLast('\n')) -> fragments.add("response")
            pattern("root.l in Imply") -> fragments.add("imp")
            pattern("root.l.r in F") -> fragments.add("future")
            pattern("all n: root.*(l+r) | (n.l.*(l+r) & n.r.*(l+r) & Literal) = none") -> add(Rule.DISJOINT_AP)
            pattern("""all imply: Imply {
                all n: childrenOf[imply] | n in (Literal + And + Or + Neg)
                all n: childrenOf[imply] & Neg | n.l in Literal
                all n: childrenAndSelfOf[imply.l] & Or | no childrenOf[n] & And
                all n: childrenAndSelfOf[imply.r] & And | no childrenOf[n] & Or
            }""") -> weak.add("body")
            pattern("Imply0.l = x0 or (Imply0.l in And and Imply0.l.l = x0)") -> weak.add("left")
            pattern("Imply0.r = x1 or (Imply0.r in Or and Imply0.r.l = x1)") -> weak.add("right")
            pattern("Imply0.r = And0 or (Imply0.r in Or and Imply0.r.l = And0)") -> weak.add("rightAnd")
            pattern("(And0->x1 + And0->x2) in subDAG[Imply0.r]") -> weak.add("and12")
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
                if (old != null) invalid("multiple legacy objectives")
                val pairs = linkedSetOf<Item>()
                do {
                    val a = name()
                    expect("->")
                    pairs.add(Item(a, name()))
                } while (eat("+"))
                expect(")")
                old = pairs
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
        return parsed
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
                    if (n=="G0" && pattern("{ l = Imply0 }")) weak.add("link")
                }
                eat("fact") -> {
                    val start=ts[cursor-1].range.first
                    expect("{")
                    if (peek == "}") invalid("empty fact")
                    val block=mutableListOf<Syntax>()
                    while (!eat("}")) block.add(expression(emptyList()))
                    syntax.add(Syntax("block",start,end,block))
                }
                peek in setOf("pred","sig","fun","abstract","assert","open") -> unsupported("outside v1")
                else -> invalid("expected declaration or fact, got $peek")
            }
        }
        syntax.forEach { lower(it,emptyList()) }
        val g = clauses.any { !it.guard && it.rule == Rule.ROOT_LABEL && it.a=="G" }
        if (fragments.any { it in setOf("bool","cnf","dnf") }) {
            if ("bool" !in fragments || !clauses.any { it.rule == Rule.NNF } ||
                fragments.none { it=="cnf" || it=="dnf" }) unsupported("incomplete CNF/DNF shape")
            if ("cnf" in fragments) clauses.add(Clause(Rule.CNF))
            if ("dnf" in fragments) clauses.add(Clause(Rule.DNF))
        }
        if ("global" in fragments) {
            if (!g) unsupported("G(Prop) needs G root")
            clauses.add(Clause(Rule.GLOBAL_PROP))
        }
        if (fragments.any { it in setOf("imp","future","response") }) {
            if (!g || !fragments.containsAll(listOf("imp","future"))) unsupported("incomplete response shape")
            clauses.add(Clause(if ("response" in fragments) Rule.RESPONSE else Rule.OUTER))
        }
        if (weak.isNotEmpty()) {
            val common = setOf("body","left","link")
            val consequent = weak == common + setOf("rightAnd","and12")
            if ((!consequent && weak != common + "right") || clauses.none { it.rule == Rule.ROOT && it.a=="G0" })
                unsupported("incomplete weakening shape")
            if (hard["Imply0"]!="Imply" || (consequent && hard["And0"]!="And")) invalid("missing weakening identity")
            clauses.add(Clause(Rule.DIRECT,"G0","Imply0","l"))
            if (consequent) clauses.add(Clause(Rule.BELOW,"Imply0","And0"))
            clauses.add(Clause(if (consequent) Rule.WEAK_C else Rule.WEAK_A))
        }
        // Frozen Robot declarations were optional outside the root. Only the two
        // historical repair profiles have this exception to hard reachability.
        val ra = setOf("And0->G0","G0->Neg0","Neg0->x2","And0->F0","F0->x0")
        val rr = setOf("And0->F0","F0->x0","And0->F1","F1->x1")
        val edges = old?.map { "${it.source}->${it.target}" }?.toSet()
        if ((edges == ra || edges == rr) && clauses.any { it.rule == Rule.NO_REUSE_OP } &&
            clauses.any { it.rule == Rule.DISTINCT } && clauses.any { !it.guard && it.rule==Rule.ROOT_LABEL && it.a=="And" } &&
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
            val r = json.readTree(file) ?: throw IllegalArgumentException("empty request")
            require(r.isObject && r.fieldNames().asSequence().all { it in setOf("schema","trace","B","optional","objectives") } &&
                r.path("schema").isInt && r["schema"].asInt()==1 && r.path("B").isInt && r.path("trace").isTextual) {
                "invalid request schema or extra fields"
            }
            val trace = file.absoluteFile.parentFile.resolve(r["trace"].asText())
            require(trace.isFile) { "missing trace $trace" }
            val text = trace.readText()
            val parts = text.split("---",limit=6)
            require(parts.size>=4 && parts[3].trim().matches(Regex("""\[[0-9]+]|[0-9]+"""))) { "invalid trace sections/bound" }
            for (section in parts.take(2)) for (line in section.lines().filterNot { it.isBlank() }) {
                require(line.substringBefore("::").split(';',',').all { it.trim() in setOf("0","1") }) {
                    "expected a sample of bits"
                }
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
