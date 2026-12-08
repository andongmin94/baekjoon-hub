import java.io.*;
import java.util.*;

public class Main {
    public static void main(String[] args) throws IOException {
        Scanner sc = new Scanner(System.in);
        
        int s = sc.nextInt();
        int m_a = sc.nextInt();
        int f_ab = sc.nextInt();
        int m_b  = sc.nextInt();
        
        if (s <= 240 || s <= m_a + f_ab + m_b) {
            System.out.println("high speed rail");
        } else {
            System.out.println("flight");
        }
    }
}
