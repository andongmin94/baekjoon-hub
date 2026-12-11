import java.io.*;
import java.util.*;

public class Main {
    public static void main(String[] args) throws IOException {
        Scanner sc = new Scanner(System.in);
        int a = sc.nextInt();
        int b = sc.nextInt();
        int c = sc.nextInt();

        long x = (long) b * c;
        long y = (b + 1L) * c * (100 - a) / 100;

        System.out.println(Math.min(x, y));
    }
}