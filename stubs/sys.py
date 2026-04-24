CPP_INCLUDE = "<cstdlib>"
CPP_NAMESPACE = "_viper_sys"
CPP_PREAMBLE = """namespace _viper_sys {
    static void exit(int code = 0) { std::exit(code); }
}"""

def exit(code: int) -> None: ...
