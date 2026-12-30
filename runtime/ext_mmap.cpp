// _mmap: files mapped in memory, for pylib/mmap.py.
#include "viper_ext.hpp"
#include <cerrno>
#ifdef _WIN32
#include <windows.h>
#include <io.h>
#else
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
#endif
namespace vp {
using namespace ext;
#define FN [](const Args& a) -> V
namespace {
struct Map { char* p; size_t n; int views = 0; void* named = nullptr; int fd = -1; };        // named: on Windows the name lasts as long as its handle; fd: of its own, since the program may close the one it gave
struct View : Obj { V map; Map* m; View(const V& v, Map* x) : Obj(K_ELLIPSIS), map(v), m(x) { ++m->views; } ~View() override { --m->views; } };       // keeps the map open
#ifdef _WIN32
std::wstring wide(const V& v) { return wide_text(data(v)); }
#endif
void unmap(Map* m) {
#ifdef _WIN32
    UnmapViewOfFile(m->p); if (m->named) CloseHandle(m->named);
#else
    ::munmap(m->p, m->n);
#endif
    if (m->fd >= 0) close(m->fd);
    delete m;
}
Map& map(const V& v) { return *get<Map*>(v); }
}
V mod_mmap() {
    V m = new_module("_mmap", {});
#ifdef _WIN32
    SYSTEM_INFO i; GetSystemInfo(&i); def(m, "PAGESIZE", V::Int(i.dwPageSize)); def(m, "ALLOCATIONGRANULARITY", V::Int(i.dwAllocationGranularity));
#else
    def(m, "PAGESIZE", V::Int(sysconf(_SC_PAGESIZE))); def(m, "ALLOCATIONGRANULARITY", V::Int(sysconf(_SC_PAGESIZE)));
#endif
    def(m, "file_size", FN {
#ifdef _WIN32
        LARGE_INTEGER n; HANDLE h = (HANDLE)_get_osfhandle((int)integer(a[0])); if (h == INVALID_HANDLE_VALUE) os_error(EBADF); if (!GetFileSizeEx(h, &n)) win_error((int)GetLastError()); return V::Int(n.QuadPart);
#else
        struct stat s; if (fstat((int)integer(a[0]), &s)) os_error(errno); return V::Int(s.st_size);
#endif
    });
    def(m, "map", FN {                             // (fd or -1, length, access: 1 read, 2 write, 3 copy, offset, POSIX flags or 0, POSIX prot or 0, name or None)
        int fd = (int)integer(a[0]); size_t n = (size_t)integer(a[1]); int64_t access = integer(a[2]), off = integer(a[3]); auto r = new Map{nullptr, n};
#ifdef _WIN32
        HANDLE f = fd < 0 ? INVALID_HANDLE_VALUE : (HANDLE)_get_osfhandle(fd); uint64_t end = fd < 0 ? n : off + n; HANDLE h = CreateFileMappingW(f, nullptr, access == 1 ? PAGE_READONLY : access == 3 ? PAGE_WRITECOPY : PAGE_READWRITE, (DWORD)(end >> 32), (DWORD)end, a[6].none() ? nullptr : wide(a[6]).c_str());
        if (h) { r->p = (char*)MapViewOfFile(h, access == 1 ? FILE_MAP_READ : access == 3 ? FILE_MAP_COPY : FILE_MAP_WRITE, (DWORD)((uint64_t)off >> 32), (DWORD)off, n); DWORD e = GetLastError(); if (r->p && !a[6].none()) r->named = h; else CloseHandle(h); SetLastError(e); }
        if (!r->p) { DWORD e = GetLastError(); delete r; win_error((int)e); }
#else
        int fl = integer(a[4]) ? (int)integer(a[4]) : access == 3 ? MAP_PRIVATE : MAP_SHARED, pr = integer(a[5]) ? (int)integer(a[5]) : access == 1 ? PROT_READ : PROT_READ | PROT_WRITE; if (fd < 0) fl |= MAP_ANONYMOUS;
        r->p = (char*)::mmap(nullptr, n, pr, fl, fd, off); if (r->p == (char*)MAP_FAILED) { int e = errno; delete r; os_error(e); }
#endif
        if (fd >= 0) r->fd = dup(fd); return handle<Map*>(r, unmap); });
    def(m, "fd", FN { return V::Int(map(a[0]).fd); });
    def(m, "views", FN { return V::Int(map(a[0]).views); });
    def(m, "view", FN { auto x = &map(a[0]); auto v = new MemObj(V(new View(a[0], x)), 0, (int64_t)x->n, 1, truth(a[1])); v->raw = x->p; v->size = (int64_t)x->n; v->owner = a[2]; return V(v); });       // (map, read only, object to show)
    def(m, "resize", FN {                          // (map, fd or -1, length, offset): nothing may be looking at it
        auto& x = map(a[0]); int fd = (int)integer(a[1]); size_t n = (size_t)integer(a[2]); int64_t off = integer(a[3]);
#ifdef _WIN32
        HANDLE f = INVALID_HANDLE_VALUE; uint64_t end = (uint64_t)off + n; std::string old;
        if (fd >= 0) { f = (HANDLE)_get_osfhandle(fd); FlushViewOfFile(x.p, 0); UnmapViewOfFile(x.p); LARGE_INTEGER e; e.QuadPart = (int64_t)end; if (!SetFilePointerEx(f, e, nullptr, FILE_BEGIN) || !SetEndOfFile(f)) { DWORD w = GetLastError(); x.p = nullptr; x.n = 0; win_error((int)w); } }
        else old.assign(x.p, std::min(n, x.n));
        HANDLE h = CreateFileMappingW(f, nullptr, PAGE_READWRITE, (DWORD)(end >> 32), (DWORD)end, nullptr); char* p = h ? (char*)MapViewOfFile(h, FILE_MAP_WRITE, (DWORD)((uint64_t)off >> 32), (DWORD)off, n) : nullptr; DWORD w = GetLastError(); if (h) CloseHandle(h);
        if (!p) { if (fd >= 0) { x.p = nullptr; x.n = 0; } win_error((int)w); } if (fd < 0) { std::memcpy(p, old.data(), old.size()); UnmapViewOfFile(x.p); } x.p = p; x.n = n;
#elif defined(MREMAP_MAYMOVE)
        if (fd >= 0 && ftruncate(fd, off + (off_t)n)) os_error(errno); void* p = mremap(x.p, x.n, n, MREMAP_MAYMOVE); if (p == MAP_FAILED) os_error(errno); x.p = (char*)p; x.n = n;
#else
        raise(E_SystemError, "mmap: resizing not available--no mremap()");
#endif
        return V::Nil(); });
    def(m, "close", FN { Map*& h = get<Map*>(a[0]); Map* x = h; h = nullptr; unmap(x); return V::Nil(); });
    def(m, "read", FN { auto& x = map(a[0]); size_t p = (size_t)integer(a[1]), n = (size_t)integer(a[2]); if (p > x.n || n > x.n - p) raise(E_IndexError, "mmap index out of range"); return bytes(std::string(x.p + p, n)); });
    def(m, "byte", FN { auto& x = map(a[0]); size_t p = (size_t)integer(a[1]); if (p >= x.n) raise(E_IndexError, "mmap index out of range"); return V::Int((unsigned char)x.p[p]); });
    def(m, "write", FN { auto& x = map(a[0]); size_t p = (size_t)integer(a[1]); std::string s = data(a[2]); if (p > x.n || s.size() > x.n - p) raise(E_ValueError, "data out of range"); std::memcpy(x.p + p, s.data(), s.size()); return V::Int((int64_t)s.size()); });
    def(m, "move", FN { auto& x = map(a[0]); size_t d = (size_t)integer(a[1]), s = (size_t)integer(a[2]), n = (size_t)integer(a[3]); if (n > x.n || d > x.n - n || s > x.n - n) raise(E_ValueError, "source, destination, or count out of range"); std::memmove(x.p + d, x.p + s, n); return V::Nil(); });
    def(m, "find", FN {                            // (map, bytes, start, end, from the right)
        auto& x = map(a[0]); std::string s = data(a[1]); size_t b = (size_t)integer(a[2]), e = (size_t)integer(a[3]); if (e > x.n) e = x.n; if (b > e || s.size() > e - b) return V::Int(-1); std::string_view v(x.p + b, e - b); size_t r = truth(a[4]) ? v.rfind(s) : v.find(s); return V::Int(r == std::string_view::npos ? -1 : (int64_t)(r + b)); });
    def(m, "flush", FN {
        auto& x = map(a[0]); size_t p = (size_t)integer(a[1]), n = (size_t)integer(a[2]); if (p > x.n || n > x.n - p) raise(E_ValueError, "flush values out of range");
#ifdef _WIN32
        if (!FlushViewOfFile(x.p + p, n)) win_error((int)GetLastError());
#else
        if (msync(x.p + p, n, MS_SYNC)) os_error(errno);
#endif
        return V::Nil(); });
    return m;
}
}
