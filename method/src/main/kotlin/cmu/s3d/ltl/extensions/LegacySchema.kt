package cmu.s3d.ltl.extensions

import cmu.s3d.ltl.experiment.MatchedDecisions
import cmu.s3d.ltl.macro.search.MacroDecisions
import java.io.File
import java.security.MessageDigest

/** Reinstantiate from fresh source input. Never opens submitted models or starts SAT. */
object LegacySchema {
    @JvmStatic fun main(args:Array<String>) {
        val scratch = File(args.single())
        System.`in`.bufferedReader().forEachLine { line ->
            val (file,engine,limit,layer)=line.split('\t')
            val p=ProblemCompiler.read(File(file))
            val round=Round(p,limit.toInt(),scratch,Deadline(Long.MAX_VALUE))
            val schema=when (engine) {
                "macro" -> MacroDecisions(round,layer=="on")
                "atlas-b" -> MatchedDecisions(round)
                else -> error("Unknown L4 schema")
            }
            val bytes=schema.decisionModel().toByteArray()
            println(MessageDigest.getInstance("SHA-256").digest(bytes).joinToString("") { "%02x".format(it) })
        }
    }
}
