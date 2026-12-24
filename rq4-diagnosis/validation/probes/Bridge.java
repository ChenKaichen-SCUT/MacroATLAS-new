import java.io.*;
import java.util.*;
import java.lang.reflect.*;

class Bridge {
    static Class<?> c;
    static Field[] fields;
    static Method call;
    static PrintStream sink=System.out;
    static ByteArrayOutputStream out=new ByteArrayOutputStream(),err=new ByteArrayOutputStream();
    static String state(Object obj)throws Exception{
        Map<Object,Integer> arrays=new IdentityHashMap<>();
        StringJoiner join=new StringJoiner(",");
        for(Field f:fields){
            Object value=f.get(obj);
            if(value instanceof int[] a){
                if(!arrays.containsKey(a))arrays.put(a,arrays.size());
                value=arrays.get(a)+":"+Arrays.toString(a).replace(",",";");
            }
            join.add(value.toString());
        }
        return join.toString();
    }
    static String tick(Object target,String sym) throws Exception {
        out.reset();err.reset();
        String status="";
        try{call.invoke(target,sym);}
        catch(InvocationTargetException ex){
            status=ex.getCause() instanceof IllegalArgumentException?"REJECT":"EXCEPTION";
        }
        System.out.flush();System.err.flush();
        String data=out.toString().strip().replace("\n","|");
        if(err.size()!=0)status="STDERR";
        if(!status.isEmpty())return data.isEmpty()?status:status+"|"+data;
        return data.isEmpty()?"SILENT":data;
    }
    public static void main(String[] args)throws Exception{
        c=Class.forName(args[0]);
        fields=c.getFields();
        for(Field f:c.getDeclaredFields())if(Modifier.isStatic(f.getModifiers())&&!f.getName().equals("stdin"))throw new Error(f.getName());
        call=c.getMethod("calculateOutput",String.class);
        var input=new BufferedReader(new InputStreamReader(System.in));
        var cons=c.getConstructor();
        System.setOut(new PrintStream(out,true));System.setErr(new PrintStream(err,true));
        sink.println(String.join(",",Arrays.stream(fields).map(Field::getName).toList()));
        String reset=state(cons.newInstance());sink.println(reset);
        for(String s;(s=input.readLine())!=null;){
            var target=cons.newInstance();
            String[] tokens=s.split(" ");
            if(tokens[0].equals("D")){
                if(!reset.equals(state(target)))throw new Error();
                for(int i=1;i<tokens.length;i++){
                    String before=state(target);
                    String y=tick(target,tokens[i]);
                    sink.println(i+"\t"+before+"\t"+tokens[i]+"\t"+y+"\t"+state(target)+"\t"+out.toString().replace("\n","|")+"\t"+err.toString().replace("\n","|"));
                    if(y.equals("REJECT")||y.equals("EXCEPTION"))break;
                }
                sink.println("END");
            }else{
                StringJoiner seq=new StringJoiner(" ");
                for(int i=1;i<tokens.length;i++){
                    String y=tick(target,tokens[i]);
                    seq.add(y);
                    if(y.equals("REJECT")||y.equals("EXCEPTION"))break;
                }
                sink.println(seq.toString()+(tokens[0].equals("T")?"\t"+state(target):""));
            }
        }
    }
}
