package edu.mit.csail.sdg.translator;

import java.nio.file.*;
import java.io.*;
import java.util.*;
import cmu.s3d.ltl.samples2ltl.TaskParser;
import cmu.s3d.ltl.learning.AlloyMaxBase;
import edu.mit.csail.sdg.alloy4.*;
import edu.mit.csail.sdg.parser.*;

public class Native {
  static int n(CompModule w,A4Solution sol,String expr)throws Exception{
    return ((A4TupleSet)sol.eval(CompUtil.parseOneExpression_fromString(w,expr))).size();
  }
  static void run(Path p,Path folder)throws Exception {
    var opt=AlloyMaxBase.Companion.defaultAlloyOptions();
    var name=p.getFileName().toString().split("\\.")[0];
    var out=folder.resolve(name);
    Files.createDirectories(out);
    var task=TaskParser.INSTANCE.parseTask(Files.readString(p));
    var learner=task.buildLearner(opt,true);
    var code=learner.generateAlloyModel();
    var bound=task.getMaxNumOfOP()+task.getLiterals().size();
    int s=Math.min(6,Math.max(3,task.getMaxNumOfOP()/2));
    boolean done=false;
    for(int b=Math.min(s,bound);;b=Math.min(b+2,bound)){
      String m=String.format(code,b);
      Files.writeString(out.resolve(b+".als"),m);
      String tag=name+"\t"+b+"\t"+(done?"after-stop":"cli");
      try(var log=new PrintWriter(Files.newBufferedWriter(out.resolve(b+".scope")))){
        var rep=new A4Reporter(){public void scope(String msg){log.print(msg);}};
        var w=CompUtil.parseEverything_fromString(rep,m);
        var cmd=w.getAllCommands().get(0);
        var sigs=w.getAllReachableSigs();
        var pair=ScopeComputer.compute(rep,opt,sigs,cmd);
        var model=pair.a;
        var sc=pair.b;
        BoundsComputer.compute(rep,model,sc,sigs);
        log.println("bits="+model.getBitwidth()+" maxseq="+model.getMaxSeq());
        log.println("name\tscope\texact\tlower\tupper");
        int upper=-1;
        for(var sig:sigs) if(!sig.builtin) {
          var expr=model.a2k(sig);
          log.println(sig.label+"\t"+sc.sig2scope(sig)+"\t"+sc.isExact(sig)+"\t"+model.query(false,expr,false).size()+"\t"+model.query(true,expr,false).size());
          if(sig.label.equals("this/DAGNode"))upper=sc.sig2scope(sig);
        }
        log.flush();
        var sol=TranslateAlloyToKodkod.execute_command(A4Reporter.NOP,sigs,cmd,opt);
        System.out.print(tag+"\t"+upper+"\t");
        if(sol.satisfiable()){
          done=true;
          System.out.println("SAT\t"+n(w,sol,"DAGNode")+"\t"+n(w,sol,"childrenAndSelfOf[root]")+"\t"+n(w,sol,"l+r")+"\t"+n(w,sol,"subDAG[root]"));
          Files.writeString(out.resolve(b+".solution"),sol.toString());
        } else System.out.println("UNSAT");
      }catch(Exception err){System.out.println(tag+"\t-\t"+err.getClass().getSimpleName());Files.writeString(out.resolve(b+".error"),err.toString());break;}
      if (b==bound)break;
    }
  }
  public static void main(String[] args)throws Exception{
    var folder=Path.of(args[0]); Files.createDirectories(folder);
    System.out.println("name\trequest\tphase\teffective\tresult\tV\tA\tE\tEA");
    for(int i=1;i<args.length;i++){
      try{run(Path.of(args[i]),folder);}catch(Exception ex){System.out.println(args[i]+"\t"+ex);}
      try(var log=new PrintStream(Files.newOutputStream(folder.resolve(Path.of(args[i]).getFileName()+".cli")))){
        var orig=System.out;
        try{System.setOut(log);cmu.s3d.ltl.app.CLIKt.main(new String[]{"--_run",args[i],"--model"});}
        catch(Exception ex){log.println(ex);}
        finally{System.setOut(orig);}
      }
    }
  }
}
