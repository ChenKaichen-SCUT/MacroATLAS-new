package cmu.s3d.ltl.extensions

import java.io.File
import kotlin.system.exitProcess

/** Intercept a versioned invocation before any historical parser, bound or fallback. */
object ReleaseEntry {
    fun dispatch(args: Array<String>) {
        if (args.none { it.substringBefore('=') == "--semantics" }) return
        val command = mutableListOf(System.getenv("PYTHON") ?: "python3", "-B",
            File("scripts/solve_extensions.py").absolutePath)
        val map = mapOf("--file" to "--request", "--filename" to "--request", "-f" to "--request",
            "--macro-debug" to "--output", "--macro-max-binary" to "--b", "--macro-search" to "--search",
            "-A" to "--findAny", "-e" to "--expected")
        var i = 0
        while (i < args.size) {
            when (val key = args[i++]) {
                "--mode", "--macro" -> {
                    val name = args[i++]
                    command.add("--engine")
                    command.add(when (name) {
                        "force","auto","macro" -> "macro"
                        "tiny","smt","atlas-b" -> name
                        else -> error("unsupported release engine $name")
                    })
                }
                "--timeout","-T" -> {
                    command.add("--timeout-ms")
                    command.add(Math.multiplyExact(args[i++].toLong(),1000L).toString())
                }
                else -> command.add(map[key] ?: key)
            }
        }
        exitProcess(ProcessBuilder(command).inheritIO().start().waitFor())
    }
}
