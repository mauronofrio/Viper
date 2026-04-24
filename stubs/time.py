CPP_INCLUDE = ["<chrono>", "<thread>"]
CPP_NAMESPACE = "_viper_time"
CPP_PREAMBLE = """namespace _viper_time {
    static double time() {
        using namespace std::chrono;
        return duration<double>(system_clock::now().time_since_epoch()).count();
    }
    static void sleep(double s) {
        std::this_thread::sleep_for(std::chrono::duration<double>(s));
    }
}"""

def time() -> float: ...
def sleep(seconds: float) -> None: ...
