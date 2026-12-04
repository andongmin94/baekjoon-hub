import java.io.*;
import java.util.*;

public class Main {
    public static void main(String[] args) throws IOException {
        BufferedReader br = new BufferedReader(new InputStreamReader(System.in));
        int t = 0;
        for (int i = 0; i < 10; i++) {
            int n = Integer.parseInt(br.readLine());
            if (n == 1) {
                t += 90;
            } else if (n == 2) {
                t += 180;
            } else if (n == 3) {
                t -= 90;
            }
        }
        t = ((t % 360) + 360) % 360;
        if (t == 0) System.out.println("N");
        if (t == 90) System.out.println("E");
        if (t == 270) System.out.println("W");
        if (t == 180) System.out.println("S");
    }
}
