import java.io.*;
import java.util.*;

public class Main {
    public static void main(String[] args) throws IOException {
        
        Scanner sc = new Scanner(System.in);
        String s = sc.nextLine();
        int n = 100;
        int k = 0;
        while(n > 0) {
            n--;
            int a = s.charAt(0) - '0';
            String next = String.valueOf(a * s.length());

            if (s.equals(next)) {
                System.out.println("FA");
                k++;
                break;
            }
            s = next;
        }
        if (k == 0) {
            System.out.println("NFA");
        }
    }
}
