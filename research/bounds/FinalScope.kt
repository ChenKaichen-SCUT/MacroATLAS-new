import cmu.s3d.ltl.samples2ltl.TaskParser
import cmu.s3d.ltl.learning.AlloyMaxBase
import edu.mit.csail.sdg.translator.A4Options
import edu.mit.csail.sdg.translator.A4Solution
import edu.mit.csail.sdg.translator.A4TupleSet
import edu.mit.csail.sdg.parser.CompModule
import edu.mit.csail.sdg.parser.CompUtil
import java.io.File

/** Outside both learners. One call, observations of that return value only. */
fun main(args: Array<String>) {
    val task = TaskParser.parseTask(File(args.single()).readText())
    val opts = AlloyMaxBase.defaultAlloyOptions()
    opts.solver = A4Options.SatSolver.SAT4JMax
    val learner = task.buildLearner(opts, minimized = true)
    val s = task.literals.size + task.maxNumOfOP
    println("REQUEST\t$s\t${task.maxNumOfOP}\t${task.literals.joinToString(",")}\t${task.excludedOperators.joinToString(",")}")
    for ((sign, rows) in listOf("+" to task.positiveExamples, "-" to task.negativeExamples)) {
        for (row in rows) {
            val bits = row.getTrace().joinToString(";") { state ->
                task.literals.joinToString("") { if (state.values[it] == true) "1" else "0" }
            }
            val loop = if (row.loop.isEmpty()) row.length()-1 else row.prefix.size
            println("TRACE\t$sign\t$loop\t$bits")
        }
    }
    val started = System.nanoTime()
    val solution = learner.learn(start = s)
    println("RETURN\t${System.nanoTime()-started}\t${if (solution == null) "UNSAT" else "SAT"}")
    if (solution == null) return
    fun read(name: String): Any {
        val field = solution.javaClass.getDeclaredField(name)
        field.isAccessible = true
        return field.get(solution)
    }
    val world = read("world") as CompModule
    val alloy = read("alloySolution") as A4Solution
    println("SCOPE\t${read("numOfNode")}\t${alloy.bitwidth}")
    for (signature in world.allReachableSigs) {
        if (!signature.label.startsWith("this/")) continue
        val atoms = alloy.eval(signature).map { it.atom(0) }.sorted()
        println("SIG\t${signature.label.substringAfter('/')}\t${atoms.joinToString(",")}")
    }
    for (name in listOf("root", "l", "r", "ordering/next", "lasso")) {
        val relation = alloy.eval(CompUtil.parseOneExpression_fromString(world, name)) as A4TupleSet
        val tuples = relation.map { t -> (0 until t.arity()).joinToString(",") { t.atom(it) } }
        println("REL\t$name\t${tuples.sorted().joinToString(";")}")
    }
    println("FORMULA\t${solution.getLTL2()}")
}
