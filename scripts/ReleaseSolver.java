import edu.mit.csail.sdg.alloy4.A4Reporter;
import edu.mit.csail.sdg.parser.CompUtil;
import edu.mit.csail.sdg.translator.*;
import java.io.*;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.util.*;

/** A persistent JVM with a fresh Alloy world and a new SAT4J invocation per request. */
public final class ReleaseSolver {
    private static final class Timing extends A4Reporter {
        long ready;
        @Override public void solve(int primaryVars, int totalVars, int clauses) {
            ready = System.nanoTime();
        }
    }

    private static void execute(String path, int serial) throws Exception {
        long begin = System.nanoTime();
        var reporter = new Timing();
        String model = Files.readString(Path.of(path), StandardCharsets.UTF_8);
        var module = CompUtil.parseEverything_fromString(reporter, model);
        if (module.getAllCommands().size()!=1) throw new IOException("command count");
        var opt = new A4Options();
        opt.solver = A4Options.SatSolver.SAT4J;
        opt.noOverflow = false;
        opt.symmetry = 0;
        var sol = TranslateAlloyToKodkod.execute_command(reporter, module.getAllReachableSigs(),
                module.getAllCommands().get(0), opt);
        long end = System.nanoTime();
        long cut = reporter.ready==0 ? end : reporter.ready;
        var row = new StringBuilder(sol.satisfiable() ? "SAT" : "UNSAT");
        row.append(" ").append(cut-begin).append(" ").append(end-cut);
        if (sol.satisfiable()) {
            for (var sig: module.getAllReachableSigs()) {
                if (!sig.label.equals("this/Cell")) continue;
                for (var field: sig.getFields()) {
                    if (sol.eval(field).size()!=0) row.append(" ").append(field.label.substring(1));
                }
            }
        }
        System.out.println(serial + " " + row);
    }

    public static void main(String[] args) throws Exception {
        try (var input = new BufferedReader(new InputStreamReader(System.in,StandardCharsets.UTF_8))) {
            int serial = 0;
            for (String path; (path=input.readLine())!=null;) {
                try { execute(path, ++serial); }
                catch (Throwable failure) {
                    failure.printStackTrace(System.err);
                    System.out.println("ERROR " + failure.toString().replaceAll("[\\r\\n]"," "));
                    break;
                }
            }
        }
    }
}
