package cmu.s3d.ltl.extensions

/** One proof per consequence. IDs are local to an input and its B scope. */
data class ProofStep(val fact:String,val rule:String,val origin:Int,val parents:List<String>,val layer:Int) {
    val id get()=fact
    val scope get()="B"
}

/** Synchronous rounds prevent unseeded implications from justifying each other.
 * Sources are token positions. Only closed tests with a completed C proof can
 * feed the interval analyzer. Keep their original implications in the model. */
internal fun deriveFacts(p:Problem, origins:Map<Int,Int>):List<ProofStep> {
    val proven=linkedMapOf<String,ProofStep>()
    var layer=0
    while(true) {
        val next=linkedMapOf<String,ProofStep>()
        fun add(f:String,rule:String,i:Int=-1,vararg premises:String) {
            if (f in proven || f in next || premises.any { it !in proven }) return
            check(premises.all { proven.getValue(it).layer < layer })
            next[f]=ProofStep(f,rule,i,premises.toList(),layer)
        }
        for (d in listOf("DAGNode","Literal","RootClosure")) add("A:$d","BASE")
        add("P:","BASE")
        for (c in p.clauses) {
            val i=p.origin(c)
            when(c.rule) {
                Rule.REACH, Rule.ROOT -> {
                    add("N:${c.a}","SEED",i)
                    if (c.rule==Rule.ROOT) p.hard[c.a]?.let { add("T::$it","ROOT",i,"N:${c.a}") }
                }
                Rule.DIRECT, Rule.BELOW -> add("N:${c.b}","EDGE",i,"N:${c.a}")
                Rule.ROOT_LABEL, Rule.COUNT -> {
                    val key="C:$i"
                    if (c.domain==null) add(key,"SOURCE",i)
                    else add(key,"LIFT",i,"A:${c.domain}")
                    if (c.rule==Rule.ROOT_LABEL) add("T::${c.a}","ROOT",i,key)
                    else if (c.comparison==">" || c.comparison in listOf("=",">=") && c.limit>0)
                        add("A:${c.a}","EXIST",i,key)
                }
                Rule.PATH_L -> add("T:L:Imply","TYPE",i,"P:L")
                Rule.PATH_LR -> add("T:LR:F","TYPE",i,"P:LR")
                else -> Unit
            }
        }
        for ((name,label) in p.hard) add("A:$label","EXIST",origins[p.declarations[name]] ?: -1,"N:$name")
        for (f in proven.keys) {
            if (f.startsWith("T:")) {
                val (_,path,o)=f.split(':')
                add("A:$o","EXIST",-1,f)
                add("P:${path}L","PATH",-1,f)
                if (path=="L" && o in binaryNames) add("P:LR","PATH",-1,f)
            }
            if (f.startsWith("A:") && f.drop(2) in operators) add("P:L","LEFT",-1,f)
        }
        add("A:NonLiteral","LEFT",-1,"P:L")
        add("A:GlobalBody","LEFT",-1,"P:L")
        add("A:ResponseHoles","HOLES",-1,"P:LL")
        if (next.isEmpty()) return proven.values.toList()
        proven.putAll(next)
        layer++
    }
}
