import cmu.s3d.ltl.samples2ltl.*;
import cmu.s3d.ltl.*;
import java.nio.file.*;
import java.security.MessageDigest;
import java.util.*;
class ReadTask {
    public static void main(String[] args) throws Exception {
        for(String f:args){
            Task t=TaskParser.INSTANCE.parseTask(Files.readString(Path.of(f)));
            if (!t.getExpected().equals(List.of("")) || !t.getExcludedOperators().equals(List.of("prop"))) throw new AssertionError(f);
            StringBuilder b=new StringBuilder();
            for(List<LassoTrace> traces: List.of(t.getPositiveExamples(),t.getNegativeExamples())){
                for(LassoTrace w:traces){
                    List<String> rows=new ArrayList<>();
                    for(State s:w.getTrace()){
                        StringJoiner bits=new StringJoiner(",");
                        for(String x:t.getLiterals())bits.add(s.getValues().get(x)?"1":"0");
                        rows.add(bits.toString());
                    }
                    b.append(String.join(";",rows)+"::"+w.getPrefix().size()+"\n");
                }
                b.append("---\n");
            }
            String model=t.buildLearner(null,true).generateAlloyModel();
            System.out.println(t.getMaxNumOfOP()+" "+hash(b.toString())+" "+hash(t.getCustomConstraints())+" "+hash(model));
        }
    }
    static String hash(String s)throws Exception {
        return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(s.getBytes(java.nio.charset.StandardCharsets.UTF_8)));
    }
}
