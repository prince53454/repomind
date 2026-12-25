package demo;

import java.util.List;
import java.util.ArrayList;

public class Animal {
    public String species = "unknown";

    public String speak(int volume) {
        return "noise";
    }

    public static String kind() {
        return "animal";
    }
}

class Helper {
    int value = 42;

    int add(int x, int y) {
        return x + y;
    }
}
