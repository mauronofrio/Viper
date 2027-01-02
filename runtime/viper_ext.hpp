// Helpers for extension modules (ext_*.cpp), compiled and linked only when a program needs them.
#pragma once
#include "viper_rt.hpp"
#include <charconv>
#include <chrono>
#include <cstring>
#include <memory>
#include <mutex>
#include <optional>
namespace vp::ext {
std::string text(const V& v, const char* error = "embedded null character");   // as data(), for C functions that stop at a NUL
std::string data(const V& v);                      // contents of a str or bytes-like value
V writable(const V& v, const std::string& who);        // the bytes of a writable buffer, as a memoryview; who: for the error
const V& unwrapped(const V& v);                        // the built-in value inside an instance of a subclass of int, str, dict...
std::string type_name(const V& v);
extern V lazy_get, lazy_ask, lazy_empty;
const std::string* embedded_file(const std::string& path);      // a data file of a package, or nullptr; the same for the whole run
extern void (*thread_over)();                     // called at the end of each thread, which still has the global lock
V*& this_loop();                                  // the asyncio loop that runs in this thread, or nullptr
V*& this_context();                               // the current context of this thread, nullptr before it is needed (rt_lib.inc)
int64_t integer(const V& v);
double number(const V& v);
void def(const V& mod, const char* name, NF f);
void def(const V& mod, const char* name, const V& v);
void gc_weight(uint32_t n);                       // a new object holds as much memory as n common ones: the collector comes sooner
// JSON: from i, the first place of s (n bytes) with a quote, a backslash or a control character; n if there is none. The number written in [b, e), which has the form of one.
inline size_t plain_run(const char* s, size_t i, size_t n) {
    for (uint64_t w; i + 8 <= n; i += 8) {
        std::memcpy(&w, s + i, 8); const uint64_t one = 0x0101010101010101ull; uint64_t q = w ^ one * '"', b = w ^ one * '\\'; if (((w - one * 32) | (q - one) | (b - one)) & ~w & one << 7) break; }
    while (i < n && (unsigned char)s[i] >= 32 && s[i] != '"' && s[i] != '\\') ++i; return i;
}
inline double read_double(const char* b, const char* e) { double d; if (std::from_chars(b, e, d).ec != std::errc()) d = std::strtod(std::string(b, e).c_str(), nullptr); return d; }
V iter_type(const char* full, NF make);           // the class of the iterators that have this tname, "module.name"
[[noreturn]] void win_error(int code);            // OSError for GetLastError() values
std::wstring wide_text(const std::string& s); std::string from_wide(const wchar_t* w, size_t n);     // single surrogates stay as they are
[[noreturn]] void os_error(int code);              // OSError subclass for errno / WSAGetLastError() values
// Opaque native handle held by pylib code; freed with its last reference.
template <class T> struct Handle : Obj { T h; void (*del)(T); Handle(T x, void (*d)(T)) : Obj(K_ELLIPSIS), h(x), del(d) {} ~Handle() override { if (h) del(h); } };
template <class T> V handle(T x, void (*d)(T)) { return V(new Handle<T>(x, d)); }
template <class T> T& get(const V& v) { auto p = v.t == OBJ ? dynamic_cast<Handle<T>*>(v.o) : nullptr; if (!p || !p->h) raise(E_ValueError, "operation on a closed or invalid handle"); return p->h; }
// A native object that one thread at a time may use. Take it before giving the global lock away.
struct Exclusive { std::mutex& m; explicit Exclusive(std::mutex& x) : m(x) { if (!m.try_lock()) { Unlocked u; m.lock(); } } ~Exclusive() { m.unlock(); } };
// Away gives the global lock away around native code that may call back; Back, in the callback, takes it again.
inline thread_local bool away = false; inline thread_local int64_t away_depth = 0;
struct Away { bool was = away; Unlocked u; Away() { away = u.on; away_depth = u.depth; } ~Away() { away = was; } };
struct Back { bool was = away; std::optional<Locked> l; Back() { if (was) l.emplace(away_depth); away = false; } ~Back() { l.reset(); away = was; } };      // in its own place: nothing may be allocated or freed without the lock
typedef std::chrono::steady_clock Clock;
struct Deadline {                                  // built from a Python timeout: None waits forever
    bool forever; Clock::time_point t;
    explicit Deadline(const V& v) : forever(v.none()) { if (!forever) t = Clock::now() + std::chrono::microseconds((int64_t)(number(v) * 1e6)); }
    int ms() const { if (forever) return -1; auto d = std::chrono::duration_cast<std::chrono::microseconds>(t - Clock::now()).count(); return d <= 0 ? 0 : (int)std::min<int64_t>((d + 999) / 1000, 1 << 30); }
};
}
