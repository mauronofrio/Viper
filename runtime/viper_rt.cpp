// Viper runtime implementation. Compiled once and cached by build.py.
#include "viper_rt.hpp"
#include <algorithm>
#include <cerrno>
#include <charconv>
#include <chrono>
#include <clocale>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <cwctype>
#include <filesystem>
#include <random>
#include <thread>
#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <fcntl.h>
#include <io.h>
#undef min
#undef max
#else
#include <pthread.h>
#include <unistd.h>
extern char** environ;
#endif
namespace vp {
static std::vector<std::string>& names() { static auto* n = new std::vector<std::string>(); return *n; }
static std::string tname(const V& v);
static const V& uw(const V& v);                    // builtin payload of a subclass instance, or v itself
static bool is_same(const V& a, const V& b);
static bool has_class(const V& v);
static const V* class_lookup(const V& v, int id);
static bool user_dunder(const V& v, const char* n, V& out);
static V bind_attr(const V& f, const V& self);
template <class... A> static V call_unbound(const V& f0, const V& self, const A&... a);
static V pct_format(const std::string& f, const V& args);
static bool num_neg(const V& v) { return v.t == INT ? v.i < 0 : v.t == FLOAT ? v.f < 0 : v.is(K_BIG) && v.as<BigObj>()->neg; }
static std::filesystem::path upath(const std::string& s) { return std::filesystem::path(std::u8string(s.begin(), s.end())); }
static std::string pathstr(const std::filesystem::path& p) { auto u = p.u8string(); return std::string(u.begin(), u.end()); }
#include "rt_core.inc"
#include "rt_ops.inc"
#include "rt_obj.inc"
#include "rt_lib.inc"
}  // namespace vp
