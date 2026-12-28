import java.lang.instrument.*;
import java.security.ProtectionDomain;
import java.nio.file.*;
import java.util.*;
import java.io.*;
import java.lang.reflect.Field;
import jdk.internal.org.objectweb.asm.*;
import edu.mit.csail.sdg.translator.*;
import edu.mit.csail.sdg.ast.Sig;
import edu.mit.csail.sdg.parser.*;
import cmu.s3d.ltl.learning.LTLLearningSolution;

public class Observe {
    static Path dest=Path.of(System.getenv("CAPTURE"));
    static long pid=ProcessHandle.current().pid();
    static synchronized void event(String type, String info) {
        try {
            Files.writeString(dest.resolve("jvm-"+pid+".tsv"),System.nanoTime()+"\t"+type+"\t"+info+"\n",
              StandardOpenOption.CREATE,StandardOpenOption.APPEND);
        } catch(Throwable t) { t.printStackTrace(); }
    }
    public static void premain(String args,Instrumentation inst) {
        Module base=Object.class.getModule();
        inst.redefineModule(base,Set.of(),Map.of("jdk.internal.org.objectweb.asm",Set.of(Observe.class.getModule())),Map.of(),Set.of(),Map.of());
        inst.addTransformer(new Listener());
        event("START",System.getProperty("sun.java.command"));
        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            synchronized(running) {
                for(Process p:running) {
                    try { event("EXIT",p.pid()+"\t"+p.exitValue()); }
                    catch(IllegalThreadStateException ex) { event("STILL_LIVE",String.valueOf(p.pid())); }
                }
            }
        }));
    }
    static final List<Process> running=Collections.synchronizedList(new ArrayList<>());
    public static void spawned(Process p) {
        try {
            running.add(p);
            event("SPAWN",p.pid()+"\t"+p.info().commandLine().orElse(""));
        } catch(Throwable t) { event("OBSERVER_ERROR",t.toString()); }
    }
    public static void code(int exit) { event("WAIT",String.valueOf(exit)); }
    public static void chosen() { event("SELECT","OpenWBOWeighted"); }
    public static void command(String[] cmd) { event("NATIVE_COMMAND",String.join("\t",cmd)); }
    public static void graph(Object obj) {
        try { Graph.dump((LTLLearningSolution)obj); event("GRAPH","first"); }
        catch(Throwable t) { event("OBSERVER_ERROR",t.toString()); t.printStackTrace(); }
    }
    static class Listener implements ClassFileTransformer {
        public byte[] transform(ClassLoader loader,String name,Class<?> old,ProtectionDomain pd,byte[] bytes) {
            if(name==null) return null;
            final boolean cli=name.equals("cmu/s3d/ltl/app/CLI");
            final boolean solution=name.equals("cmu/s3d/ltl/learning/LTLLearningSolution");
            final boolean factory=name.equals("kodkod/engine/satlab/SATFactory");
            final boolean external=name.equals("kodkod/engine/satlab/ExternalMaxSolver");
            if(!(cli||solution||factory||external)) return null;
            try {
                ClassReader r=new ClassReader(bytes);
                ClassWriter w=new ClassWriter(r,ClassWriter.COMPUTE_MAXS);
                r.accept(new ClassVisitor(Opcodes.ASM8,w) {
                    public MethodVisitor visitMethod(int access,String method,String descriptor,String sig,String[] ex) {
                        MethodVisitor out=super.visitMethod(access,method,descriptor,sig,ex);
                        return new MethodVisitor(Opcodes.ASM8,out) {
                            void report(String n,String d){ super.visitMethodInsn(Opcodes.INVOKESTATIC,"Observe",n,d,false); }
                            public void visitCode() {
                                super.visitCode();
                                if(solution && method.equals("getLTL2") && descriptor.equals("()Ljava/lang/String;")) {
                                    super.visitVarInsn(Opcodes.ALOAD,0); report("graph","(Ljava/lang/Object;)V");
                                }
                                if(factory && method.equals("OpenWBOWeighted")) report("chosen","()V");
                            }
                            public void visitMethodInsn(int op,String owner,String m,String d,boolean itf) {
                                boolean nativeExec=external && owner.equals("java/lang/Runtime") && m.equals("exec") && d.equals("([Ljava/lang/String;)Ljava/lang/Process;");
                                if(nativeExec){ super.visitInsn(Opcodes.DUP); report("command","([Ljava/lang/String;)V"); }
                                super.visitMethodInsn(op,owner,m,d,itf);
                                if(nativeExec || (cli && owner.equals("java/lang/ProcessBuilder") && m.equals("start"))) {
                                    super.visitInsn(Opcodes.DUP); report("spawned","(Ljava/lang/Process;)V");
                                }
                                if(cli && owner.equals("java/lang/Process") && m.equals("waitFor") && d.equals("()I")) {
                                    super.visitInsn(Opcodes.DUP); report("code","(I)V");
                                }
                            }
                        };
                    }
                },0);
                event("HOOK",name); return w.toByteArray();
            } catch(Throwable t) { event("OBSERVER_ERROR",t.toString()); return null; }
        }
    }
    static class Graph {
        static Object value(LTLLearningSolution s,String name) throws Exception {
            Field f=LTLLearningSolution.class.getDeclaredField(name); f.setAccessible(true); return f.get(s);
        }
        static void dump(LTLLearningSolution s) throws Exception {
            CompModule world=(CompModule)value(s,"world");
            A4Solution a=(A4Solution)value(s,"alloySolution");
            List<String> lines=new ArrayList<>();
            lines.add("pid\t"+pid); lines.add("scope\t"+value(s,"numOfNode"));
            lines.add("rootID\t"+s.getRoot());
            for(Sig sig:world.getAllReachableSigs()) {
                if(sig.builtin) continue;
                lines.add("signature\t"+sig.label);
                for(A4Tuple row:a.eval(sig)) lines.add("member\t"+sig.label+"\t"+row.atom(0));
            }
            for(String key:new String[]{"root","l","r","DAGNode"}) {
                A4TupleSet val=(A4TupleSet)a.eval(CompUtil.parseOneExpression_fromString(world,key));
                for(A4Tuple row:val) {
                    String id=row.atom(0);
                    lines.add(key+"\t"+id+(val.arity()==2?"\t"+row.atom(1):""));
                    if(key.equals("DAGNode")) {
                        LTLLearningSolution.Node node=s.getNodeAndChildren(id);
                        lines.add("node\t"+id+"\t"+node.getName()+"\t"+node.getLeft()+"\t"+node.getRight());
                    }
                }
            }
            Path p=dest.resolve("graph.tmp");
            Files.write(p,lines,StandardOpenOption.CREATE_NEW);
            Files.move(p,dest.resolve("graph.tsv"),StandardCopyOption.ATOMIC_MOVE);
        }
    }
}
