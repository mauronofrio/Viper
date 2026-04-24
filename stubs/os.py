CPP_INCLUDE = ["<cstdlib>", "<filesystem>"]
CPP_NAMESPACE = "_viper_os"
CPP_PREAMBLE = """namespace _viper_os {
    static std::string getcwd() {
        return std::filesystem::current_path().string();
    }
    static bool path_exists(const std::string& p) {
        return std::filesystem::exists(p);
    }
    static std::string path_join(const std::string& a, const std::string& b) {
        return (std::filesystem::path(a) / b).string();
    }
    static std::string path_basename(const std::string& p) {
        return std::filesystem::path(p).filename().string();
    }
    static std::string path_dirname(const std::string& p) {
        return std::filesystem::path(p).parent_path().string();
    }
    static std::string getenv(const std::string& k, const std::string& def = "") {
        const char* v = std::getenv(k.c_str());
        return v ? std::string(v) : def;
    }
}"""

def getcwd() -> str: ...
def getenv(key: str, default: str) -> str: ...
