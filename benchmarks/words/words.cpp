#include <iostream>
#include <sstream>
#include <string>
#include <unordered_map>
int main() {
    std::unordered_map<std::string, long long> count;
    for (int r = 0; r < 500000; ++r) { std::istringstream in("the quick brown fox " + std::to_string(r % 1000)); std::string w; while (in >> w) ++count[w]; }
    std::cout << count.size() << " " << count["the"] << " " << count["7"] << "\n";
}
