import edu.mit.csail.sdg.alloy4.A4Reporter;
import edu.mit.csail.sdg.parser.CompUtil;
import edu.mit.csail.sdg.translator.*;
import java.nio.file.Path;

public class Soft {
    public static void main(String[] args) throws Exception {
        A4Options opt = new A4Options();
        opt.solver = A4Options.SatSolver.OpenWBOWeighted;
        opt.solverDirectory = Path.of("lib").toAbsolutePath().toString();
        opt.inferPartialInstance = true;
        for (var premise : new String[]{"no l no r", "l=r", "some l"}) {
            for (var operation : new String[]{"minsome", "softno", "maxsome[2]"}) {
                var text = "sig N {l,r: set N} fact { " + premise +
                           " } run { " + operation + " (l+r) } for exactly 2 N";
                var m = CompUtil.parseEverything_fromString(A4Reporter.NOP,text);
                System.out.print(text + "\t");
                var answer = TranslateAlloyToKodkod.execute_command(A4Reporter.NOP,
                                 m.getAllReachableSigs(),m.getAllCommands().get(0),opt);
                if (!answer.satisfiable()) System.out.println("UNSAT");
                else {
                    var rel = CompUtil.parseOneExpression_fromString(m,"l+r");
                    var pairs = (A4TupleSet)answer.eval(rel);
                    System.out.println("SAT\t"+pairs.size());
                }
            }
        }
    }
}
