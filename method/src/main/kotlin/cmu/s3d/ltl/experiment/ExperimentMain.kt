package cmu.s3d.ltl.experiment

import cmu.s3d.ltl.extensions.ReleaseEntry

object ExperimentMain {
    @JvmStatic fun main(args: Array<String>) { ReleaseEntry.dispatch(args) }
}
