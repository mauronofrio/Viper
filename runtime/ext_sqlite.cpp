// _sqlite: thin layer on the SQLite library of the system (part of Windows 10 and later). pylib/_sqlite3.py builds the module.
#include "viper_ext.hpp"
#ifdef _WIN32
#include <windows.h>
#else
#include <dlfcn.h>
#endif
namespace vp {
using namespace ext;
#define FN [](const Args& a) -> V
struct sqlite3; struct sqlite3_stmt; struct sqlite3_context; struct sqlite3_value; struct sqlite3_backup;
typedef long long i64;
#define API(X) \
    X(libversion, const char*, ()) X(open_v2, int, (const char*, sqlite3**, int, const char*)) X(close_v2, int, (sqlite3*)) X(errmsg, const char*, (sqlite3*)) X(errstr, const char*, (int)) X(extended_errcode, int, (sqlite3*)) \
    X(extended_result_codes, int, (sqlite3*, int)) X(busy_timeout, int, (sqlite3*, int)) X(prepare_v2, int, (sqlite3*, const char*, int, sqlite3_stmt**, const char**)) X(step, int, (sqlite3_stmt*)) X(reset, int, (sqlite3_stmt*)) \
    X(finalize, int, (sqlite3_stmt*)) X(clear_bindings, int, (sqlite3_stmt*)) X(bind_int64, int, (sqlite3_stmt*, int, i64)) X(bind_double, int, (sqlite3_stmt*, int, double)) X(bind_null, int, (sqlite3_stmt*, int)) \
    X(bind_text, int, (sqlite3_stmt*, int, const char*, int, void (*)(void*))) X(bind_blob, int, (sqlite3_stmt*, int, const void*, int, void (*)(void*))) X(bind_parameter_count, int, (sqlite3_stmt*)) X(bind_parameter_name, const char*, (sqlite3_stmt*, int)) \
    X(column_count, int, (sqlite3_stmt*)) X(column_name, const char*, (sqlite3_stmt*, int)) X(column_decltype, const char*, (sqlite3_stmt*, int)) X(column_type, int, (sqlite3_stmt*, int)) X(column_int64, i64, (sqlite3_stmt*, int)) \
    X(column_double, double, (sqlite3_stmt*, int)) X(column_text, const unsigned char*, (sqlite3_stmt*, int)) X(column_blob, const void*, (sqlite3_stmt*, int)) X(column_bytes, int, (sqlite3_stmt*, int)) \
    X(changes, int, (sqlite3*)) X(total_changes, int, (sqlite3*)) X(last_insert_rowid, i64, (sqlite3*)) X(get_autocommit, int, (sqlite3*)) X(interrupt, void, (sqlite3*)) X(complete, int, (const char*)) X(limit, int, (sqlite3*, int, int)) \
    X(create_function_v2, int, (sqlite3*, const char*, int, int, void*, void (*)(sqlite3_context*, int, sqlite3_value**), void (*)(sqlite3_context*, int, sqlite3_value**), void (*)(sqlite3_context*), void (*)(void*))) \
    X(create_collation_v2, int, (sqlite3*, const char*, int, void*, int (*)(void*, int, const void*, int, const void*), void (*)(void*))) X(user_data, void*, (sqlite3_context*)) X(aggregate_context, void*, (sqlite3_context*, int)) \
    X(value_type, int, (sqlite3_value*)) X(value_int64, i64, (sqlite3_value*)) X(value_double, double, (sqlite3_value*)) X(value_text, const unsigned char*, (sqlite3_value*)) X(value_blob, const void*, (sqlite3_value*)) X(value_bytes, int, (sqlite3_value*)) \
    X(result_int64, void, (sqlite3_context*, i64)) X(result_double, void, (sqlite3_context*, double)) X(result_null, void, (sqlite3_context*)) X(result_text, void, (sqlite3_context*, const char*, int, void (*)(void*))) \
    X(result_blob, void, (sqlite3_context*, const void*, int, void (*)(void*))) X(result_error, void, (sqlite3_context*, const char*, int)) X(result_error_toobig, void, (sqlite3_context*)) X(result_error_nomem, void, (sqlite3_context*)) \
    X(backup_init, sqlite3_backup*, (sqlite3*, const char*, sqlite3*, const char*)) X(backup_step, int, (sqlite3_backup*, int)) X(backup_finish, int, (sqlite3_backup*)) X(backup_remaining, int, (sqlite3_backup*)) X(backup_pagecount, int, (sqlite3_backup*))
#define X(n, r, args) static r (*q_##n) args;
API(X)
#undef X
static void load_library() {
#ifdef _WIN32
    HMODULE h = LoadLibraryExA("winsqlite3.dll", nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32); auto sym = [&](const char* n) { return (void*)GetProcAddress(h, n); };
#else
    void* h = dlopen("libsqlite3.so.0", RTLD_NOW); auto sym = [&](const char* n) { return dlsym(h, n); };
#endif
    if (!h) raise(E_ImportError, "sqlite3 needs the SQLite library of the system (Windows 10 or later, or libsqlite3.so.0)");
#define X(n, r, args) q_##n = (r (*) args)sym("sqlite3_" #n); if (!q_##n) raise(E_ImportError, "the SQLite library of the system lacks sqlite3_" #n);
    API(X)
#undef X
}
static void (*const COPY)(void*) = (void (*)(void*))(intptr_t)-1;      // SQLITE_TRANSIENT
static sqlite3*& db(const V& v) { return get<sqlite3*>(v); }
static sqlite3_stmt*& st(const V& v) { return get<sqlite3_stmt*>(v); }
static V blob(const void* p, int n) { return bytes(std::string(p ? (const char*)p : "", p ? n : 0)); }
// Text for SQLite, which wants true UTF-8: a lone surrogate is an error, the one of str.encode().
static std::string utf8(const V& v) { std::string s = data(v); for (size_t i = 0; (i = s.find('\xed', i)) != std::string::npos; ++i) if ((unsigned char)s[i + 1] > 0x9f) { callv(getattr(v, intern("encode"))); break; } return s; }
// 0 ok, -1 the type needs an adapter, otherwise SQLite's code
static int bind(sqlite3_stmt* s, int i, const V& v) {
    if (v.none()) return q_bind_null(s, i); if (v.t == INT) return q_bind_int64(s, i, v.i); if (v.t == BOOL) return q_bind_int64(s, i, v.b); if (v.t == FLOAT) return q_bind_double(s, i, v.f);
    if (v.is(K_BIG)) raise(E_OverflowError, "Python int too large to convert to SQLite INTEGER");
    if (v.is(K_STR)) { std::string t = utf8(v); if (t.size() > INT32_MAX) raise(E_OverflowError, "string longer than INT_MAX bytes"); return q_bind_text(s, i, t.data(), (int)t.size(), COPY); }
    if (v.is(K_BYTES) || v.is(K_MEM)) { std::string t = data(v); if (t.size() > INT32_MAX) raise(E_OverflowError, "BLOB longer than INT_MAX bytes"); return q_bind_blob(s, i, t.data(), (int)t.size(), COPY); }
    return -1;
}
static bool utf8_ok(const std::string& s) {
    size_t i = 0, n = s.size(); auto c = (const unsigned char*)s.data();
    while (i < n) { if (c[i] < 0x80) { ++i; continue; } int k = c[i] >= 0xf0 && c[i] < 0xf5 ? 3 : c[i] >= 0xe0 && c[i] < 0xf0 ? 2 : c[i] >= 0xc2 && c[i] < 0xe0 ? 1 : 0; if (!k || i + k >= n) return false; if ((c[i] == 0xe0 && c[i + 1] < 0xa0) || (c[i] == 0xed && c[i + 1] > 0x9f) || (c[i] == 0xf0 && c[i + 1] < 0x90) || (c[i] == 0xf4 && c[i + 1] > 0x8f)) return false; for (int j = 1; j <= k; ++j) if ((c[i + j] & 0xc0) != 0x80) return false; i += k + 1; }
    return true;
}
static V value(sqlite3_value* v) {
    switch (q_value_type(v)) { case 1: return V::Int(q_value_int64(v)); case 2: return V::Flt(q_value_double(v)); case 3: { auto t = (const char*)q_value_text(v); std::string s(t, q_value_bytes(v)); if (!utf8_ok(s)) raise(E_ValueError, "not UTF-8"); return str(s); } case 4: { auto p = q_value_blob(v); return blob(p, q_value_bytes(v)); } default: return V::Nil(); }
}
static bool result(sqlite3_context* c, const V& v) {
    if (v.none()) q_result_null(c); else if (v.t == INT) q_result_int64(c, v.i); else if (v.t == BOOL) q_result_int64(c, v.b); else if (v.t == FLOAT) q_result_double(c, v.f);
    else if (v.is(K_BIG)) raise(E_OverflowError, "Python int too large to convert to SQLite INTEGER"); else if (v.is(K_STR)) { std::string t = utf8(v); q_result_text(c, t.data(), (int)t.size(), COPY); } else if (v.is(K_BYTES) || v.is(K_MEM)) { std::string t = data(v); q_result_blob(c, t.data(), (int)t.size(), COPY); } else return false;
    return true;
}
static void drop(void* p) { delete (V*)p; }
static V arguments(int n, sqlite3_value** v) { std::vector<V> r; for (int i = 0; i < n; ++i) r.push_back(value(v[i])); return tuple(std::move(r)); }
// Exceptions must not cross SQLite's C code: the Python side gets SQLite's error, as in CPython.
static void failed(sqlite3_context* c, const PyExc& e, const char* what) { if (exc_match(e.v, E_OverflowError)) q_result_error_toobig(c); else if (exc_match(e.v, E_MemoryError)) q_result_error_nomem(c); else q_result_error(c, what, -1); }
static void on_call(sqlite3_context* c, int n, sqlite3_value** v) { Back lock; try { if (result(c, callv(*(V*)q_user_data(c), arguments(n, v)))) return; } catch (const PyExc& e) { failed(c, e, "user-defined function raised exception"); return; } q_result_error(c, "user-defined function raised exception", -1); }
static void on_step(sqlite3_context* c, int n, sqlite3_value** v) {
    Back lock; V** p = (V**)q_aggregate_context(c, sizeof(V*)); const V& make = *(V*)q_user_data(c); const char* what = "user-defined aggregate's '__init__' method raised error";
    try { if (!p) return; if (!*p) *p = new V(callv(make, V::Nil())); what = "user-defined aggregate's 'step' method raised error"; callv(make, **p, arguments(n, v)); } catch (const PyExc& e) { failed(c, e, what); }
}
static void on_final(sqlite3_context* c) {
    Back lock; V** p = (V**)q_aggregate_context(c, 0); if (!p || !*p) { q_result_null(c); return; }
    try { if (!result(c, callv(getattr(**p, intern("finalize"))))) q_result_error(c, "user-defined aggregate's 'finalize' method raised error", -1); } catch (const PyExc& e) { failed(c, e, "user-defined aggregate's 'finalize' method raised error"); }
    delete *p; *p = nullptr;
}
static int on_compare(void* f, int n, const void* a, int m, const void* b) { Back lock; try { V r = callv(*(V*)f, str(std::string((const char*)a, n)), str(std::string((const char*)b, m))); int64_t k = integer(r); return k < 0 ? -1 : k > 0; } catch (const PyExc&) { return 0; } }
V mod_sqlite() {
    load_library(); V m = new_module("_sqlite", {});
    def(m, "version", str(q_libversion()));
    def(m, "open", FN { sqlite3* d = nullptr; int r = q_open_v2(text(a[0], "embedded null byte").c_str(), &d, (int)integer(a[1]), nullptr); if (r) { V e = tuple({V::Int(d ? q_extended_errcode(d) : r), str(d ? q_errmsg(d) : q_errstr(r))}); q_close_v2(d); return e; } q_extended_result_codes(d, 1); q_busy_timeout(d, (int)integer(a[2])); return handle<sqlite3*>(d, [](sqlite3* x) { q_close_v2(x); }); });
    def(m, "close", FN { sqlite3*& d = db(a[0]); q_close_v2(d); d = nullptr; return V::Nil(); });
    def(m, "error", FN { sqlite3* d = db(a[0]); return tuple({V::Int(q_extended_errcode(d)), str(q_errmsg(d))}); });
    def(m, "errstr", FN { return str(q_errstr((int)integer(a[0]))); });
    // prepare(db, sql) -> (code, statement or None, unread text)
    def(m, "prepare", FN { std::string s = utf8(a[1]); sqlite3_stmt* t = nullptr; const char* rest = nullptr; int r = q_prepare_v2(db(a[0]), s.c_str(), (int)s.size() + 1, &t, &rest); return tuple({V::Int(r), t ? handle<sqlite3_stmt*>(t, [](sqlite3_stmt* x) { q_finalize(x); }) : V::Nil(), str(rest ? rest : "")}); });
    def(m, "finalize", FN { sqlite3_stmt*& s = st(a[0]); q_finalize(s); s = nullptr; return V::Nil(); });
    def(m, "thread", FN { static int64_t last = 0; static thread_local int64_t me = 0; if (!me) me = ++last; return V::Int(me); });
    def(m, "step", FN { auto s = st(a[0]); int r; { Away w; r = q_step(s); } return V::Int(r); }); def(m, "reset", FN { return V::Int(q_reset(st(a[0]))); }); def(m, "clear", FN { q_clear_bindings(st(a[0])); return V::Nil(); });
    def(m, "bind", FN { return V::Int(bind(st(a[0]), (int)integer(a[1]), a[2])); });
    // bind_all(statement, values) -> index of the first value that did not fit, or -1
    def(m, "bind_all", FN { auto s = st(a[0]); auto v = to_vec(a[1]); for (size_t i = 0; i < v.size(); ++i) if (bind(s, (int)i + 1, v[i])) return V::Int((int64_t)i); return V::Int(-1); });
    def(m, "parameters", FN { auto s = st(a[0]); std::vector<V> r; for (int i = 1, n = q_bind_parameter_count(s); i <= n; ++i) { auto p = q_bind_parameter_name(s, i); r.push_back(p ? str(p) : V::Nil()); } return tuple(std::move(r)); });
    def(m, "columns", FN { auto s = st(a[0]); std::vector<V> r; for (int i = 0, n = q_column_count(s); i < n; ++i) { auto t = q_column_decltype(s, i); r.push_back(tuple({str(q_column_name(s, i)), t ? str(t) : V::Nil()})); } return list(std::move(r)); });
    // row(statement, text as bytes) ; raw(statement) gives every column as bytes or None
    def(m, "rows", FN {                            // (statement at a row, list, how many or 0) -> what the last step said
        auto s = st(a[0]); V keep = a[0], out = a[1]; int64_t limit = integer(a[2]); int n = q_column_count(s), code = 100;
        for (int64_t k = 0; code == 100 && (!limit || k < limit); ++k) {
            std::vector<V> r; r.reserve(n);
            for (int i = 0; i < n; ++i) switch (q_column_type(s, i)) { case 1: r.push_back(V::Int(q_column_int64(s, i))); break; case 2: r.push_back(V::Flt(q_column_double(s, i))); break;
                case 3: { auto p = (const char*)q_column_text(s, i); std::string t(p, q_column_bytes(s, i)); if (!utf8_ok(t)) return V::Int(100); r.push_back(str(std::move(t))); break; } case 4: { auto p = q_column_blob(s, i); r.push_back(blob(p, q_column_bytes(s, i))); break; } default: r.push_back(V::Nil()); }
            out.as<ListObj>()->v.push_back(tuple(std::move(r))); { Away w; code = q_step(s); }
        }
        return V::Int(code); });
    def(m, "row", FN { auto s = st(a[0]); bool rawtext = truth(a[1]); int n = q_column_count(s); std::vector<V> r; r.reserve(n);
        for (int i = 0; i < n; ++i) switch (q_column_type(s, i)) { case 1: r.push_back(V::Int(q_column_int64(s, i))); break; case 2: r.push_back(V::Flt(q_column_double(s, i))); break;
            case 3: { auto p = (const char*)q_column_text(s, i); std::string t(p, q_column_bytes(s, i)); r.push_back(rawtext || !utf8_ok(t) ? tuple({bytes(t)}) : str(t)); break; } case 4: { auto p = q_column_blob(s, i); r.push_back(blob(p, q_column_bytes(s, i))); break; } default: r.push_back(V::Nil()); }
        return tuple(std::move(r)); });
    def(m, "raw", FN { auto s = st(a[0]); std::vector<V> r; for (int i = 0, n = q_column_count(s); i < n; ++i) if (q_column_type(s, i) == 5) r.push_back(V::Nil()); else { auto p = q_column_blob(s, i); r.push_back(blob(p, q_column_bytes(s, i))); } return list(std::move(r)); });
    def(m, "changes", FN { return V::Int(q_changes(db(a[0]))); }); def(m, "total_changes", FN { return V::Int(q_total_changes(db(a[0]))); }); def(m, "last_rowid", FN { return V::Int(q_last_insert_rowid(db(a[0]))); });
    def(m, "autocommit", FN { return V::Bool(q_get_autocommit(db(a[0]))); }); def(m, "interrupt", FN { q_interrupt(db(a[0])); return V::Nil(); }); def(m, "complete", FN { return V::Bool(q_complete(text(a[0]).c_str())); });
    def(m, "limit", FN { return V::Int(q_limit(db(a[0]), (int)integer(a[1]), (int)integer(a[2]))); });
    def(m, "function", FN { int fl = 1 | (truth(a[3]) ? 0x800 : 0); std::string n = text(a[1]); if (a[4].none()) return V::Int(q_create_function_v2(db(a[0]), n.c_str(), (int)integer(a[2]), fl, nullptr, nullptr, nullptr, nullptr, nullptr)); auto f = new V(a[4]); bool agg = truth(a[5]); return V::Int(q_create_function_v2(db(a[0]), n.c_str(), (int)integer(a[2]), fl, f, agg ? nullptr : on_call, agg ? on_step : nullptr, agg ? on_final : nullptr, drop)); });
    def(m, "collation", FN { if (a[2].none()) return V::Int(q_create_collation_v2(db(a[0]), text(a[1]).c_str(), 1, nullptr, nullptr, nullptr)); return V::Int(q_create_collation_v2(db(a[0]), text(a[1]).c_str(), 1, new V(a[2]), on_compare, drop)); });
    def(m, "backup_init", FN { auto b = q_backup_init(db(a[0]), text(a[1]).c_str(), db(a[2]), text(a[3]).c_str()); if (!b) return V::Nil(); return handle<sqlite3_backup*>(b, [](sqlite3_backup* x) { q_backup_finish(x); }); });
    def(m, "backup_step", FN { auto b = get<sqlite3_backup*>(a[0]); int r = q_backup_step(b, (int)integer(a[1])); return tuple({V::Int(r), V::Int(q_backup_remaining(b)), V::Int(q_backup_pagecount(b))}); });
    def(m, "backup_finish", FN { auto& b = get<sqlite3_backup*>(a[0]); int r = q_backup_finish(b); b = nullptr; return V::Int(r); });
    return m;
}
}
