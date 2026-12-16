package cmu.s3d.ltl.macro.constraint

import cmu.s3d.ltl.macro.unary.UnaryOperator

/** T08. A partial path has no default vertex. Project after computing
 * the dependency closure so unrequested bits do not enlarge the product. */
class SubtreeObserver(private val demand: Set<String>): ConstraintAutomaton<Int> {
    private val fields = mapOf("a" to 0,"d" to 1,"p" to 3,"h" to 5,"i" to 9,"f" to 10)
    private val live = buildSet {
        demand.forEach { add(fields.getValue(it)) }
        if (1 in this) add(0)
        if (5 in this) { add(4); add(3) }
        if (3 in this) add(2)
        if (9 in this) add(6)
        if (10 in this) { add(8); add(7) }
    }
    private fun step(op:String, l:Int?=null, r:Int?=null):Int {
        fun bit(q:Int?,i:Int) = if (q==null) i in 2..5 || i>=8 else (q and (1 shl i))!=0
        val flags=booleanArrayOf(l!=null, bit(l,0),
            op !in setOf("F","G","X","Until") && bit(l,2) && bit(r,2),
            bit(l,2), bit(l,2) && bit(r,3), bit(l,4), op=="Imply", op=="F",
            r==null || bit(r,7), l==null || bit(l,6), bit(l,8))
        return live.sumOf { if (flags[it]) 1 shl it else 0 }
    }
    override fun literalState(proposition:String)=step(proposition)
    override fun unaryState(operator:UnaryOperator,child:Int)=step(operator.atlasName,child)
    override fun binaryState(operator:BinaryOperator,left:Int,right:Int)=step(operator.atlasName,left,right)
    override fun output(state:Int)=demand.filter { (state and (1 shl fields.getValue(it)))!=0 }.toSet()
    override fun isAccepting(state:Int)=true // consumers read the Moore color
}
