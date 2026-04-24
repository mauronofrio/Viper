CPP_INCLUDE = "<random>"
CPP_NAMESPACE = "_viper_random"
CPP_PREAMBLE = """namespace _viper_random {
    static std::mt19937 rng(std::random_device{}());
    static int randint(int a, int b) {
        return std::uniform_int_distribution<int>(a, b)(rng);
    }
    static double random() {
        return std::uniform_real_distribution<double>(0.0, 1.0)(rng);
    }
    static double uniform(double a, double b) {
        return std::uniform_real_distribution<double>(a, b)(rng);
    }
}"""

def randint(a: int, b: int) -> int: ...
def random() -> float: ...
def uniform(a: float, b: float) -> float: ...
