// Viper runtime implementation. Compiled once and cached by build.py.
#include "viper_rt.hpp"
#include <deque>
#include <csignal>
#include <algorithm>
#include <cerrno>
#include <climits>
#include <charconv>
#include <chrono>
#include <clocale>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <csignal>
#include <ctime>
#include <cwctype>
#include <cfloat>
#include <filesystem>
#include <random>
#include <sys/stat.h>
#include <map>
#include <memory>
#include <set>
#include <unordered_set>
#include <optional>
#include <condition_variable>
#include <mutex>
#include <random>
#include <thread>
#if defined(__x86_64__)
#include <immintrin.h>
#endif
#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <sddl.h>
#include <winioctl.h>
#include <tlhelp32.h>
#include <fcntl.h>
#include <io.h>
#undef min
#undef max
#else
#include <fcntl.h>
#include <pthread.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <sys/utsname.h>
#include <sys/wait.h>
#include <unistd.h>
extern char** environ;
#endif
// Math functions. CPython on Windows uses the Universal CRT; MinGW's own versions differ in the last bit.
#ifndef _WIN32
#include <sys/ioctl.h>
#include <unistd.h>
#endif
#include "rt_unwind.inc"
namespace cm {
#ifdef _WIN32
static void* ucrt(const char* n) { static HMODULE h = LoadLibraryExA("ucrtbase.dll", nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32); return h ? (void*)GetProcAddress(h, n) : nullptr; }
#define CM1(f) static double f(double x) { static auto p = (double (*)(double))ucrt(#f); return p ? p(x) : std::f(x); }
#define CM2(f) static double f(double x, double y) { static auto p = (double (*)(double, double))ucrt(#f); return p ? p(x, y) : std::f(x, y); }
#else
#define CM1(f) static double f(double x) { return std::f(x); }
#define CM2(f) static double f(double x, double y) { return std::f(x, y); }
#endif
CM2(hypot) CM2(pow) CM1(sin) CM1(cos) CM1(tan) CM1(asin) CM1(acos) CM1(atan) CM1(sinh) CM1(cosh) CM1(tanh) CM1(asinh) CM1(acosh) CM1(atanh) CM1(exp) CM1(exp2) CM1(expm1) CM1(log) CM1(log1p) CM1(log2) CM1(log10) CM1(erf) CM1(erfc) CM1(cbrt) CM2(atan2)
}
// Functions CPython implements itself; same algorithms, so results agree to the last bit.
namespace cm {
static double hypot_n(std::vector<double> v) {
    double mx = 0; bool nan = false; for (auto& x : v) { x = std::fabs(x); nan |= std::isnan(x); if (x > mx) mx = x; }
    if (std::isinf(mx)) return mx; if (nan) return std::nan(""); if (mx == 0 || v.size() <= 1) return mx;
    int e; std::frexp(mx, &e);
    if (e < -1023) { for (auto& x : v) x /= DBL_MIN; return DBL_MIN * hypot_n(v); }
    double scale = std::ldexp(1.0, -e), csum = 1, f1 = 0, f2 = 0;
    auto add = [&](double a, double b) { double hi = a * b, lo = std::fma(a, b, -hi), t = csum + hi; f2 += (csum - t) + hi; csum = t; f1 += lo; };
    for (double x : v) { x *= scale; add(x, x); }
    double h = std::sqrt(csum - 1.0 + (f1 + f2)); add(-h, h); h += (csum - 1.0 + (f1 + f2)) / (2.0 * h); return h / scale;
}
static const double LN[] = {23531376880.410759688572007674451636754734846804940, 42919803642.649098768957899047001988850926355848959, 35711959237.355668049440185451547166705960488635843, 17921034426.037209699919755754458931112671403265390, 6039542586.3520280050642916443072979210699388420708, 1439720407.3117216736632230727949123939715485786372, 248874557.86205415651146038641322942321632125127801, 31426415.585400194380614231628318205362874684987640, 2876370.6289353724412254090516208496135991145378768, 186056.26539522349504029498971604569928220784236328, 8071.6720023658162106380029022722506138218516325024, 210.82427775157934587250973392071336271166969580291, 2.5066282746310002701649081771338373386264310793408};
static const double LD[] = {0, 39916800, 120543840, 150917976, 105258076, 45995730, 13339535, 2637558, 357423, 32670, 1925, 66, 1};
static const double PI = 3.141592653589793238462643383279502884197, G = 6.024680040776729583740234375, GH = 5.524680040776729583740234375;
static double lanczos(double x) { double n = 0, d = 0; if (x < 5) for (int i = 12; i >= 0; --i) { n = n * x + LN[i]; d = d * x + LD[i]; } else for (int i = 0; i < 13; ++i) { n = n / x + LN[i]; d = d / x + LD[i]; } return n / d; }
static double sinpi(double x) {
    double y = std::fmod(std::fabs(x), 2.0), r = 0;
    switch ((int)std::round(2.0 * y)) { case 0: r = sin(PI * y); break; case 1: r = cos(PI * (y - 0.5)); break; case 2: r = sin(PI * (1.0 - y)); break; case 3: r = -cos(PI * (y - 1.5)); break; case 4: r = sin(PI * (y - 2.0)); break; }
    return std::copysign(1.0, x) * r;
}
// NaN stands for a domain error, as in the callers' M1 macro.
static double gamma(double x) {
    if (!std::isfinite(x)) return std::isnan(x) || x > 0 ? x : std::nan("");
    if (x == 0) return std::nan("");
    if (x == std::floor(x)) { if (x < 0) return std::nan(""); if (x <= 23) { double r = 1; for (int i = 2; i < (int)x; ++i) r *= i; return r; } }
    double a = std::fabs(x); if (a < 1e-20) return 1.0 / x;
    if (a > 200) return x < 0 ? 0.0 / sinpi(x) : HUGE_VAL;
    double y = a + GH, z = a > GH ? (y - a) - GH : (y - GH) - a, r; z = z * G / y;
    if (x < 0) { r = -PI / sinpi(a) / a * exp(y) / lanczos(a); r -= z * r; if (a < 140) r /= pow(y, a - 0.5); else { double s = pow(y, a / 2 - 0.25); r /= s; r /= s; } }
    else { r = lanczos(a) / exp(y); r += z * r; if (a < 140) r *= pow(y, a - 0.5); else { double s = pow(y, a / 2 - 0.25); r *= s; r *= s; } }
    return r;
}
static double lgamma(double x) {
    if (!std::isfinite(x)) return std::isnan(x) ? x : HUGE_VAL;
    if (x == std::floor(x) && x <= 2) return x <= 0 ? std::nan("") : 0.0;
    double a = std::fabs(x); if (a < 1e-20) return -log(a);
    double r = log(lanczos(a)) - G; r += (a - 0.5) * (log(a + G - 0.5) - 1);
    if (x < 0) r = 1.144729885849400174143427351353058711647 - log(std::fabs(sinpi(a))) - log(a) - r;
    return r;
}
}
#include "rt_alloc.inc"
namespace vp {
static std::deque<std::string>& names() { static auto* n = new std::deque<std::string>(); return *n; }      // a deque: name_str(id).c_str() stays valid
static std::string tname(const V& v);
static const V& uw(const V& v);                    // builtin payload of a subclass instance, or v itself
static bool is_same(const V& a, const V& b);
static bool has_class(const V& v);
static const V* class_lookup(const V& v, int id);
static bool user_dunder_id(const V& v, int id, V& out);
#define user_dunder(v, n, out) ([&]() -> bool { static int id_ = intern(n); return user_dunder_id(v, id_, out); }())
static V bind_attr(const V& f, const V& self);
template <class... A> static V call_unbound(const V& f0, const V& self, const A&... a);
static V pct_format(const std::string& f, const V& args, bool by = false);
static const V& mem_snap(const V& v); namespace ext { V writable(const V& v, const std::string& who); } static V mem_hash(const V& v); static V mem_values(const V& v); static V mem_of(const V& v); static bool mem_equal(const V& a, const V& b); static int64_t mem_len(const V& v); static V mem_get(const V& c, const V& k); static void mem_set(const V& c, const V& k, const V& v); static bool mem_attr(const V& o, int id, V& out);
static std::string uni_err_str(const V& cls, const std::vector<V>& a);
static bool num_neg(const V& v) { return v.t == INT ? v.i < 0 : v.t == FLOAT ? v.f < 0 : v.is(K_BIG) && v.as<BigObj>()->neg; }
static const std::string& no_nul(const std::string& s) { if (s.find('\0') != std::string::npos) raise(E_ValueError, "embedded null character"); return s; }
// File names. Windows allows single surrogates in them; elsewhere the bytes that are not UTF-8 are \udc80 to \udcff.
static bool surrogates(const std::string& s) { for (size_t i = 0; i + 1 < s.size(); ++i) if ((unsigned char)s[i] == 0xED && (unsigned char)s[i + 1] >= 0xA0) return true; return false; }
#ifdef _WIN32
static std::wstring wide_name(const std::string& s) {
    std::wstring w; w.reserve(s.size());
    for (size_t i = 0; i < s.size();) {
        unsigned char c = s[i]; int n = c < 0x80 ? 1 : c < 0xE0 ? 2 : c < 0xF0 ? 3 : 4; uint32_t u = n == 1 ? c : c & (0xFF >> (n + 1)); for (int k = 1; k < n && i + k < s.size(); ++k) u = u << 6 | (s[i + k] & 63); i += n;
        if (u > 0xFFFF) { w += (wchar_t)(0xD800 + ((u - 0x10000) >> 10)); w += (wchar_t)(0xDC00 + ((u - 0x10000) & 1023)); } else w += (wchar_t)u;
    }
    return w;
}
static std::filesystem::path upath(const std::string& s) {
    no_nul(s); std::wstring w = wide_name(s); if (w.size() < 240 || w.compare(0, 4, L"\\\\?\\") == 0 || w.compare(0, 4, L"\\\\.\\") == 0) return std::filesystem::path(w);
    std::wstring full(GetFullPathNameW(w.c_str(), 0, nullptr, nullptr), L'\0'); if (full.empty()) return std::filesystem::path(w); full.resize(GetFullPathNameW(w.c_str(), (DWORD)full.size(), &full[0], nullptr));      // longer than Windows takes, unless it is told not to look into it
    return std::filesystem::path(full.compare(0, 2, L"\\\\") == 0 ? L"\\\\?\\UNC" + full.substr(1) : L"\\\\?\\" + full);
}
static std::string pathstr(const std::filesystem::path& p) {
    std::string o; const std::wstring& w = p.native();
    for (size_t i = 0; i < w.size(); ++i) {
        uint32_t c = w[i]; if ((c & 0xFC00) == 0xD800 && i + 1 < w.size() && (w[i + 1] & 0xFC00) == 0xDC00) c = 0x10000 + ((c - 0xD800) << 10) + (w[++i] - 0xDC00);
        if (c < 0x80) o += (char)c; else if (c < 0x800) { o += (char)(0xC0 | c >> 6); o += (char)(0x80 | (c & 63)); } else if (c < 0x10000) { o += (char)(0xE0 | c >> 12); o += (char)(0x80 | (c >> 6 & 63)); o += (char)(0x80 | (c & 63)); }
        else { o += (char)(0xF0 | c >> 18); o += (char)(0x80 | (c >> 12 & 63)); o += (char)(0x80 | (c >> 6 & 63)); o += (char)(0x80 | (c & 63)); }
    }
    return o;
}
#else
static V codec_encode(const V& v, const std::string& enc, const std::string& er); static V codec_decode(const V& b, const std::string& enc, const std::string& er);
static std::filesystem::path upath(const std::string& s) { no_nul(s); return std::filesystem::path(surrogates(s) ? codec_encode(str(s), "utf-8", "surrogateescape").as<BytesObj>()->s : s); }
static std::string pathstr(const std::filesystem::path& p) {
    const std::string& s = p.native(); bool plain = true; for (unsigned char c : s) if (c >= 0x80) plain = false; return plain ? s : codec_decode(bytes(s), "utf-8", "surrogateescape").as<StrObj>()->s;
}
#endif
#include "rt_core.inc"
#include "rt_ops.inc"
#include "rt_obj.inc"
#include "rt_complex.inc"
#include "rt_deque.inc"
#include "rt_re.inc"
#include "rt_gc.inc"
#include "rt_thread.inc"
#include "rt_signal.inc"
#include "rt_lib.inc"
#include "rt_generic.inc"
}  // namespace vp
extern "C" [[noreturn]] void __wrap__ZSt20__throw_length_errorPKc(const char*) { vp::raise(vp::E_MemoryError); }      // in place of std::length_error, see LINK in build.py
