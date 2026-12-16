import edu.mit.csail.sdg.alloy4.*;
import edu.mit.csail.sdg.parser.*;
import edu.mit.csail.sdg.translator.*;
public class Grades {
 public static void main(String[] x) throws Exception{
  for(String g:new String[]{
    "fact { maxsome a }","fact { minsome a }","fact { maxsome[0] a minsome[1] b }",
    "fact { maxsome a minsome[1] b }","fact { maxsome[1] a minsome b }",
    "fact { maxsome[1] a minsome[1] b }","fact { minsome[1] b maxsome[1] a }",
    "fact { maxsome[1] a maxsome[1] a maxsome[1] a minsome[1] b }",
    "fact { maxsome[1] (a+a+a) minsome[1] b }",
    "soft fact { some a }", "soft[2] fact { #a = 2 and #b = 3 } soft fact { #a = 1 }",
    "soft[2] fact { #a = 2 and #b = 3 } soft[2] fact { #a = 1 }",
    "fact { softno a }","fact { #N=8 }","fact { #N<0 }",
    "fact { no (N-N) => minsome (N-N) }","fact { some (N-N) => minsome (N-N) }"
  }){
   var src="sig N {} one sig D { a,b: set N } fact { (#a=1 and #b=1) or (#a=2 and #b=3) } "+g+" run {} for exactly 8 N";
   var opt=new A4Options(); opt.solver=A4Options.SatSolver.SAT4JMax;opt.noOverflow=false; opt.inferPartialInstance=true;
   System.out.print(g+"\t");
   try {
    var w=CompUtil.parseEverything_fromString(A4Reporter.NOP,src);
    var sol=TranslateAlloyToKodkod.execute_command(A4Reporter.NOP,w.getAllReachableSigs(),w.getAllCommands().get(0),opt);
    if(!sol.satisfiable()){System.out.println("UNSAT");continue;}
    for(String expr:new String[]{"a","b"})System.out.print(((A4TupleSet) sol.eval(CompUtil.parseOneExpression_fromString(w,expr))).size()+" ");
    System.out.println();
   }catch(Exception ex){System.out.println("ERR "+ex.toString().replace('\n',' '));}
  }
 }
}
