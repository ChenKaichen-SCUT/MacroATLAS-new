package cmu.s3d.ltl.macro.kernel

import cmu.s3d.ltl.LassoTrace
import cmu.s3d.ltl.macro.constraint.BinaryOperator
import cmu.s3d.ltl.macro.dag.*
import cmu.s3d.ltl.macro.unary.UnaryOperator

/** Independent test-only witness semantics; does not call normalizer, fiber table or macro code. */
internal object WitnessLassoOracle {
    fun evaluate(dag: FormulaDag, trace: LassoTrace): BooleanArray {
        val size = trace.length()
        require(size > 0)
        val loop = if (trace.loop.isEmpty()) size - 1 else trace.prefix.size
        fun successor(i: Int): Int = if (i == size - 1) loop else i + 1
        val states = HashMap<NodeId, BooleanArray>()
        for (id in dag.postOrder()) states[id] = when (val node = dag.node(id)) {
            is LiteralNode -> BooleanArray(size) { trace.getStateAt(it).values[node.proposition] == true }
            is UnaryNode -> {
                val child = states.getValue(node.child)
                BooleanArray(size) { start -> when (node.operator) {
                    UnaryOperator.NOT -> !child[start]
                    UnaryOperator.X -> child[successor(start)]
                    UnaryOperator.F, UnaryOperator.G -> {
                        val visited = BooleanArray(size)
                        var position = start
                        var value = node.operator == UnaryOperator.G
                        while (!visited[position]) {
                            visited[position] = true
                            value = if (node.operator == UnaryOperator.G) value && child[position] else value || child[position]
                            position = successor(position)
                        }
                        value
                    }
                } }
            }
            is BinaryNode -> {
                val left = states.getValue(node.left)
                val right = states.getValue(node.right)
                BooleanArray(size) { i -> when (node.operator) {
                    BinaryOperator.AND -> left[i] && right[i]
                    BinaryOperator.OR -> left[i] || right[i]
                    BinaryOperator.IMPLIES -> !left[i] || right[i]
                    BinaryOperator.UNTIL -> {
                        // A first witness precedes the first repeated position.
                        var p = i
                        var steps = 0
                        while (steps < size && !right[p] && left[p]) {
                            p = successor(p)
                            steps++
                        }
                        right[p]
                    }
                } }
            }
        }
        return states.getValue(dag.root)
    }
}
