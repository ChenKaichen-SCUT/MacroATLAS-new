import java.nio.file.*;
import edu.mit.csail.sdg.alloy4.A4Reporter;
import edu.mit.csail.sdg.parser.CompUtil;
import edu.mit.csail.sdg.translator.A4Options;
import edu.mit.csail.sdg.translator.TranslateAlloyToKodkod;

/** Replay exported texts with no learner classes or original solution bindings. */
class ReplayAux {
    public static void main(String[] argv) throws Exception {
        for (String file : Files.readAllLines(Path.of(argv[0]))) {
            String source = Files.readString(Path.of(file));
            var module = CompUtil.parseEverything_fromString(A4Reporter.NOP, source);
            if (module.getAllCommands().size() != 1) throw new IllegalArgumentException(file);
            var options = new A4Options();
            options.solver = source.contains("minsome") || source.contains("maxsome") || source.contains("softno")
                    ? A4Options.SatSolver.SAT4JMax : A4Options.SatSolver.SAT4J;
            var solution = TranslateAlloyToKodkod.execute_command(A4Reporter.NOP, module.getAllReachableSigs(),
                    module.getAllCommands().get(0), options);
            System.out.println(file + (solution.satisfiable() ? " SAT" : " UNSAT"));
        }
    }
}
