import java.io.*;
import java.util.*;

public class Main {
    public static void main(String[] args) throws IOException {
        BufferedReader br = new BufferedReader(new InputStreamReader(System.in));
        StringTokenizer st = new StringTokenizer(br.readLine());
        int x = Integer.parseInt(st.nextToken());
        int y = Integer.parseInt(st.nextToken());
        int x_ = 0, y_ = 0;
        for (int i = 1; i <= x; i++) {
            x_ *= 10;
            x_++;
        }
        for (int i = 1; i <= y; i++) {
            y_ *= 10;
            y_++;
        }
        System.out.println(x_+y_);
    }
}
