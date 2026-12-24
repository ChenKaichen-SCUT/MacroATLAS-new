"""Only instrument an isolated copy of ATLAS and LTLSketcher."""
import shutil, pathlib, sys
P=pathlib.Path
def insert(path,mark,body,before=False):
    txt=path.read_text()
    assert txt.count(mark)==1
    path.write_text(txt.replace(mark,(body+mark if before else mark+body)))

shutil.copytree('A','AO',ignore=shutil.ignore_patterns('target','benchmark*','bin'))
shutil.copytree('S','SO',ignore=shutil.ignore_patterns('experiment_results','__pycache__'))
p=P('AO/src/main/kotlin/cmu/s3d/ltl/learning')
insert(p/'LTLLearner.kt','            val solution = TranslateAlloyToKodkod.execute_command',r'''            val hash = java.security.MessageDigest.getInstance("SHA-256").digest(alloyScript.toByteArray()).joinToString("") { "%02x".format(it) }
            java.io.File(System.getenv("RQ_OUT"), "queries.tsv").appendText("$n\t$hash\t${options.solver}\n")
''',True)
insert(p/'LTLLearningSolution.kt','    fun getLTL2(): String {\n',r'''        // Read the first returned instance in this call, including unreachable nodes.
        val ns = alloySolution.eval(CompUtil.parseOneExpression_fromString(world, "DAGNode")) as A4TupleSet
        fun quote(v: String?) = if (v == null) "null" else "\"" + v + "\""
        val graph = ns.joinToString(",") {
            val id = it.atom(0)
            val item = getNodeAndChildren(id)
            quote(id)+":["+quote(item.left)+","+quote(item.right)+"]"
        }
        val ids = ns.map { it.atom(0) }.toSet()
        val sigs = world.allReachableSigs.filter { it.label.startsWith("this/") }.joinToString(",") { sig ->
            quote(sig.label.removePrefix("this/"))+":"+alloySolution.eval(sig).map { it.atom(0) }.filter { it in ids }.joinToString(",", "[", "]") { quote(it) }
        }
        java.io.File(System.getenv("RQ_OUT"),"graph.json").writeText("{\"scope\":"+numOfNode+",\"root\":"+quote(getRoot())+",\"nodes\":{"+graph+"},\"sigs\":{"+sigs+"}}\n")
''')
insert(P('SO/algorithm_tree_new.py'),'            cLTL.reduce()\n','''            import os, json
            def export(node):
                if node.left is None:
                    return node.label
                return [node.label,export(node.left)]+([] if node.right is None else [export(node.right)])
            with open(os.path.join(os.environ["RQ_OUT"],"formula.json"),"x") as stream:
                json.dump(export(cLTL),stream)
                stream.write("\\n")
''')
