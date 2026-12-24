import java.nio.file.*;
import java.lang.management.*;
import cmu.s3d.ltl.samples2ltl.*;
import edu.mit.csail.sdg.alloy4.A4Reporter;
import edu.mit.csail.sdg.parser.CompUtil;
class Front {
    static String group(String[] a,int l,int r) {
        if(l+1==r)return a[l];
        int k=(l+r)/2;
        return "("+group(a,l,k)+" + "+group(a,k,r)+")";
    }
    public static void main(String[] args) throws Throwable {
        System.out.println(ManagementFactory.getRuntimeMXBean().getInputArguments());
        System.out.println("stack "+ManagementFactory.getPlatformMXBean(com.sun.management.HotSpotDiagnosticMXBean.class).getVMOption("ThreadStackSize"));
        var t=TaskParser.INSTANCE.parseTask(Files.readString(Path.of(args[0])));
        System.out.println("parsed task");
        var l=t.buildLearner(null,true);
        System.out.println("learner");
        String a=String.format(l.generateAlloyModel(),6);
        System.out.println("formatted "+a.length());
        var f=Path.of(args[0]+".als");
        if(Files.exists(f)){if(!a.equals(Files.readString(f)))throw new Error();}
        else Files.writeString(f,a);
        StringBuilder b=new StringBuilder();
        for(String line:a.split("\n",-1)){
            int start=-1,end=-1;
            if(line.contains("next = ")&&args[1].contains("n")){
                start=line.indexOf("next = ")+7;end=line.length();
            }
            if(line.endsWith(") & valuation")&&args[1].contains("f")){
                start=line.indexOf("no (")+4;end=line.indexOf(") & valuation");
            }
            if(start>=0){
                String[] z=line.substring(start,end).split(" \\+ ");
                line=line.substring(0,start)+group(z,0,z.length)+line.substring(end);
            }
            b.append(line).append("\n");
        }
        String q=b.substring(0,b.length()-1);
        System.out.println("parse "+q.length());
        try{
            var w=CompUtil.parseEverything_fromString(A4Reporter.NOP,q);
            System.out.println("parsed "+w.getAllCommands().size());
        }catch(Throwable e){e.printStackTrace();System.exit(1);}
    }
}
