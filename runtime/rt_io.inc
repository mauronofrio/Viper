// File objects: a descriptor with its buffers (FileCore), seen as raw, buffered or text (FileObj), as the three layers of `io`.
#ifndef _WIN32
#define _O_BINARY 0
#define _O_NOINHERIT O_CLOEXEC
#endif
static V E_Unsupported; static ClassObj *C_raw, *C_reader, *C_writer, *C_random;
[[noreturn]] static void no_op(const char* m) { throw_exc(mkexc(E_Unsupported, {str(m)})); }
namespace ext { [[noreturn]] void win_error(int code); }      // rt_lib.inc
[[noreturn]] static void fd_err() { int e = errno; throw_exc(callv(E_OSError, V::Int(e), str(std::strerror(e)))); }

// One write(). A pipe that does not wait and has no room for all of it says ENOSPC on Windows: less is tried, then it is EAGAIN as elsewhere.
static int64_t os_write(int fd, const char* p, size_t n) {
#ifdef _WIN32
    if (n > 32767 && isatty(fd)) n = 32767;
    for (unsigned c = (unsigned)std::min<size_t>(n, INT32_MAX);;) { _doserrno = 0; int64_t r = ::write(fd, p, c); if (r >= 0 || errno != ENOSPC || _doserrno != 0) return r; errno = EAGAIN; if (!(c /= 2)) return r; }
#else
    return ::write(fd, p, n);
#endif
}
static void no_data(int64_t r) {                      // an empty pipe that does not wait: Windows calls it an invalid argument
#ifdef _WIN32
    if (r < 0 && errno == EINVAL && _doserrno == ERROR_NO_DATA) errno = EAGAIN;
#else
    (void)r;
#endif
}
static int64_t os_read(int fd, char* b, size_t n) {
    if (fd == 0) std::fflush(stdout);
    for (;;) {
        int64_t r; int e; bool cut = false;
        { Unlocked u; errno = 0;
#ifdef _WIN32
          SetLastError(0); r = _read(fd, b, (unsigned)std::min<size_t>(n, 1 << 30)); e = errno; if (r < 0 && e == EINVAL && GetLastError() == ERROR_NO_DATA) e = EAGAIN; cut = r == 0 && GetLastError() == ERROR_OPERATION_ABORTED; if (cut) Sleep(20);   // Ctrl+C: the handler runs on another thread
#else
          r = ::read(fd, b, n); e = errno; cut = r < 0 && e == EINTR;
#endif
        }
        if (cut) { run_signals(); continue; }
        if (r < 0) { errno = e; if (e == EAGAIN) return -1; fd_err(); }
        return r;
    }
}
struct FileCore; static thread_local char this_thread;
static std::unordered_set<FileCore*>& open_files() { static auto s = new std::unordered_set<FileCore*>; return *s; }
struct FileCore {
    int fd; FILE* fp = nullptr;                       // fp: stdout and stderr, written through the C library
    bool waiting = false /* nothing yet, on a descriptor that does not wait */, own = true, rd = false, wr = false, app = false, created = false, closed = false; int can_seek = -1; V name; size_t size = 8192;
    std::string rb, wb; size_t rp = 0;                // bytes read ahead (from rp), bytes not written yet: never both
    const std::string* mem = nullptr; size_t mp = 0;  // an embedded file, instead of a descriptor
    const char* turn = nullptr;                       // the thread that is reading or writing: the global lock is given away meanwhile
    explicit FileCore(int f) : fd(f) { open_files().insert(this); }
    FileCore(const FileCore&) = delete;
    ~FileCore() { open_files().erase(this); try { close(); } catch (PyExc&) {} }
    size_t ahead() const { return rb.size() - rp; }
    int64_t write_some(const char* p, size_t n) {     // -1: it would have to wait
        for (;;) {
            int64_t r; int e; { Unlocked u; r = os_write(fd, p, n); e = errno; }
            if (r >= 0) return r; if (e == EAGAIN || e == EWOULDBLOCK) return -1; if (e == EINTR) { run_signals(); continue; } errno = e; fd_err();
        }
    }
    size_t drain(const char* p, size_t n) {           // straight to the system: how much of it went
        size_t k = 0; while (k < n) { int64_t r = write_some(p + k, n - k); if (r < 0) break; k += (size_t)r; } return k;
    }
    [[noreturn]] static void would_block(size_t written) { throw_exc(callv(E_BlockingIOError, V::Int(EAGAIN), str("write could not complete without blocking"), V::Int((int64_t)written))); }
    void flush() {
        if (fp) { if (std::fflush(fp)) { int e = errno; std::clearerr(fp); errno = e; fd_err(); } return; }
        if (wb.empty()) return; std::string t; t.swap(wb); size_t k = drain(t.data(), t.size()); if (k < t.size()) { wb.insert(0, t, k, std::string::npos); would_block(0); }
    }
    void drop_ahead() { if (ahead() && seekable()) lseek64_(-(int64_t)ahead(), SEEK_CUR); rb.clear(); rp = 0; }
    void put(const char* p, size_t n) {
        if (fp) { std::fwrite(p, 1, n, fp); return; }
        if (ahead()) drop_ahead();
        if (wb.size() + n > size && !wb.empty()) {
            std::string t; t.swap(wb); size_t k = drain(t.data(), t.size());
            if (k < t.size()) { wb.insert(0, t, k, std::string::npos); size_t room = size > wb.size() ? size - wb.size() : 0; if (n > room) { wb.append(p, room); would_block(room); } wb.append(p, n); return; }
        }
        if (n < size) { wb.append(p, n); return; }
        size_t k = drain(p, n); if (k < n) { size_t rest = std::min(n - k, size); wb.append(p + k, rest); if (k + rest < n) would_block(k + rest); }
    }
    int64_t lseek64_(int64_t o, int w) {
        if (mem) { int64_t p = o + (w == SEEK_SET ? 0 : w == SEEK_CUR ? (int64_t)mp : (int64_t)mem->size()); if (p < 0) { errno = EINVAL; return -1; } mp = (size_t)p; return p; }
#ifdef _WIN32
        return _lseeki64(fd, o, w);
#else
        return ::lseek(fd, o, w);
#endif
    }
    int64_t get(char* b, size_t n) { if (!mem) return os_read(fd, b, n); n = mp < mem->size() ? std::min(n, mem->size() - mp) : 0; std::memcpy(b, mem->data() + mp, n); mp += n; return (int64_t)n; }
    bool seekable() { if (mem) return true; if (can_seek < 0) { can_seek = lseek64_(0, SEEK_CUR) >= 0;
#ifdef _WIN32
        if (GetFileType((HANDLE)_get_osfhandle(fd)) != FILE_TYPE_DISK) can_seek = 0;
#endif
        } return can_seek; }
    int64_t tell() { if (fp) std::fflush(fp); if (!seekable()) { struct stat st; errno = fstat(fd, &st) ? EBADF : ESPIPE; fd_err(); } int64_t p = lseek64_(0, SEEK_CUR); if (p < 0) fd_err(); return p - (int64_t)ahead() + (int64_t)wb.size(); }
    int64_t seek(int64_t o, int w) {
        if (w == SEEK_CUR && ahead()) o -= (int64_t)ahead(); flush(); if (!seekable()) { struct stat st; errno = fstat(fd, &st) ? EBADF : ESPIPE; fd_err(); }
        int64_t p = lseek64_(o, w); if (p < 0) fd_err(); rb.clear(); rp = 0; return p;
    }
    void truncate(int64_t n) {
        flush();
#ifdef _WIN32
        if (int e = _chsize_s(fd, n)) { errno = e; fd_err(); }
#else
        if (::ftruncate(fd, n)) fd_err();
#endif
    }
    bool more(size_t want) {                          // reads once more; false at the end
        if (!wb.empty()) flush(); if (rp) { rb.erase(0, rp); rp = 0; }
        size_t k = rb.size(); rb.resize(k + std::max(want, size)); int64_t r; try { r = get(&rb[k], rb.size() - k); } catch (PyExc&) { rb.resize(k); throw; } rb.resize(k + std::max<int64_t>(r, 0)); waiting = r < 0; return r > 0;
    }
    std::string take(size_t n) { n = std::min(n, ahead()); if (!rp && n == rb.size()) { std::string s; s.swap(rb); return s; } std::string s = rb.substr(rp, n); rp += n; if (rp == rb.size()) { rb.clear(); rp = 0; } return s; }
    std::string read(size_t n) { while (ahead() < n && more(n == std::string::npos ? std::max<size_t>(65536, ahead()) : n - ahead())) {} return take(n); }
    int let_go() { if (!own || fp || mem) return 0; int f = fd, r, e; { Unlocked u; r = ::close(f); e = errno; } errno = e; return r; }
    void close() {
        if (closed) return; closed = true;
        struct End { FileCore* c; ~End() { if (c) c->let_go(); } } end{this};
        if (fp) std::fflush(fp); else flush();
        end.c = nullptr; if (let_go()) fd_err();
    }
};
struct Turn {
    FileCore* c; bool mine;
    explicit Turn(FileCore* k) : c(k), mine(k->turn != &this_thread) { if (!mine) return; while (c->turn) { Unlocked u; std::this_thread::sleep_for(std::chrono::milliseconds(1)); } c->turn = &this_thread; }
    ~Turn() { if (mine) c->turn = nullptr; }
};
static void flush_files() { for (auto c : std::vector<FileCore*>(open_files().begin(), open_files().end())) if (!c->closed) try { c->flush(); } catch (PyExc&) {} }

enum { L_RAW = 1, L_BUF = 2, L_TEXT = 4 };
static bool has_surrogate(const std::string& s) { for (size_t i = 0; (i = s.find('\xED', i)) != std::string::npos; ++i) if (i + 1 < s.size() && (unsigned char)s[i + 1] >= 0xA0) return true; return false; }
static size_t utf8_tail(const std::string& s) {        // bytes at the end that start a character without finishing it
    for (size_t k = 1; k <= 3 && k <= s.size(); ++k) { unsigned char c = (unsigned char)s[s.size() - k]; if ((c & 0xC0) == 0x80) continue; return (c >= 0xF0 ? 4 : c >= 0xE0 ? 3 : c >= 0xC0 ? 2 : 1) > (int)k ? k : 0; }
    return 0;
}
struct FileObj; static void unclosed(FileObj* f);
struct FileObj : Obj {
    std::shared_ptr<FileCore> c; int level; V child, mode; AttrMap attrs; bool gone = false;      // child: the layer below, once asked; gone: after detach()
    // The text layer.
    std::string enc = "utf-8", errs = "strict", nl; bool universal = true, line_buf = false, through = false, iterating = false;
    enum Step { UTF8, SINGLE, WHOLE } step = UTF8; bool sig = false, mark = false;  // sig: a byte order mark may come; mark: one is still to be written
    std::string wnl;                                                                // what "\n" becomes when written, if not itself
    std::string text, chunk, tail; size_t tp = 0; bool clean = true; int seen = 0;  // `chunk`: the bytes `text` comes from; `tail`: read but not decoded
    FileObj(std::shared_ptr<FileCore> k, int l) : Obj(K_FILE), c(std::move(k)), level(l) { gc_track(this); }
    void gc_visit(const Visitor& g) override { g(child); g(attrs); } void gc_clear() override { attrs.drop(); }
    bool closed() const { return c->closed; }
    ~FileObj() override {                              // whoever has a layer closes all those below, and says so if nobody did
        if (!c || c->closed || c->fp || c->mem || gone) return; if (c->own) unclosed(this); try { c->close(); } catch (PyExc&) {}
    }
    void set_encoding(const std::string& e) {
        std::string k = enc_canon(e); if (k.empty()) raise(E_LookupError, "unknown encoding: " + e); enc = e; sig = k == "utf-8-sig"; mark = sig || k == "utf-16" || k == "utf-32";
        step = sig || k == "utf-8" ? UTF8 : k == "ascii" || k == "iso8859-1" || charmap(enc_key(e)) ? SINGLE : WHOLE;
    }
    void set_newline(const V& v) {
        bool none = !v.set() || v.none(); if (!none && !v.is(K_STR)) raise(E_TypeError, "open() argument 'newline' must be str or None, not " + tname(v));
        nl = none ? "" : S(v); if (nl != "" && nl != "\n" && nl != "\r" && nl != "\r\n") raise(E_ValueError, "illegal newline value: " + nl); universal = none; wnl = nl == "\n" ? "" : nl;
#ifdef _WIN32
        if (none) wnl = "\r\n";
#endif
    }
    void chk(bool w) {
        if (gone) raise(E_ValueError, level == L_TEXT ? "underlying buffer has been detached" : "raw stream has been detached");
        if (closed()) raise(E_ValueError, level == L_BUF ? w ? "write to closed file" : "read of closed file" : level == L_TEXT ? "I/O operation on closed file." : "I/O operation on closed file");
        if (w ? !c->wr : !c->rd) no_op(level == L_TEXT ? w ? "not writable" : "not readable" : level == L_BUF ? w ? "write" : "read" : w ? "File not open for writing" : "File not open for reading");
    }
    void base() { if (gone) chk(true); if (closed()) raise(E_ValueError, "I/O operation on closed file."); }        // as the methods that all files take from IOBase
    void can(bool w, const char* what) { if (level == L_BUF && !gone && !(w ? c->wr : c->rd)) no_op(what); }        // a buffered reader has no write(), closed or not
    void live(const char* what) { if (gone) chk(true); if (closed()) raise(E_ValueError, level == L_BUF ? std::string(what) + " of closed file" : level == L_TEXT ? "I/O operation on closed file." : "I/O operation on closed file"); }
    void forget() { text.clear(); chunk.clear(); tail.clear(); tp = 0; clean = true; iterating = false; }
    // ---- reading text
    std::string decoded(const std::string& b) { return S(codec_decode(bytes(b), step == UTF8 ? "utf-8" : enc, errs)); }
    void translate(std::string& s) {
        if (!universal && !nl.empty()) return; if (s.find('\r') == std::string::npos) { if (!(seen & 1) && s.find('\n') != std::string::npos) seen |= 1; return; }
        size_t w = 0; for (size_t i = 0; i < s.size(); ++i) { char ch = s[i]; if (ch == '\n') seen |= 1; else if (ch == '\r') { bool two = i + 1 < s.size() && s[i + 1] == '\n'; seen |= two ? 4 : 2; if (universal) { ch = '\n'; if (two) ++i; } else if (two) { s[w++] = '\r'; ch = '\n'; ++i; } } s[w++] = ch; }
        s.resize(w);
    }
    size_t byte_of(size_t p) {                        // how many bytes of `chunk` give the first p bytes of `text`
        if (p >= text.size()) return chunk.size(); if (!p) return 0; bool cr = universal && chunk.find('\r') != std::string::npos;
        if (clean) { if (!cr) return p; size_t i = 0; for (size_t o = 0; o < p; ++o) i += chunk[i] == '\r' && i + 1 < chunk.size() && chunk[i + 1] == '\n' ? 2 : 1; return i; }
        if (step == SINGLE && errs == "strict") { size_t n = 0, i = 0; for (size_t q = 0; q < p; ++n) get_u8(text, q); if (!cr) return n; for (; n; --n) i += chunk[i] == '\r' && i + 1 < chunk.size() && chunk[i + 1] == '\n' ? 2 : 1; return i; }
        size_t lo = 0, hi = chunk.size(); int s = seen; std::string en = enc_canon(enc); bool u16 = en.compare(0, 6, "utf-16") == 0, u32 = en.compare(0, 6, "utf-32") == 0, big = en == "utf-16-be" || chunk.compare(0, 2, "\xFE\xFF") == 0;
        auto size = [&](size_t m, bool* crlf) { std::string b = chunk.substr(0, m); if (step == UTF8) b.resize(b.size() - utf8_tail(b)); size_t k = 0, unit = u32 ? 4 : u16 ? 2 : 1; b.resize(b.size() / unit * unit);
            if (u16 && b.size() > 1 && ((unsigned char)b[b.size() - (big ? 2 : 1)] & 0xFC) == 0xD8) b.resize(b.size() - 2);
            for (int cut = 0; cut < 4; ++cut) try { std::string t = decoded(b); if (crlf) *crlf = t.size() > 1 && t.compare(t.size() - 2, 2, "\r\n") == 0; translate(t); k = t.size(); break; } catch (PyExc&) { if (b.empty()) break; b.pop_back(); } return k; };
        auto fits = [&](size_t m) { return size(m, nullptr) >= p; }; while (lo < hi) { size_t m = (lo + hi) / 2; if (fits(m)) hi = m; else lo = m + 1; }
        if (cr && text[p - 1] == '\n') { size_t u = u32 ? 4 : u16 ? 2 : 1; bool two = false; if (lo + u <= chunk.size() && size(lo + u, &two) == p && two) lo += u; }
        seen = s; return lo;
    }
    void take_in(std::string b, bool end) {           // more bytes: decodes what is complete
        if (!tail.empty()) { b.insert(0, tail); tail.clear(); }
        if (sig && step == UTF8) { if (b.size() < 3 && !end) { tail = b; return; } if (b.compare(0, 3, "\xEF\xBB\xBF") == 0) b.erase(0, 3); sig = false; }
        size_t keep = 0; if (!end) { if (step == UTF8) keep = utf8_tail(b); if (!keep && (universal || nl.empty()) && !b.empty() && b.back() == '\r') keep = 1; }
        if (keep) { tail = b.substr(b.size() - keep); b.resize(b.size() - keep); }
        if (tp) { chunk.erase(0, byte_of(tp)); text.erase(0, tp); tp = 0; } if (b.empty()) return;
        std::string t; try { t = decoded(b); } catch (PyExc&) { tail.insert(0, b); throw; } bool same = t == b; clean = text.empty() ? same : clean && same; translate(t);
        if (text.empty()) { text.swap(t); chunk.swap(b); } else { text += t; chunk += b; }
    }
    bool more() {
        if (step == WHOLE) { std::string b = c->read(std::string::npos); if (b.empty()) return false; take_in(std::move(b), true); return true; }
        if (!c->ahead() && !c->more(0)) { if (tail.empty()) return false; take_in("", true); return true; }
        take_in(c->take(std::string::npos), false); return true;
    }
    std::string rest() { std::string b = c->read(std::string::npos); take_in(std::move(b), true); std::string s; if (tp) s = text.substr(tp); else s.swap(text); text.clear(); chunk.clear(); tp = 0; return s; }
    std::string chars(size_t n) {
        std::string out; while (n) { if (tp >= text.size()) { if (!more()) break; continue; } size_t p = tp; for (; n && p < text.size(); --n) get_u8(text, p); out.append(text, tp, p - tp); tp = p; } return out;
    }
    size_t line_end(size_t from) {                    // after the first end of line at or past `from`; npos if there is none yet
        const char *b = text.data() + from; size_t n = text.size() - from;
        if (universal || nl == "\n") { auto p = (const char*)std::memchr(b, '\n', n); return p ? p - text.data() + 1 : std::string::npos; }
        if (!nl.empty()) { size_t i = text.find(nl, from); return i == std::string::npos ? i : i + nl.size(); }
        size_t i = text.find_first_of("\r\n", from); return i == std::string::npos ? i : i + (text[i] == '\r' && i + 1 < text.size() && text[i + 1] == '\n' ? 2 : 1);
    }
    bool line(std::string& o, int64_t limit = -1) {
        o.clear(); if (!limit) return false;
        if (level != L_TEXT) {
            for (size_t from = c->rp;;) {
                size_t i = c->rb.find('\n', from), end = i == std::string::npos ? c->rb.size() : i + 1; if (limit >= 0 && end - c->rp >= (size_t)limit) { o = c->take((size_t)limit); return true; }
                if (i != std::string::npos) { o = c->take(end - c->rp); return true; } size_t have = c->ahead(); if (!c->more(0)) { o = c->take(have); return !o.empty(); } from = c->rp + have;
            }
        }
        size_t scanned = 0, e;                        // "\r\n" may be cut between two chunks: look again at the last byte
        for (;;) { e = line_end(tp + scanned); if (e != std::string::npos) break; scanned = text.size() - tp; if (scanned && nl == "\r\n") --scanned; if (!more()) { e = text.size(); break; } }
        if (limit >= 0) { size_t p = tp; for (int64_t k = 0; k < limit && p < e; ++k) get_u8(text, p); e = p; }
        if (!tp && e == text.size()) { o.swap(text); text.clear(); chunk.clear(); return !o.empty(); }
        o.assign(text, tp, e - tp); tp = e; return !o.empty();
    }
    int64_t tell() { if (level != L_TEXT) return c->tell(); int64_t p = c->tell(); return p - (int64_t)tail.size() - (int64_t)chunk.size() + (int64_t)byte_of(tp); }
    // ---- writing text
    void write(const std::string& s) {
        if (level != L_TEXT) { c->put(s.data(), s.size()); return; } if (!text.empty() || !tail.empty()) forget();
        bool nls = std::memchr(s.data(), '\n', s.size()) != nullptr;
        if (step == UTF8 && !mark && !has_surrogate(s)) emit(s, nls);
        else {
            std::string e = enc; if (mark) { mark = false; if (!c->fp && c->seekable() && c->tell()) { std::string k = enc_canon(enc); e = k == "utf-8-sig" ? "utf-8" : k + "-le"; } } else if (sig || step == WHOLE) { std::string k = enc_canon(enc); if (k == "utf-8-sig") e = "utf-8"; else if (k == "utf-16" || k == "utf-32") e = k + "-le"; }
            std::string t = s; if (nls && !wnl.empty()) { t.clear(); for (char ch : s) if (ch == '\n') t += wnl; else t += ch; } V b = codec_encode(str(std::move(t)), e, errs); auto& d = b.as<BytesObj>()->s; c->put(d.data(), d.size());
        }
        if (through || (line_buf && (nls || s.find('\r') != std::string::npos))) c->flush();
    }
    void emit(const std::string& s, bool nls) {
#ifdef _WIN32
        if (c->fp == stderr) { std::fwrite(s.data(), 1, s.size(), stderr); return; }          // still in the text mode of the C library
#endif
        if (!nls || wnl.empty()) { c->put(s.data(), s.size()); return; }
        for (size_t i = 0; i < s.size();) { size_t e = s.find('\n', i); if (e == std::string::npos) { c->put(s.data() + i, s.size() - i); break; } if (e > i) c->put(s.data() + i, e - i); c->put(wnl.data(), wnl.size()); i = e + 1; }
    }
    V mk(std::string s) { return level == L_TEXT ? str(std::move(s)) : bytes(std::move(s)); }
};
static bool file_next(const V& f, V& o) { auto F = f.as<FileObj>(); auto own = F->c; Turn turn(own.get()); F->can(false, "read"); if (F->level == L_BUF && F->closed()) raise(E_ValueError, "readline of closed file"); F->chk(false); F->iterating = true; std::string s; if (!F->line(s)) { F->iterating = false; return false; } o = F->mk(std::move(s)); return true; }
static ClassObj* file_class(const V& f) { auto F = f.as<FileObj>(); return F->level == L_TEXT ? C_file : F->level == L_RAW ? C_raw : F->c->rd && F->c->wr ? C_random : F->c->rd ? C_reader : C_writer; }
static V py_stdout, py_stderr, py_stdin;

// The last two names of files that were given as bytes: an error shows them as bytes.
static std::string byte_names[2]; static int byte_at = 0;
static V name_given(const std::string& p) { return !p.empty() && (p == byte_names[0] || p == byte_names[1]) ? codec_encode(str(p), "utf-8", "surrogateescape") : str(p); }
static std::string fs_path(const V& v0) {              // os.fspath() as text
    V v = v0; if (!uw(v).is(K_STR) && !uw(v).is(K_BYTES)) { V r; if (!user_dunder(v, "__fspath__", r)) raise(E_TypeError, "expected str, bytes or os.PathLike object, not " + class_of(v)->name); if (!uw(r).is(K_STR) && !uw(r).is(K_BYTES)) raise(E_TypeError, "expected " + tname(v) + ".__fspath__() to return str or bytes, not " + tname(r)); v = r; }
    std::string p = uw(v).is(K_STR) ? S(uw(v)) : S(codec_decode(uw(v), "utf-8", "surrogateescape")); if (p.find('\0') != std::string::npos) raise(E_ValueError, sizeof(wchar_t) == 2 ? "embedded null character" : "embedded null byte");
    if (uw(v).is(K_BYTES)) { if (p != byte_names[0] && p != byte_names[1]) byte_names[byte_at ^= 1] = p; } else for (auto& b : byte_names) if (b == p) b.clear();
    return p;
}
static std::string core_mode(FileCore& c) { std::string p = c.rd && c.wr ? "+" : ""; return (c.created ? "xb" : c.app ? "ab" : c.rd ? "rb" : "wb") + p; }
static V py_open(const Args& a) {
    static const char* N[] = {"file", "mode", "buffering", "encoding", "errors", "newline", "closefd", "opener"}; if (a.n > 8) raise(E_TypeError, "open() takes at most 8 arguments (" + std::to_string(a.n) + " given)");
    V q[8]; for (int i = 0; i < 8; ++i) q[i] = a.opt(i, N[i]); if (!q[0].set()) raise(E_TypeError, "open() missing required argument 'file' (pos 1)");
    if (a.kw) for (auto& k : a.kw->v) { bool ok = false; for (auto n : N) ok = ok || name_str(k.first) == n; if (!ok) odd_keyword("open()", name_str(k.first), Names(std::begin(N), std::end(N))); }
    auto given = [&](int i) { return q[i].set() && !q[i].none(); };
    if (q[1].set() && !uw(q[1]).is(K_STR)) raise(E_TypeError, "open() argument 'mode' must be str, not " + tname(q[1]));
    for (int i : {3, 4}) if (given(i) && !uw(q[i]).is(K_STR)) raise(E_TypeError, std::string("open() argument '") + N[i] + "' must be str or None, not " + tname(q[i]));
    V name = q[0]; bool by_fd = is_int(name); if (name.t == BOOL) warn_("RuntimeWarning", "bool is used as a file descriptor"); if (!by_fd) { V r; if (!uw(name).is(K_STR) && !uw(name).is(K_BYTES)) { if (!user_dunder(name, "__fspath__", r)) raise(E_TypeError, "expected str, bytes or os.PathLike object, not " + class_of(name)->name); fs_path(name); name = r; } }
    std::string m = q[1].set() ? S(uw(q[1])) : "r"; int plus = 0, bin = 0, txt = 0, kind = 0; char how = 0;
    for (size_t i = 0; i < m.size(); ++i) { char ch = m[i]; if (m.find(ch, i + 1) != std::string::npos || !std::strchr("rwxab+t", ch)) raise(E_ValueError, "invalid mode: '" + m + "'"); if (ch == '+') plus = 1; else if (ch == 'b') bin = 1; else if (ch == 't') txt = 1; else { how = ch; ++kind; } }
    if (bin && txt) raise(E_ValueError, "can't have text and binary mode at once"); if (kind > 1) raise(E_ValueError, "must have exactly one of create/read/write/append mode"); if (!kind) raise(E_ValueError, "Must have exactly one of create/read/write/append mode and at most one plus");
    for (int i : {3, 4, 5}) if (bin && given(i)) raise(E_ValueError, std::string("binary mode doesn't take ") + (i == 3 ? "an encoding" : i == 4 ? "an errors" : "a newline") + " argument");
    int64_t buffering = q[2].set() ? index_of(q[2]) : -1; if (buffering < -1) raise(E_ValueError, "invalid buffering size");
    if (!bin && given(3) && S(uw(q[3])) != "locale" && enc_canon(S(uw(q[3]))).empty() && !C_file->builtin && buffering != 0) {      // a codec of the program: the text layer in Python, over a buffered file
        KW k; auto add = [&](int i, const V& v) { if (v.set()) k.v.emplace_back(intern(N[i]), v); }; add(6, q[6]); add(7, q[7]); std::string bm; for (char ch : m) if (ch != 't') bm += ch; V x[] = {q[0], str(bm + "b"), V::Int(buffering == 1 ? -1 : buffering)}; V raw = py_open(Args{x, 3, &k});
        try { KW t; static int lb = intern("line_buffering"), md = intern("mode"); for (int i : {3, 4, 5}) if (q[i].set()) t.v.emplace_back(intern(N[i]), q[i]); t.v.emplace_back(lb, V::Bool(buffering == 1)); V f = call(V(C_file), Args{&raw, 1, &t}); setattr(f, md, str(m)); return f; }
        catch (PyExc&) { raw.as<FileObj>()->c->close(); throw; }
    }
    auto o = new FileObj(nullptr, bin ? L_BUF : L_TEXT); V hold(o); if (!bin) { o->set_newline(q[5]); if (given(3) && S(uw(q[3])) != "locale") o->set_encoding(S(uw(q[3]))); if (given(4)) o->errs = S(uw(q[4])); }
    bool own = !q[6].set() || truth(q[6]); int fd; const std::string* res = nullptr; if (!own && !by_fd) raise(E_ValueError, "Cannot use closefd=False with file name");
    if (by_fd) {
        fd = (int)index_of(name); if (fd < 0) raise(E_ValueError, "negative file descriptor"); struct stat st; if (fstat(fd, &st)) {
#ifdef _WIN32
            if (errno == EBADF) ext::win_error(ERROR_INVALID_HANDLE);
#endif
            fd_err(); }
#ifdef _WIN32
        if (fd > 2 || own) _setmode(fd, _O_BINARY);
#endif
    } else {
        int fl = _O_BINARY | _O_NOINHERIT | (plus ? O_RDWR : how == 'r' ? O_RDONLY : O_WRONLY) | (how == 'w' ? O_CREAT | O_TRUNC : how == 'x' ? O_CREAT | O_EXCL : how == 'a' ? O_CREAT | O_APPEND : 0); std::string p = fs_path(name);
        if (given(7)) { V r = callv(q[7], name, V::Int(fl)); if (!is_int(r)) raise(E_TypeError, "expected integer from opener"); fd = (int)index_of(r); if (fd < 0) raise(E_ValueError, "opener returned " + std::to_string(fd)); struct stat st; if (fstat(fd, &st) && errno == EBADF) { errno = EBADF; fd_err(); }
#ifdef _WIN32
            _setmode(fd, _O_BINARY);
#endif
        } else {
            int e; auto up = upath(p); { Unlocked u;
#ifdef _WIN32
            fd = _wopen(up.c_str(), fl, _S_IREAD | _S_IWRITE);
#else
            fd = ::open(up.c_str(), fl, 0666);
#endif
            e = errno; }
#ifndef _WIN32
            struct stat st; if (fd >= 0 && !fstat(fd, &st) && S_ISDIR(st.st_mode)) { ::close(fd); fd = -1; e = EISDIR; }
#endif
            if (fd < 0 && how == 'r' && !plus && (e == ENOENT || e == EACCES)) res = resource_at(p);
            if (fd < 0 && !res) throw_exc(callv(E_OSError, V::Int(e), str(std::strerror(e)), name));
        }
    }
    o->c = std::make_shared<FileCore>(fd); auto c = o->c.get(); c->mem = res; c->own = own; c->name = name; c->rd = how == 'r' || plus; c->wr = how != 'r' || plus; c->app = how == 'a'; c->created = how == 'x'; if (c->app && c->seekable()) c->lseek64_(0, SEEK_END);
    if (buffering == 0) { if (!bin) { if (own && fd >= 0) c->close(); raise(E_ValueError, "can't have unbuffered text I/O"); } o->level = L_RAW; } else if (buffering > 1) c->size = (size_t)buffering;
    if (!bin) { o->mode = str(m); o->line_buf = buffering == 1 || (buffering < 0 && fd >= 0 && isatty(fd)); }
    return hold;
}
static V file_layer(const V& f) {                       // the layer below, always the same object
    auto F = f.as<FileObj>(); if (!F->child.set()) { auto n = new FileObj(F->c, F->level == L_TEXT ? L_BUF : L_RAW); F->child = V(n); } return F->child;
}
static AttrMap& file_attrs(const V& f) { return f.as<FileObj>()->attrs; }
static bool file_attr(const V& f, int id, V& out) {
    static int nm = intern("name"), md = intern("mode"), cl = intern("closed"), en = intern("encoding"), er = intern("errors"), nw = intern("newlines"), lb = intern("line_buffering"), wt = intern("write_through"), bu = intern("buffer"), rw = intern("raw"), cf = intern("closefd"), cs = intern("_CHUNK_SIZE");
    auto F = f.as<FileObj>(); bool t = F->level == L_TEXT; if (id == cl) { if (F->gone) F->chk(true); out = V::Bool(F->closed()); return true; }
    if (id == nm) { if (!F->c->name.set()) return false; out = F->c->name; return true; } if (id == md) { out = t ? F->mode : str(core_mode(*F->c)); return out.set(); }
    if (F->level == L_RAW) { static int bs = intern("_blksize"); if (id == bs) { out = V::Int(8192);
#ifndef _WIN32
        struct stat st; if (!F->c->mem && !fstat(F->c->fd, &st) && st.st_blksize > 1) out = V::Int((int64_t)st.st_blksize);
#endif
        return true; } }
    if (id == rw && F->level == L_BUF) { out = file_layer(f); return true; } if (id == cf && F->level == L_RAW) { out = V::Bool(F->c->own); return true; } if (!t) return false;
    if (id == bu) { if (F->gone) out = V::Nil(); else out = file_layer(f); return true; } if (id == en) { out = str(F->enc); return true; } if (id == er) { out = str(F->errs); return true; }
    if (id == lb) { out = V::Bool(F->line_buf); return true; } if (id == wt) { out = V::Bool(F->through); return true; } if (id == cs) { out = V::Int(8192); return true; }
    if (id == nw) { std::vector<V> v; if (F->seen & 2) v.push_back(str("\r")); if (F->seen & 1) v.push_back(str("\n")); if (F->seen & 4) v.push_back(str("\r\n")); out = v.empty() ? V::Nil() : v.size() == 1 ? v[0] : tuple(std::move(v)); return true; }
    return false;
}
static bool file_set(const V& f, int id, const V& v) {  // the attributes that can be changed (tempfile does)
    static int nm = intern("name"), md = intern("mode"), cs = intern("_CHUNK_SIZE"); auto F = f.as<FileObj>(); if (id == cs) return true;
    static const std::unordered_map<int, int> FIXED = {{nm, L_BUF | L_TEXT}, {md, L_RAW | L_BUF}, {intern("closed"), 7}, {intern("raw"), L_BUF}, {intern("closefd"), L_RAW}, {intern("buffer"), L_TEXT}, {intern("encoding"), L_TEXT}, {intern("errors"), L_TEXT}, {intern("newlines"), L_TEXT}, {intern("line_buffering"), L_TEXT}, {intern("write_through"), L_TEXT}};
    if (auto x = FIXED.find(id); x != FIXED.end() && (x->second & F->level)) raise(E_AttributeError, "attribute '" + name_str(id) + "' of '_io." + file_class(f)->name + "' objects is not writable");
    if (id == nm) { F->c->name = v; return true; } if (id == md && F->level == L_TEXT) { F->mode = v; return true; } return false;
}
static bool file_unname(const V& f, int id) { static int nm = intern("name"); auto F = f.as<FileObj>(); if (id != nm || F->level != L_RAW || !F->c->name.set()) return false; F->c->name = V(); return true; }
static bool file_method(const V& f, int id) {           // which layers have a method that not all have
    static const std::unordered_map<int, int> M = {{intern("read1"), L_BUF}, {intern("peek"), L_BUF}, {intern("readinto1"), L_BUF}, {intern("readinto"), L_RAW | L_BUF}, {intern("readall"), L_RAW}, {intern("detach"), L_BUF | L_TEXT}, {intern("reconfigure"), L_TEXT}};
    static int pk = intern("peek"); if (id == pk && !f.as<FileObj>()->c->rd) return false; auto it = M.find(id); return it == M.end() || (it->second & f.as<FileObj>()->level);
}
static std::string file_repr(const V& f) {
    auto F = f.as<FileObj>(); std::string s = "<_io." + file_class(f)->name; if (F->level == L_RAW && F->closed()) return s + " [closed]>"; if (F->c->name.set()) s += " name=" + repr(F->c->name); if (F->level == L_TEXT && F->mode.set()) s += " mode=" + repr(F->mode); if (F->level == L_TEXT) s += " encoding='" + F->enc + "'";
    if (F->level == L_RAW && !F->c->name.set()) s += " fd=" + std::to_string(F->c->fd); if (F->level == L_RAW) s += " mode='" + core_mode(*F->c) + "' closefd=" + (F->c->own ? "True" : "False"); return s + ">";
}
static void unclosed(FileObj* f) {                      // f is on its way out: its count is kept away from zero meanwhile
    f->rc += 1 << 20; std::optional<TbSaved> ts; if (tb_on) ts.emplace(); V keep = std::move(cur_exc); cur_exc = V();
    try { V v(f); warn_("ResourceWarning", "unclosed file " + file_repr(v)); } catch (PyExc& e) { try { unraisable(caught(e, 0), str("unclosed file")); } catch (PyExc&) {} }
    cur_exc = std::move(keep); f->rc = 0;
}
static V file_over(const V& below, int level) {         // a new upper layer on the same descriptor
    auto B = below.as<FileObj>(); if (B->gone || B->closed()) B->live("I/O"); auto o = new FileObj(B->c, level); V r(o); o->child = below; return r;
}
static void init_files() {
    #define FO auto f = a[0].as<FileObj>()
    #define FT FO; auto own_ = f->c; Turn turn(own_.get())
    auto size = [](const Args& a, int i) -> int64_t { if (a.n <= i || a[i].none()) return -1; if (!is_int(a[i])) raise(E_TypeError, "argument should be integer or None, not '" + tname(a[i]) + "'"); return index_of(a[i]); }; static auto size_ = size;
    reg(K_FILE, "write", FN {
        FT; a.need(2, 2, "write"); if (f->level != L_TEXT) { V b = uw(a[1]); std::string d = b.is(K_BYTES) ? std::string() : buffer_of(a[1]); f->can(true, "write"); f->chk(true); auto& s = b.is(K_BYTES) ? b.as<BytesObj>()->s : d; if (f->level == L_RAW && !f->c->fp) { int64_t k = f->c->write_some(s.data(), s.size()); return k < 0 ? V::Nil() : V::Int(k); } f->c->put(s.data(), s.size()); return V::Int((int64_t)s.size()); }
        if (!uw(a[1]).is(K_STR)) raise(E_TypeError, "write() argument must be str, not " + tname(a[1])); f->chk(true); f->write(S(uw(a[1]))); return V::Int(len(a[1])); });
    reg(K_FILE, "writelines", FN { FO; a.need(2, 2, "writelines"); f->base(); static int w = intern("write"); ForIter it(a[1]); V x; while (it.next(x)) callm(a[0], w, x); return V::Nil(); });
    reg(K_FILE, "read", FN {
        FT; int64_t n = size_(a, 1); f->can(false, "read"); f->chk(false); if (f->level == L_TEXT) return str(n < 0 ? f->rest() : f->chars((size_t)n)); if (f->level == L_BUF) { if (n < -1) raise(E_ValueError, "read length must be non-negative or -1"); f->c->waiting = false; std::string s = f->c->read(n < 0 ? std::string::npos : (size_t)n); return s.empty() && f->c->waiting ? V::Nil() : bytes(std::move(s)); }
        if (n < 0) { f->c->waiting = false; std::string s = f->c->read(std::string::npos); return s.empty() && f->c->waiting ? V::Nil() : bytes(std::move(s)); } std::string s((size_t)n, 0); int64_t r = n ? f->c->get(&s[0], (size_t)n) : 0; if (r < 0) return V::Nil(); s.resize((size_t)r); return bytes(std::move(s)); });
    reg(K_FILE, "readall", FN { FT; f->chk(false); f->c->waiting = false; std::string s = f->c->read(std::string::npos); return s.empty() && f->c->waiting ? V::Nil() : bytes(std::move(s)); });
    reg(K_FILE, "read1", FN { FT; int64_t n = size_(a, 1); f->can(false, "read1"); f->chk(false); if (n < 0) n = (int64_t)f->c->size; if (n && !f->c->ahead()) f->c->more(0); return bytes(f->c->take((size_t)n)); });
    reg(K_FILE, "peek", FN { FT; f->live("peek"); if (!f->c->rd) no_op("peek"); if (!f->c->ahead()) f->c->more(0); return bytes(f->c->rb.substr(f->c->rp)); });
    auto into = [](const Args& a, bool once) -> V {
        FT; a.need(2, 2, "readinto"); f->can(false, once ? "read1" : "read"); if (f->level == L_BUF && f->closed()) raise(E_ValueError, "readinto of closed file"); f->chk(false); V to = ext::writable(a[1], "readinto() argument"); size_t n = (size_t)len(to); auto& c = *f->c; std::string s;
        if (f->level == L_RAW) { s.resize(n); int64_t r = n ? c.get(&s[0], n) : 0; if (r < 0) return V::Nil(); s.resize((size_t)r); } else if (once) { if (n && !c.ahead()) c.more(n); s = c.take(n); } else s = c.read(n);
        if (auto m = to.as<MemObj>(); m->step == 1) { if (!s.empty()) std::memcpy(m->item(0), s.data(), s.size()); } else for (size_t i = 0; i < s.size(); ++i) *m->item((int64_t)i) = s[i];
        return V::Int((int64_t)s.size()); }; static auto into_ = into;
    reg(K_FILE, "readinto", FN { return into_(a, false); }); reg(K_FILE, "readinto1", FN { return into_(a, true); });
    reg(K_FILE, "readline", FN { FT; int64_t n = size_(a, 1); f->can(false, "read"); if (f->level == L_BUF && f->closed()) raise(E_ValueError, "readline of closed file"); f->chk(false); std::string s; f->line(s, n); return f->mk(std::move(s)); });
    reg(K_FILE, "readlines", FN { FT; int64_t n = size_(a, 1), k = 0; f->base(); f->chk(false); std::vector<V> v; std::string s; while (f->line(s)) { k += f->level == L_TEXT ? u8len(s) : (int64_t)s.size(); v.push_back(f->mk(std::move(s))); if (n > 0 && k >= n) { f->iterating = f->level == L_TEXT; break; } } return list(std::move(v)); });
    reg(K_FILE, "close", FN {
        FT; if (f->gone || f->closed()) return V::Nil(); static int fl = intern("flush"); const V* own = f->attrs.get(fl); if (!own) { f->c->close(); return V::Nil(); }
        const V g = *own; try { callv(g); } catch (PyExc&) { std::exception_ptr e = std::current_exception(); try { f->c->close(); } catch (PyExc&) {} std::rethrow_exception(e); } f->c->close(); return V::Nil(); });       // the program put a flush() of its own here
    reg(K_FILE, "__iter__", FN { FO; f->base(); return a[0]; }); reg(K_FILE, "flush", FN { FT; if (f->level == L_RAW || (f->level == L_BUF && !f->c->wr)) f->base(); f->live("flush"); f->c->flush(); return V::Nil(); });
    reg(K_FILE, "fileno", FN { FO; if (f->gone) f->chk(true); if (f->closed()) raise(E_ValueError, "I/O operation on closed file"); if (f->c->mem) no_op("fileno"); return V::Int(f->c->fd); });
    reg(K_FILE, "isatty", FN { FO; if (f->gone) f->chk(true); if (f->closed()) raise(E_ValueError, "I/O operation on closed file"); return V::Bool(f->c->fd >= 0 && isatty(f->c->fd) != 0); });
    #define ASK(n, x) reg(K_FILE, n, FN { FO; if (f->gone) f->chk(true); if (f->closed()) raise(E_ValueError, "I/O operation on closed file"); return V::Bool(x); })
    reg(K_FILE, "readable", FN { FO; if (f->level != L_RAW && !f->gone && !f->c->rd) return V::Bool(false); if (f->gone) f->chk(true); if (f->closed()) raise(E_ValueError, "I/O operation on closed file"); return V::Bool(f->c->rd); });
    reg(K_FILE, "writable", FN { FO; if (f->level != L_RAW && !f->gone && !f->c->wr) return V::Bool(false); if (f->gone) f->chk(true); if (f->closed()) raise(E_ValueError, "I/O operation on closed file"); return V::Bool(f->c->wr); });
     ASK("seekable", f->c->seekable());
    reg(K_FILE, "seek", FN {
        FT; a.need(2, 3, "seek"); int64_t p = index_of(a[1]), w = a.n > 2 ? index_of(a[2]) : 0; f->live("seek"); if (w < 0 || w > 2) raise(E_ValueError, f->level == L_TEXT ? "invalid whence (" + std::to_string(w) + ", should be 0, 1 or 2)" : "whence value " + std::to_string(w) + " unsupported"); if (f->level != L_TEXT) return V::Int(f->c->seek(p, (int)w));
        if (!f->c->seekable()) no_op("underlying stream is not seekable"); if (w && p) no_op(w == 1 ? "can't do nonzero cur-relative seeks" : "can't do nonzero end-relative seeks"); if (p < 0) raise(E_ValueError, "negative seek position " + std::to_string(p));
        if (w == 1) { p = f->tell(); w = 0; } f->forget(); p = f->c->seek(p, (int)w); std::string k = enc_canon(f->enc); f->sig = k == "utf-8-sig" && !p; f->mark = !p && (f->sig || k == "utf-16" || k == "utf-32"); return V::Int(p); });
    reg(K_FILE, "tell", FN { FT; if (f->level == L_BUF && !f->gone && f->closed()) raise(E_ValueError, "I/O operation on closed file"); f->live("tell"); if (f->level == L_TEXT) { if (!f->c->seekable()) no_op("underlying stream is not seekable"); if (f->iterating) raise(E_OSError, "telling position disabled by next() call"); } return V::Int(f->tell()); });
    reg(K_FILE, "truncate", FN { FT; f->live("truncate"); if (!f->c->wr) no_op(f->level == L_RAW ? "File not open for writing" : "truncate"); int64_t n = a.n > 1 && !a[1].none() ? index_of(a[1]) : f->c->tell(); f->c->truncate(n); return V::Int(n); });
    reg(K_FILE, "detach", FN { FT; f->live("detach"); f->c->flush(); V b = file_layer(a[0]); f->forget(); f->gone = true; f->child = V(); return b; });
    reg(K_FILE, "reconfigure", FN {
        FO; f->live("reconfigure"); V e = a.kwget("encoding"), r = a.kwget("errors"), n = a.kwget("newline"), l = a.kwget("line_buffering"), w = a.kwget("write_through"); bool es = e.set() && !e.none(), rs = r.set() && !r.none();
        if ((es || rs || n.set()) && (!f->chunk.empty() || !f->tail.empty())) no_op("It is not possible to set the encoding or newline of stream after the first read"); f->c->flush();
        static int en = intern("encode"); for (auto x : {&e, &r}) if (x->set() && uw(*x).is(K_STR)) callm(uw(*x), en); if (es) { f->set_encoding(S(uw(e)) == "locale" ? "utf-8" : S(uw(e))); if (!rs) f->errs = "strict"; } if (rs) f->errs = S(uw(r)); if (n.set()) f->set_newline(n); if (l.set() && !l.none()) f->line_buf = truth(l); if (w.set() && !w.none()) f->through = truth(w); return V::Nil(); });
    reg(K_FILE, "__enter__", FN { FO; f->base(); return a[0]; }); reg(K_FILE, "__exit__", FN { FO; if (!f->gone) f->c->close(); return V::Nil(); }); reg(K_FILE, "__next__", FN { V o; if (!file_next(a[0], o)) throw_exc(mkexc(E_StopIteration, {})); return o; });
    #undef FO
    #undef FT
    #undef ASK
    auto std_file = [](int fd, FILE* p, const char* n, bool w) { auto c = std::make_shared<FileCore>(fd); c->own = false; c->fp = p; c->rd = !w; c->wr = w; c->name = str(n); auto o = new FileObj(c, L_TEXT); V r(o); o->mode = str(w ? "w" : "r"); o->set_newline(V::Nil()); if (fd == 2) { o->errs = "backslashreplace"; o->line_buf = true; } else o->line_buf = isatty(fd); return r; };
    py_stdout = std_file(1, stdout, "<stdout>", true); py_stderr = std_file(2, stderr, "<stderr>", true); py_stdin = std_file(0, nullptr, "<stdin>", false);
}
