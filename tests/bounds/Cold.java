import java.io.*;
import java.nio.file.*;
import org.sat4j.core.VecInt;
import org.sat4j.minisat.SolverFactory;
import org.sat4j.specs.*;

/** Offline only. Fresh instances reading complete snapshots with query units. */
public final class Cold {
    static boolean decide(Path file) throws Exception {
        ISolver s=SolverFactory.newDefault();
        try(BufferedReader r=Files.newBufferedReader(file)) {
            String[] header=r.readLine().split(" ");
            s.newVar(Integer.parseInt(header[2]));
            int n=Integer.parseInt(header[3]);
            for (int i=0; i<n; i++) {
                VecInt c=new VecInt();
                for (String token:r.readLine().split(" ")) {
                    int lit=Integer.parseInt(token);
                    if (lit!=0) c.push(lit);
                }
                s.addClause(c);
            }
            if (r.readLine()!=null) throw new IOException();
            return s.isSatisfiable();
        } catch (ContradictionException contradiction) { return false; }
        finally { s.reset(); }
    }
    public static void main(String[] args) throws Exception {
        for (String line:Files.readAllLines(Path.of(args[0]))) {
            String[] item=line.split(" ",2);
            boolean result=decide(Path.of(item[1]));
            if (result!=item[0].equals("SAT")) throw new AssertionError(line);
            System.out.println(line);
        }
    }
}
