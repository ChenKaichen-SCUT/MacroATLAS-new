package cmu.s3d.ltl.extensions

import java.io.File
import kotlin.system.exitProcess

/** All invocations, including unmarked requests, use the same atlas-release CLI. */
object ReleaseEntry {
    fun dispatch(args: Array<String>): Nothing {
        val classes = File(ReleaseEntry::class.java.protectionDomain.codeSource.location.toURI())
        val script = generateSequence(classes) { it.parentFile }
            .map { File(it, "scripts/solve_extensions.py") }.first { it.isFile }
        val command = listOf("python3", "-I", "-B", script.absolutePath) + args
        exitProcess(ProcessBuilder(command).inheritIO().start().waitFor())
    }
}
