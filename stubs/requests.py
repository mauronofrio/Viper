CPP_INCLUDE = ["<string>", "<stdexcept>"]
CPP_NAMESPACE = "_viper_requests"
CPP_PREAMBLE = """namespace _viper_requests {
    static Response get(const std::string& url) {
        throw std::runtime_error("requests.get: not implemented (link with libcurl)");
        return Response{};
    }
    static Response post(const std::string& url, const std::string& data = "") {
        throw std::runtime_error("requests.post: not implemented (link with libcurl)");
        return Response{};
    }
    static Response put(const std::string& url, const std::string& data = "") {
        throw std::runtime_error("requests.put: not implemented (link with libcurl)");
        return Response{};
    }
    static Response delete_(const std::string& url) {
        throw std::runtime_error("requests.delete: not implemented (link with libcurl)");
        return Response{};
    }
}"""

class Response:
    text: str
    status_code: int
    ok: bool

def get(url: str) -> Response: ...
def post(url: str, data: str) -> Response: ...
def put(url: str, data: str) -> Response: ...
