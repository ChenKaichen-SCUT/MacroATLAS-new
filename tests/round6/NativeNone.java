import edu.mit.csail.sdg.alloy4.A4Reporter;
import edu.mit.csail.sdg.alloy4.Err;
import edu.mit.csail.sdg.parser.CompUtil;

/** Frozen Alloy parser only. No learning problem or SAT invocation. */
public class NativeNone {
    public static void main(String[] args) throws Exception {
        String prefix="abstract sig DAGNode { l: set DAGNode }\nsig F extends DAGNode {}\n"
            +"pred ok[e: DAGNode->DAGNode] { no e }\n";
        for (String e : new String[]{"ok[none]", "ok[none->none]", "no (some F => none else l)"}) {
            System.out.println(e);
            try {
                CompUtil.parseEverything_fromString(new A4Reporter(),prefix+"fact { "+e+" }\nrun {} for 2");
                System.out.println("ACCEPT");
            } catch (Err err) {
                System.out.println("REJECT "+err);
            }
        }
    }
}
