// _ctypes_rt: memory, foreign calls and callbacks for pylib/_ctypes.py.
// Memory is named by (owner, offset): the owner is a bytearray, so that every access is checked and memoryviews of it
// stay live; without owner the offset is an address, and a bad one becomes an OSError.
#include "viper_ext.hpp"
#include <cerrno>
#include <csetjmp>
#include <csignal>
#include <cwchar>
#ifdef _WIN32
#include <windows.h>
#else
#include <dlfcn.h>
#endif
#if !defined(__x86_64__)
#error "ctypes is implemented for x86-64 only"
#endif
#ifdef _WIN32
// viper_foreign_call(function, slots, how many: even, at least 4)
asm(R"(
    .text
    .globl viper_foreign_call
    .def viper_foreign_call; .scl 2; .type 32; .endef
    .seh_proc viper_foreign_call
viper_foreign_call:
    pushq %rbp
    .seh_pushreg %rbp
    movq %rsp, %rbp
    .seh_setframe %rbp, 0
    .seh_endprologue
    movq %rcx, %r11
    leaq (,%r8,8), %rax
    subq %rax, %rsp
1:  subq $1, %r8
    movq (%rdx,%r8,8), %rax
    movq %rax, (%rsp,%r8,8)
    jnz 1b
    movq (%rsp), %rcx
    movq 8(%rsp), %rdx
    movq 16(%rsp), %r8
    movq 24(%rsp), %r9
    movq %rcx, %xmm0
    movq %rdx, %xmm1
    movq %r8, %xmm2
    movq %r9, %xmm3
    call *%r11
    movq %rbp, %rsp
    popq %rbp
    ret
    .seh_endproc
)");
extern "C" void viper_foreign_call();
#endif
namespace vp {
using namespace ext;
#define FN [](const Args& a) -> V
namespace {
// ---------- faults ----------
thread_local void** guard = nullptr; thread_local uint64_t fault_at = 0; thread_local bool fault_write = false;
#ifdef _WIN32
extern "C" __attribute__((returns_twice)) void NTAPI RtlCaptureContext(PCONTEXT);
void on_segv() { if (guard) RtlRestoreContext((CONTEXT*)guard, nullptr); }       // all registers, unlike __builtin_longjmp, which with GCC 16 does not get out of a handler
LONG CALLBACK note_fault(EXCEPTION_POINTERS* e) {
    auto r = e->ExceptionRecord; if (guard && r->ExceptionCode == EXCEPTION_ACCESS_VIOLATION && r->NumberParameters >= 2) { fault_write = r->ExceptionInformation[0] == 1; fault_at = r->ExceptionInformation[1]; }
    return EXCEPTION_CONTINUE_SEARCH;
}
#else
void on_segv() { if (guard) __builtin_longjmp(guard, 1); }
#endif
struct Unguard { void** g = guard; Unguard() { guard = nullptr; } ~Unguard() { guard = g; } };
template <class F> __attribute__((noinline)) bool try_run(F* f) {       // f must own nothing: a fault skips its destructors
    void** volatile up = guard;
#ifdef _WIN32
    alignas(16) CONTEXT here; volatile bool back = false; RtlCaptureContext(&here); if (back) { guard = up; return false; } back = true;
#else
    void* here[5]; if (__builtin_setjmp(here)) { guard = up; return false; }
#endif
    guard = (void**)&here; asm volatile("" ::: "memory"); (*f)(); asm volatile("" ::: "memory"); guard = up; return true;      // the signal handler reads guard, which the compiler cannot know
}
[[noreturn]] void fault() {
    char b[80]; std::snprintf(b, sizeof b, "exception: access violation %s 0x%016llX", fault_write ? "writing" : "reading", (unsigned long long)fault_at); raise(E_OSError, b);
}
template <class F> void run(F f) { fault_at = 0; if (!try_run(&f)) fault(); }
// ---------- memory ----------
char* at(const V& owner, const V& off, size_t n) {
    int64_t o = integer(off); if (owner.none()) return (char*)o;
    auto& s = owner.as<BytesObj>()->s; if (o < 0 || (size_t)o > s.size() || n > s.size() - (size_t)o) raise(E_ValueError, "the memory of this ctypes object was resized"); return &s[0] + o;
}
void fetch(const V& owner, const V& off, void* to, size_t n) { char* p = at(owner, off, n); if (owner.none()) run([=] { std::memmove(to, p, n); }); else std::memcpy(to, p, n); }
void store(const V& owner, const V& off, const void* from, size_t n) { char* p = at(owner, off, n); if (owner.none()) run([=] { std::memmove(p, from, n); }); else std::memcpy(p, from, n); }
int size_of(char c) {
    switch (c) {
        case 'c': case 'b': case 'B': case '?': return 1; case 'h': case 'H': case 'v': return 2; case 'u': return sizeof(wchar_t);
        case 'i': case 'I': case 'f': return 4; case 'l': case 'L': return sizeof(long); case 'q': case 'Q': case 'd': case 'P': case 'z': case 'Z': case 'O': return 8;
#ifdef _WIN32
        case 'g': return 8; case 'X': return 8;
#else
        case 'g': return sizeof(long double);
#endif
    }
    return 0;
}
void swap_bytes(char* p, int n) { for (int i = 0; i < n / 2; ++i) std::swap(p[i], p[n - 1 - i]); }
V u64(uint64_t x) { return x <= INT64_MAX ? V::Int((int64_t)x) : bigint(std::to_string(x).c_str()); }
std::string narrow(const wchar_t* w, size_t n) {
    std::string r; for (size_t i = 0; i < n; ++i) {
        uint32_t c = (uint32_t)w[i]; if (sizeof(wchar_t) == 2) { c &= 0xFFFF; if (c >= 0xD800 && c < 0xDC00 && i + 1 < n && ((uint32_t)w[i + 1] & 0xFC00) == 0xDC00) c = 0x10000 + ((c - 0xD800) << 10) + (((uint32_t)w[++i] & 0xFFFF) - 0xDC00); }
        if (c < 0x80) r += (char)c; else if (c < 0x800) { r += (char)(0xC0 | c >> 6); r += (char)(0x80 | (c & 63)); }
        else if (c < 0x10000) { r += (char)(0xE0 | c >> 12); r += (char)(0x80 | (c >> 6 & 63)); r += (char)(0x80 | (c & 63)); }
        else if (c < 0x110000) { r += (char)(0xF0 | c >> 18); r += (char)(0x80 | (c >> 12 & 63)); r += (char)(0x80 | (c >> 6 & 63)); r += (char)(0x80 | (c & 63)); } else raise(E_ValueError, "character is not in range [U+0000; U+10ffff]");
    }
    return r;
}
std::wstring wide(const std::string& s) {
    std::wstring w; for (size_t i = 0; i < s.size();) {
        unsigned char c = (unsigned char)s[i]; int n = c < 0x80 ? 1 : c < 0xE0 ? 2 : c < 0xF0 ? 3 : 4; uint32_t x = n == 1 ? c : c & (0xFF >> (n + 1)); for (int k = 1; k < n; ++k) x = x << 6 | ((unsigned char)s[i + k] & 63); i += n;
        if (sizeof(wchar_t) == 2 && x > 0xFFFF) { x -= 0x10000; w += (wchar_t)(0xD800 + (x >> 10)); w += (wchar_t)(0xDC00 + (x & 0x3FF)); } else w += (wchar_t)x;
    }
    return w;
}
V wide_bytes(const std::string& s) { std::wstring w = wide(s); return bytes(std::string((const char*)w.c_str(), (w.size() + 1) * sizeof(wchar_t))); }
// A Python object as seen by C: a pointer to one of these.
constexpr uint64_t MAGIC = 0x5669706572004F62ull;
struct Box { uint64_t magic; V v; };
V get_box(uint64_t p) {
    if (!p) raise(E_ValueError, "PyObject is NULL"); uint64_t m = 0; if (!(p & 7)) run([&m, p] { m = *(uint64_t*)p; });
    if (m != MAGIC) raise(E_ValueError, "this address does not hold a Python object (Viper: id() cannot be turned back into an object)"); return ((Box*)p)->v;
}
size_t zlen(const char* p, size_t max) { size_t n = 0; run([&n, p, max] { size_t k = 0; while (k < max && p[k]) ++k; n = k; }); return n; }
size_t wlen(const wchar_t* p, size_t max) { size_t n = 0; run([&n, p, max] { size_t k = 0; while (k < max && p[k]) ++k; n = k; }); return n; }
std::string peek(const char* p, size_t n) { std::string s(n, 0); char* t = &s[0]; run([=] { std::memmove(t, p, n); }); return s; }
template <class T> T as(const char* p) { T x; std::memcpy(&x, p, sizeof x); return x; }
V get_value(char c, const char* p) {
    switch (c) {
        case 'c': return bytes(std::string(p, 1)); case 'b': return V::Int((signed char)*p); case 'B': return V::Int((unsigned char)*p); case '?': return V::Bool(*p != 0);
        case 'h': return V::Int(as<int16_t>(p)); case 'H': return V::Int(as<uint16_t>(p)); case 'v': return V::Bool(as<int16_t>(p) != 0); case 'u': { wchar_t w = as<wchar_t>(p); return str(narrow(&w, 1)); }
        case 'i': return V::Int(as<int>(p)); case 'I': return V::Int(as<unsigned>(p)); case 'l': return V::Int(as<long>(p)); case 'L': return u64(as<unsigned long>(p));
        case 'q': return V::Int(as<int64_t>(p)); case 'Q': return u64(as<uint64_t>(p)); case 'f': return V::Flt(as<float>(p)); case 'd': return V::Flt(as<double>(p));
#ifdef _WIN32
        case 'g': return V::Flt(as<double>(p));
#else
        case 'g': return V::Flt((double)as<long double>(p));
#endif
        case 'P': { uint64_t x = as<uint64_t>(p); return x ? u64(x) : V::Nil(); }
        case 'z': { auto s = as<const char*>(p); return s ? bytes(peek(s, zlen(s, SIZE_MAX))) : V::Nil(); }
        case 'Z': case 'X': { auto s = as<const wchar_t*>(p); if (!s) return V::Nil(); size_t n = wlen(s, SIZE_MAX); std::string b = peek((const char*)s, n * sizeof(wchar_t)); return str(narrow((const wchar_t*)b.data(), n)); }
        case 'O': return get_box(as<uint64_t>(p));
    }
    raise(E_ValueError, "unknown type code");
}
uint64_t mask(const V& v0) {                           // the low 64 bits of an integer
    static int idx = intern("__index__"); V v = unwrapped(v0), f; if (v.t == BOOL) return v.b; if (v.t == INT) return (uint64_t)v.i;
    if (v.is(K_BIG)) { auto b = v.as<BigObj>(); uint64_t x = b->d.empty() ? 0 : b->d[0]; if (b->d.size() > 1) x |= (uint64_t)b->d[1] << 32; return b->neg ? 0 - x : x; }
    if (v0.is(K_INST) && try_getattr(v0, idx, f)) return mask(callv(f));
    raise(E_TypeError, "'" + type_name(v0) + "' object cannot be interpreted as an integer");
}
// Writes v as a C value; returns what must live as long as the value is used.
V put_value(char c, char* p, const V& v0) {
    const V& v = unwrapped(v0); int n = size_of(c);
    switch (c) {
        case 'c': if (v.is(K_BYTES) && v.as<BytesObj>()->s.size() == 1) *p = v.as<BytesObj>()->s[0]; else if (v.t == INT && v.i >= 0 && v.i < 256) *p = (char)v.i; else raise(E_TypeError, "one character bytes, bytearray or integer expected"); break;
        case 'u': { if (!v.is(K_STR)) raise(E_TypeError, "unicode string expected instead of " + type_name(v0) + " instance"); std::wstring w = wide(data(v)); if (w.size() != 1) raise(E_TypeError, "one character unicode string expected"); std::memcpy(p, w.data(), sizeof(wchar_t)); break; }
        case 'b': case 'B': case 'h': case 'H': case 'i': case 'I': case 'l': case 'L': case 'q': case 'Q': { uint64_t x = mask(v0); std::memcpy(p, &x, n); break; }
        case '?': *p = truth(v0); break; case 'v': { int16_t x = truth(v0) ? -1 : 0; std::memcpy(p, &x, 2); break; }
        case 'f': case 'd': case 'g': {
            if (v0.is(K_STR) || v0.is(K_BYTES) || v0.none() || (v0.t == OBJ && !v.is(K_BIG) && !v0.is(K_INST) && v.t != FLOAT)) raise(E_TypeError, "must be real number, not " + type_name(v0)); double d = number(v0);
            if (c == 'f') { float f = (float)d; if (std::isinf(f) && !std::isinf(d)) raise(E_OverflowError, "float too large to pack with f format"); std::memcpy(p, &f, 4); } else if (n == 8) std::memcpy(p, &d, 8); else { long double g = d; std::memcpy(p, &g, n); } break; }
        case 'P': { uint64_t x = 0; if (!v.none()) { if (v.t != INT && v.t != BOOL && !v.is(K_BIG)) raise(E_TypeError, "cannot be converted to pointer"); x = mask(v); } std::memcpy(p, &x, 8); break; }
        case 'z': case 'Z': {
            uint64_t x = 0; if (v.none()) { std::memcpy(p, &x, 8); return V::Nil(); }
            if (v.t == INT || v.is(K_BIG)) { x = mask(v); std::memcpy(p, &x, 8); return V::Nil(); }
            V keep; if (c == 'z') { if (!v.is(K_BYTES) || v.as<BytesObj>()->mut) raise(E_TypeError, "bytes or integer address expected instead of " + type_name(v0) + " instance"); keep = v; }
            else { if (!v.is(K_STR)) raise(E_TypeError, "unicode string or integer address expected instead of " + type_name(v0) + " instance"); keep = wide_bytes(data(v)); }
            x = (uint64_t)keep.as<BytesObj>()->s.data(); std::memcpy(p, &x, 8); return keep; }
        case 'O': { auto b = new Box{MAGIC, v0}; V keep = handle<Box*>(b, [](Box* x) { x->magic = 0; delete x; }); std::memcpy(p, &b, 8); return keep; }
        default: raise(E_NotImplementedError, std::string("ctypes: values of type '") + c + "' cannot be written in Viper");
    }
    return V::Nil();
}
// ---------- calls ----------
thread_local uint64_t saved_error = 0; thread_local int saved_errno = 0;
thread_local bool keeps_lock = false;                  // inside a call that did not give the global lock away
thread_local int64_t depth_now = 0;
enum { STDCALL = 0, CDECL_ = 1, HRES = 2, PYAPI = 4, USE_ERRNO = 8, USE_ERROR = 16 };
#ifdef _WIN32
// Every argument takes one 8-byte slot. The first four go both in integer and in floating point registers, so the
// callee finds them wherever it looks; slots beyond its own arguments do no harm.
struct Slots { std::vector<uint64_t> s; void i(uint64_t x) { s.push_back(x); } void d(uint64_t x) { s.push_back(x); } size_t size() const { return s.size(); } };
template <class R> R call_as(void* f, const Slots& a) {
    uint64_t s[128] = {}; std::copy(a.s.begin(), a.s.end(), s); size_t n = std::max<size_t>(4, (a.s.size() + 1) & ~(size_t)1); return ((R (*)(void*, const uint64_t*, size_t))viper_foreign_call)(f, s, n);
}
#else
struct Slots { std::vector<uint64_t> g, x, m; void i(uint64_t v) { (g.size() < 6 ? g : m).push_back(v); } void d(uint64_t v) { (x.size() < 8 ? x : m).push_back(v); } size_t size() const { return m.size(); } };
template <class R, size_t... I> R call_n(void* f, const uint64_t* g, const double* x, const uint64_t* m, std::index_sequence<I...>) {
    return ((R (*)(uint64_t, uint64_t, uint64_t, uint64_t, uint64_t, uint64_t, ...))f)(g[0], g[1], g[2], g[3], g[4], g[5], x[0], x[1], x[2], x[3], x[4], x[5], x[6], x[7], m[I]...);
}
template <class R> R call_as(void* f, const Slots& a) {
    uint64_t g[6] = {}, m[128] = {}; double x[8] = {}; std::copy(a.g.begin(), a.g.end(), g); if (!a.x.empty()) std::memcpy(x, a.x.data(), a.x.size() * 8); std::copy(a.m.begin(), a.m.end(), m);
    return a.m.size() <= 8 ? call_n<R>(f, g, x, m, std::make_index_sequence<8>()) : call_n<R>(f, g, x, m, std::make_index_sequence<128>());
}
#endif
// (address, flags, result code, result size, argument codes, arguments). Codes are those of put_value, "V" for the
// bytes of a structure passed by value. NotImplemented: an argument needs the slow path of _ctypes.py.
V foreign_call(const Args& a) {
    void* f = (void*)mask(a[0]); int64_t flags = integer(a[1]); std::string res = data(a[2]), codes = data(a[4]); size_t rsize = (size_t)integer(a[3]); auto& vals = a[5].as<TupleObj>()->v; bool lenient = truth(a[6]);
    char rc = res.empty() ? 0 : res[0]; Slots s; std::vector<V> keep; std::vector<std::string> copies; copies.reserve(vals.size() + 1); if (vals.size() > 120) raise(E_ValueError, "too many arguments");
    std::string out; if (rc == 'V') {
#ifdef _WIN32
        if (rsize != 1 && rsize != 2 && rsize != 4 && rsize != 8) { out.assign(rsize + 16, 0); s.i((uint64_t)&out[0]); }
#else
        raise(E_NotImplementedError, "ctypes: structures by value are supported on Windows only");
#endif
    }
    for (size_t i = 0; i < vals.size(); ++i) {
        char c = codes[i]; const V& v = vals[i]; uint64_t x = 0;
        if (c == 'V') {
#ifdef _WIN32
            const std::string& b = v.as<BytesObj>()->s; size_t n = b.size(); if (n == 1 || n == 2 || n == 4 || n == 8) std::memcpy(&x, b.data(), n); else { copies.push_back(b + std::string(16, 0)); x = (uint64_t)copies.back().data(); } s.i(x); continue;
#else
            raise(E_NotImplementedError, "ctypes: structures by value are supported on Windows only");
#endif
        }
        if (lenient) {                                  // only what surely converts; errors are raised by the slow path
            bool in = v.t == INT || v.t == BOOL, ok = false;
            switch (c) { case 'z': ok = v.none() || (v.is(K_BYTES) && !v.as<BytesObj>()->mut); break; case 'Z': ok = v.none() || v.is(K_STR); break; case 'P': ok = in || v.none(); break; case 'f': case 'd': case 'g': ok = in || v.t == FLOAT; break;
                case 'b': case 'B': case 'h': case 'H': case 'i': case 'I': case 'l': case 'L': case 'q': case 'Q': ok = in; break; }
            if (!ok) { return getattr(native_module("builtins"), intern("NotImplemented")); }
        }
        char buf[16] = {}; V k = put_value(c, buf, v); if (!k.none()) keep.push_back(k); std::memcpy(&x, buf, 8);
        if (c == 'b' || c == 'h' || c == 'i' || c == 'l') { int n = size_of(c); x = n == 1 ? (uint64_t)(int64_t)(int8_t)x : n == 2 ? (uint64_t)(int64_t)(int16_t)x : n == 4 ? (uint64_t)(int64_t)(int32_t)x : x; }
        if (c == 'f' || c == 'd' || (c == 'g' && size_of(c) == 8)) s.d(x); else if (c == 'g') raise(E_NotImplementedError, "ctypes: long double arguments are not supported"); else s.i(x);
    }
    if (s.size() > 128) raise(E_ValueError, "too many arguments"); if (!f) raise(E_ValueError, "NULL function pointer");
    uint64_t r = 0; double d = 0; float fl = 0; bool ok; const Slots* sp = &s; auto go = [&, f, sp] {
        if (flags & USE_ERRNO) errno = saved_errno;
#ifdef _WIN32
        if (flags & USE_ERROR) SetLastError((DWORD)saved_error);
#endif
        if (rc == 'd' || rc == 'g') d = call_as<double>(f, *sp); else if (rc == 'f') fl = call_as<float>(f, *sp); else r = call_as<uint64_t>(f, *sp);
#ifdef _WIN32
        if (flags & USE_ERROR) saved_error = GetLastError();
#endif
        if (flags & USE_ERRNO) saved_errno = errno;
    };
    bool kept = keeps_lock; int64_t up = depth_now; depth_now = rec_depth; Frame* top = Frame::top; fault_at = 0; std::fflush(stdout);
    if (flags & PYAPI) { keeps_lock = true; ok = try_run(&go); } else { keeps_lock = false; Unlocked u; ok = try_run(&go); }
    keeps_lock = kept; depth_now = up; if (!ok) { Frame::top = top; fault(); }
    if (!rc) return V::Nil();
    if (rc == 'V') return bytes(out.empty() ? std::string((char*)&r, rsize) : out.substr(0, rsize));
    if (rc == 'd' || rc == 'g') return V::Flt(d); if (rc == 'f') return V::Flt(fl);
    return get_value(rc, (char*)&r);
}
// ---------- callbacks ----------
struct Closure { char code[128]; V fn, make, report; std::string codes; std::vector<int64_t> sizes; std::vector<V> types; char res; int64_t flags; V last; Closure* next; };
Closure* spare = nullptr;
#ifdef _WIN32
uint64_t enter(Closure* c, uint64_t* slots, double* fl) {
    Unguard quiet; DWORD werr = GetLastError(); int e = errno; uint64_t r = 0; bool have = keeps_lock;
    if (c->flags & USE_ERROR) std::swap(*(DWORD*)&saved_error, werr); if (c->flags & USE_ERRNO) std::swap(saved_errno, e);
    auto body = [&] {
        bool was = keeps_lock; keeps_lock = true;
        try {
            const char* stage = "calling ctypes callback function"; V self(c->fn), rep(c->report); std::vector<V> av;
            try {
                for (size_t i = 0; i < c->codes.size(); ++i) {
                    char k = c->codes[i]; const char* p = (k == 'f' || k == 'd' || k == 'g') && i < 4 ? (char*)&fl[i] : (char*)&slots[i];
                    if (k != 'V') { av.push_back(get_value(k, p)); continue; }
                    size_t n = (size_t)c->sizes[i]; if (n != 1 && n != 2 && n != 4 && n != 8) p = *(const char**)p; av.push_back(callv(c->make, c->types[i], bytes(std::string(p, n))));
                }
                V x = call(self, Args{av.data(), (int)av.size(), nullptr});
                if (c->res) { stage = "converting result of ctypes callback function"; c->last = put_value(c->res, (char*)&r, x); if (c->res == 'i' || c->res == 'l') r = (uint64_t)(int64_t)(int32_t)r; else if (c->res == 'h') r = (uint64_t)(int64_t)(int16_t)r; else if (c->res == 'b') r = (uint64_t)(int64_t)(int8_t)r; }
            } catch (PyExc& x) { r = 0; callv(rep, str(stage), self, caught(x, 0)); }
        } catch (PyExc&) {}
        std::fflush(stdout); keeps_lock = was;
    };
    if (have) body(); else { Locked l(depth_now); body(); }
    if (c->flags & USE_ERRNO) std::swap(saved_errno, e); if (c->flags & USE_ERROR) std::swap(*(DWORD*)&saved_error, werr);
    errno = e; SetLastError(werr); return r;
}
Closure* new_closure() {
    if (!spare) {
        // A page of thunks and the unwind table that lets the system walk through them.
        struct Page { RUNTIME_FUNCTION rf[256]; unsigned char unwind[8]; }; const size_t N = 256, head = (sizeof(Page) + 127) / 128 * 128; char* m = (char*)VirtualAlloc(nullptr, head + N * 128, MEM_COMMIT | MEM_RESERVE, PAGE_EXECUTE_READWRITE); if (!m) win_error((int)GetLastError());
        auto pg = (Page*)m; const unsigned char u[8] = {1, 24, 1, 0, 24, 0xA2, 0, 0}; std::memcpy(pg->unwind, u, 8);
        for (size_t i = 0; i < N; ++i) { DWORD b = (DWORD)(head + i * 128); pg->rf[i].BeginAddress = b; pg->rf[i].EndAddress = b + 128; pg->rf[i].UnwindData = (DWORD)offsetof(Page, unwind); auto c = new Closure(); std::memset(c->code, 0, sizeof c->code); *(char**)c->code = m + b; c->next = spare; spare = c; }
        RtlAddFunctionTable(pg->rf, (DWORD)N, (DWORD64)m);
    }
    Closure* c = spare; spare = c->next; return c;
}
char* thunk(Closure* c) {
    char* t = *(char**)c->code; static const unsigned char a[] = {0x48, 0x89, 0x4C, 0x24, 8, 0x48, 0x89, 0x54, 0x24, 0x10, 0x4C, 0x89, 0x44, 0x24, 0x18, 0x4C, 0x89, 0x4C, 0x24, 0x20, 0x48, 0x83, 0xEC, 0x58,
        0xF2, 0x0F, 0x11, 0x44, 0x24, 0x20, 0xF2, 0x0F, 0x11, 0x4C, 0x24, 0x28, 0xF2, 0x0F, 0x11, 0x54, 0x24, 0x30, 0xF2, 0x0F, 0x11, 0x5C, 0x24, 0x38, 0x48, 0xB9}, b[] = {0x48, 0x8D, 0x54, 0x24, 0x60, 0x4C, 0x8D, 0x44, 0x24, 0x20, 0x48, 0xB8},
        z[] = {0xFF, 0xD0, 0x66, 0x48, 0x0F, 0x6E, 0xC0, 0x48, 0x83, 0xC4, 0x58, 0xC3};
    char* p = t; auto add = [&p](const void* s, size_t n) { std::memcpy(p, s, n); p += n; }; void* h = (void*)enter; add(a, sizeof a); add(&c, 8); add(b, sizeof b); add(&h, 8); add(z, sizeof z); FlushInstructionCache(GetCurrentProcess(), t, 128); return t;
}
V make_callback(const Args& a) {                       // (function, flags, result code, argument codes, sizes, types, make, report)
    use_threads(); auto c = new_closure(); c->fn = a[0]; c->flags = integer(a[1]); std::string r = data(a[2]); c->res = r.empty() ? 0 : r[0]; c->codes = data(a[3]); c->sizes.clear(); for (auto& x : a[4].as<TupleObj>()->v) c->sizes.push_back(integer(x)); c->types = a[5].as<TupleObj>()->v; c->make = a[6]; c->report = a[7];
    char* t = thunk(c); V h = handle<Closure*>(c, [](Closure* c) { V x = std::move(c->fn), y = std::move(c->last); c->fn = c->last = c->make = c->report = V(); c->types.clear(); c->next = spare; spare = c; }); return tuple({u64((uint64_t)t), h});
}
#else
V make_callback(const Args&) { raise(E_NotImplementedError, "ctypes: callbacks are supported on Windows only"); }
#endif
}
V mod_ctypes_rt() {
    V m = new_module("_ctypes_rt", {}); on_fault = on_segv;
#ifdef _WIN32
    AddVectoredExceptionHandler(1, note_fault); def(m, "exe", u64((uint64_t)GetModuleHandleW(nullptr)));
#endif
    def(m, "call", foreign_call); def(m, "callback", make_callback);
    def(m, "size", FN { return V::Int(size_of(data(a[0])[0])); });
    def(m, "addr", FN { return u64((uint64_t)at(a[0], a[1], 0)); });
    def(m, "get", FN { char b[16]; char c = data(a[2])[0]; int n = size_of(c); fetch(a[0], a[1], b, n); if (a.n > 3 && truth(a[3])) swap_bytes(b, n); return get_value(c, b); });
    def(m, "put", FN { char b[16] = {}; char c = data(a[2])[0]; int n = size_of(c); V k = put_value(c, b, a[3]); if (a.n > 4 && truth(a[4])) swap_bytes(b, n); store(a[0], a[1], b, n); return k; });
    def(m, "read", FN { size_t n = (size_t)integer(a[2]); std::string s(n, 0); if (n) fetch(a[0], a[1], &s[0], n); return bytes(s); });
    def(m, "write", FN { std::string s = data(a[2]); if (!s.empty()) store(a[0], a[1], s.data(), s.size()); return V::Nil(); });
    def(m, "many", FN {                                // (owner, offset, code, count, step): the values of a slice of an array
        char c = data(a[2])[0]; int n = size_of(c); int64_t k = integer(a[3]), st = integer(a[4]) * n, o = integer(a[1]); std::vector<V> r; r.reserve((size_t)k); char b[16];
        for (int64_t i = 0; i < k; ++i) { fetch(a[0], V::Int(o + i * st), b, n); r.push_back(get_value(c, b)); } return list(std::move(r)); });
    def(m, "bits", FN {                                // (owner, offset, size, shift, count, signed, swapped)
        uint64_t x = 0; int n = (int)integer(a[2]); char b[8] = {}; fetch(a[0], a[1], b, n); if (truth(a[6])) swap_bytes(b, n); std::memcpy(&x, b, 8); int k = (int)integer(a[4]); x >>= integer(a[3]);
        if (k < 64) { x &= (1ull << k) - 1; if (truth(a[5]) && x >> (k - 1)) x |= ~0ull << k; } return truth(a[5]) ? V::Int((int64_t)x) : u64(x); });
    def(m, "set_bits", FN {                            // the same, with the value before `signed`
        uint64_t x = 0, v = mask(a[5]); int n = (int)integer(a[2]), sh = (int)integer(a[3]), k = (int)integer(a[4]); char b[8] = {}; fetch(a[0], a[1], b, n); if (truth(a[6])) swap_bytes(b, n); std::memcpy(&x, b, 8);
        uint64_t f = (k < 64 ? (1ull << k) - 1 : ~0ull) << sh; x = (x & ~f) | (v << sh & f); std::memcpy(b, &x, 8); if (truth(a[6])) swap_bytes(b, n); store(a[0], a[1], b, n); return V::Nil(); });
    def(m, "text", FN {                                // (owner or None, offset, longest or -1, wide): up to the final zero
        int64_t k = integer(a[2]); size_t mx = k < 0 ? SIZE_MAX : (size_t)k; bool w = truth(a[3]); const char* p = at(a[0], a[1], k < 0 ? 0 : mx * (w ? sizeof(wchar_t) : 1));
        if (!w) return bytes(peek(p, zlen(p, mx))); size_t n = wlen((const wchar_t*)p, mx); std::string b = peek(p, n * sizeof(wchar_t)); return str(narrow((const wchar_t*)b.data(), n)); });
    def(m, "wide_text", FN { size_t n = (size_t)integer(a[1]); std::string b = peek((const char*)mask(a[0]), n * sizeof(wchar_t)); return str(narrow((const wchar_t*)b.data(), n)); });
    def(m, "wide", FN { return wide_bytes(data(a[0])); });
    def(m, "view", FN {                                // the live bytearray, offset and length behind a buffer, or None if it is read-only
        const V& b = a[0]; if (b.is(K_MEM)) { auto v = b.as<MemObj>(); if (v->raw && !v->ro && v->open && v->flat && (v->step == v->size1 || v->n <= 1)) return tuple({V::Nil(), V::Int((int64_t)(intptr_t)(v->raw + v->off)), V::Int(v->n * v->size1)}); if (v->ro || v->step != v->size1 || !v->open || !v->base.is(K_BYTES) || !v->base.as<BytesObj>()->mut) return V::Nil(); return tuple({v->base, V::Int(v->off), V::Int(v->n * v->size1)}); }
        const V& u = unwrapped(b); if (!u.is(K_BYTES) || !u.as<BytesObj>()->mut) return V::Nil(); return tuple({u, V::Int(0), V::Int((int64_t)u.as<BytesObj>()->s.size())}); });
    def(m, "errno", FN { int o = saved_errno; if (a.n) saved_errno = (int)integer(a[0]); return V::Int(o); });
#ifdef _WIN32
    def(m, "last_error", FN { DWORD o = (DWORD)saved_error; if (a.n) saved_error = (DWORD)mask(a[0]); return V::Int((int32_t)o); });
    def(m, "load", FN { std::wstring w = wide(data(a[0])); HMODULE h; DWORD e, f = (DWORD)integer(a[1]); { Unlocked u; UINT old = SetErrorMode(SEM_FAILCRITICALERRORS); h = LoadLibraryExW(w.c_str(), nullptr, f); e = GetLastError(); SetErrorMode(old); } if (!h) { if (e == ERROR_MOD_NOT_FOUND) return V::Nil(); win_error((int)e); } return u64((uint64_t)h); });
    def(m, "free", FN { if (!FreeLibrary((HMODULE)mask(a[0]))) win_error((int)GetLastError()); return V::Nil(); });
    def(m, "symbol", FN { FARPROC p = a[1].is(K_STR) || a[1].is(K_BYTES) ? GetProcAddress((HMODULE)mask(a[0]), data(a[1]).c_str()) : GetProcAddress((HMODULE)mask(a[0]), MAKEINTRESOURCEA(integer(a[1]))); return p ? u64((uint64_t)p) : V::Nil(); });
    def(m, "message", FN { wchar_t* p = nullptr; DWORD n = FormatMessageW(FORMAT_MESSAGE_ALLOCATE_BUFFER | FORMAT_MESSAGE_FROM_SYSTEM | FORMAT_MESSAGE_IGNORE_INSERTS, nullptr, (DWORD)mask(a[0]), MAKELANGID(LANG_NEUTRAL, SUBLANG_DEFAULT), (LPWSTR)&p, 0, nullptr);
        if (!n) return str("<no description>"); while (n && (p[n - 1] <= L' ' || p[n - 1] == L'.')) --n; V r = str(narrow(p, n)); LocalFree(p); return r; });
#else
    def(m, "load", FN { std::string n = a[0].none() ? "" : data(a[0]); void* h; { Unlocked u; h = dlopen(a[0].none() ? nullptr : n.c_str(), (int)integer(a[1]) | RTLD_NOW); } if (!h) raise(E_OSError, dlerror()); return u64((uint64_t)h); });
    def(m, "free", FN { if (dlclose((void*)mask(a[0]))) raise(E_OSError, dlerror()); return V::Nil(); });
    def(m, "symbol", FN { void* p = dlsym((void*)mask(a[0]), data(a[1]).c_str()); return p ? u64((uint64_t)p) : V::Nil(); });
#endif
    def(m, "memmove", u64((uint64_t)(void*)(void* (*)(void*, const void*, size_t))std::memmove)); def(m, "memset", u64((uint64_t)(void*)(void* (*)(void*, int, size_t))std::memset));
    return m;
}
}
