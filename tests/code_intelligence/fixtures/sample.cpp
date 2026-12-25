#include <iostream>
#include <string>

class Animal {
public:
    std::string species = "unknown";

    std::string speak(int volume) {
        return "noise";
    }

    static std::string kind() {
        return "animal";
    }
};

struct Helper {
    int value = 42;

    int add(int x, int y) {
        return x + y;
    }
};

int main() {
    Animal a;
    a.speak(1);
    return 0;
}
