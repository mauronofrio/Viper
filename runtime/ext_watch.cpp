// _watch: native half of pylib/watchfiles/_rust_notify.py. A thread of its own follows the folders (ReadDirectoryChangesW, inotify, or a look at every file now and then)
// and collects what changed, with the same events as the Rust crate notify 8.
#include "viper_ext.hpp"
#include <condition_variable>
#include <map>
#include <set>
#ifdef _WIN32
#include <windows.h>
#undef min
#undef max
#else
#include <dirent.h>
#include <fcntl.h>
#include <poll.h>
#include <sys/inotify.h>
#include <sys/stat.h>
#include <unistd.h>
#endif
namespace vp {
using namespace ext;
#define FN [](const Args& a) -> V
namespace {
// The thread never holds the global lock: all that it touches lives in memory from malloc.
template <class T> struct Mal {
    typedef T value_type; Mal() {} template <class U> Mal(const Mal<U>&) {}
    T* allocate(size_t n) { void* p = std::malloc(n * sizeof(T)); if (!p) std::abort(); return (T*)p; } void deallocate(T* p, size_t) { std::free(p); }
    template <class U> bool operator==(const Mal<U>&) const { return true; }
};
typedef std::basic_string<char, std::char_traits<char>, Mal<char>> Str;
template <class T> using Vec = std::vector<T, Mal<T>>;
template <class K, class T> using Map = std::map<K, T, std::less<K>, Mal<std::pair<const K, T>>>;
template <class T, class... A> T* make(A&&... a) { return new (Mal<T>().allocate(1)) T(std::forward<A>(a)...); }
template <class T> void drop(T* p) { p->~T(); std::free(p); }
Str num(long long n) { char b[24]; std::snprintf(b, sizeof b, "%lld", n); return b; }
Str rusty(const Str& s) {                         // as Rust shows a text
    Str r = "\""; for (char c : s) { if (c == '"' || c == '\\') (r += '\\') += c; else if (c == '\n') r += "\\n"; else if (c == '\r') r += "\\r"; else if (c == '\t') r += "\\t"; else if ((unsigned char)c < 32 || c == 127) { char b[12]; std::snprintf(b, sizeof b, "\\u{%x}", c); r += b; } else r += c; }
    return r += '"';
}
#ifdef _WIN32
typedef std::basic_string<wchar_t, std::char_traits<wchar_t>, Mal<wchar_t>> Path;
const wchar_t SEP = L'\\'; inline bool sep(wchar_t c) { return c == L'\\' || c == L'/'; }
bool plain(const Path& p, Str& o) {                // as UTF-8; false: it has half a surrogate pair, shown as U+FFFD
    int k = WideCharToMultiByte(CP_UTF8, 0, p.data(), (int)p.size(), nullptr, 0, nullptr, nullptr); o.assign((size_t)k, 0); WideCharToMultiByte(CP_UTF8, 0, p.data(), (int)p.size(), o.data(), k, nullptr, nullptr);
    return p.empty() || WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, p.data(), (int)p.size(), nullptr, 0, nullptr, nullptr);
}
Path path_of(const std::string& s) { auto w = wide_text(s); return Path(w.data(), w.size()); }
Str os_text(int code) {
    wchar_t b[1024]; DWORD n = FormatMessageW(FORMAT_MESSAGE_FROM_SYSTEM | FORMAT_MESSAGE_IGNORE_INSERTS, nullptr, (DWORD)code, 0, b, 1024, nullptr); while (n && (b[n - 1] == L'\n' || b[n - 1] == L'\r' || b[n - 1] == L' ')) --n;
    Str o; plain(Path(b, n), o); return o + " (os error " + num(code) + ")";
}
bool missing(int e) { return e == ERROR_FILE_NOT_FOUND || e == ERROR_PATH_NOT_FOUND || e == ERROR_INVALID_DRIVE || e == ERROR_BAD_NETPATH || e == ERROR_BAD_NET_NAME; }
int os_last() { return (int)GetLastError(); }
Path reach(const Path& p) {                        // for files deeper than MAX_PATH
    if (p.size() < 240 || p.compare(0, 4, L"\\\\?\\") == 0) return p; Path b(33000, 0); DWORD n = GetFullPathNameW(p.c_str(), (DWORD)b.size(), b.data(), nullptr); if (!n || n >= b.size()) return p; b.resize(n);
    return b.compare(0, 2, L"\\\\") == 0 ? L"\\\\?\\UNC" + b.substr(1) : L"\\\\?\\" + b;
}
#else
typedef Str Path;
const char SEP = '/'; inline bool sep(char c) { return c == '/'; }
bool plain(const Path& p, Str& o) {
    o.clear(); bool ok = true; for (size_t i = 0; i < p.size();) {
        unsigned char c = (unsigned char)p[i]; size_t n = c < 0x80 ? 1 : c >= 0xC2 && c < 0xE0 ? 2 : (c & 0xF0) == 0xE0 ? 3 : c >= 0xF0 && c < 0xF5 ? 4 : 0; bool good = n && i + n <= p.size(); for (size_t k = 1; good && k < n; ++k) good = ((unsigned char)p[i + k] & 0xC0) == 0x80;
        if (good && n > 2) { unsigned char d = (unsigned char)p[i + 1]; good = !(c == 0xE0 && d < 0xA0) && !(c == 0xED && d > 0x9F) && !(c == 0xF0 && d < 0x90) && !(c == 0xF4 && d > 0x8F); }
        if (good) { o.append(p, i, n); i += n; } else { o += "\xEF\xBF\xBD"; ok = false; ++i; }
    }
    return ok;
}
Path path_of(const std::string& s) { return Path(s.data(), s.size()); }
Str os_text(int code) {
    char b[256] = ""; const char* t = b;
#ifdef __GLIBC__
    t = strerror_r(code, b, sizeof b);
#else
    if (strerror_r(code, b, sizeof b)) t = "Unknown error";
#endif
    return Str(t) + " (os error " + num(code) + ")";
}
bool missing(int e) { return e == ENOENT; }
int os_last() { return errno; }
#endif
Path join(Path p, const Path& name) {
    bool drive = false;
#ifdef _WIN32
    drive = p.size() == 2 && p[1] == L':';
#endif
    if (!p.empty() && !sep(p.back()) && !drive) p += SEP; return p += name;
}
struct Info { bool ok = false, dir = false, link = false; int64_t mtime = 0; uint64_t dev = 0, ino = 0; int error = 0; };
Info look(const Path& p, bool follow) {
    Info r;
#ifdef _WIN32
    HANDLE h = CreateFileW(reach(p).c_str(), 0, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, nullptr, OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS | (follow ? 0 : FILE_FLAG_OPEN_REPARSE_POINT), nullptr);
    if (h == INVALID_HANDLE_VALUE) { r.error = os_last(); return r; } BY_HANDLE_FILE_INFORMATION f; FILE_ATTRIBUTE_TAG_INFO t{}; r.ok = GetFileInformationByHandle(h, &f); if (!r.ok) r.error = os_last();
    else { if (f.dwFileAttributes & FILE_ATTRIBUTE_REPARSE_POINT && GetFileInformationByHandleEx(h, FileAttributeTagInfo, &t, sizeof t)) r.link = t.ReparseTag & 0x20000000; r.dir = !r.link && f.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY; r.mtime = (int64_t)(((uint64_t)f.ftLastWriteTime.dwHighDateTime << 32 | f.ftLastWriteTime.dwLowDateTime) / 10000000); r.dev = f.dwVolumeSerialNumber; r.ino = (uint64_t)f.nFileIndexHigh << 32 | f.nFileIndexLow; }
    CloseHandle(h);
#else
    struct stat s; if ((follow ? ::stat : ::lstat)(p.c_str(), &s)) { r.error = errno; return r; } r.ok = true; r.dir = S_ISDIR(s.st_mode); r.link = S_ISLNK(s.st_mode); r.mtime = s.st_mtime; r.dev = s.st_dev; r.ino = s.st_ino;
#endif
    return r;
}
// What the thread and the program share. The last of the two to leave drops it.
struct Watch {
    std::atomic<int> users{1}; std::mutex m; bool debug = false, failed = false, recursive = true, polls = false; Str error; int64_t delay = 0; std::set<std::pair<int, Str>, std::less<std::pair<int, Str>>, Mal<std::pair<int, Str>>> changes;
    std::atomic<bool> stop{false}; std::condition_variable cv;
    enum { ADDED = 1, MODIFIED, DELETED, NOTHING = 0 };
    void leave() { if (--users == 0) drop(this); }
    void fail(const Str& why) { std::lock_guard<std::mutex> l(m); failed = true; error = "error in underlying watcher: " + why; }
    void event(int change, const char* kind, const Path* path, int64_t tracker = -1) {
        Str s, t; if (path && !plain(*path, s)) { std::lock_guard<std::mutex> l(m); failed = true; error = "Unable to decode path " + rusty(s) + " to string"; return; }
        if (path && change == MODIFIED) { std::lock_guard<std::mutex> l(m); if (changes.count({DELETED, s}) || changes.count({ADDED, s})) return; }      // it comes with a file that is made or deleted
        if (debug) {
            Str d = "Event { kind: " + Str(kind) + ", paths: [" + (path ? rusty(s) : Str()) + "], attr:tracker: " + (tracker < 0 ? Str("None") : "Some(" + num(tracker) + ")") + ", attr:flag: " + (path ? "None" : "Some(Rescan)") + ", attr:info: None, attr:source: None }";
            if (!path) d = "raw-event=" + d + " no paths found\n"; else if (change) d = "raw-event=" + d + " change=" + num(change) + "\n"; else d = "raw-event=" + Str(kind) + " event.kind=" + kind + " no change detected\n"; std::fputs(d.c_str(), stderr);
        }
        if (path && change) { std::lock_guard<std::mutex> l(m); changes.insert({change, s}); }
    }
    void io_error(int code, const Path& path, bool walking) {       // a file that is not there any more counts as deleted
        Str s; plain(path, s); if (debug) std::fputs(("raw-error=" + os_text(code) + " error.paths=[" + rusty(s) + "]\n").c_str(), stderr);
        if (missing(code)) { std::lock_guard<std::mutex> l(m); changes.insert({DELETED, s}); return; } fail((walking ? "IO error for operation on " + s + ": " : Str()) + os_text(code) + " about [" + rusty(s) + "]");
    }
    // Every file under root, links followed. each(path, info); only folders if `folders`. Errors are events, or nothing if `quiet`.
    template <class F> void walk(const Path& root, bool folders, bool quiet, F each) { Vec<Path> up; Info i = look(root, false); if (!i.ok) { if (!quiet) io_error(i.error, root, true); return; } enter(root, i, up, folders, quiet, each); }
    template <class F> void enter(const Path& p, Info i, Vec<Path>& up, bool folders, bool quiet, F& each) {
        if (i.link) {
            i = look(p, true); if (!i.ok) { if (!quiet) io_error(i.error, p, true); return; }
            if (i.dir) for (auto& u : up) if (Info j = look(u, true); j.ok && j.dev == i.dev && j.ino == i.ino) { Str a, b; plain(p, a); plain(u, b); if (!quiet) fail("File system loop found: " + a + " points to an ancestor " + b); return; }
        }
        if (i.dir || !folders) each(p, i); if (!i.dir || (!recursive && !up.empty())) return; up.push_back(p);
#ifdef _WIN32
        WIN32_FIND_DATAW d; HANDLE h = FindFirstFileW(join(reach(p), L"*").c_str(), &d); if (h == INVALID_HANDLE_VALUE) { if (int e = os_last(); !quiet && e != ERROR_NO_MORE_FILES) io_error(e, p, true); up.pop_back(); return; }
        do {
            if (!wcscmp(d.cFileName, L".") || !wcscmp(d.cFileName, L"..")) continue; Info k; k.ok = true; k.link = d.dwFileAttributes & FILE_ATTRIBUTE_REPARSE_POINT && d.dwReserved0 & 0x20000000; k.dir = !k.link && d.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY;
            k.mtime = (int64_t)(((uint64_t)d.ftLastWriteTime.dwHighDateTime << 32 | d.ftLastWriteTime.dwLowDateTime) / 10000000); enter(join(p, d.cFileName), k, up, folders, quiet, each);
        } while (!stop && FindNextFileW(h, &d)); FindClose(h);
#else
        DIR* h = ::opendir(p.c_str()); if (!h) { if (!quiet) io_error(errno, p, true); up.pop_back(); return; }
        while (!stop) {
            dirent* d = ::readdir(h); if (!d) break; if (!std::strcmp(d->d_name, ".") || !std::strcmp(d->d_name, "..") || (folders && d->d_type != DT_DIR && d->d_type != DT_LNK && d->d_type != DT_UNKNOWN)) continue;
            Path q = join(p, d->d_name); Info k = look(q, false); if (!k.ok) { if (!quiet) io_error(k.error, q, false); continue; } enter(q, k, up, folders, quiet, each);
        }
        ::closedir(h);
#endif
        up.pop_back();
    }
    // ---------- polling
    struct Seen { int64_t mtime; uint64_t round; }; struct Root { Path path; Map<Path, Seen> files; }; Vec<Root> roots; uint64_t round = 0;
    void scan(Root& r, bool first) {
        ++round; walk(r.path, false, false, [&](const Path& p, const Info& i) { auto [at, fresh] = r.files.insert({p, {i.mtime, round}}); if (!first) { if (fresh) event(ADDED, "Create(Any)", &p); else if (i.mtime > at->second.mtime) event(MODIFIED, "Modify(Metadata(WriteTime))", &p); } at->second = {i.mtime, round}; });
        if (!stop) for (auto i = r.files.begin(); i != r.files.end();) { if (i->second.round != round) { event(DELETED, "Remove(Any)", &i->first); i = r.files.erase(i); } else ++i; }
    }
    void poll_loop() { for (;;) { { std::unique_lock<std::mutex> l(m); cv.wait_for(l, std::chrono::milliseconds(std::clamp<int64_t>(delay, 1, 1000000000)), [&] { return stop.load(); }); } if (stop) return; for (auto& r : roots) scan(r, false); } }
#ifdef _WIN32
    // ---------- ReadDirectoryChangesW
    struct Dir { OVERLAPPED o{}; HANDLE h; Path dir, file, only; alignas(8) char buf[2][16384]; int now = 0; bool reading = false; }; Vec<Dir*> dirs; HANDLE port = nullptr;
    void read(Dir* d) {
        d->o = OVERLAPPED{}; d->reading = ReadDirectoryChangesW(d->h, d->buf[d->now], sizeof d->buf[0], recursive && d->file.empty(), FILE_NOTIFY_CHANGE_FILE_NAME | FILE_NOTIFY_CHANGE_DIR_NAME | FILE_NOTIFY_CHANGE_ATTRIBUTES | FILE_NOTIFY_CHANGE_SIZE | FILE_NOTIFY_CHANGE_LAST_WRITE | FILE_NOTIFY_CHANGE_CREATION | FILE_NOTIFY_CHANGE_SECURITY, nullptr, &d->o, nullptr);
    }
    static Path parts(const Path& p) { Path r; for (size_t i = 0; i < p.size();) { size_t k = i; while (k < p.size() && !sep(p[k])) ++k; if (k > i && !(k == i + 1 && p[i] == L'.')) { r.append(p, i, k - i); r += L'\0'; } i = k + 1; } return r; }      // equal paths can be written in different ways
    void dir_loop() {
        for (;;) {
            DWORD n = 0; ULONG_PTR key = 0; OVERLAPPED* o = nullptr; bool ok = GetQueuedCompletionStatus(port, &n, &key, &o, INFINITE); if (stop) { if (o) ((Dir*)key)->reading = false; break; } if (!o) { if (!ok) break; continue; }
            Dir* d = (Dir*)key; const char* p = d->buf[d->now]; d->now ^= 1; read(d); if (!ok || !n) continue;       // first the next request: meanwhile other changes come
            for (;;) {
                DWORD next, what, size; std::memcpy(&next, p, 4); std::memcpy(&what, p + 4, 4); std::memcpy(&size, p + 8, 4); Path name(size / 2, 0); std::memcpy(name.data(), p + 12, size / 2 * 2); Path full = join(d->dir, name);
                if (d->file.empty() || parts(full) == d->only) switch (what) {
                    case FILE_ACTION_ADDED: event(ADDED, "Create(Any)", &full); break; case FILE_ACTION_REMOVED: event(DELETED, "Remove(Any)", &full); break; case FILE_ACTION_MODIFIED: event(MODIFIED, "Modify(Any)", &full); break;
                    case FILE_ACTION_RENAMED_OLD_NAME: event(DELETED, "Modify(Name(From))", &full); break; case FILE_ACTION_RENAMED_NEW_NAME: event(ADDED, "Modify(Name(To))", &full); break;
                }
                if (!next) break; p += next;
            }
        }
    }
    void run() { if (polls) poll_loop(); else dir_loop(); }
    void halt() { { std::lock_guard<std::mutex> l(m); stop = true; } cv.notify_all(); if (port) PostQueuedCompletionStatus(port, 0, 0, nullptr); }
    static bool absolute(const Path& p) { return (p.size() > 2 && p[1] == L':' && sep(p[2])) || (p.size() > 1 && sep(p[0]) && sep(p[1])); }
    void add(Path p) {
        if (!absolute(p) && !(p.size() > 1 && p[1] == L':')) { Path c(GetCurrentDirectoryW(0, nullptr), 0); c.resize(GetCurrentDirectoryW((DWORD)c.size(), c.data())); p = !p.empty() && sep(p[0]) ? c.substr(0, 2) + p : join(c, p); }
        Info i = p.find(L'\0') == Path::npos ? look(p, true) : Info(); if (!i.ok) raise(E_FileNotFoundError, "Input watch path is neither a file nor a directory."); Path dir = p; if (!i.dir) { size_t k = p.size(); while (k && sep(p[k - 1])) --k; while (k && !sep(p[k - 1])) --k; while (k > 1 && sep(p[k - 1]) && p[k - 2] != L':') --k; dir.resize(k); }
        HANDLE h = CreateFileW(dir.c_str(), FILE_LIST_DIRECTORY, FILE_SHARE_READ | FILE_SHARE_DELETE | FILE_SHARE_WRITE, nullptr, OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OVERLAPPED, nullptr);
        if (h == INVALID_HANDLE_VALUE) { Str s; plain(p, s); Str e = "Error in watcher: Error { kind: " + Str(i.dir ? "PathNotFound" : "Generic(\"You attempted to watch a single file, but parent directory could not be opened.\")") + ", paths: [" + rusty(s) + "] }"; e += " (Error { kind: Generic(" + rusty(e) + "), paths: [] })"; raise(E_OSError, e.c_str()); }
        Dir* d = make<Dir>(); d->h = h; d->dir = dir; if (!i.dir) { d->file = p; d->only = parts(p); } dirs.push_back(d); CreateIoCompletionPort(h, port, (ULONG_PTR)d, 0);
    }
    void begin() { for (auto d : dirs) read(d); }
    std::string open() { port = CreateIoCompletionPort(INVALID_HANDLE_VALUE, nullptr, 0, 1); return port ? "" : "Error creating recommended watcher: Failed to create wakeup semaphore."; }
    ~Watch() {
        int left = 0; for (auto d : dirs) { if (d->reading) { CancelIoEx(d->h, &d->o); ++left; } }
        while (left) { DWORD n; ULONG_PTR key = 0; OVERLAPPED* o = nullptr; if (!GetQueuedCompletionStatus(port, &n, &key, &o, INFINITE) && !o) break; if (o) --left; }      // until then Windows may write in the buffers
        for (auto d : dirs) { CloseHandle(d->h); drop(d); } if (port) CloseHandle(port);
    }
#else
    // ---------- inotify
    struct Mark { int wd; uint32_t mask; bool recursive, dir; }; Map<Path, Mark> marks; Map<int, Path> paths; int fd = -1, wake[2] = {-1, -1}; Str why; int why_code = 0;
    bool add_one(const Path& p, bool rec, bool self) {
        uint32_t mask = IN_ATTRIB | IN_CREATE | IN_DELETE | IN_MODIFY | IN_MOVED_FROM | IN_MOVED_TO | (debug ? IN_OPEN | IN_CLOSE_WRITE : 0) | (self ? IN_DELETE_SELF | IN_MOVE_SELF : 0), all = mask; if (auto i = marks.find(p); i != marks.end()) { mask |= i->second.mask; all = mask | IN_MASK_ADD; }
        int wd = ::inotify_add_watch(fd, p.c_str(), all); Str s; if (wd < 0) { why_code = errno; plain(p, s); why = (why_code == ENOSPC ? Str("OS file watch limit reached.") : os_text(why_code)) + " about [" + rusty(s) + "]"; return false; }
        Info i = look(p, true); if (!i.ok) { why_code = i.error; why = os_text(i.error); return false; } marks[p] = {wd, mask, rec, i.dir}; paths[wd] = p; return true;
    }
    bool add_tree(const Path& p, bool rec, bool self) {
        if (rec) { Info i = look(p, true); if (!i.ok) { why_code = i.error; why = missing(i.error) ? Str("No path was found.") : os_text(i.error); return false; } rec = i.dir; } if (!rec) return add_one(p, false, true);
        bool ok = true; walk(p, true, true, [&](const Path& q, const Info&) { if (ok) { ok = add_one(q, true, self); self = false; } }); return ok;
    }
    void forget(const Path& p) {
        auto i = marks.find(p); if (i == marks.end()) return; int wd = i->second.wd; marks.erase(i); if (::inotify_rm_watch(fd, wd)) return; paths.erase(wd);
        for (auto k = paths.begin(); k != paths.end();) if (k->second.size() > p.size() && k->second.compare(0, p.size(), p) == 0 && (sep(k->second[p.size()]) || sep(p.back()))) { ::inotify_rm_watch(fd, k->first); marks.erase(k->second); k = paths.erase(k); } else ++k;
    }
    void read_events() {
        Vec<Path> gone, come; alignas(8) char buf[65536];
        for (;;) {
            ssize_t n = ::read(fd, buf, sizeof buf); if (n < 0 && errno == EINTR) continue; if (n < 0 && errno != EAGAIN) { fail(os_text(errno)); break; } if (n <= 0) break;
            for (char* q = buf; q < buf + n;) {
                auto e = (const inotify_event*)q; q += sizeof(inotify_event) + e->len; if (e->mask & IN_Q_OVERFLOW) event(NOTHING, "Other", nullptr); auto i = paths.find(e->wd); if (i == paths.end()) continue;
                const Path p = e->len && e->name[0] ? join(i->second, e->name) : i->second; const bool dir = e->mask & IN_ISDIR; auto mark = [&](const Path& x) { auto k = marks.find(x); return k == marks.end() ? nullptr : &k->second; };
                auto leaves = [&] { if (mark(p)) gone.push_back(p); }; auto comes = [&] { if (dir) { size_t k = p.rfind('/'); auto up = mark(k ? p.substr(0, k) : Path("/")); if (!up && k != Path::npos) up = mark(p.substr(0, k + 1)); if (up && up->recursive) come.push_back(p); } };
                if (e->mask & IN_MOVED_FROM) { leaves(); event(DELETED, "Modify(Name(From))", &p, e->cookie); }
                else if (e->mask & IN_MOVED_TO) { event(ADDED, "Modify(Name(To))", &p, e->cookie); comes(); }
                if (e->mask & IN_MOVE_SELF) event(DELETED, "Modify(Name(From))", &p);
                if (e->mask & IN_CREATE) { event(ADDED, dir ? "Create(Folder)" : "Create(File)", &p); comes(); }
                if (e->mask & IN_DELETE) { event(DELETED, dir ? "Remove(Folder)" : "Remove(File)", &p); leaves(); }
                if (e->mask & IN_DELETE_SELF) { auto k = mark(p); event(DELETED, !k ? "Remove(Other)" : k->dir ? "Remove(Folder)" : "Remove(File)", &p); leaves(); }
                if (e->mask & IN_MODIFY) event(MODIFIED, "Modify(Data(Any))", &p); if (e->mask & IN_CLOSE_WRITE) event(NOTHING, "Access(Close(Write))", &p); if (e->mask & IN_ATTRIB) event(MODIFIED, "Modify(Metadata(Any))", &p); if (e->mask & IN_OPEN) event(NOTHING, "Access(Open(Any))", &p);
            }
        }
        for (auto& p : gone) forget(p); for (auto& p : come) add_tree(p, true, false);
    }
    void run() { if (polls) return poll_loop(); while (!stop) { pollfd f[2] = {{fd, POLLIN, 0}, {wake[0], POLLIN, 0}}; if (::poll(f, 2, -1) < 0 && errno != EINTR) { fail(os_text(errno)); return; } if (!stop && f[0].revents) read_events(); } }
    void halt() { { std::lock_guard<std::mutex> l(m); stop = true; } cv.notify_all(); if (wake[1] >= 0) { ssize_t r = ::write(wake[1], "", 1); (void)r; } }
    void add(Path p) {
        if (p.find('\0') != Path::npos) raise(E_OSError, "file name contained an unexpected NUL byte"); if (p.empty() || p[0] != '/') { Vec<char> c(65536); if (!::getcwd(c.data(), c.size())) os_error(errno); p = join(c.data(), p); } why_code = 0;
        if (!add_tree(p, recursive, true)) { Str s; plain(p, s); raise(missing(why_code) ? E_FileNotFoundError : why_code == EACCES || why_code == EPERM ? E_PermissionError : E_OSError, why.c_str()); }
    }
    void begin() {}
    std::string open() {
        fd = ::inotify_init1(IN_CLOEXEC | IN_NONBLOCK); if (fd < 0 && errno == ENOSYS) { polls = true; return ""; }       // some containers have none
        return fd < 0 || ::pipe2(wake, O_CLOEXEC | O_NONBLOCK) ? std::string("Error creating recommended watcher: ") + os_text(errno).c_str() : "";
    }
    ~Watch() { for (int f : {fd, wake[0], wake[1]}) if (f >= 0) ::close(f); }
#endif
};
std::string shown(const Watch& w) {
    if (!w.polls)
#ifdef _WIN32
    { char b[32]; std::snprintf(b, sizeof b, "0x%016llx", (unsigned long long)(uintptr_t)w.port); return std::string("Recommended(\n    ReadDirectoryChangesWatcher {\n        tx: Sender { .. },\n        cmd_rx: Receiver { .. },\n        wakeup_sem: ") + b + ",\n    },\n)"; }
#else
        return "Recommended(\n    INotifyWatcher {\n        channel: Sender { .. },\n        waker: Waker { .. },\n    },\n)";
#endif
    std::string d = std::to_string(w.delay); if (w.delay >= 1000) { d = std::to_string(w.delay / 1000); if (w.delay % 1000) { std::string f = std::to_string(1000 + w.delay % 1000).substr(1); while (f.back() == '0') f.pop_back(); d += "." + f; } d += "s"; } else d += w.delay ? "ms" : "ns";
    return "Poll(\n    PollWatcher {\n        watches: Mutex { .. },\n        data_builder: Mutex { .. },\n        want_to_stop: false,\n        message_channel: Sender { .. },\n        delay: Some(\n            " + d + ",\n        ),\n        follow_sylinks: true,\n    },\n)";
}
}
V mod_watch() {
    V m = new_module("_watch", {});
    // (paths, debug, polling, milliseconds between two looks, recursive, errors about a path are ignored) -> the watcher, or why there is none
    def(m, "start", FN {
        Watch* w = make<Watch>(); V h = handle<Watch*>(w, [](Watch* w) { w->halt(); w->leave(); }); w->debug = truth(a[1]); w->polls = truth(a[2]); w->delay = integer(a[3]); w->recursive = truth(a[4]); const bool lax = truth(a[5]); auto all = to_vec(a[0]);
        if (!w->polls) { std::string e = w->open(); if (!e.empty()) return str(e); } for (auto& p : all) if (w->polls) if (Path q = path_of(data(p)); q.find(Path::value_type(0)) != Path::npos || !look(q, true).ok) raise(E_FileNotFoundError, "No such file or directory");
        for (auto& p : all) if (w->polls) { w->roots.push_back({path_of(data(p)), {}}); Unlocked u; w->scan(w->roots.back(), true); } else try { w->add(path_of(data(p))); } catch (PyExc&) { if (!lax) throw; }
        if (w->debug) { std::string s = shown(*w), o; s = s.substr(s.find('\n') + 1, s.rfind('\n') - s.find('\n') - 2); for (size_t i = 0; i < s.size(); ++i) if (s[i] != '\n') o += s[i]; else { while (i + 1 < s.size() && s[i + 1] == ' ') ++i; if (s[i + 1] == '}' || s[i + 1] == ')') o.pop_back(); o += ' '; } std::fputs(("watcher: " + o.substr(o.find_first_not_of(' ')) + "\n").c_str(), stderr); } w->begin(); ++w->users; try { helper_thread([](void* p) { auto w = (Watch*)p; w->run(); w->leave(); }, w); } catch (PyExc&) { --w->users; throw; } return h;
    });
    def(m, "count", FN { auto w = get<Watch*>(a[0]); std::lock_guard<std::mutex> l(w->m); return w->failed ? str(w->error.c_str()) : V::Int((int64_t)w->changes.size()); });      // a text: what went wrong
    def(m, "take", FN { auto w = get<Watch*>(a[0]); V r = set_(); std::lock_guard<std::mutex> l(w->m); for (auto& c : w->changes) r.as<SetObj>()->add(tuple({V::Int(c.first), str(std::string(c.second.data(), c.second.size()))})); w->changes.clear(); return r; });
    def(m, "clear", FN { auto w = get<Watch*>(a[0]); std::lock_guard<std::mutex> l(w->m); w->changes.clear(); return V::Nil(); });
    def(m, "show", FN { return str(shown(*get<Watch*>(a[0]))); });
    return m;
}
}
