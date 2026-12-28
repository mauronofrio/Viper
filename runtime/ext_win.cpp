// _win: the Windows registry and sounds, for pylib/winreg.py and pylib/winsound.py.
#include "viper_ext.hpp"
#ifdef _WIN32
#include <windows.h>
#include <mmsystem.h>
#endif
namespace vp {
using namespace ext;
#define FN [](const Args& a) -> V
#ifdef _WIN32
namespace {
std::wstring wide(const V& v) { if (v.none()) return L""; std::string s = data(v); std::wstring w((size_t)MultiByteToWideChar(CP_UTF8, 0, s.data(), (int)s.size(), nullptr, 0), L'\0'); if (!s.empty()) MultiByteToWideChar(CP_UTF8, 0, s.data(), (int)s.size(), &w[0], (int)w.size()); return w; }
V text(const wchar_t* w, size_t n) { std::string s((size_t)WideCharToMultiByte(CP_UTF8, 0, w, (int)n, nullptr, 0, nullptr, nullptr), 0); if (n) WideCharToMultiByte(CP_UTF8, 0, w, (int)n, &s[0], (int)s.size(), nullptr, nullptr); return str(s); }
HKEY key(const V& v) { return (HKEY)(intptr_t)integer(v); }
V number_of(uint64_t n) { return n >> 63 ? binop(ADD, binop(MUL, V::Int((int64_t)(n >> 1)), V::Int(2)), V::Int((int64_t)(n & 1))) : V::Int((int64_t)n); }
void check(LSTATUS e) { if (e) win_error((int)e); }
V value_of(const std::string& b, DWORD type) {
    auto w = (const wchar_t*)b.data(); size_t n = b.size() / 2;
    switch (type) {
        case REG_DWORD: { uint32_t x = 0; std::memcpy(&x, b.data(), std::min<size_t>(4, b.size())); return V::Int(x); }
        case REG_QWORD: { uint64_t x = 0; std::memcpy(&x, b.data(), std::min<size_t>(8, b.size())); return number_of(x); }
        case REG_SZ: case REG_EXPAND_SZ: { size_t k = 0; while (k < n && w[k]) ++k; return text(w, k); }
        case REG_MULTI_SZ: { std::vector<V> r; if (n && !w[n - 1]) --n; for (size_t p = 0; p < n;) { size_t q = p; while (q < n && w[q]) ++q; r.push_back(text(w + p, q - p)); p = q + 1; } return list(std::move(r)); }
        default: return b.empty() ? V::Nil() : bytes(b);
    }
}
}
V mod_win() {
    V m = new_module("_win", {});
    def(m, "connect", FN { HKEY r; check(RegConnectRegistryW(a[0].none() ? nullptr : wide(a[0]).c_str(), key(a[1]), &r)); return V::Int((int64_t)(intptr_t)r); });
    def(m, "open", FN { HKEY r; check(RegOpenKeyExW(key(a[0]), wide(a[1]).c_str(), (DWORD)integer(a[2]), (REGSAM)integer(a[3]), &r)); return V::Int((int64_t)(intptr_t)r); });
    def(m, "create", FN { HKEY r; check(RegCreateKeyExW(key(a[0]), wide(a[1]).c_str(), (DWORD)integer(a[2]), nullptr, 0, (REGSAM)integer(a[3]), nullptr, &r, nullptr)); return V::Int((int64_t)(intptr_t)r); });
    def(m, "close", FN { check(RegCloseKey(key(a[0]))); return V::Nil(); });
    def(m, "flush", FN { check(RegFlushKey(key(a[0]))); return V::Nil(); });
    def(m, "delete_key", FN { check(RegDeleteKeyExW(key(a[0]), wide(a[1]).c_str(), (REGSAM)integer(a[2]), 0)); return V::Nil(); });
    def(m, "delete_value", FN { check(RegDeleteValueW(key(a[0]), a[1].none() ? nullptr : wide(a[1]).c_str())); return V::Nil(); });
    def(m, "query", FN {
        std::wstring n = wide(a[1]); DWORD t = 0, k = 256; std::string b; LSTATUS e; do { b.resize(k); e = RegQueryValueExW(key(a[0]), a[1].none() ? nullptr : n.c_str(), nullptr, &t, (BYTE*)&b[0], &k); if (e == ERROR_MORE_DATA && k <= b.size()) k = (DWORD)b.size() * 2; } while (e == ERROR_MORE_DATA);
        check(e); b.resize(k); return tuple({value_of(b, t), V::Int(t)}); });
    def(m, "enum_key", FN { wchar_t b[257]; DWORD n = 257; check(RegEnumKeyExW(key(a[0]), (DWORD)integer(a[1]), b, &n, nullptr, nullptr, nullptr, nullptr)); return text(b, n); });
    def(m, "enum_value", FN {
        std::wstring n(16384, 0); std::string b(1024, 0); for (;;) { DWORD k = 16384, z = (DWORD)b.size(), t; LSTATUS e = RegEnumValueW(key(a[0]), (DWORD)integer(a[1]), &n[0], &k, nullptr, &t, (BYTE*)&b[0], &z); if (e == ERROR_MORE_DATA) { b.resize(b.size() * 2); continue; } check(e); b.resize(z); return tuple({text(n.data(), k), value_of(b, t), V::Int(t)}); } });
    def(m, "info", FN { DWORD k, v; FILETIME f; check(RegQueryInfoKeyW(key(a[0]), nullptr, nullptr, nullptr, &k, nullptr, nullptr, &v, nullptr, nullptr, nullptr, &f)); return tuple({V::Int(k), V::Int(v), V::Int((int64_t)((uint64_t)f.dwHighDateTime << 32 | f.dwLowDateTime))}); });
    def(m, "set", FN {                             // (key, name, type, bytes)
        std::string b = data(a[3]); check(RegSetValueExW(key(a[0]), a[1].none() ? nullptr : wide(a[1]).c_str(), 0, (DWORD)integer(a[2]), (const BYTE*)b.data(), (DWORD)b.size())); return V::Nil(); });
    def(m, "expand", FN { std::wstring s = wide(a[0]), o(ExpandEnvironmentStringsW(s.c_str(), nullptr, 0), 0); DWORD n = ExpandEnvironmentStringsW(s.c_str(), &o[0], (DWORD)o.size()); if (!n) win_error((int)GetLastError()); return text(o.data(), n - 1); });
    def(m, "play", FN { bool ok; int64_t f = integer(a[1]);
        static auto PlaySoundW = (int(WINAPI*)(LPCWSTR, HMODULE, DWORD))(void*)GetProcAddress(LoadLibraryExA("winmm.dll", nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32), "PlaySoundW");
        if (a[0].none()) ok = PlaySoundW(nullptr, nullptr, (DWORD)f); else if (f & SND_MEMORY) { std::string b = data(a[0]); Unlocked u; ok = PlaySoundW((LPCWSTR)(const void*)b.data(), nullptr, (DWORD)f); } else { std::wstring w = wide(a[0]); Unlocked u; ok = PlaySoundW(w.c_str(), nullptr, (DWORD)f); } return V::Bool(ok); });
    def(m, "beep", FN { DWORD f = (DWORD)integer(a[0]), d = (DWORD)integer(a[1]); bool ok; { Unlocked u; ok = Beep(f, d); } return V::Bool(ok); });
    def(m, "message_beep", FN { return V::Bool(MessageBeep((UINT)integer(a[0]))); });
    return m;
}
#else
V mod_win() { return new_module("_win", {}); }
#endif
}
