package cmu.s3d.ltl.extensions

import java.io.File
import kotlin.system.exitProcess

/** Intercept a versioned invocation before any historical parser, bound or fallback. */
object ReleaseEntry {
    fun dispatch(args: Array<String>) {
        if (args.none { it.substringBefore('=') == "--semantics" }) {
            require(args.none { it.substringBefore('=') == "--materialization" }) {
                "materialization requires explicit ATLAS semantics"
            }
            return
        }
        // Resolve against the built checkout. Relative request/output arguments
        // deliberately stay relative to the original caller.
        val location = File(ReleaseEntry::class.java.protectionDomain.codeSource.location.toURI())
        val script = generateSequence(location) { it.parentFile }
            .map { File(it, "scripts/solve_extensions.py") }.firstOrNull { it.isFile }
            ?: error("missing versioned solver beside the built checkout")
        val command = mutableListOf(System.getenv("PYTHON") ?: "python3", "-B", script.absolutePath)
        val map = mapOf("--file" to "--request", "--filename" to "--request", "-f" to "--request",
            "--macro-debug" to "--output", "--macro-max-binary" to "--b", "--macro-search" to "--search",
            "-A" to "--findAny", "-e" to "--expected")
        var i = 0
        while (i < args.size) {
            val token = args[i++]
            val key = token.substringBefore('=')
            fun value(): String = if ('=' in token) token.substringAfter('=') else
                args.getOrNull(i++) ?: error("missing value for $key")
            when (key) {
                "--mode", "--macro" -> {
                    val engine = when (val name = value()) {
                        "force", "auto", "macro" -> "macro"
                        "tiny", "smt", "atlas-b" -> name
                        else -> error("unsupported release engine $name")
                    }
                    command.add("--engine=$engine")
                }
                "--timeout", "-T" -> {
                    val ms = Math.multiplyExact(value().toLong(), 1000L)
                    command.add("--timeout-ms=$ms")
                }
                else -> command.add((map[key] ?: key) + token.removePrefix(key))
            }
        }
        exitProcess(ProcessBuilder(command).inheritIO().start().waitFor())
    }
}
