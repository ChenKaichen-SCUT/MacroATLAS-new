import java.io.*;
import java.security.MessageDigest;
import java.util.*;
import static java.nio.charset.StandardCharsets.US_ASCII;
import org.sat4j.core.VecInt;
import org.sat4j.minisat.SolverFactory;
import org.sat4j.specs.*;

/** One stream per request. Only BEGIN creates a solver. No formula parser. */
public final class ReleaseSolver {
    private ISolver solver;
    private String request, session, base, chain;
    private int sequence, step, width, call, high, conflict;
    private int[] projection;

    private static void expect(boolean value) throws IOException {
        if (!value) throw new IOException("invalid incremental frame");
    }
    private static String hash(byte[] bytes) throws Exception {
        return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
    }
    private static String hash(String text) throws Exception {
        return hash(text.getBytes(US_ASCII));
    }
    private static int nat(String s) throws IOException {
        int i = Integer.parseInt(s);
        expect(i >= 0 && Integer.toString(i).equals(s));
        return i;
    }
    private VecInt literals(String line, boolean clause) throws IOException {
        VecInt out = new VecInt();
        int start = 0;
        if (line.isEmpty() && !clause) return out;
        while (true) {
            int end = line.indexOf(' ', start);
            int i = Integer.parseInt(line, start, end < 0 ? line.length() : end, 10);
            if (clause && end < 0) {
                expect(i == 0 && out.size() > 0);
                return out;
            }
            expect(i != 0 && i <= high && i >= -high);
            out.push(i);
            if (end < 0) return out;
            start = end + 1;
        }
    }
    private void load(byte[] payload, int count, boolean begin) throws Exception {
        solver.newVar(high);
        BufferedReader input = new BufferedReader(new InputStreamReader(new ByteArrayInputStream(payload), US_ASCII));
        if (begin) {
            VecInt ids = literals(input.readLine(), false);
            projection = Arrays.copyOf(ids.toArray(), ids.size());
            int prev = 1;
            for (int id : projection) {
                expect(id > prev);
                solver.registerLiteral(id);
                prev = id;
            }
        }
        expect(payload[payload.length-1] == '\n');
        for (int i=1; i<=count; i++) {
            VecInt row = literals(input.readLine(), true);
            if (conflict == 0) {
                try { solver.addClause(row); }
                catch (ContradictionException ex) {
                    if (!begin) throw ex;
                    conflict = i;
                }
            }
        }
        expect(input.readLine() == null);
    }
    private String solve(byte[] payload, long ms, StringBuilder answer) throws Exception {
        String text = new String(payload, US_ASCII);
        expect(text.substring(0,64).matches("[0-9a-f]{64}"));
        expect(text.length()==64 || (text.length()>65 && text.charAt(64)==' '));
        VecInt assumptions = literals(text.length()==64 ? "" : text.substring(65), false);
        solver.setTimeoutMs(ms);
        try {
            if (!solver.isSatisfiable(assumptions)) return "UNSAT";
        } catch (TimeoutException timeout) { return "TIMEOUT"; }
        int[] values = new int[high+1];
        for (int x : solver.model()) {
            expect(x!=0 && x<=high && x>=-high && values[Math.abs(x)]==0);
            values[Math.abs(x)]=x;
        }
        for (int id : projection) {
            expect(values[id]!=0);
            answer.append(' ').append(values[id]);
        }
        return "SAT";
    }
    private void operation(String header, InputStream in) throws Exception {
        String[] h = header.split(" ",-1);
        expect(h.length==15);
        String op=h[0];
        int number=nat(h[3]), m=nat(h[4]), seq=nat(h[5]), id=nat(h[6]);
        int first=nat(h[9]), last=nat(h[10]), count=nat(h[11]), length=nat(h[14]);
        long ms=Long.parseLong(h[13]);
        expect(seq==++sequence && ms>0);
        for (int j : new int[]{1,2,7,8,12}) expect(h[j].matches("[0-9a-f]{64}"));
        byte[] data=in.readNBytes(length);
        expect(data.length==length && hash(data).equals(h[12]));
        boolean begin=op.equals("BEGIN"), growing=begin || op.equals("APPEND");
        if (request==null) request=h[1];
        expect(request.equals(h[1]));
        if (begin) {
            expect(solver==null && number==step+1 && m>width && h[7].equals(h[12]));
            base=chain=h[7];
            session=h[2];
            step=number;
            width=m;
        }
        expect(number==step && m==width && h[2].equals(session) && h[7].equals(base)
                && h[8].equals(chain) && (begin || solver!=null));
        expect(growing ? first==high+1 && last>high && count>0 : first==0 && last==high && count==0);
        expect(op.equals("ASK") ? id==call+1 : id==0);
        expect(conflict==0 || op.equals("END"));
        StringBuilder output = new StringBuilder();
        String status="OK";
        long start=System.nanoTime();
        if (growing) {
            if (begin) solver=SolverFactory.newDefault();
            high=last;
            load(data,count,begin);
            if (!begin) chain=hash(chain+h[12]);
            if (conflict!=0) status="LOAD_CONFLICT";
        } else if (op.equals("ASK")) {
            call=id;
            status=solve(data,ms,output);
        } else {
            expect(op.equals("END") && length==0);
            solver.reset();
            solver=null;
            high=conflict=0;
            projection=null;
        }
        long cost=System.nanoTime()-start;
        System.out.print(hash(header)+" "+status+" "+cost+" "+conflict+output+"\n");
        System.out.flush();
        if (System.out.checkError()) throw new IOException("lost receiver");
    }
    public static void main(String[] args) throws Exception {
        ReleaseSolver process=new ReleaseSolver();
        InputStream in=new BufferedInputStream(System.in);
        StringBuilder line=new StringBuilder();
        for (int c; (c=in.read())!=-1;) {
            if (c=='\n') {
                process.operation(line.toString(),in);
                line.setLength(0);
            } else {
                expect(c>=32 && c<127 && line.length()<1024);
                line.append((char)c);
            }
        }
        expect(line.length()==0 && process.solver==null);
    }
}
