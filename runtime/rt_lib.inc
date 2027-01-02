struct Compiled { const V& (*get)(); int package; };
static const std::string& virtual_root();
static std::map<std::string, Compiled>& compiled() { static std::map<std::string, Compiled> m; return m; }
static std::map<const Obj*, void (*)()>& runs() { static auto* m = new std::map<const Obj*, void (*)()>; return *m; }      // for importlib.reload
static const std::string* resource_at(const std::string& path);
static std::unordered_map<std::string, std::string>& resources() { static std::unordered_map<std::string, std::string> m; return m; }
void add_resource(const char* n, std::string d) { resources()[n] = std::move(d); }
static std::vector<const char*>& file_names() { static std::vector<const char*> v; return v; }
int add_file(const char* n) { file_names().push_back(n); return (int)file_names().size() - 1; }
struct FileModule { V m; bool in_c = false; }; static std::vector<FileModule>& file_modules() { static auto* v = new std::vector<FileModule>; return *v; }      // by index in file_names()
static V module_of(int line) { auto& v = file_modules(); size_t f = (size_t)(line >> LINE_BITS); return f < v.size() ? v[f].m : V(); }
static bool line_in_c(int line) { auto& v = file_modules(); size_t f = (size_t)(line >> LINE_BITS); return f < v.size() && v[f].in_c; }
static V frame_at(int64_t depth); static void traceback_type(); static V caller_names(int skip); static V new_function(const Args& a); static std::shared_ptr<std::vector<TbEntry>> calls_now(int64_t skip, size_t most);
// Constant displays written by the compiler: N T F i<int>; f<float>; s<size>;<text> b<size>;<bytes> t/l/e/d<count>;<items>
static V lit_value(const char*& p) {
    char k = *p++; if (k == 'N') return V::Nil(); if (k == 'T' || k == 'F') return V::Bool(k == 'T');
    char* e; if (k == 'f') { double d = std::strtod(p, &e); p = e + 1; return V::Flt(d); } int64_t n = std::strtoll(p, &e, 10); p = e + 1; if (k == 'i') return V::Int(n);
    if (k == 's' || k == 'b') { std::string s(p, n); p += n; return k == 's' ? str(std::move(s)) : bytes(std::move(s)); }
    if (k == 'd') { V d = dict(); for (int64_t i = 0; i < n; ++i) { V x = lit_value(p), y = lit_value(p); setitem(d, x, y); } return d; }
    std::vector<V> v; v.reserve(n); for (int64_t i = 0; i < n; ++i) v.push_back(lit_value(p)); if (k == 't') return tuple(std::move(v)); if (k == 'l') return list(std::move(v)); return set_const(std::move(v));
}
V literal(const char* p) { return lit_value(p); }
// Builtin functions, methods of builtin types, native modules, program entry.
static V codec_decode(const V& b, const std::string& enc, const std::string& er); static V codec_encode(const V& v, const std::string& enc, const std::string& er); static std::string enc_canon(const std::string& e); static std::string enc_arg(const Args& a, int i); static std::string err_arg(const Args& a, int i);
static const std::string& SA(const V& v0, const char* what = "argument") { const V& v = uw(v0); if (!v.is(K_STR)) raise(E_TypeError, std::string(what) + " must be str, not " + tname(v0)); return S(v); }
static void reg(Kind k, const char* n, NF f) { int id = intern(n); if ((int)mtab[k].size() <= id) mtab[k].resize(id + 64); mtab[k][id] = f; }
// How many arguments a method takes, as CPython says it: none, one, by position only, or also by name.
[[noreturn]] static void args_bad(const Args& a, const char* n, int lo, int hi, int how) {
    std::string own = a.n && a[0].is(K_CLASS) ? a[0].as<ClassObj>()->name : a.n ? tname(a[0]) : "object"; own = own.substr(own.rfind('.') + 1); int k = a.n - 1; auto plural = [](int x) { return x == 1 ? " argument" : " arguments"; }; std::string g = std::to_string(k), f = n;
    if (how < 3 && a.named()) raise(E_TypeError, own + "." + f + "() takes no keyword arguments");
    if (how < 2) raise(E_TypeError, own + "." + f + (how ? "() takes exactly one argument (" : "() takes no arguments (") + g + " given)");
    if (how == 2) raise(E_TypeError, f + " expected " + (lo == hi ? "" : k < lo ? "at least " : "at most ") + std::to_string(k < lo ? lo : hi) + plural(k < lo ? lo : hi) + ", got " + g);
    if (k < lo) raise(E_TypeError, f + "() takes at least " + std::to_string(lo) + " positional" + plural(lo) + " (" + g + " given)");
    raise(E_TypeError, f + "() takes at most " + std::to_string(hi) + plural(hi) + " (" + std::to_string(k + (a.kw ? (int)a.kw->v.size() : 0)) + " given)");
}
void Args::bad_method(int lo, int hi, const char* fname) const {
    if (std::strncmp(fname, "__", 2) == 0) raise(E_TypeError, std::string(!std::strcmp(fname, "__setitem__") ? " " : "") + "expected " + std::to_string(lo) + (lo == 1 ? " argument" : " arguments") + ", got " + std::to_string(n - 1));
    args_bad(*this, fname, lo, hi, hi == 0 ? 0 : hi == 1 && lo == 1 ? 1 : 2);
}
static inline void args_none(const Args& a, const char* n) { if (__builtin_expect(a.n != 1 || a.named(), 0)) args_bad(a, n, 0, 0, 0); }
static inline void args_one(const Args& a, const char* n) { if (__builtin_expect(a.n != 2 || a.named(), 0)) args_bad(a, n, 1, 1, 1); }
static inline void args_pos(const Args& a, int lo, int hi, const char* n) { if (__builtin_expect(a.n - 1 < lo || a.n - 1 > hi || a.named(), 0)) args_bad(a, n, lo, hi, 2); }
static void args_named(const Args& a, const char* f, std::initializer_list<const char*> names) {      // names: from the first argument after self
    for (auto& p : a.kw->v) { int i = 0; const std::string& k = name_str(p.first); for (auto x : names) { if (k == x) break; ++i; } if (i == (int)names.size()) odd_keyword(std::string(f) + "()", k, Names(names.begin(), names.end()));
        if (i + 1 < a.n) raise(E_TypeError, "argument for " + std::string(f) + "() given by name ('" + k + "') and position (" + std::to_string(i + 1) + ")"); }
}
static inline void args_kw(const Args& a, int lo, int hi, const char* n, std::initializer_list<const char*> names) { if (__builtin_expect(a.named(), 0) && a.n - 1 + (int)a.kw->v.size() <= hi) args_named(a, n, names); if (__builtin_expect(a.n - 1 < lo || a.n - 1 + (a.kw ? (int)a.kw->v.size() : 0) > hi, 0)) args_bad(a, n, lo, hi, 3); }
static void def(const char* n, NF f) { auto x = new NativeObj(n, f); x->mod = "builtins"; builtins()[n] = V(x); }
#define FN [](const Args& a) -> V
static ClassObj* mkcls(const char* n, std::vector<V> bases, Kind nat = K_NONOBJ, NF ctor = nullptr) { auto c = new ClassObj; V r(c); ++c->rc; c->name = n; c->builtin = true; c->native = nat; c->ctor = ctor; c->bases = bases; if (bases.empty()) c->mro = {c}; else compute_mro(c); return c; }
static void init_proxy(); static void init_generic(); static void init_modict();                        // rt_generic.inc
static std::unordered_multimap<int, V*>& followers() { static std::unordered_multimap<int, V*> m; return m; }
static std::unordered_map<int, V>& replaced_builtins() { static std::unordered_map<int, V> m; return m; }      // UNDEF: deleted
static void builtin_changed(int id, const V& v) { replaced_builtins()[id] = v; auto r = followers().equal_range(id); for (auto i = r.first; i != r.second; ++i) *i->second = v; }
static bool builtin_now(int id, V& out) { auto r = replaced_builtins().find(id); if (r != replaced_builtins().end()) { out = r->second; return out.set(); } auto it = builtins().find(name_str(id)); if (it == builtins().end()) return false; out = it->second; return true; }
V bi(const char* n, V* at) {
    if (at) { int id = intern(n); followers().emplace(id, at); V v; if (builtin_now(id, v)) return v; }
    auto it = builtins().find(n); if (it == builtins().end()) raise(E_NameError, std::string("name '") + n + "' is not defined"); return it->second;
}

std::string plain_digits(const std::string& s); static bool is_buffer(const V& v); static std::string buffer_of(const V& v);
static V to_int(const Args& a) {
    a.take(0, 2, "int"); V b = a.opt(1, "base"); if (!a.n) { if (b.set()) raise(E_TypeError, "int() missing string argument"); return V::Int(0); } const V& x = a[0]; const V& v = uw(x);
    if (V r; !b.set() && x.is(K_INST) && user_dunder(x, "__int__", r)) return strict_number(r, "__int__", true);
    if (v.is(K_STR) && !b.set()) {                                 // the usual text: a sign and at most 18 digits
        const std::string& s = v.as<StrObj>()->s; const char *p = s.data(), *e = p + s.size(); bool neg = p < e && *p == '-'; p += neg || (p < e && *p == '+');
        if (e - p > 0 && e - p <= 18) { int64_t r = 0; for (; p < e; ++p) { unsigned d = (unsigned char)*p - '0'; if (d > 9) break; r = r * 10 + d; } if (p == e) return V::Int(neg ? -r : r); }
    }
    if (v.is(K_STR) || (v.is(K_BYTES) && !(b.set() && x.is(K_MEM)))) { int64_t given = b.set() ? clamp_of(b) : 10; if (given && (given < 2 || given > 36)) raise(E_ValueError, "int() base must be >= 2 and <= 36, or 0"); int base = (int)given; const std::string s = v.is(K_STR) ? plain_digits(S(v)) : v.as<BytesObj>()->s; V r; check_digits(s, base); if (!parse_int(s, base, r)) raise(E_ValueError, "invalid literal for int() with base " + std::to_string(base) + ": " + repr(v)); return r; }
    if (b.set()) { int64_t given = clamp_of(b); if (given && (given < 2 || given > 36)) raise(E_ValueError, "int() base must be >= 2 and <= 36, or 0"); raise(E_TypeError, "int() can't convert non-string with explicit base"); }
    if (v.t == FLOAT) return int_from_double(v.f); if (v.t == BOOL) return V::Int(v.b); if (is_int(v)) return v;
    V r; if (user_dunder(x, "__index__", r)) return strict_number(r, "__index__", true);
    if (user_dunder(x, "__trunc__", r)) { warn_("DeprecationWarning", "The delegation of int() to __trunc__ is deprecated."); if (is_int(uw(r))) return pos(uw(r)); if (V i; user_dunder(r, "__index__", i)) return strict_number(i, "__index__", true); raise(E_TypeError, "__trunc__ returned non-Integral (type " + tname(r) + ")"); }
    if (is_buffer(x)) { V q[] = {bytes(buffer_of(x))}; return to_int(Args{q, 1, nullptr}); }
    raise(E_TypeError, "int() argument must be a string, a bytes-like object or a real number, not '" + tname(x) + "'");
}
static V to_float(const Args& a) {
    a.take(0, 1, "float"); if (!a.n) return V::Flt(0); const V& v = uw(a[0]);
    if (V r; a[0].is(K_INST) && user_dunder(a[0], "__float__", r)) return strict_number(r, tname(a[0]) + ".__float__", false);
    if (v.is(K_STR) || v.is(K_BYTES)) {
        { const std::string& q = v.is(K_STR) ? S(v) : v.as<BytesObj>()->s; const char *f = q.data(), *z = f + q.size(); while (f < z && (*f == ' ' || (*f >= 9 && *f <= 13))) ++f; while (f < z && (z[-1] == ' ' || (z[-1] >= 9 && z[-1] <= 13))) --z; if (f + 1 < z && *f == '+' && f[1] != '-') ++f;
          const char* g = f + (f < z && *f == '-'); if (g < z && ((*g >= '0' && *g <= '9') || *g == '.')) { double d; auto r = std::from_chars(f, z, d); if (r.ec == std::errc() && r.ptr == z) return V::Flt(d); } }       // the rest: inf, nan, underscores, other digits, overflow
        std::string s = v.is(K_STR) ? plain_digits(S(v)) : v.as<BytesObj>()->s, t; size_t b = s.find_first_not_of(" \t\n\r\f\v"), e = s.find_last_not_of(" \t\n\r\f\v"); if (b != std::string::npos) t = s.substr(b, e - b + 1);
        bool ok = t.find('\0') == std::string::npos; std::string l; for (size_t i = 0; i < t.size(); ++i) if (t[i] != '_') l += (char)std::tolower(t[i]); else ok = ok && i && std::isdigit((unsigned char)t[i - 1]) && i + 1 < t.size() && std::isdigit((unsigned char)t[i + 1]); ok = ok && !l.empty() && l.find('x') == std::string::npos && l.find('(') == std::string::npos; char* end = nullptr; double d = ok ? std::strtod(l.c_str(), &end) : 0; if (!ok || *end) raise(E_ValueError, "could not convert string to float: " + repr(v)); return V::Flt(d);
    }
    if (is_num(v)) return V::Flt(num(v)); static int fl = intern("__float__"), ix = intern("__index__"); if (a[0].is(K_INST) && (class_lookup(a[0], fl) || class_lookup(a[0], ix))) return V::Flt(num(a[0]));
    if (is_buffer(a[0])) { V q[] = {bytes(buffer_of(a[0]))}; try { return to_float(Args{q, 1, nullptr}); } catch (PyExc& e) { if (!exc_match(e.v, E_ValueError)) throw; } raise(E_ValueError, "could not convert string to float: " + repr(a[0])); }
    if (a[0].is(K_MODULE) && a[0].as<ModuleObj>()->absent) not_translated(a[0], "");      // tkinter: float(_tkinter.TK_VERSION)
    raise(E_TypeError, "float() argument must be a string or a real number, not '" + tname(a[0]) + "'");
}
static std::string to_bytes(const V& v, const char* what) { if (v.is(K_MEM)) return to_bytes(uw(v), what); if (v.is(K_BYTES)) return v.as<BytesObj>()->s; if (is_int(v)) { if (v.is(K_BIG)) raise(E_OverflowError, "cannot fit 'int' into an index-sized integer"); int64_t n = index_of(v); if (n < 0) raise(E_ValueError, "negative count"); if (n > INT64_MAX / 32) raise(E_MemoryError); return std::string(n, '\0'); } if (v.is(K_STR)) raise(E_TypeError, "string argument without an encoding"); static int im = intern("__iter__"), gi = intern("__getitem__"); if (v.none() || v.t == FLOAT || v.is(K_CPLX) || (v.is(K_INST) && !v.as<InstObj>()->payload.set() && !class_lookup(v, im) && !class_lookup(v, gi))) raise(E_TypeError, "cannot convert '" + tname(v) + "' object to " + (what[4] ? "bytes" : "bytearray")); std::string s; V its; try { its = iter(v); } catch (PyExc& e) { if (not_iterable(e, v)) raise(E_TypeError, "cannot convert '" + tname(v) + "' object to " + (what[4] ? "bytes" : "bytearray")); throw; } ForIter it(its); V x; while (it.next(x)) { V w = as_int(x); int64_t n = w.t == INT ? w.i : -1; if (n < 0 || n > 255) raise(E_ValueError, std::string(what) + " must be in range(0, 256)"); s += (char)n; } return s; }
namespace ext { std::string data(const V& v); }
static std::string buffer_of(const V& v) { if (uw(v).is(K_STR)) raise(E_TypeError, "a bytes-like object is required, not '" + tname(v) + "'"); return ext::data(v); }
static void coding_args(const Args& a, const char* f, const char* none) {       // the encoding and errors of str(), bytes() and bytearray()
    const char* N[] = {"encoding", "errors"}; for (int i = 0; i < 2; ++i) { V x = a.opt(i + 1, N[i]); if (x.set() && !uw(x).is(K_STR)) raise(E_TypeError, std::string(f) + "() argument '" + N[i] + "' must be str, not " + (x.none() ? none : tname(x))); }
}
static V mkbytes(const Args& a, bool mut) { std::string s;
    if (a.n + (a.kw ? a.kw->v.size() : 0) > 3) raise(E_TypeError, std::string(mut ? "bytearray" : "bytes") + "() takes at most 3 arguments (" + std::to_string(a.n + (a.kw ? a.kw->v.size() : 0)) + " given)");
    if (V x; !a.n && (x = a.kwget("source")).set()) { KW k; for (auto& p : a.kw->v) if (name_str(p.first) != "source") k.v.push_back(p); return mkbytes(Args{&x, 1, k.v.empty() ? nullptr : &k}, mut); }
    if (a.n > 1 || (a.kw && !a.kw->v.empty())) {
        coding_args(a, mut ? "bytearray" : "bytes", "None"); V e = a.opt(1, "encoding"), r = a.opt(2, "errors"); if (!a.n || !uw(a[0]).is(K_STR)) { if (e.set()) raise(E_TypeError, "encoding without a string argument"); if (r.set()) raise(E_TypeError, "errors without a string argument"); }
        if (a.n && !e.set() && r.set()) raise(E_TypeError, "string argument without an encoding");
    }
    static int by = intern("__bytes__"), bu = intern("__buffer__");
    if (a.n == 1 && a[0].is(K_INST)) {                      // bytes() asks __bytes__, then the buffer; bytearray() only the buffer
        if (const V* f = mut ? nullptr : class_lookup(a[0], by)) { V r = call_unbound(*f, a[0]); if (!uw(r).is(K_BYTES) || uw(r).as<BytesObj>()->mut) raise(E_TypeError, "__bytes__ returned non-bytes (type " + tname(r) + ")"); return r; }
        static int ix = intern("__index__"); if (!a[0].as<InstObj>()->payload.set() && class_lookup(a[0], ix)) { V n = as_int(a[0]); return mkbytes(Args{&n, 1, nullptr}, mut); }
        if (class_lookup(a[0], bu)) return V(new BytesObj(ext::data(a[0]), mut));
    }
    if (a.n) s = uw(a[0]).is(K_STR) && (a.n > 1 || (a.kw && !a.kw->v.empty())) ? codec_encode(uw(a[0]), enc_arg(a, 1), err_arg(a, 2)).as<BytesObj>()->s : to_bytes(a[0], mut ? "byte" : "bytes"); return V(new BytesObj(std::move(s), mut)); }
static V mkrange(const Args& a) { a.take(1, 3, "range"); V x = V::Int(0), y, z = V::Int(1); if (a.n == 1) y = as_int(a[0]); else { x = as_int(a[0]); y = as_int(a[1]); if (a.n == 3) z = as_int(a[2]); } if (!truth(z)) raise(E_ValueError, "range() arg 3 must not be zero"); return range_v(x, y, z); }
static void clinic(const Args& a, const char* f, std::initializer_list<const char*> names, int lo, V* out);
static V deque_new(const Args& a) { V q[2]; clinic(a, "deque", {"iterable", "maxlen"}, 0, q); auto d = new DequeObj; V r(d); deque_init(d, a); return r; }
#define DM(name, lo, hi, body) reg(K_DEQUE, name, [](const Args& a) -> V { if (hi == 0) args_none(a, name); else if (hi == 1 && lo == 1) args_one(a, name); else args_pos(a, lo, hi, name); auto d = DQ(a[0]); (void)d; body; })
static void init_deque() {
    DM("append", 1, 1, d->push(a[1]); return V::Nil()); DM("appendleft", 1, 1, d->pushleft(a[1]); return V::Nil());
    DM("pop", 0, 0, if (!d->n) raise(E_IndexError, "pop from an empty deque"); return d->pop()); DM("popleft", 0, 0, if (!d->n) raise(E_IndexError, "pop from an empty deque"); return d->popleft());
    DM("extend", 1, 1, deque_extend(uw(a[0]), a[1], false); return V::Nil()); DM("extendleft", 1, 1, deque_extend(uw(a[0]), a[1], true); return V::Nil());
    DM("rotate", 0, 1, deque_rotate(d, a.n > 1 ? index_of(a[1]) : 1); return V::Nil()); DM("reverse", 0, 0, for (size_t i = 0; i + 1 < d->n - i; ++i) std::swap(d->at(i), d->at(d->n - 1 - i)); return V::Nil()); DM("clear", 0, 0, d->clear(); return V::Nil());
    DM("copy", 0, 0, return deque_copy(a[0], d->all())); DM("__copy__", 0, 0, return deque_copy(a[0], d->all()));
    DM("count", 1, 1, int64_t c = 0; uint64_t st = d->state; for (size_t i = 0; i < d->n; ++i) { V x = d->at(i); c += is_same(x, a[1]) || eq(x, a[1]); if (d->state != st) raise(E_RuntimeError, "deque mutated during iteration"); } return V::Int(c));
    DM("insert", 2, 2, int64_t n = (int64_t)d->n; int64_t i = index_of(a[1]); if (n == d->maxlen) raise(E_IndexError, "deque already at its maximum size"); if (i >= n) { d->push(a[2]); return V::Nil(); } if (i <= -n || i == 0) { d->pushleft(a[2]); return V::Nil(); }
        if (i < 0) i += n; d->push(V()); for (int64_t j = n; j > i; --j) d->at(j) = std::move(d->at(j - 1)); d->at(i) = a[2]; return V::Nil());
    DM("remove", 1, 1, uint64_t st = d->state; for (size_t i = 0; i < d->n; ++i) { V x = d->at(i); bool e = is_same(x, a[1]) || eq(x, a[1]); if (d->state != st) raise(E_IndexError, "deque mutated during iteration"); if (e) { deque_del(uw(a[0]), V::Int((int64_t)i)); return V::Nil(); } } raise(E_ValueError, repr(a[1]) + " is not in deque"); return V());
    DM("index", 1, 3, int64_t n = (int64_t)d->n; static const char* W = "slice indices must be integers or have an __index__ method"; int64_t i = a.n > 2 ? clamp_of(a[2], W) : 0; int64_t e = a.n > 3 ? clamp_of(a[3], W) : n; if (i < 0) i = std::max<int64_t>(0, i + n); if (e < 0) e += n; e = std::min(e, n);
        uint64_t st = d->state; for (; i < e; ++i) { V x = d->at(i); bool s = is_same(x, a[1]) || eq(x, a[1]); if (d->state != st) raise(E_RuntimeError, "deque mutated during iteration"); if (s) return V::Int(i); } raise(E_ValueError, repr(a[1]) + " is not in deque"); return V());
    DM("__reversed__", 0, 0, return deque_iter(uw(a[0]), true));
    DM("__reduce__", 0, 0, V st = V::Nil(); static int di = intern("__dict__"); if (a[0].is(K_INST)) { V q; if (try_getattr(a[0], di, q) && truth(q)) st = q; } return tuple({type_of(a[0]), d->maxlen < 0 ? tuple({}) : tuple({tuple({}), V::Int(d->maxlen)}), st, deque_iter(uw(a[0]), false)}));
}
#undef DM
// The constructor of a named tuple, a function with the parameters it would have in Python. nt_new(class name, field names, defaults)
static V nt_new(const Args& a) {
    auto names = new std::vector<int>{intern("_cls")}; for (auto& x : to_vec(a[1])) names->push_back(id_of(x)); int n = (int)names->size(); static int nm = intern("__new__");
    auto fi = new FuncInfo{"__new__", names->data(), n, 0, 0, false, false, 0, name_str(intern(S(a[0]) + ".__new__")).c_str(), "collections", 0};      // lives as long as the class
    return mkfunc(fi, [n](const V* v) {
        if (v[0].is(K_CLASS)) if (auto c = v[0].as<ClassObj>(); c != C_tuple && c->native == K_TUPLE && new_owner(c) == C_tuple) {       // what tuple.__new__ would do
            auto o = new InstObj; V r(o); o->cls = v[0]; auto t = TupleObj::make(n - 1); o->payload = V(t); for (int i = 1; i < n; ++i) t->v[i - 1] = v[i]; return r;
        }
        V t = tuple(std::vector<V>(v + 1, v + n)); return call_unbound(getattr(V(C_tuple), nm), v[0], t); }, a[2].none() ? std::vector<V>{} : to_vec(a[2]), {});
}
#include "rt_data.inc"
static V reduce_fn, state_fn;
static void need_reducer() { if (!reduce_fn.set()) raise(E_NotImplementedError, "Viper needs `import copyreg` in the program to reduce objects"); }
// What sys.getsizeof() says, as CPython 3.13 on 64 bits: the size of the object, and that of what comes before it (for the collector, __dict__ and weak references).
// Lists count the items they have: how much more CPython would keep depends on how they were made.
static std::pair<int64_t, int64_t> size_of(const V& v) {
    if (v.t == INT) { uint64_t m = v.i < 0 ? 0 - (uint64_t)v.i : (uint64_t)v.i; return {24 + 4 * (m >> 60 ? 3 : m >> 30 ? 2 : 1), 0}; } if (v.t == BOOL) return {28, 0}; if (v.t == FLOAT) return {24, 0}; if (v.t != OBJ) return {16, 0};
    switch (v.kind()) {
        case K_BIG: { auto& d = v.as<BigObj>()->d; int64_t bits = (int64_t)d.size() * 32 - (d.empty() ? 0 : __builtin_clz(d.back())); return {24 + 4 * std::max<int64_t>(1, (bits + 29) / 30), 0}; }
        case K_STR: { auto s = v.as<StrObj>(); if (s->ascii()) return {41 + s->len, 0}; int w = 1; for (unsigned char c : s->s) w = std::max(w, c >= 0xf0 ? 4 : c >= 0xc4 ? 2 : 1); return {56 + w * (s->len + 1), 0}; }
        case K_BYTES: { auto b = v.as<BytesObj>(); int64_t n = (int64_t)b->s.size(); return {b->mut ? 56 + (n ? n + 1 : 0) : 33 + n, 0}; }
        case K_CPLX: return {32, 0}; case K_NOTIMPL: case K_ELLIPSIS: return {16, 0}; case K_RANGE: return {48, 0}; case K_SLICE: return {40, 16}; case K_FUNC: return {144, 16}; case K_NATIVE: case K_MODULE: return {56, 16}; case K_BOUND: return {48, 16};
        case K_TUPLE: return {24 + 8 * (int64_t)v.as<TupleObj>()->v.size(), 16}; case K_LIST: return {40 + 8 * (int64_t)v.as<ListObj>()->v.size(), 16};
        case K_SET: { int64_t n = (int64_t)v.as<SetObj>()->tab.size(); return {200 + (n > 8 ? 16 * n : 0), 16}; }
        case K_DICT: { auto d = v.as<DictObj>(); if (!d->live) return {48, 16}; int64_t n = 8; auto room = [&] { return 2 * n / 3; }; while (d->live > room()) { int64_t want = room() * 3; while (n < want) n *= 2; }
            bool names = true; for (auto& e : d->es) if (e.k.set() && !e.k.is(K_STR)) { names = false; break; } return {48 + 32 + n * (n < 256 ? 1 : n < 65536 ? 2 : 4) + room() * (names ? 16 : 24), 16}; }
        case K_CLASS: return {1056, 16};
        case K_INST: { auto c = class_of(v); const V& p = uw(v); auto l = layout_of(c); if (c->in_c) return {l.first, 0}; if (&p != &v) { int64_t own = 8 * (int64_t)c->slots.size(); return {size_of(p).first + own, c->slotted ? 16 : 32}; } return {l.first, c->slotted ? 16 : 32}; }
        default: return {48, 16};
    }
}
static V reduce_of(const V& v, int64_t proto) {              // object.__reduce_ex__
    static int nm = intern("__name__"); V n, s;
    if (v.is(K_NATIVE) && descriptor(v.as<NativeObj>())) return tuple({bi("getattr"), tuple({V(static_cast<ClassObj*>(v.as<NativeObj>()->owner)), str(v.as<NativeObj>()->name)})});
    if (v.is(K_NATIVE) && !std::strcmp(v.as<NativeObj>()->name, "__new__") && try_getattr(v, intern("__self__"), s) && s.is(K_CLASS)) return tuple({bi("getattr"), tuple({s, str("__new__")})});
    if ((v.is(K_NATIVE) || (v.is(K_FUNC) && v.as<FuncObj>()->nobind)) && try_getattr(v, nm, n)) return n;    // a global, found by name
    if (v.is(K_BOUND) && try_getattr(v, nm, n) && try_getattr(v, intern("__self__"), s)) return s.none() || s.is(K_MODULE) ? n : tuple({bi("getattr"), tuple({s, n})});
    if (is_same(v, EllipsisV)) return str("Ellipsis"); if (v.is(K_ELLIPSIS)) raise(E_TypeError, "cannot pickle '" + tname(v) + "' object"); if (v.is(K_NOTIMPL)) return str("NotImplemented");
    if (v.is(K_INST) && uw(v).is(K_ITER)) if (V r = reduce_of(uw(v), proto); r.is(K_TUPLE) && T(r).size() > 1 && T(r)[0].is(K_CLASS)) { std::vector<V> t(T(r).begin(), T(r).end()); t[0] = type_of(v); return tuple(t); }
    if (uw(v).is(K_DEQUE)) return native_method(uw(v), intern("__reduce__"))(Args{&v, 1, nullptr});
    need_reducer(); return callv(reduce_fn, v, V::Int(proto), V::Bool(v.is(K_INST) || is_num(v) || v.is(K_STR) || v.is(K_BYTES) || v.is(K_TUPLE) || v.is(K_LIST) || v.is(K_DICT) || v.is(K_CPLX)));
}
static std::unordered_map<std::string, ClassObj*>& iter_classes() { static auto* m = new std::unordered_map<std::string, ClassObj*>(); return *m; }
static ClassObj* iter_class(const char* n) {                 // the classes of iterators, made when first asked for
    auto& c = iter_classes()[n]; if (c) return c; std::string s = n; size_t d = s.rfind('.'); auto b = builtins().find(s); if (b != builtins().end() && b->second.is(K_CLASS)) return c = b->second.as<ClassObj>();
    c = mkcls(s.substr(d == std::string::npos ? 0 : d + 1).c_str(), {V(C_object)}, K_ITER, nullptr); if (d != std::string::npos) c->module = str(s.substr(0, d)); return c;
}
static V iter_rest(ForIter& f) {                    // what is left of it, as an iterator that both use from now on
    if (f.mode == 3) return f.src; V r; if (f.mode == 0) r = iter(range_v(V::Int(f.cur), num_op(ADD, V::Int(f.cur), num_op(MUL, V::Int(f.left), V::Int(f.step))), V::Int(f.step ? f.step : 1)));
    else { r = iter(f.src); r.as<SeqIterBase>()->i = f.cur == INT64_MAX ? SIZE_MAX : (size_t)f.cur; } f.mode = 3; f.src = r; return r;
}
static V iters_reduce(const char* n, std::vector<ForIter>& it, const V& f) {
    std::string name = n; std::vector<V> r; if (name == "map" || name == "filter") r.push_back(f); for (auto& i : it) r.push_back(iter_rest(i)); if (name == "enumerate") r.push_back(f);
    return name == "zip" && truth(f) ? tuple({bi(n), tuple(r), V::Bool(true)}) : tuple({bi(n), tuple(r)});
}
static bool callable(const V& v) { Kind k = v.kind(); static int id = intern("__call__"); return k == K_FUNC || k == K_NATIVE || k == K_BOUND || k == K_CLASS || k == K_STATICM || (k == K_INST && class_lookup(v, id)); }
// Arguments that can all be given by name: out has a place for each name.
static void clinic(const Args& a, const char* f, std::initializer_list<const char*> names, int lo, V* out) {
    int hi = (int)names.size(), k = a.kw ? (int)a.kw->v.size() : 0; std::string fn = std::string(f) + "()"; if (a.n + k > hi) raise(E_TypeError, fn + " takes at most " + std::to_string(hi) + (k && !a.n ? " keyword" : "") + " argument" + (hi == 1 ? "" : "s") + " (" + std::to_string(a.n + k) + " given)");
    for (int i = 0; i < a.n; ++i) out[i] = a[i];
    std::string odd; if (k) for (auto& p : a.kw->v) { int i = 0; const std::string n = name_str(p.first); for (auto x : names) { if (n == x) break; ++i; } if (i == hi) { if (odd.empty()) odd = n; continue; } if (i < a.n) raise(E_TypeError, "argument for " + fn + " given by name ('" + n + "') and position (" + std::to_string(i + 1) + ")"); out[i] = p.second; }
    int i = 0; for (auto x : names) { if (i < lo && !out[i].set()) raise(E_TypeError, fn + " missing required argument '" + x + "' (pos " + std::to_string(i + 1) + ")"); ++i; }
    if (!odd.empty()) odd_keyword(fn, odd, Names(names.begin(), names.end()));
}
static void module_args(const Args& a, V* q) {      // name, doc
    clinic(a, "module", {"name", "doc"}, 1, q); if (!uw(q[0]).is(K_STR)) raise(E_TypeError, "module() argument 'name' must be str, not " + tname_none(q[0])); if (!q[1].set()) q[1] = V::Nil();
}
static V minmax(const Args& a, bool mx) {
    const char* nm = mx ? "max" : "min"; if (!a.n) raise(E_TypeError, std::string(nm) + " expected at least 1 argument, got 0"); static const int ky = intern("key"), dfl = intern("default"); if (a.kw) for (auto& p : a.kw->v) if (p.first != ky && p.first != dfl) odd_keyword(std::string(nm) + "()", name_str(p.first), Names{"key", "default"});
    if (a.n > 1 && a.kwget("default").set()) raise(E_TypeError, std::string("Cannot specify a default for ") + nm + "() with multiple positional arguments"); V key = a.kwget("key"), df = a.kwget("default"); std::vector<V> v; if (a.n == 1) v = to_vec(a[0]); else v.assign(a.a, a.a + a.n); if (key.none()) key = V();
    if (v.empty()) { if (df.set()) return df; raise(E_ValueError, std::string(nm) + "() iterable argument is empty"); }
    V best = v[0], bk = key.set() ? callv(key, best) : best;
    for (size_t i = 1; i < v.size(); ++i) { V k = key.set() ? callv(key, v[i]) : v[i]; if (mx ? gt(k, bk) : lt(k, bk)) { best = v[i]; bk = k; } } return best;
}
// Merge sort on natural runs, like CPython's: sorted input costs one pass. Elements move as plain bytes, and when a
// comparison raises they are all put back, in some order.
template <class T, class F> static void run_sort(T* a, size_t n, F less) {
    if (n < 2) return; auto raw_copy = [](T* d, const T* s, size_t k) { std::memmove((void*)d, (const void*)s, k * sizeof(T)); };
    size_t minrun = n, r = 0; while (minrun >= 64) { r |= minrun & 1; minrun >>= 1; } minrun += r;
    std::unique_ptr<char, void (*)(void*)> room((char*)nullptr, std::free); size_t cap = 0;
    auto merge = [&](size_t lo, size_t mid, size_t hi) {
        // what is already in place at both ends stays there
        { size_t l = lo, h = mid; while (l < h) { size_t m = (l + h) / 2; if (less(a[mid], a[m])) h = m; else l = m + 1; } lo = l; } if (lo == mid) return;
        { size_t l = mid, h = hi; while (l < h) { size_t m = (l + h) / 2; if (less(a[m], a[mid - 1])) l = m + 1; else h = m; } hi = l; } if (hi == mid) return;
        size_t k = std::min(mid - lo, hi - mid); if (k > cap) { room.reset((char*)std::malloc(k * sizeof(T))); cap = k; if (!room) { cap = 0; throw std::bad_alloc(); } } T* t = (T*)room.get();
        if (mid - lo <= hi - mid) {
            raw_copy(t, a + lo, k); T *p = t, *pe = t + k, *q = a + mid, *qe = a + hi, *o = a + lo;
            try { while (p < pe && q < qe) if (less(*q, *p)) raw_copy(o++, q++, 1); else raw_copy(o++, p++, 1); } catch (...) { raw_copy(o, p, pe - p); throw; } raw_copy(o, p, pe - p);
        } else {
            raw_copy(t, a + mid, k); T *p = a + mid, *pb = a + lo, *q = t + k, *o = a + hi;
            try { while (p > pb && q > t) if (less(q[-1], p[-1])) raw_copy(--o, --p, 1); else raw_copy(--o, --q, 1); } catch (...) { raw_copy(o - (q - t), t, q - t); throw; } raw_copy(o - (q - t), t, q - t);
        }
    };
    std::vector<std::pair<size_t, size_t>> st;                    // start, length
    auto join = [&](size_t i) { merge(st[i].first, st[i + 1].first, st[i + 1].first + st[i + 1].second); st[i].second += st[i + 1].second; st.erase(st.begin() + i + 1); };
    for (size_t i = 0; i < n;) {
        size_t e = i + 1; if (e < n) { if (less(a[e], a[i])) { ++e; while (e < n && less(a[e], a[e - 1])) ++e; for (size_t x = i, y = e; x + 1 < y; ++x) { --y; std::swap(a[x], a[y]); } } else { ++e; while (e < n && !less(a[e], a[e - 1])) ++e; } }
        size_t want = std::min(n, i + minrun);
        for (; e < want; ++e) { size_t l = i, h = e; while (l < h) { size_t m = (l + h) / 2; if (less(a[e], a[m])) h = m; else l = m + 1; } if (l < e) { alignas(T) char x[sizeof(T)]; raw_copy((T*)x, a + e, 1); raw_copy(a + l + 1, a + l, e - l); raw_copy(a + l, (T*)x, 1); } }
        st.emplace_back(i, e - i); i = e;
        while (st.size() > 1) { size_t k = st.size() - 2; if ((k > 0 && st[k - 1].second <= st[k].second + st[k + 1].second) || (k > 1 && st[k - 2].second <= st[k - 1].second + st[k].second)) { if (st[k - 1].second < st[k + 1].second) --k; } else if (st[k].second > st[k + 1].second) break; join(k); }
    }
    while (st.size() > 1) { size_t k = st.size() - 2; if (k > 0 && st[k - 1].second < st[k + 1].second) --k; join(k); }
}
static bool sort_lt(const V& x, const V& y) {
    if (x.is(K_TUPLE) && y.is(K_TUPLE)) { auto &p = T(x), &q = T(y); for (size_t i = 0; i < p.size() && i < q.size(); ++i) if (!(is_same(p[i], q[i]) || eq(p[i], q[i]))) return sort_lt(p[i], q[i]); return p.size() < q.size(); }
    if (x.is(K_STR) && y.is(K_STR)) return x.as<StrObj>()->s < y.as<StrObj>()->s; return lt(x, y);
}
template <class T, class K> static void sort_by(T* a, size_t n, K key) {       // key(element): the V to compare
    bool ai = true, af = true, as = true; for (size_t i = 0; i < n && (ai || af || as); ++i) { const V& k = key(a[i]); ai &= k.t == INT; af &= k.t == FLOAT; as &= k.is(K_STR); }
    if (ai) run_sort(a, n, [&](const T& x, const T& y) { return key(x).i < key(y).i; }); else if (af) run_sort(a, n, [&](const T& x, const T& y) { return key(x).f < key(y).f; });
    else if (as) run_sort(a, n, [&](const T& x, const T& y) { return key(x).template as<StrObj>()->s < key(y).template as<StrObj>()->s; }); else run_sort(a, n, [&](const T& x, const T& y) { return sort_lt(key(x), key(y)); });
}
static void sort_vec(std::vector<V>& v, V key, bool rev) {
    typedef std::pair<V, V> P; if (key.none()) key = V(); std::vector<P> p; if (key.set()) { p.reserve(v.size()); for (auto& x : v) { V k = callv(key, x); p.emplace_back(std::move(k), x); } }
    if (key.set()) { if (rev) std::reverse(p.begin(), p.end()); sort_by(p.data(), p.size(), [](const P& x) -> const V& { return x.first; }); if (rev) std::reverse(p.begin(), p.end()); for (size_t i = 0; i < v.size(); ++i) v[i] = std::move(p[i].second); }
    else { if (rev) std::reverse(v.begin(), v.end()); sort_by(v.data(), v.size(), [](const V& x) -> const V& { return x; }); if (rev) std::reverse(v.begin(), v.end()); }
}
static V py_sum(const Args& a) {
    if (!a.n) raise(E_TypeError, "sum() takes at least 1 positional argument (0 given)"); a.need(1, 2, "sum"); only_kw(a, "sum", {"start"}); V r = a.opt(1, "start"); if (!r.set()) r = V::Int(0); if (r.is(K_STR)) raise(E_TypeError, "sum() can't sum strings [use ''.join(seq) instead]"); if (r.is(K_BYTES)) raise(E_TypeError, r.as<BytesObj>()->mut ? "sum() can't sum bytearray [use b''.join(seq) instead]" : "sum() can't sum bytes [use b''.join(seq) instead]"); ForIter it(a[0]); V x; bool have = it.next(x);
    while (have && r.t == INT && x.t == INT) { r = add(r, x); have = it.next(x); }
    if (have && (r.t == FLOAT || (r.t == INT && x.t == FLOAT))) {     // Neumaier summation, as CPython >= 3.12
        double s = num(r), c = 0; while (have && (x.t == FLOAT || x.t == INT || x.t == BOOL)) { double y = num(x), t = s + y; if (x.t == FLOAT) { if (std::fabs(s) >= std::fabs(y)) c += (s - t) + y; else c += (y - t) + s; } s = t; have = it.next(x); }
        if (c != 0 && std::isfinite(c)) s += c; r = V::Flt(s);
    }
    while (have) { r = add(r, x); have = it.next(x); } return r;
}
static V py_round(const Args& a0) {
    V got[2]; clinic(a0, "round", {"number", "ndigits"}, 1, got); const Args a{got, 1, nullptr}; const V& x = uw(a[0]); V nd = got[1]; V r; if (has_class(a[0])) { static int id = intern("__round__"); if (const V* f = class_lookup(a[0], id)) return nd.set() ? call_unbound(*f, a[0], nd) : call_unbound(*f, a[0]); }
    if (!is_num(x)) raise(E_TypeError, "type " + tname(a[0]) + " doesn't define __round__ method");
    if (!nd.set() || nd.none()) { if (x.t != FLOAT) return pos(x); return int_from_double(std::nearbyint(x.f)); }
    int64_t n = clamp_of(nd); if (x.t != FLOAT) { if (n >= 0) return pos(x); V p = num_op(POW, V::Int(10), V::Int(-n)), m = num_op(MOD, x, p), lo = num_op(SUB, x, m), t = num_op(MUL, m, V::Int(2)); bool nan; int c = num_cmp(t, p, nan); if (c > 0 || (c == 0 && truth(num_op(MOD, num_op(FDIV, lo, p), V::Int(2))))) lo = num_op(ADD, lo, p); return lo; }
    if (!std::isfinite(x.f) || n > 323) return x; if (n < -308) return V::Flt(std::copysign(0.0, x.f)); if (n < 0) { double p = cm::pow(10.0, (double)-n); double z = std::nearbyint(x.f / p) * p; if (!std::isfinite(z)) raise(E_OverflowError, "rounded value too large to represent"); return V::Flt(z); }
    char f[512]; std::snprintf(f, 512, "%.*f", (int)n, x.f); return V::Flt(std::strtod(f, nullptr));
}
static V powmod(const V& b0, const V& e0, const V& m0) {
    for (auto p : {&b0, &e0, &m0}) if (!is_int(uw(*p))) raise(E_TypeError, "pow() 3rd argument not allowed unless all arguments are integers");
    if (num_neg(uw(m0))) { V r = powmod(uw(b0), uw(e0), neg(uw(m0))); return truth(r) ? add(r, uw(m0)) : r; }      // the result has the sign of the modulus
    Big b = to_big(uw(b0)), e = to_big(uw(e0)), m = to_big(uw(m0)), q, r; if (m.d.empty()) raise(E_ValueError, "pow() 3rd argument cannot be 0");
    if (e.neg) { Big r0 = m, r1, s0 = big_i(0), s1 = big_i(1), t; bdivmod(b, m, q, r1); while (!r1.d.empty()) { bdivmod(r0, r1, q, t); r0 = r1; r1 = t; Big u = badd(s0, bneg(bmul(q, s1))); s0 = s1; s1 = u; } if (!(r0.d.size() == 1 && r0.d[0] == 1)) raise(E_ValueError, "base is not invertible for the given modulus"); bdivmod(s0, m, q, b); e.neg = false; }
    Big x = big_i(1); bdivmod(b, m, q, b); for (size_t i = 0, n = bbits(e); i < n; ++i) { if (e.d[i / 32] >> (i % 32) & 1) { bdivmod(bmul(x, b), m, q, r); x = r; } bdivmod(bmul(b, b), m, q, r); b = r; } bdivmod(x, m, q, r); return from_big(r); }
static V prefixed(const V& v, int base, const char* p) { V i = as_int(v); std::string s = int_str(i, base); return str(s[0] == '-' ? "-" + std::string(p) + s.substr(1) : p + s); }
#include "rt_codec.inc"
#include "rt_io.inc"
#ifdef _WIN32
[[noreturn]] static void win_err(const std::string& path = "") {                // OSError for GetLastError()
    DWORD e = GetLastError(); wchar_t* p = nullptr; DWORD n = FormatMessageW(FORMAT_MESSAGE_ALLOCATE_BUFFER | FORMAT_MESSAGE_FROM_SYSTEM | FORMAT_MESSAGE_IGNORE_INSERTS, nullptr, e, 0, (LPWSTR)&p, 0, nullptr);
    std::wstring w(p ? p : L"Windows Error", p ? n : 13); if (p) LocalFree(p); while (!w.empty() && (w.back() <= L' ' || w.back() == L'.')) w.pop_back();
    int c = e == ERROR_ACCESS_DENIED || e == ERROR_SHARING_VIOLATION || e == ERROR_LOCK_VIOLATION || e == ERROR_CURRENT_DIRECTORY ? EACCES : e == ERROR_ALREADY_EXISTS || e == ERROR_FILE_EXISTS ? EEXIST : e == ERROR_DIR_NOT_EMPTY ? ENOTEMPTY : e == ERROR_DIRECTORY ? ENOTDIR : e == ERROR_NOT_SAME_DEVICE ? EXDEV : e == ERROR_INVALID_HANDLE ? EBADF : e == ERROR_BROKEN_PIPE || e == ERROR_NO_DATA ? EPIPE : e == ERROR_NOT_ENOUGH_MEMORY ? ENOMEM : e == ERROR_DISK_FULL ? ENOSPC : e == ERROR_BAD_NETPATH || e == ERROR_INVALID_DRIVE || e == ERROR_NO_MORE_FILES || e == ERROR_BAD_PATHNAME || e == ERROR_FILENAME_EXCED_RANGE ? ENOENT : e == ERROR_FILE_NOT_FOUND || e == ERROR_PATH_NOT_FOUND || e == ERROR_NO_ASSOCIATION ? ENOENT : EINVAL; throw_exc(callv(E_OSError, V::Int(c), str(pathstr(std::filesystem::path(w))), path.empty() ? V::Nil() : name_given(path), V::Int((int64_t)e)));
}
[[noreturn]] static void win_err2(const std::string& p, const std::string& q) { static int f2 = intern("filename2"); try { win_err(p); } catch (PyExc& e) { setattr(e.v, f2, name_given(q)); throw; } }
static DWORD parent_pid() { DWORD r = 0, me = GetCurrentProcessId(); HANDLE h = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0); PROCESSENTRY32 e; e.dwSize = sizeof e; for (int ok = Process32First(h, &e); ok; ok = Process32Next(h, &e)) if (e.th32ProcessID == me) { r = e.th32ParentProcessID; break; } CloseHandle(h); return r; }
#endif
namespace ext { V iter_type(const char* full, NF make) { std::string s = full; size_t d = s.rfind('.'); auto c = mkcls(s.substr(d + 1).c_str(), {V(C_object)}, K_ITER, make); V r(c); c->module = str(s.substr(0, d)); iter_classes()[s] = c; return r; }
std::string type_name(const V& v) { return tname(v); }
#ifdef _WIN32
std::wstring wide_text(const std::string& s) { return wide_name(s); }
std::string from_wide(const wchar_t* w, size_t n) { return pathstr(std::filesystem::path(std::wstring(w, n))); }
[[noreturn]] void win_error(int code) { SetLastError((DWORD)code); win_err(); }
#endif
}
static V dunder_import(const Args& a);
static V dir_of(const V& v) {                         // object.__dir__()
    std::vector<std::string> n; auto addm = [&](AttrMap& m) { if (m.has_dict()) for (auto& e : m.d().as<DictObj>()->es) if (e.k.is(K_STR)) n.push_back(S(e.k)); for (auto& e : m) if (e.id() != proxied()) n.push_back(name_str(e.id())); }; if (v.is(K_FUNC)) addm(v.as<FuncObj>()->attrs); if (v.is(K_BOUND) && v.as<BoundObj>()->fn.is(K_FUNC)) addm(v.as<BoundObj>()->fn.as<FuncObj>()->attrs); if (v.is(K_INST)) { static int dc = intern("__dict__"); if (const V* p = v.as<InstObj>()->c()->lookup(dc)) { V keep = *p, d = getattr(v, dc); if (uw(d).is(K_DICT)) for (auto& e : uw(d).as<DictObj>()->es) if (e.k.is(K_STR)) n.push_back(S(e.k)); } else addm(v.as<InstObj>()->attrs); } if (v.is(K_MODULE)) { if (!v.as<ModuleObj>()->ext.count(intern("__name__"))) n.push_back("__name__"); addm(v.as<ModuleObj>()->attrs); for (auto& e : v.as<ModuleObj>()->ext) if (e.second->set()) n.push_back(name_str(e.first)); } else { ClassObj* c = v.is(K_CLASS) ? v.as<ClassObj>() : class_of(v); static const std::vector<const char*> own{"__dict__", "__module__", "__weakref__", "__doc__"}; for (auto k : c->mro) { addm(k->attrs); if (k->builtin) for (int id : builtin_names()[k->name]) n.push_back(name_str(id)); else for (auto x : own) if (x[2] == 'w' ? !k->slotted : x[2] != 'd' || x[3] != 'i' || !k->slotted) n.push_back(x); } } std::sort(n.begin(), n.end()); n.erase(std::unique(n.begin(), n.end()), n.end()); std::vector<V> r; for (auto& s : n) r.push_back(str(s)); return list(r);
}
static void init_builtins() {
    C_object = mkcls("object", {}, K_NONOBJ, FN { if (a.n || (a.kw && !a.kw->v.empty())) raise(E_TypeError, "object() takes no arguments"); auto o = new InstObj; o->cls = V(C_object); return V(o); }); C_object->slotted = true; V O(C_object);
    C_type = mkcls("type", {O}, K_NONOBJ, FN { if (a.n == 1 && !a.named()) return type_of(a[0]); if (a.n != 3) raise(E_TypeError, "type() takes 1 or 3 arguments"); type_args(a); AttrMap m; m.set_dict(a[2]); return make_class(to_str(a[0]).c_str(), to_vec(a[1]), m, nullptr, a.kw ? *a.kw : KW()); });
    C_int = mkcls("int", {O}, K_NONOBJ, to_int); C_int->native_scalar = true; C_float = mkcls("float", {O}, K_NONOBJ, to_float); C_float->native_scalar = true;
    C_bool = mkcls("bool", {V(C_int)}, K_NONOBJ, FN { if (a.n > 1) raise(E_TypeError, "bool expected at most 1 argument, got " + std::to_string(a.n)); return V::Bool(a.n && truth(a[0])); });
    C_str = mkcls("str", {O}, K_STR, FN { only_kw(a, "str", {"object", "encoding", "errors"}); if (int k = a.n + (a.kw ? (int)a.kw->v.size() : 0); a.named() && k > 3) raise(E_TypeError, "str() takes at most 3 arguments (" + std::to_string(k) + " given)"); if (a.named()) args_named(Args{a.a, a.n + 1, a.kw}, "str", {"object", "encoding", "errors"}); Args{a.a, a.n, nullptr}.take(0, 3, "str"); V ob = a.n ? V() : a.kwget("object"); if (ob.set()) { std::vector<V> v{ob}; KW k; for (auto& p : a.kw->v) if (name_str(p.first) != "object") k.v.push_back(p); return call(V(C_str), Args{v.data(), 1, k.v.empty() ? nullptr : &k}); } if (!a.n) return str(""); if (a.n > 1 || a.named()) coding_args(a, "str", "NoneType"); if ((a.n > 1 || (a.kw && !a.kw->v.empty())) && uw(a[0]).is(K_BYTES)) return coding_args(a, "str", "NoneType"), codec_decode(uw(a[0]), enc_arg(a, 1), err_arg(a, 2)); if (a.n > 1 || (a.kw && a.n && !a.kw->v.empty())) raise(E_TypeError, uw(a[0]).is(K_STR) ? "decoding str is not supported" : "decoding to str: need a bytes-like object, " + tname(a[0]) + " found"); return str_v(a[0]); });
    C_bytes = mkcls("bytes", {O}, K_BYTES, FN { only_kw(a, "bytes", {"source", "encoding", "errors"}); return mkbytes(a, false); }); C_bytearray = mkcls("bytearray", {O}, K_BYTES, FN { only_kw(a, "bytearray", {"source", "encoding", "errors"}); return mkbytes(a, true); });
    C_list = mkcls("list", {O}, K_LIST, FN { a.take(0, 1, "list"); return list(a.n ? to_vec(a[0]) : std::vector<V>()); });
    C_tuple = mkcls("tuple", {O}, K_TUPLE, FN { a.take(0, 1, "tuple"); if (a.n && a[0].is(K_TUPLE)) return a[0]; return tuple(a.n ? to_vec(a[0]) : std::vector<V>()); });
    C_dict = mkcls("dict", {O}, K_DICT, FN { a.need(0, 1, "dict"); V d = dict(); if (a.n) merge_dict(d, a[0]); if (a.kw) for (auto& p : a.kw->v) d.as<DictObj>()->put(name_val(p.first), p.second); return d; });
    C_set = mkcls("set", {O}, K_SET, FN { a.need(0, 1, "set"); return a.n ? mkset(uw(a[0]), false) : set_(); }); C_frozenset = mkcls("frozenset", {O}, K_SET, FN { a.need(0, 1, "frozenset"); return !a.n ? set_(true) : a[0].is(K_SET) && a[0].as<SetObj>()->frozen ? a[0] : mkset(uw(a[0]), true); });
    C_range = mkcls("range", {O}, K_RANGE, mkrange); C_slice = mkcls("slice", {O}, K_SLICE, FN { a.take(1, 3, "slice"); V N = V::Nil(); return a.n == 1 ? slice(N, a[0], N) : slice(a[0], a[1], a.n > 2 ? a[2] : N); });
    C_member = mkcls("member_descriptor", {O}, K_MEMBER); C_getset = mkcls("getset_descriptor", {O}, K_MEMBER); C_prop = mkcls("property", {O}, K_PROP, FN { V q[4]; clinic(a, "property", {"fget", "fset", "fdel", "doc"}, 0, q); auto p = new PropObj; V r(p); p->get = q[0]; p->set = q[1]; p->del = q[2]; V dc = q[3]; if (dc.set() && !dc.none()) { p->doc = dc; p->own_doc = true; } return r; });
    C_static = mkcls("staticmethod", {O}, K_STATICM, FN { a.take(1, 1, "staticmethod"); if (a.named()) raise(E_TypeError, "staticmethod() takes no keyword arguments"); return V(new WrapObj(K_STATICM, a[0])); }); C_classm = mkcls("classmethod", {O}, K_CLASSM, FN { a.take(1, 1, "classmethod"); if (a.named()) raise(E_TypeError, "classmethod() takes no keyword arguments"); return V(new WrapObj(K_CLASSM, a[0])); });
    C_deque = mkcls("deque", {O}, K_DEQUE, deque_new); C_deque->module = str("collections"); init_deque();
    C_complex = mkcls("complex", {O}, K_CPLX, complex_new); builtins()["complex"] = V(C_complex);
    C_mem = mkcls("memoryview", {O}, K_MEM, mem_new); builtins()["memoryview"] = V(C_mem);
    C_super = mkcls("super", {O}, K_SUPER, FN {
        if (a.named()) raise(E_TypeError, "super() takes no keyword arguments"); if (!a.n) raise(E_RuntimeError, "super(): __class__ cell not found"); a.take(0, 2, "super()"); if (!a[0].is(K_CLASS)) raise(E_TypeError, "super() argument 1 must be a type, not " + tname_none(a[0])); return a.n == 1 || a[1].none() ? super_(a[0], V::Nil()) : super_bind(a[0], a[1]); });
    { auto n = new NativeObj("__getattribute__", FN { a.need(2, 2, "__getattribute__"); int id = id_of(a[1]); static int cl = intern("__class__"), dc = intern("__dict__"), rp = intern("__repr__");      // of a subclass: what super finds comes first
        if (a[0].is(K_INST)) { const V& p = a[0].as<InstObj>()->payload; V out; if (p.set() && id != cl && id != dc && id != rp && try_getattr(p, id, out)) return out; plain_get = a[0].as<InstObj>()->c()->own_get; } BareOn b(a[0].o, id); return getattr(a[0], id); }); n->meth = true; n->owner = C_super; C_super->attrs.put(intern("__getattribute__"), V(n)); }
    C_none = mkcls("NoneType", {O}, K_NONOBJ, FN { if (a.n || a.named()) raise(E_TypeError, "NoneType takes no arguments"); return V::Nil(); }); C_func = mkcls("function", {O}); C_func->ctor = [](const Args& a) -> V { return new_function(a); }; C_native = mkcls("builtin_function_or_method", {O}); C_methd = mkcls("method_descriptor", {O}); C_slotd = mkcls("wrapper_descriptor", {O}); C_clsd = mkcls("classmethod_descriptor", {O}); C_slotm = mkcls("method-wrapper", {O}); C_method = mkcls("method", {O}, K_NONOBJ, FN { if (a.n != 2) raise(E_TypeError, "method expected 2 arguments, got " + std::to_string(a.n)); if (a[1].none()) raise(E_TypeError, "instance must not be None"); return V(new BoundObj(a[1], a[0], true)); }); C_module = mkcls("module", {O}, K_MODULE, FN { V q[2]; module_args(a, q); auto m = new ModuleObj; V r(m); m->name = S(q[0]); m->attrs.put(intern("__name__"), q[0]); m->attrs.put(intern("__doc__"), q[1]); return r; }); C_iter = mkcls("iterator", {O}); C_gen = mkcls("generator", {O}); C_coro = mkcls("coroutine", {O}); C_file = mkcls("TextIOWrapper", {O}, K_FILE), C_raw = mkcls("FileIO", {O}, K_FILE), C_reader = mkcls("BufferedReader", {O}, K_FILE), C_writer = mkcls("BufferedWriter", {O}, K_FILE), C_random = mkcls("BufferedRandom", {O}, K_FILE); for (auto c : {C_file, C_raw, C_reader, C_writer, C_random}) c->module = str("_io"); C_notimpl = mkcls("NotImplementedType", {O}, K_NONOBJ, FN { if (a.n || a.named()) raise(E_TypeError, "NotImplementedType takes no arguments"); return NotImplemented; }); C_ellipsis = mkcls("ellipsis", {O}, K_NONOBJ, FN { if (a.n || a.named()) raise(E_TypeError, "EllipsisType takes no arguments"); return bi("Ellipsis"); });
    C_view[0] = mkcls("dict_keys", {O}, K_VIEW); C_view[1] = mkcls("dict_values", {O}, K_VIEW); C_view[2] = mkcls("dict_items", {O}, K_VIEW); C_view[3] = mkcls("odict_keys", {V(C_view[0])}, K_VIEW); C_view[4] = mkcls("odict_values", {V(C_view[1])}, K_VIEW); C_view[5] = mkcls("odict_items", {V(C_view[2])}, K_VIEW);
    for (auto c : {C_object, C_type, C_int, C_float, C_bool, C_str, C_bytes, C_bytearray, C_list, C_tuple, C_dict, C_set, C_frozenset, C_range, C_slice, C_prop, C_static, C_classm, C_super}) builtins()[c->name] = V(c);
#define X(n, p) { auto c = mkcls(#n, {builtins().count(#p) ? builtins()[#p] : O}); c->is_exc = true; E_##n = V(c); builtins()[#n] = E_##n; }
    VP_EXC(X)
#undef X
    { auto c = mkcls("UnsupportedOperation", {E_OSError, builtins()["ValueError"]}); c->is_exc = true; c->module = str("io"); E_Unsupported = V(c); }
    init_generic(); init_modict();
    builtins()["IOError"] = builtins()["EnvironmentError"] = E_OSError;
#ifdef _WIN32
    builtins()["WindowsError"] = E_OSError;
#endif
    NotImplemented = V(new Obj(K_NOTIMPL)); EllipsisV = V(new Obj(K_ELLIPSIS)); builtins()["NotImplemented"] = NotImplemented; builtins()["Ellipsis"] = EllipsisV;
    def("print", FN { only_kw(a, "print", {"sep", "end", "file", "flush"}); V sep = a.kwget("sep"), end = a.kwget("end"), f = a.kwget("file"), fl = a.kwget("flush"); for (auto x : {&sep, &end}) if (x->set() && !x->none() && !uw(*x).is(K_STR)) raise(E_TypeError, std::string(x == &sep ? "sep" : "end") + " must be None or a string, not " + tname(*x)); sep = uw(sep); end = uw(end); std::string s, sp = sep.is(K_STR) ? S(sep) : " "; if (!f.set() || f.none()) { static V sysm = native_module("sys"); static int so = intern("stdout"); if (!try_getattr(sysm, so, f)) raise(E_RuntimeError, "lost sys.stdout"); if (f.none()) return V::Nil(); } if (f.is(K_FILE)) {
            auto out = [&] { Turn turn(f.as<FileObj>()->c.get()); f.as<FileObj>()->chk(true); f.as<FileObj>()->write(s); };
            for (int i = 0; i < a.n; ++i) { if (i) s += sp; if (a[i].t == OBJ && !a[i].is(K_STR) && !a[i].is(K_BIG) && !a[i].is(K_BYTES) && !s.empty()) { out(); s.clear(); } s += to_str(a[i]); }       // its __str__ may print too, or fail
            s += end.is(K_STR) ? S(end) : "\n"; out(); Turn turn(f.as<FileObj>()->c.get()); if (fl.set() && truth(fl)) f.as<FileObj>()->c->flush(); } else { static int w = intern("write"), fs = intern("flush"); for (int i = 0; i < a.n; ++i) { if (i) callm(f, w, str(sp)); callm(f, w, str(to_str(a[i]))); } callm(f, w, end.is(K_STR) ? end : str("\n")); if (fl.set() && truth(fl)) callm(f, fs); } return V::Nil(); });
    def("len", FN { a.need(1, 1, "len"); return V::Int(len(a[0])); });
    def("abs", FN { a.need(1, 1, "abs"); const V& v = uw(a[0]); if (v.t == FLOAT) return V::Flt(std::fabs(v.f)); if (is_int(v)) return num_neg(v) ? neg(v) : pos(v); if (v.is(K_CPLX) && !(a[0].is(K_INST) && class_lookup(a[0], intern("__abs__")))) return V::Flt(cplx_abs(v)); V r; if (user_dunder(a[0], "__abs__", r)) return r; raise(E_TypeError, "bad operand type for abs(): '" + tname(a[0]) + "'"); });
    def("min", FN { return minmax(a, false); }); def("max", FN { return minmax(a, true); }); def("sum", py_sum); def("round", py_round);
    def("sorted", FN { a.take(1, 1, "sorted"); only_kw(a, "sort", {"key", "reverse"}); auto v = to_vec(a[0]); V r = a.kwget("reverse"); sort_vec(v, a.kwget("key"), r.set() && truth(r)); return list(std::move(v)); });
    builtins()["reversed"] = V(mkcls("reversed", {V(C_object)}, K_ITER, FN { if (a.named()) raise(E_TypeError, "reversed() takes no keyword arguments"); a.take(1, 1, "reversed"); V v = a[0]; if (is_num(v) || v.none() || v.is(K_CPLX) || v.is(K_FUNC)) raise(E_TypeError, "'" + tname(v) + "' object is not reversible"); V r; static int rv = intern("__reversed__"), gi = intern("__getitem__"); const V* rf = v.is(K_INST) ? class_lookup(v, rv) : nullptr; if ((rf && rf->none()) || (!rf && v.is(K_INST) && !v.as<InstObj>()->payload.set() && !class_lookup(v, gi))) raise(E_TypeError, "'" + tname(v) + "' object is not reversible"); if (user_dunder(v, "__reversed__", r)) return r; if (v.is(K_MEM)) len(v); else v = uw(v); if (v.is(K_DEQUE)) return deque_iter(v, true); const char* rn = v.is(K_LIST) ? "list_reverseiterator" : v.is(K_RANGE) ? "range_iterator" : v.is(K_DICT) || (v.is(K_VIEW) && v.as<ViewObj>()->what == 0) ? "dict_reversekeyiterator" : v.is(K_VIEW) ? (v.as<ViewObj>()->what == 1 ? "dict_reversevalueiterator" : "dict_reverseitemiterator") : "reversed"; if (v.is(K_DICT)) return V(new DictBack(v, 0)); if (v.is(K_VIEW)) { auto w = v.as<ViewObj>(); if (w->d.is(K_DICT)) return V(new DictBack(w->d, w->what)); v = list(to_vec(v)); } if (v.is(K_SET) || v.is(K_ITER)) raise(E_TypeError, "'" + tname(v) + "' object is not reversible"); if (v.is(K_RANGE)) return iter(getitem(v, slice(V::Nil(), V::Nil(), V::Int(-1)))); return V(new BackIter(v, rn)); }));
    builtins()["enumerate"] = V(mkcls("enumerate", {V(C_object)}, K_ITER, FN { int given = a.n + (a.kw ? (int)a.kw->v.size() : 0); if (given > 2) raise(E_TypeError, "enumerate() takes at most 2 arguments (" + std::to_string(given) + " given)");
        if (a.kw) for (auto& p : a.kw->v) if (const std::string& k = name_str(p.first); (k != "iterable" || a.n) && (k != "start" || a.n > 1 || given == 1)) raise(E_TypeError, "'" + k + "' is an invalid keyword argument for enumerate()");
        V src = a.opt(0, "iterable"), n = a.opt(1, "start"); if (!src.set()) raise(E_TypeError, "enumerate() missing required argument 'iterable'"); n = n.set() ? as_int(n) : V::Int(0); return over({ForIter(src)}, n, [](std::vector<ForIter>& it, V& n, V& o) { V x; if (!it[0].next(x)) return false; pair_to(o, n, std::move(x)); n = add(n, V::Int(1)); return true; }, "enumerate"); }));
    builtins()["zip"] = V(mkcls("zip", {V(C_object)}, K_ITER, FN { std::vector<ForIter> it; for (int i = 0; i < a.n; ++i) it.emplace_back(a[i]); only_kw(a, "zip", {"strict"}); V st = a.kwget("strict"); bool strict = st.set() && truth(st); return over(std::move(it), V::Bool(strict), [](std::vector<ForIter>& it, V& s, V& o) { const bool strict = s.i; if (it.empty()) return false; V few[4]; std::vector<V> many(it.size() > 4 ? it.size() : 0); V* const r = it.size() > 4 ? many.data() : few; for (size_t i = 0; i < it.size(); ++i) if (!it[i].next(r[i])) { if (strict) { if (i) raise(E_ValueError, "zip() argument " + std::to_string(i + 1) + " is shorter than argument" + (i == 1 ? " 1" : "s 1-" + std::to_string(i))); for (size_t j = 1; j < it.size(); ++j) if (it[j].next(r[j])) raise(E_ValueError, "zip() argument " + std::to_string(j + 1) + " is longer than argument" + (j == 1 ? " 1" : "s 1-" + std::to_string(j))); } return false; } if (V* p = spent(o, it.size())) std::swap_ranges(r, r + it.size(), p); else o = tuple_from(r, it.size()); return true; }, "zip"); }));
    builtins()["map"] = V(mkcls("map", {V(C_object)}, K_ITER, FN { if (a.n < 2) raise(E_TypeError, "map() must have at least two arguments."); V f = a[0]; std::vector<ForIter> it; for (int i = 1; i < a.n; ++i) it.emplace_back(a[i]); return over(std::move(it), f, [](std::vector<ForIter>& it, V& f, V& o) { std::vector<V> r(it.size()); for (size_t i = 0; i < it.size(); ++i) if (!it[i].next(r[i])) return false; o = call(f, Args{r.data(), (int)r.size(), nullptr}); return true; }, "map"); }));
    builtins()["filter"] = V(mkcls("filter", {V(C_object)}, K_ITER, FN { a.take(2, 2, "filter"); V f = a[0]; return over({ForIter(a[1])}, f, [](std::vector<ForIter>& it, V& f, V& o) { V x; while (it[0].next(x)) if (f.none() ? truth(x) : truth(callv(f, x))) { o = x; return true; } return false; }, "filter"); }));
    def("any", FN { ForIter it(a[0]); V x; while (it.next(x)) if (truth(x)) return V::Bool(true); return V::Bool(false); }); def("all", FN { ForIter it(a[0]); V x; while (it.next(x)) if (!truth(x)) return V::Bool(false); return V::Bool(true); });
    def("input", FN {                                  // sys.stdin and sys.stdout may be any object by now
        a.take(0, 1, "input"); static V sysm = native_module("sys"); static int si = intern("stdin"), so = intern("stdout"); V in, out; if (!try_getattr(sysm, si, in) || in.none()) raise(E_RuntimeError, "input(): lost sys.stdin"); if (!try_getattr(sysm, so, out) || out.none()) raise(E_RuntimeError, "input(): lost sys.stdout");
        static int wr = intern("write"), fl = intern("flush"), rl = intern("readline"); if (a.n) { V t = str(to_str(a[0])); if (out.is(K_FILE)) out.as<FileObj>()->write(S(t)); else callm(out, wr, t); } if (!out.is(K_FILE)) try { callm(out, fl); } catch (PyExc&) {}
        std::string s; if (in.is(K_FILE)) { auto f = in.as<FileObj>(); f->chk(false); if (!f->line(s)) raise(E_EOFError, "EOF when reading a line"); }
        else { V l = callm(in, rl); if (!uw(l).is(K_STR)) raise(E_TypeError, "object.readline() returned non-string"); s = S(uw(l)); if (s.empty()) raise(E_EOFError, "EOF when reading a line"); }
        if (!s.empty() && s.back() == '\n') s.pop_back(); return str(s); });
    def("pow", [](const Args& a0) -> V { V got[3]; clinic(a0, "pow", {"base", "exp", "mod"}, 2, got); const Args a{got, 2, nullptr}; V m = got[2]; if (m.set() && !m.none()) for (int i = 0; i < 2; ++i) if (uw(a[i]).is(K_CPLX)) raise(E_ValueError, "complex modulo"); if (m.set() && !m.none() && has_class(a[0])) { static int pw = intern("__pow__"); if (const V* f = class_lookup(a[0], pw)) { V g = *f, r = call_unbound(g, a[0], a[1], m); if (!r.is(K_NOTIMPL)) return r; raise(E_TypeError, "unsupported operand type(s) for ** or pow(): '" + tname(a[0]) + "', '" + tname(a[1]) + "', '" + tname(m) + "'"); } } return m.set() && !m.none() ? powmod(a[0], a[1], m) : binop(POW, a[0], a[1]); }); def("divmod", FN { a.need(2, 2, "divmod"); static int id = intern("__divmod__"), rid = intern("__rdivmod__"); auto user = [](const V& x) { return x.is(K_INST) || (x.is(K_CLASS) && x.as<ClassObj>()->meta.set()); };
        if (user(a[0]) || user(a[1])) {
            V r; auto ask = [&](const V& x, int i, const V& y) { if (!user(x)) return false; const V* f = class_lookup(x, i); if (!f) return false; V g = *f; r = call_unbound(g, x, y); return !r.is(K_NOTIMPL); };
            bool same = a[0].is(K_INST) && a[1].is(K_INST) && a[0].as<InstObj>()->c() == a[1].as<InstObj>()->c(), first = !same && a[1].is(K_INST) && class_of(a[1])->subof(class_of(a[0])); if (first && a[0].is(K_INST)) { const V *p = class_lookup(a[1], rid), *q = class_lookup(a[0], rid); first = p && (!q || !is_same(*p, *q)); }
            if (first && ask(a[1], rid, a[0])) return r; if (ask(a[0], id, a[1])) return r; if (!same && !first && ask(a[1], rid, a[0])) return r;
        }
        if (!(is_num(uw(a[0])) && is_num(uw(a[1])))) raise(E_TypeError, "unsupported operand type(s) for divmod(): '" + tname(a[0]) + "' and '" + tname(a[1]) + "'"); if ((uw(a[0]).t == FLOAT || uw(a[1]).t == FLOAT) && !truth(a[1])) raise(E_ZeroDivisionError, "float divmod()"); return tuple({binop(FDIV, a[0], a[1]), binop(MOD, a[0], a[1])}); });
    def("chr", FN { a.need(1, 1, "chr"); const V w = as_int(a[0]); int64_t c = w.t == INT ? w.i : -1; if (c < 0 || c > 0x10FFFF) raise(E_ValueError, "chr() arg not in range(0x110000)"); return chr_v((uint32_t)c); }); def("ord", FN { a.need(1, 1, "ord"); if (a[0].is(K_BYTES) && len(a[0]) == 1) return V::Int((unsigned char)a[0].as<BytesObj>()->s[0]); if (uw(a[0]).is(K_BYTES) && !a[0].is(K_MEM)) raise(E_TypeError, "ord() expected a character, but string of length " + std::to_string(len(a[0])) + " found"); if (!uw(a[0]).is(K_STR)) raise(E_TypeError, "ord() expected string of length 1, but " + tname(a[0]) + " found"); auto& s = S(uw(a[0])); if (u8len(s) != 1) raise(E_TypeError, "ord() expected a character, but string of length " + std::to_string(u8len(s)) + " found"); size_t p = 0; return V::Int(get_u8(s, p)); });
    def("hex", FN { return prefixed(a[0], 16, "0x"); }); def("oct", FN { return prefixed(a[0], 8, "0o"); }); def("bin", FN { return prefixed(a[0], 2, "0b"); });
    def("hash", FN { return V::Int(hash(a[0])); }); def("id", FN { return V::Int(a[0].t == OBJ ? (int64_t)(uintptr_t)a[0].o : a[0].i * 32 + a[0].t); }); def("repr", FN { a.need(1, 1, "repr"); return repr_v(a[0]); });
    def("ascii", FN { a.need(1, 1, "ascii"); V r = repr_v(a[0]); std::string o; const std::string& t = S(uw(r)); if (std::all_of(t.begin(), t.end(), [](char c) { return (unsigned char)c < 128; })) return r; for (uint32_t c : cps(t)) { char t[16]; if (c < 128) o += (char)c; else { std::snprintf(t, 16, c < 256 ? "\\x%02x" : c < 65536 ? "\\u%04x" : "\\U%08x", c); o += t; } } return str(o); });
    def("format", FN { if (a.n > 1 && !uw(a[1]).is(K_STR)) raise(E_TypeError, "format() argument 2 must be str, not " + tname_none(a[1])); return format_v(a[0], a.n > 1 ? S(uw(a[1])) : ""); });
    def("isinstance", FN { a.need(2, 2, "isinstance"); return V::Bool(isinstance(a[0], a[1])); });
    def("issubclass", FN { a.need(2, 2, "issubclass"); return V::Bool(issubclass(a[0], a[1])); });
    def("breakpoint", FN { V h; if (!try_getattr(native_module("sys"), intern("breakpointhook"), h)) raise(E_RuntimeError, "lost sys.breakpointhook"); return call(h, a); });
    def("callable", FN { a.need(1, 1, "callable"); return V::Bool(callable(a[0])); });
    def("getattr", FN { a.need(2, 3, "getattr"); int id = id_of(a[1]); if (a.n == 2) return getattr(a[0], id); V r; return find_attr(a[0], id, r) ? r : a[2]; });
    def("hasattr", FN { a.need(2, 2, "hasattr"); V r; if (static const int dc = intern("__dict__"); a[1].is(K_STR) && dictless(a[0]) && id_of(a[1]) == dc) return V::Bool(true); return V::Bool(find_attr(a[0], id_of(a[1]), r)); });
    def("setattr", FN { a.need(3, 3, "setattr"); known_setattr(a[0], id_of(a[1]), a[2]); return V::Nil(); }); def("delattr", FN { a.need(2, 2, "delattr"); delattr(a[0], id_of(a[1])); return V::Nil(); });
    def("iter", FN { a.take(1, 2, "iter"); if (a.n == 2) { if (!callable(a[0])) raise(E_TypeError, "iter(v, w): v must be callable"); return V(new CallIter(a[0], a[1])); } V r = iter(a[0]); return a[0].is(K_INST) && r.is(K_ITER) && is_same(r, uw(a[0])) ? V(a[0]) : r; });
    def("aiter", FN { a.need(1, 1, "aiter"); static int ai = intern("__aiter__"), an = intern("__anext__"); if (!a[0].is(K_INST) || !class_lookup(a[0], ai)) raise(E_TypeError, "'" + tname(a[0]) + "' object is not an async iterable"); V r = callm(a[0], ai); if (!r.is(K_INST) || !class_lookup(r, an)) raise(E_TypeError, "aiter() returned not an async iterator of type '" + tname(r) + "'"); return r; });
    def("next", FN { a.take(1, 2, "next"); if (is_coro(a[0])) raise(E_TypeError, "'coroutine' object is not an iterator"); V o; if (uw(a[0]).is(K_ITER) && a[0].is(K_INST) && !class_lookup(a[0], intern("__next__"))) { if (iter_next(uw(a[0]), o)) return o; if (a.n > 1) return a[1]; throw_exc(mkexc(E_StopIteration, {})); } if (a[0].is(K_INST) && a.n == 1) { static int id = intern("__next__"); if (const V* f = class_lookup(a[0], id)) return call_unbound(*f, a[0]); } if (!a[0].is(K_ITER) && !a[0].is(K_FILE) && !a[0].is(K_INST)) raise(E_TypeError, "'" + tname(a[0]) + "' object is not an iterator"); if (iter_next(a[0], o)) return o; if (a.n > 1) return a[1]; if (auto g = as_gen(a[0])) g->stop(); V r = a[0].is(K_ITER) ? a[0].as<IterObj>()->value() : V::Nil(); throw_exc(mkexc(E_StopIteration, r.none() ? std::vector<V>{} : std::vector<V>{r})); });
    def("vars", FN { a.take(0, 1, "vars"); if (!a.n) raise(E_TypeError, "vars() takes exactly 1 argument (0 given)"); static int id = intern("__dict__"); V r; if (!try_getattr(a[0], id, r)) raise(E_TypeError, "vars() argument must have __dict__ attribute"); return r; });
    def("__import__", dunder_import);
    def("dir", FN { a.need(0, 1, "dir"); if (!a.n) return list({}); /* names of the current scope are not tracked */ V r; if ((a[0].is(K_INST) || (a[0].is(K_CLASS) && a[0].as<ClassObj>()->meta.set())) && class_lookup(a[0], intern("__dir__")) && user_dunder(a[0], "__dir__", r)) { V l = list(to_vec(r)); static int so = intern("sort"); callm(l, so); return l; }
        if (a[0].is(K_MODULE)) { static int dn = intern("__dir__"), so = intern("sort"); auto m = a[0].as<ModuleObj>(); V* p = m->place(dn); if (!p || !p->set()) p = m->attrs.get(dn); if (p && p->is(K_FUNC)) { V f = *p, l = list(to_vec(callv(f))); callm(l, so); return l; } }
        return dir_of(a[0]); });
    def("open", py_open); NF ex = FN { throw_exc(mkexc(E_SystemExit, a.n ? std::vector<V>{a[0]} : std::vector<V>{})); }; def("exit", ex); def("quit", ex);
}
#include "rt_unicode.inc"
bool is_ws(uint32_t c) { return c == ' ' || (c >= 9 && c <= 13) || (c >= 28 && c <= 31) || c == 0x85 || c == 0xA0 || c == 0x3000 || c == 0x1680 || (c >= 0x2000 && c <= 0x200a) || c == 0x2028 || c == 0x2029 || c == 0x202f || c == 0x205f; }
enum { U_ALPHA = 1, U_DIGIT = 2, U_DECIMAL = 4, U_NUMERIC = 8, U_UPPER = 16, U_LOWER = 32, U_TITLE = 64, U_START = 128, U_CONTINUE = 256, U_CASED = 512, U_IGNORABLE = 1024, U_SPECIAL = 2048 };
static inline const UniRec& urec(uint32_t c) { static const UniRec none{0, -1, 0, 0, 0, 0}; return c < 0x110000 ? uni_recs[uni_blocks[uni_index[c >> 7] << 7 | (c & 127)]] : none; }
static inline bool uis(uint32_t c, int f) { return urec(c).flags & f; }
int cdecimal(uint32_t c) { return urec(c).decimal; }
static const UniFull& ufull(uint32_t c) { return *std::lower_bound(std::begin(uni_full), std::end(uni_full), c, [](const UniFull& x, uint32_t y) { return x.c < y; }); }
uint32_t cup(uint32_t c) { auto& r = urec(c); return r.flags & U_SPECIAL ? cps(ufull(c).up)[0] : c + (uint32_t)r.up; }          // the first character, if they are more
uint32_t clow(uint32_t c) { auto& r = urec(c); return r.flags & U_SPECIAL ? cps(ufull(c).low)[0] : c + (uint32_t)r.low; }
bool calpha(uint32_t c) { return uis(c, U_ALPHA); }
bool calnum(uint32_t c) { return uis(c, U_ALPHA | U_DIGIT | U_DECIMAL | U_NUMERIC); }
static bool cupper(uint32_t c) { return uis(c, U_UPPER); } static bool clower(uint32_t c) { return uis(c, U_LOWER); }
// Case with the characters that become more than one, and the sigma at the end of a word.
enum Casing { TO_UPPER, TO_TITLE, TO_LOWER, TO_FOLD };
static void put_case(std::string& o, const std::vector<uint32_t>& u, size_t i, Casing k) {
    uint32_t c = u[i];
    if (c == 0x3A3 && k == TO_LOWER) {
        size_t a = i, b = i + 1; while (a > 0 && uis(u[a - 1], U_IGNORABLE)) --a; while (b < u.size() && uis(u[b], U_IGNORABLE)) ++b;
        put_u8(o, a > 0 && uis(u[a - 1], U_CASED) && !(b < u.size() && uis(u[b], U_CASED)) ? 0x3C2 : 0x3C3); return;
    }
    auto& r = urec(c);
    if (r.flags & U_SPECIAL) { auto f = &ufull(c); o += k == TO_UPPER ? f->up : k == TO_TITLE ? f->title : k == TO_LOWER ? f->low : f->fold; return; }
    put_u8(o, c + (uint32_t)(k == TO_UPPER ? r.up : k == TO_TITLE ? r.title : k == TO_LOWER ? r.low : r.fold));
}
static std::string casemap(const std::string& s, Casing k) {
    std::string o; if (u8len(s) == (int64_t)s.size()) { o = s; for (char& c : o) if (k == TO_UPPER ? c >= 'a' && c <= 'z' : c >= 'A' && c <= 'Z') c ^= 32; return o; }
    o.reserve(s.size() + 8);
    for (size_t p = 0; p < s.size();) {
        char a = s[p]; if (!(a & 0x80)) { ++p; o += k == TO_UPPER ? (a >= 'a' && a <= 'z' ? a ^ 32 : a) : a >= 'A' && a <= 'Z' ? a ^ 32 : a; continue; }
        uint32_t c = get_u8(s, p); auto& r = urec(c);
        if (r.flags & U_SPECIAL || c == 0x3A3) { auto u = cps(s); o.clear(); for (size_t i = 0; i < u.size(); ++i) put_case(o, u, i, k); return o; }      // more characters, or the end of a word
        put_u8(o, c + (uint32_t)(k == TO_UPPER ? r.up : k == TO_LOWER ? r.low : r.fold));
    }
    return o;
}
// The decimal digits of other scripts as 0-9, for int() and float().
std::string plain_digits(const std::string& s) { bool plain = true; for (unsigned char c : s) plain &= c < 128; if (plain) return s; std::string o; for (auto c : cps(s)) if (c >= 128 && is_ws(c)) o += ' '; else if (cdecimal(c) >= 0) o += (char)('0' + cdecimal(c)); else put_u8(o, c); return o; }
static V strip(const Args& a, int side, const char* nm) {
    args_pos(a, 0, 1, nm); if (a[0].is(K_BYTES)) { std::string s = a[0].as<BytesObj>()->s, w = a.n > 1 && !a[1].none() ? buffer_of(a[1]) : " \t\n\r\f\v"; size_t b = side & 1 ? s.find_first_not_of(w) : 0; if (b == std::string::npos) return bytes_like(a[0], ""); size_t e = side & 2 ? s.find_last_not_of(w) : s.size() - 1; return bytes_like(a[0], s.substr(b, e - b + 1)); }
    if (a[0].as<StrObj>()->ascii() && (a.n < 2 || a[1].none())) {
        auto& s = S(a[0]); size_t b = 0, e = s.size(); if (side & 1) while (b < e && is_ws((unsigned char)s[b])) ++b; if (side & 2) while (e > b && is_ws((unsigned char)s[e - 1])) --e;
        return b == 0 && e == s.size() ? a[0] : str(s.substr(b, e - b));
    }
    auto& s = S(a[0]); std::vector<uint32_t> w; bool def = a.n < 2 || a[1].none(); if (!def) { if (!uw(a[1]).is(K_STR)) raise(E_TypeError, std::string(nm) + " arg must be None or str"); w = cps(S(uw(a[1]))); } auto in = [&](uint32_t c) { return def ? is_ws(c) : std::find(w.begin(), w.end(), c) != w.end(); };
    size_t b = 0, e = s.size(); if (side & 1) while (b < e) { size_t p = b; if (!in(get_u8(s, p))) break; b = p; } if (side & 2) while (e > b) { size_t p = e - 1, q; while (p > b && (s[p] & 0xC0) == 0x80) --p; q = p; if (!in(get_u8(s, q))) break; e = p; }
    return b == 0 && e == s.size() ? a[0] : str(s.substr(b, e - b));
}
static int64_t c_int(const V& v) { int64_t n = index_of(v); if (n > INT32_MAX) raise(E_OverflowError, "signed integer is greater than maximum"); if (n < INT32_MIN) raise(E_OverflowError, "signed integer is less than minimum"); return n; }
static int64_t end_arg(const Args& a, int i, int64_t none) {      // an end of a slice
    if (i >= a.n || a[i].none()) return none; static int ix = intern("__index__"); if (!is_int(uw(a[i])) && !(a[i].is(K_INST) && class_lookup(a[i], ix))) raise(E_TypeError, "slice indices must be integers or None or have an __index__ method"); return clamp_of(a[i]);
}
static bool span_args(const Args& a, int64_t n, int64_t& b, int64_t& e) {      // the part of a string between a[2] and a[3]; false: it starts after its end
    b = end_arg(a, 2, 0); e = end_arg(a, 3, n); if (b < 0) b = std::max<int64_t>(0, b + n); if (e < 0) e = std::max<int64_t>(0, e + n); if (e > n) e = n; return b <= e;
}
static bool is_buffer(const V& v) { static int bu = intern("__buffer__"); return uw(v).is(K_BYTES) || uw(v).is(K_MEM) || (v.is(K_INST) && class_lookup(v, bu)); }
static std::string byte_sub(const V& v) {                              // what bytes.find() and the like look for: bytes or a number
    if (is_buffer(v)) return buffer_of(v); static int ix = intern("__index__"); if (!is_int(uw(v)) && !(v.is(K_INST) && class_lookup(v, ix))) raise(E_TypeError, "argument should be integer or bytes-like object, not '" + tname(v) + "'"); int64_t n = clamp_of(v); if (n < 0 || n > 255) raise(E_ValueError, "byte must be in range(0, 256)"); return std::string(1, (char)n);
}
static ClassObj* cls_of(const Args& a) { return a[0].is(K_CLASS) ? a[0].as<ClassObj>() : class_of(a[0]); }
static V in_class(const Args& a, const V& r) { auto c = cls_of(a); return c == C_bool ? V::Bool(truth(r)) : c->builtin ? r : callv(V(c), r); }        // what a class method gives, in the class it was called on
static const std::string& raw(const V& v); static const std::string& raw_as(const V& self, const V& x) {      // an argument of a method of str or bytes: of the same kind
    if (self.is(K_BYTES) ? uw(x).is(K_STR) : !uw(x).is(K_STR)) raise(E_TypeError, self.is(K_BYTES) ? "a bytes-like object is required, not 'str'" : "must be str, not " + tname(x)); if (self.is(K_BYTES) && !uw(x).is(K_BYTES)) { static thread_local std::string keep[4]; static int k = 0; return keep[k++ & 3] = buffer_of(x); } return raw(uw(x)); }
static const std::string& str_arg(const V& x, const char* fn, int i) { if (!uw(x).is(K_STR)) raise(E_TypeError, std::string(fn) + "() argument " + (i ? std::to_string(i) + " " : "") + "must be str, not " + (x.none() ? "None" : tname(x))); return S(uw(x)); }
static const std::string& raw(const V& v) { if (v.is(K_MEM)) return uw(v).as<BytesObj>()->s; return v.is(K_BYTES) ? v.as<BytesObj>()->s : SA(v); }
static V same(const V& like, std::string s) { if (s.empty() && !like.is(K_BYTES)) { static V* none = new V(str("")); return *none; } return like.is(K_BYTES) ? bytes_like(like, std::move(s)) : str(std::move(s)); }
static V split(const Args& a, bool right) {
    args_kw(a, 0, 2, right ? "rsplit" : "split", {"sep", "maxsplit"}); V sep = a.opt(1, "sep"), mx = a.opt(2, "maxsplit"); int64_t m = mx.set() ? index_of(mx) : -1; if (m < 0) m = INT64_MAX; const std::string& s = raw(a[0]);
    bool by = a[0].is(K_BYTES); std::vector<V> r; r.reserve(4); auto piece = [&](size_t p, size_t q) { if (by) r.push_back(bytes_like(a[0], s.substr(p, q - p))); else if (q - p == 1 && !(s[p] & 0x80)) r.push_back(chr_v((unsigned char)s[p])); else r.push_back(str(s.substr(p, q - p))); };
    if (!sep.set() || sep.none()) {
        // length of the space that starts at / ends before a position, 0 if there is none
        auto after = [&](size_t p) -> size_t { unsigned char c = s[p]; if (c < 128) return c == ' ' || (c >= 9 && c <= 13) || (!by && c >= 28 && c <= 31); if (by || (c & 0xC0) == 0x80) return 0; size_t q = p; return is_ws(get_u8(s, q)) ? q - p : 0; };
        auto start = [&](size_t e) { size_t p = e - 1; if (!by) while (p > 0 && (s[p] & 0xC0) == 0x80) --p; return p; };
        size_t p = 0, e = s.size();
        if (!right) for (;;) {
            while (p < e) { size_t w = after(p); if (!w) break; p += w; }
            if (p >= e) break;
            if (m-- <= 0) { piece(p, e); break; }
            size_t q = p; while (q < e && !after(q)) ++q;
            piece(p, q); p = q;
        }
        else {
            for (;;) {
                while (e > 0 && after(start(e))) e = start(e);
                if (!e) break;
                if (m-- <= 0) { piece(0, e); break; }
                size_t q = e; while (q > 0 && !after(start(q))) q = start(q);
                piece(q, e); e = q;
            }
            std::reverse(r.begin(), r.end());
        }
    } else {
        if (!by && !uw(sep).is(K_STR)) raise(E_TypeError, "must be str or None, not " + tname(sep)); const std::string& d = raw_as(a[0], sep); if (d.empty()) raise(E_ValueError, "empty separator");
        if (!right) { size_t p = 0, q; while (m-- > 0 && (q = find_in(s, d, p)) != std::string::npos) { piece(p, q); p = q + d.size(); } piece(p, s.size()); }
        else { size_t e = s.size(), q; while (m-- > 0 && e >= d.size() && (q = s.rfind(d, e - d.size())) != std::string::npos) { piece(q + d.size(), e); e = q; } piece(0, e); std::reverse(r.begin(), r.end()); }
    }
    return list(std::move(r));
}
static int64_t sfind(const Args& a, bool right, const char* nm) {      // code point index or -1
    args_pos(a, 1, 3, nm); bool by = a[0].is(K_BYTES); int64_t b, e; if (!by) str_arg(a[1], nm, 1); bool ok = span_args(a, len(a[0]), b, e); std::string own; if (by) own = byte_sub(a[1]); const std::string &s = raw(a[0]), &d = by ? own : S(uw(a[1])); if (!ok) return -1;
    auto o = by ? nullptr : a[0].as<StrObj>(); size_t bo = by ? (size_t)b : o->off(b), eo = by ? (size_t)e : o->off(e); auto part = std::string_view(s).substr(bo, eo - bo);
    size_t r = right ? part.rfind(d) : find_in(part, d); if (r == std::string_view::npos) return -1; return by ? (int64_t)(bo + r) : o->chr_at(bo + r);
}
static V scount(const Args& a) {
    args_pos(a, 1, 3, "count"); bool by = a[0].is(K_BYTES); int64_t b, e; if (!by) str_arg(a[1], "count", 1); bool ok = span_args(a, len(a[0]), b, e); std::string own; if (by) own = byte_sub(a[1]); const std::string &s = raw(a[0]), &d = by ? own : S(uw(a[1])); if (!ok) return V::Int(0);
    if (d.empty()) return V::Int(e - b + 1); auto o = by ? nullptr : a[0].as<StrObj>(); size_t p = by ? (size_t)b : o->off(b), z = by ? (size_t)e : o->off(e); int64_t n = 0; auto part = std::string_view(s).substr(0, z); while ((p = find_in(part, d, p)) != std::string_view::npos) { ++n; p += d.size(); } return V::Int(n);
}
static V affix(const Args& a, bool end) {
    const char* nm = end ? "endswith" : "startswith"; args_pos(a, 1, 3, nm); bool by = a[0].is(K_BYTES); std::string_view s = raw(a[0]); int64_t b, e; bool ok = span_args(a, a.n > 2 ? len(a[0]) : 0, b, e);
    if (a.n > 2 && ok) { auto o = by ? nullptr : a[0].as<StrObj>(); size_t p = by ? (size_t)b : o->off(b), q = by ? (size_t)e : o->off(e); s = s.substr(p, q - p); }
    auto t = [&](const V& p) { std::string own; if (by && !uw(p).is(K_BYTES)) { if (!is_buffer(p)) raise(E_TypeError, "a bytes-like object is required, not '" + tname(p) + "'"); own = buffer_of(p); } const std::string& d = by && !uw(p).is(K_BYTES) ? own : raw(uw(p)); return ok && s.size() >= d.size() && std::memcmp(end ? s.data() + s.size() - d.size() : s.data(), d.data(), d.size()) == 0; };
    if (uw(a[1]).is(K_TUPLE)) { for (auto& p : T(uw(a[1]))) { if (!by && !uw(p).is(K_STR)) raise(E_TypeError, std::string("tuple for ") + nm + " must only contain str, not " + tname(p)); if (t(p)) return V::Bool(true); } return V::Bool(false); }
    if (by ? !is_buffer(a[1]) : !uw(a[1]).is(K_STR)) raise(E_TypeError, std::string(nm) + (by ? " first arg must be bytes or a tuple of bytes, not " : " first arg must be str or a tuple of str, not ") + tname(a[1])); return V::Bool(t(a[1]));
}
static V justify(const Args& a, int mode) {
    static const char* names[] = {"ljust", "rjust", "center"}; args_pos(a, 1, 2, names[mode]); bool by = a[0].is(K_BYTES); int64_t w = index_of(a[1]); std::string f = " ", o; const std::string& s = raw(a[0]);
    if (a.n > 2) {
        const V& x = uw(a[2]); if (by) { if (!x.is(K_BYTES) || a[2].is(K_MEM) || x.as<BytesObj>()->s.size() != 1) raise(E_TypeError, std::string(names[mode]) + "() argument 2 must be a byte string of length 1, not " + tname_none(a[2])); } else { if (!x.is(K_STR)) raise(E_TypeError, "The fill character must be a unicode character, not " + tname(a[2])); if (u8len(S(x)) != 1) raise(E_TypeError, "The fill character must be exactly one character long"); } f = raw(x);
    }
    int64_t p = w < 0 ? 0 : w - len(a[0]); if (p <= 0) return by ? bytes_like(a[0], s) : a[0]; if (p > INT64_MAX / 32) raise(E_MemoryError); o.reserve(s.size() + p * f.size()); int64_t l = mode == 0 ? 0 : mode == 1 ? p : p / 2 + (p & w & 1); for (int64_t i = 0; i < l; ++i) o += f; o += s; for (int64_t i = l; i < p; ++i) o += f; return same(a[0], o);
}
static V zfill(const Args& a) { args_one(a, "zfill"); int64_t w = index_of(a[1]), p = w < 0 ? 0 : w - len(a[0]); std::string s = raw(a[0]); if (p > INT64_MAX / 32) raise(E_MemoryError); if (p > 0) s.insert(!s.empty() && (s[0] == '-' || s[0] == '+') ? 1 : 0, p, '0'); return same(a[0], s); }
static V expandtabs(const Args& a) {
    args_kw(a, 0, 1, "expandtabs", {"tabsize"}); V tv = a.opt(1, "tabsize"); int64_t t = tv.set() ? c_int(tv) : 8, col = 0; std::string o; bool by = a[0].is(K_BYTES);
    for (char c : raw(a[0])) { if (c == '\t') { int64_t n = t > 0 ? t - col % t : 0; o.append(n, ' '); col += n; } else { o += c; if (c == '\n' || c == '\r') col = 0; else if (by || (c & 0xC0) != 0x80) ++col; } } return same(a[0], o);
}
// The methods of bytes know only the ASCII letters.
static bool b_up(char c) { return c >= 'A' && c <= 'Z'; } static bool b_low(char c) { return c >= 'a' && c <= 'z'; } static bool b_dig(char c) { return c >= '0' && c <= '9'; } static bool b_spc(char c) { return c == ' ' || (c >= 9 && c <= 13); }
template <class F> static V b_all(const Args& a, const char* n, F f) { args_none(a, n); auto& s = raw(a[0]); for (char c : s) if (!f(c)) return V::Bool(false); return V::Bool(!s.empty()); }
static V b_cased(const Args& a, const char* n, bool up) { args_none(a, n); bool any = false; for (char c : raw(a[0])) { if (up ? b_low(c) : b_up(c)) return V::Bool(false); any = any || b_up(c) || b_low(c); } return V::Bool(any); }
static void str_named(const V& v, const char* fn, const char* arg) { if (v.set() && !uw(v).is(K_STR)) raise(E_TypeError, std::string(fn) + "() argument '" + arg + "' must be str, not " + tname_none(v)); }
static void text_args(const Args& a, const char* fn) { str_named(a.opt(1, "encoding"), fn, "encoding"); str_named(a.opt(2, "errors"), fn, "errors"); }
static void init_bytes_case() {
    reg(K_BYTES, "isalpha", FN { return b_all(a, "isalpha", [](char c) { return b_up(c) || b_low(c); }); }); reg(K_BYTES, "isalnum", FN { return b_all(a, "isalnum", [](char c) { return b_up(c) || b_low(c) || b_dig(c); }); });
    reg(K_BYTES, "isdigit", FN { return b_all(a, "isdigit", b_dig); }); reg(K_BYTES, "isspace", FN { return b_all(a, "isspace", b_spc); }); reg(K_BYTES, "isascii", FN { args_none(a, "isascii"); for (char c : raw(a[0])) if (c & 0x80) return V::Bool(false); return V::Bool(true); });
    reg(K_BYTES, "isupper", FN { return b_cased(a, "isupper", true); }); reg(K_BYTES, "islower", FN { return b_cased(a, "islower", false); });
    reg(K_BYTES, "istitle", FN { args_none(a, "istitle"); bool any = false, in = false; for (char c : raw(a[0])) { if (b_up(c)) { if (in) return V::Bool(false); in = any = true; } else if (b_low(c)) { if (!in) return V::Bool(false); any = true; } else in = false; } return V::Bool(any); });
    reg(K_BYTES, "title", FN { args_none(a, "title"); std::string s = raw(a[0]); bool in = false; for (char& c : s) { if (b_low(c)) { if (!in) c ^= 32; in = true; } else if (b_up(c)) { if (in) c ^= 32; in = true; } else in = false; } return bytes_like(a[0], s); });
    reg(K_BYTES, "capitalize", FN { args_none(a, "capitalize"); std::string s = raw(a[0]); for (size_t i = 0; i < s.size(); ++i) if (i ? b_up(s[i]) : b_low(s[i])) s[i] ^= 32; return bytes_like(a[0], s); });
    reg(K_BYTES, "swapcase", FN { args_none(a, "swapcase"); std::string s = raw(a[0]); for (char& c : s) if (b_up(c) || b_low(c)) c ^= 32; return bytes_like(a[0], s); });
}
template <class F> static V all_cp(const V& s, F f) { auto u = cps(S(s)); if (u.empty()) return V::Bool(false); for (auto c : u) if (!f(c)) return V::Bool(false); return V::Bool(true); }
static V part(const Args& a, bool right) {
    if (a.n == 2 && !a.kw && a[0].is(K_STR) && a[1].is(K_STR) && a[0].as<StrObj>()->ascii()) {
        const std::string &s = a[0].as<StrObj>()->s, &d = a[1].as<StrObj>()->s; size_t n = d.size(), p = n == 1 ? right ? s.rfind(d[0]) : s.find(d[0]) : right ? s.rfind(d) : find_in(s, d);
        if (n) {
            static const V none = str(""); auto cut = [&](size_t b, size_t e) { return b == e ? none : V(new StrObj(StrObj::Ascii{}, s.data() + b, e - b)); };
            auto o = TupleObj::make(3); V r(o); if (p == std::string::npos) { o->v[0] = right ? none : a[0]; o->v[1] = none; o->v[2] = right ? a[0] : none; } else { o->v[0] = cut(0, p); o->v[1] = a[1]; o->v[2] = cut(p + n, s.size()); } return r;
        }
    }
    args_one(a, right ? "rpartition" : "partition"); bool mut = a[0].is(K_BYTES) && a[0].as<BytesObj>()->mut; const std::string &s = raw(a[0]), &d = raw_as(a[0], a[1]); if (d.empty()) raise(E_ValueError, "empty separator"); size_t p = right ? s.rfind(d) : find_in(s, d); auto e = [&] { return same(a[0], ""); };
    if (p == std::string::npos) { V whole = mut ? same(a[0], s) : a[0]; return right ? tuple({e(), e(), whole}) : tuple({whole, e(), e()}); } return tuple({same(a[0], s.substr(0, p)), mut ? same(a[0], d) : a[1], same(a[0], s.substr(p + d.size()))});
}
// Text also breaks at \v \f \x1c \x1d \x1e \x85 \u2028 \u2029.
static size_t line_break(const std::string& s, size_t p, bool text) {
    size_t q = s.find_first_of(text ? "\n\r\v\f\x1c\x1d\x1e\xC2\xE2" : "\n\r", p);
    for (; q != std::string::npos; q = s.find_first_of("\n\r\v\f\x1c\x1d\x1e\xC2\xE2", q + 1)) {
        if (!(s[q] & 0x80)) return q; if ((unsigned char)s[q] == 0xC2 ? s.compare(q, 2, "\xC2\x85") == 0 : s.compare(q, 3, "\xE2\x80\xA8") == 0 || s.compare(q, 3, "\xE2\x80\xA9") == 0) return q;
    }
    return q;
}
static std::string titled(const std::string& s) { std::string o; bool in = false; auto u = cps(s); for (size_t i = 0; i < u.size(); ++i) { put_case(o, u, i, in ? TO_LOWER : TO_TITLE); in = uis(u[i], U_CASED); } return o; }
// Encodings where ASCII is itself, and arguments that need no look at their errors: there are none.
static bool same_in_ascii(const Args& a) {
    static V held[4]; static int turn = 0;             // the names seen last: nearly always the same objects
    auto fine = [](const V& x, bool name) { if (!x.is(K_STR)) return false; if (name) { for (auto& h : held) if (h.t == OBJ && h.o == x.o) return true; if (!ascii_based(x.as<StrObj>()->s)) return false; held[turn++ & 3] = x; return true; } const std::string& s = x.as<StrObj>()->s; return x.as<StrObj>()->ascii() && s.find('\0') == std::string::npos; };
    if (a.n > 3 || (a.n > 1 && !fine(a[1], true)) || (a.n > 2 && !fine(a[2], false))) return false;
    if (a.kw) { static const int en = intern("encoding"), er = intern("errors"); for (auto& p : a.kw->v) if (!(p.first == en && a.n < 2 ? fine(p.second, true) : p.first == er && a.n < 3 && fine(p.second, false))) return false; }
    return true;
}
static void init_str() {
    init_mem();
    reg(K_STR, "upper", FN { args_none(a, "upper"); return str(casemap(S(a[0]), TO_UPPER)); }); reg(K_STR, "lower", FN { args_none(a, "lower"); return str(casemap(S(a[0]), TO_LOWER)); }); reg(K_STR, "casefold", FN { args_none(a, "casefold"); return str(casemap(S(a[0]), TO_FOLD)); });
    reg(K_STR, "title", FN { args_none(a, "title"); return str(titled(S(a[0]))); }); reg(K_STR, "capitalize", FN { args_none(a, "capitalize"); auto& s = S(a[0]); std::string o; if (a[0].as<StrObj>()->ascii()) { o = s; for (size_t i = 0; i < o.size(); ++i) if (i ? b_up(o[i]) : b_low(o[i])) o[i] ^= 32; return str(std::move(o)); } auto u = cps(s); for (size_t i = 0; i < u.size(); ++i) put_case(o, u, i, i ? TO_LOWER : TO_TITLE); return str(o); }); reg(K_STR, "swapcase", FN { args_none(a, "swapcase"); std::string o; auto u = cps(S(a[0])); for (size_t i = 0; i < u.size(); ++i) if (cupper(u[i])) put_case(o, u, i, TO_LOWER); else if (clower(u[i])) put_case(o, u, i, TO_UPPER); else put_u8(o, u[i]); return str(o); });
    for (Kind k : {K_STR, K_BYTES}) {
        reg(k, "strip", FN { return strip(a, 3, "strip"); }); reg(k, "lstrip", FN { return strip(a, 1, "lstrip"); }); reg(k, "rstrip", FN { return strip(a, 2, "rstrip"); });
        reg(k, "split", FN { return split(a, false); }); reg(k, "rsplit", FN { return split(a, true); }); reg(k, "partition", FN { return part(a, false); }); reg(k, "rpartition", FN { return part(a, true); });
        reg(k, "startswith", FN { return affix(a, false); }); reg(k, "endswith", FN { return affix(a, true); }); reg(k, "count", scount); reg(k, "zfill", zfill); reg(k, "expandtabs", expandtabs);
        reg(k, "ljust", FN { return justify(a, 0); }); reg(k, "rjust", FN { return justify(a, 1); }); reg(k, "center", FN { return justify(a, 2); });
        reg(k, "find", FN { return V::Int(sfind(a, false, "find")); }); reg(k, "rfind", FN { return V::Int(sfind(a, true, "rfind")); });
        reg(k, "index", FN { int64_t r = sfind(a, false, "index"); if (r < 0) raise(E_ValueError, a[0].is(K_STR) ? "substring not found" : "subsection not found"); return V::Int(r); }); reg(k, "rindex", FN { int64_t r = sfind(a, true, "rindex"); if (r < 0) raise(E_ValueError, a[0].is(K_STR) ? "substring not found" : "subsection not found"); return V::Int(r); });
        reg(k, "replace", FN { if (a[0].is(K_STR)) { args_kw(a, 2, 3, "replace", {"", "", "count"}); str_arg(a[1], "replace", 1); str_arg(a[2], "replace", 2); } else args_pos(a, 2, 3, "replace"); const std::string &s = raw(a[0]), &x = raw_as(a[0], a[1]), &y = raw_as(a[0], a[2]); V cv = a.opt(3, "count"); bool by = a[0].is(K_BYTES); int64_t m = cv.set() ? index_of(cv) : -1; if (m < 0) m = INT64_MAX; std::string o; if (x.empty()) { size_t p = 0; while (m-- > 0) { o += y; if (p >= s.size()) return same(a[0], o); size_t q = p; if (by) ++q; else get_u8(s, q); o += s.substr(p, q - p); p = q; } return same(a[0], o + s.substr(p)); } size_t p = 0, q; while (m-- > 0 && (q = find_in(s, x, p)) != std::string::npos) { o.append(s, p, q - p); o += y; p = q + x.size(); } if (!p) return a[0].is(K_BYTES) ? same(a[0], s) : a[0]; o.append(s, p, std::string::npos); return same(a[0], o); });
        reg(k, "join", FN { args_one(a, "join"); if (a[0].is(K_STR) && (a[1].is(K_LIST) || a[1].is(K_TUPLE))) {      // only strings: no code of the program runs, and nothing has to be kept
            const bool l = a[1].is(K_LIST); const V* v = l ? L(a[1]).data() : T(a[1]).data(); const size_t n = l ? L(a[1]).size() : T(a[1]).size(); const std::string& d = S(a[0]); size_t size = 0, i = 0; for (; i < n && v[i].is(K_STR); ++i) size += S(v[i]).size() + d.size();
            if (i == n) { if (n == 1) return v[0]; std::string o; o.reserve(size); for (size_t k = 0; k < n; ++k) { if (k) o.append(d); o.append(S(v[k])); } return same(a[0], std::move(o)); }
        } static int im = intern("__iter__"), gi = intern("__getitem__"); if (const V& q = uw(a[1]); q.t != OBJ || q.is(K_FUNC) || (a[1].is(K_INST) && !a[1].as<InstObj>()->payload.set() && !class_lookup(a[1], im) && !class_lookup(a[1], gi))) raise(E_TypeError, "can only join an iterable"); struct Held { BytesObj* b; explicit Held(const V& x) : b(x.is(K_BYTES) && x.as<BytesObj>()->mut ? x.as<BytesObj>() : nullptr) { if (b) ++b->views; } ~Held() { if (b) --b->views; } } held(uw(a[0])); std::vector<V> v; try { v = to_vec(a[1]); } catch (PyExc& e) { if (not_iterable(e, a[1])) raise(E_TypeError, "can only join an iterable"); throw; } std::string o; auto& d = raw(a[0]); for (size_t i = 0; i < v.size(); ++i) { if (i) o += d; const V& x = uw(v[i]); if (x.kind() == a[0].kind()) { o += raw(x); continue; } static int bu = intern("__buffer__"); bool by = a[0].is(K_BYTES); if (by && v[i].is(K_INST) && class_lookup(v[i], bu)) { o += ext::data(v[i]); continue; } raise(E_TypeError, "sequence item " + std::to_string(i) + (by ? ": expected a bytes-like object, " : ": expected str instance, ") + tname(v[i]) + " found"); } return same(a[0], o); });
        reg(k, "removeprefix", FN { args_one(a, "removeprefix"); if (a[0].is(K_STR)) str_arg(a[1], "removeprefix", 0); auto &s = raw(a[0]), &d = raw_as(a[0], a[1]); return s.compare(0, d.size(), d) == 0 ? same(a[0], s.substr(d.size())) : a[0].is(K_STR) ? a[0] : same(a[0], s); }); reg(k, "removesuffix", FN { args_one(a, "removesuffix"); if (a[0].is(K_STR)) str_arg(a[1], "removesuffix", 0); auto &s = raw(a[0]), &d = raw_as(a[0], a[1]); return !d.empty() && s.size() >= d.size() && s.compare(s.size() - d.size(), d.size(), d) == 0 ? same(a[0], s.substr(0, s.size() - d.size())) : a[0].is(K_STR) ? a[0] : same(a[0], s); });
        reg(k, "splitlines", FN { args_kw(a, 0, 1, "splitlines", {"keepends"}); V kv = a.opt(1, "keepends"); bool keep = kv.set() && truth(kv); auto& s = raw(a[0]); std::vector<V> r; size_t p = 0; while (p < s.size()) { size_t q = line_break(s, p, a[0].is(K_STR)), e; if (q == std::string::npos) q = e = s.size(); else e = q + (s[q] == '\r' && q + 1 < s.size() && s[q + 1] == '\n' ? 2 : (s[q] & 0x80) == 0 ? 1 : (unsigned char)s[q] == 0xC2 ? 2 : 3); r.push_back(same(a[0], s.substr(p, (keep ? e : q) - p))); p = e; } return list(r); });
    }
    init_bytes_case();
    reg(K_STR, "isdigit", FN { args_none(a, "isdigit"); return all_cp(a[0], [](uint32_t c) { return uis(c, U_DIGIT); }); }); reg(K_STR, "isdecimal", FN { args_none(a, "isdecimal"); return all_cp(a[0], [](uint32_t c) { return uis(c, U_DECIMAL); }); }); reg(K_STR, "isnumeric", FN { args_none(a, "isnumeric"); return all_cp(a[0], [](uint32_t c) { return uis(c, U_NUMERIC); }); });
    reg(K_STR, "isalpha", FN { args_none(a, "isalpha"); return all_cp(a[0], calpha); }); reg(K_STR, "isalnum", FN { args_none(a, "isalnum"); return all_cp(a[0], calnum); }); reg(K_STR, "isspace", FN { args_none(a, "isspace"); return all_cp(a[0], is_ws); });
    reg(K_STR, "isupper", FN { args_none(a, "isupper"); bool any = false; for (auto c : cps(S(a[0]))) { if (uis(c, U_LOWER | U_TITLE)) return V::Bool(false); any |= cupper(c); } return V::Bool(any); }); reg(K_STR, "islower", FN { args_none(a, "islower"); bool any = false; for (auto c : cps(S(a[0]))) { if (uis(c, U_UPPER | U_TITLE)) return V::Bool(false); any |= clower(c); } return V::Bool(any); });
    reg(K_STR, "istitle", FN { args_none(a, "istitle"); bool any = false, in = false; for (auto c : cps(S(a[0]))) { if (uis(c, U_UPPER | U_TITLE)) { if (in) return V::Bool(false); in = any = true; } else if (clower(c)) { if (!in) return V::Bool(false); } else in = false; } return V::Bool(any); });
    reg(K_STR, "isidentifier", FN { args_none(a, "isidentifier"); auto u = cps(S(a[0])); if (u.empty() || !uis(u[0], U_START)) return V::Bool(false); return all_cp(a[0], [](uint32_t c) { return uis(c, U_CONTINUE); }); }); reg(K_STR, "isascii", FN { args_none(a, "isascii"); return V::Bool(a[0].as<StrObj>()->ascii()); }); reg(K_STR, "isprintable", FN { args_none(a, "isprintable"); auto& s = S(a[0]); for (size_t p = 0; p < s.size();) if (!printable(get_u8(s, p))) return V::Bool(false); return V::Bool(true); });
    reg(K_STR, "format", FN { AutoNumber i; if (a.n == 2 && S(uw(a[0])) == "{}") return format_v(a[1], ""); return str(str_format(S(a[0]), a, i)); }); reg(K_STR, "format_map", FN { args_one(a, "format_map"); if (a.n != 2) raise(E_TypeError, "str.format_map() takes exactly one argument (" + std::to_string(a.n - 1) + " given)"); AutoNumber i; return str(str_format(S(a[0]), Args{a.a, 1, nullptr}, i, &a[1])); });
    reg(K_STR, "encode", FN { if (a.n && a[0].is(K_STR) && a[0].as<StrObj>()->ascii() && ((a.n == 1 && !a.kw) || same_in_ascii(a))) return bytes(a[0].as<StrObj>()->s); args_kw(a, 0, 2, "encode", {"encoding", "errors"}); text_args(a, "encode"); return codec_encode(a[0], enc_arg(a, 1), err_arg(a, 2)); });
    reg(K_STR, "maketrans", FN { args_pos(a, 1, 3, "maketrans"); V d = dict(); const V* p = a.a + 1; int n = a.n - 1; if (n == 1 && !uw(p[0]).is(K_DICT)) raise(E_TypeError, "if you give only one argument to maketrans it must be a dict"); if (n == 1) { for (auto& e : uw(p[0]).as<DictObj>()->es) if (e.k.set()) { size_t q = 0; if (e.k.is(K_STR) ? len(e.k) != 1 : !is_int(e.k)) raise(e.k.is(K_STR) ? E_ValueError : E_TypeError, e.k.is(K_STR) ? "string keys in translate table must be of length 1" : "keys in translate table must be strings or integers"); d.as<DictObj>()->put(e.k.is(K_STR) ? V::Int(get_u8(S(e.k), q)) : e.k, e.v); } return d; } str_arg(p[1], "maketrans", 2); if (!uw(p[0]).is(K_STR)) raise(E_TypeError, "first maketrans argument must be a string if there is a second argument"); if (n > 2) str_arg(p[2], "maketrans", 3); auto x = cps(SA(p[0])), y = cps(SA(p[1])); if (x.size() != y.size()) raise(E_ValueError, "the first two maketrans arguments must have equal length"); for (size_t i = 0; i < x.size(); ++i) d.as<DictObj>()->put(V::Int(x[i]), V::Int(y[i])); if (n > 2) for (auto c : cps(SA(p[2]))) d.as<DictObj>()->put(V::Int(c), V::Nil()); return d; });
    reg(K_STR, "translate", FN { args_one(a, "translate"); std::string o; for (auto c : cps(S(a[0]))) { V v = V::Int(c); const V& t = uw(a[1]); if (t.is(K_DICT) && !a[1].is(K_INST)) { V* p = t.as<DictObj>()->get(v); if (p) v = *p; } else try { v = getitem(a[1], v); } catch (PyExc& e) { if (!exc_match(e.v, E_LookupError)) throw; } if (v.is(K_STR)) o += S(v); else if (!v.none()) { if (!is_int(v)) raise(E_TypeError, "character mapping must return integer, None or str"); int64_t n = index_of(v); if (n < 0 || n > 0x10FFFF) raise(E_ValueError, "character mapping must be in range(0x110000)"); put_u8(o, (uint32_t)n); } } return str(o); });
    reg(K_BYTES, "decode", FN { if (a.n && a[0].is(K_BYTES)) if (auto& s = a[0].as<BytesObj>()->s; !s.empty() && ((a.n == 1 && !a.kw) || same_in_ascii(a)) && all_ascii(s)) return V(new StrObj(StrObj::Ascii{}, s.data(), s.size())); args_kw(a, 0, 2, "decode", {"encoding", "errors"}); text_args(a, "decode"); if (raw(a[0]).empty()) return str(""); return codec_decode(a[0], enc_arg(a, 1), err_arg(a, 2)); });
    reg(K_BYTES, "hex", FN { args_kw(a, 0, 2, "hex", {"sep", "bytes_per_sep"});
        auto& s = a[0].as<BytesObj>()->s; V sp = a.opt(1, "sep"), pv = a.opt(2, "bytes_per_sep"); if (pv.set() && as_int(pv).is(K_BIG)) raise(E_OverflowError, "Python int too large to convert to C int"); int64_t per = pv.set() ? c_int(pv) : 1;
        if (sp.set()) {
            if (len(sp) != 1) raise(E_ValueError, "sep must be length 1."); if (!uw(sp).is(K_STR) && (!uw(sp).is(K_BYTES) || sp.is(K_MEM) || uw(sp).as<BytesObj>()->mut)) raise(E_TypeError, "sep must be str or bytes."); const std::string& c = raw(uw(sp)); if (c[0] & 0x80) raise(E_ValueError, "sep must be ASCII.");
            std::string o; size_t n = s.size(), k = per < 0 ? 0 - (size_t)per : (size_t)per; for (size_t i = 0; i < n; ++i) { if (i && k && (per > 0 ? (n - i) % k == 0 : i % k == 0)) o += c; unsigned char x = s[i]; o += "0123456789abcdef"[x >> 4]; o += "0123456789abcdef"[x & 15]; } return str(std::move(o));
        }
        std::string o(s.size() * 2, 0); for (size_t i = 0; i < s.size(); ++i) { unsigned char c = s[i]; o[2 * i] = "0123456789abcdef"[c >> 4]; o[2 * i + 1] = "0123456789abcdef"[c & 15]; } return str(std::move(o)); }); reg(K_BYTES, "fromhex", FN { args_one(a, "fromhex");
        a.need(2, 2, "fromhex"); const std::string& h = str_arg(a[1], "fromhex", 0); std::string o; auto dig = [&](size_t i) { char c = i < h.size() ? h[i] : 0; return c >= '0' && c <= '9' ? c - '0' : (c | 32) >= 'a' && (c | 32) <= 'f' ? (c | 32) - 'a' + 10 : -1; };
        for (size_t i = 0; i < h.size(); ++i) { if (h[i] == ' ' || (h[i] >= 9 && h[i] <= 13)) continue; int x = dig(i), y = x < 0 ? 0 : dig(i + 1); if (x < 0 || y < 0) raise(E_ValueError, "non-hexadecimal number found in fromhex() arg at position " + std::to_string(u8len(h.substr(0, x < 0 ? i : i + 1)))); o += (char)(x << 4 | y); ++i; }
        return in_class(a, V(new BytesObj(o, cls_of(a)->subof(C_bytearray)))); });
    reg(K_BYTES, "append", FN { args_one(a, "append"); char c = byte_of(a[1]); a[0].as<BytesObj>()->resizing(); a[0].as<BytesObj>()->s += c; return V::Nil(); }); reg(K_BYTES, "extend", FN { args_one(a, "extend"); if (uw(a[1]).is(K_STR)) raise(E_TypeError, "expected iterable of integers; got: 'str'"); { static int im = intern("__iter__"), gi = intern("__getitem__"); if (uw(a[1]).t != OBJ || uw(a[1]).is(K_BIG) || (a[1].is(K_INST) && !a[1].as<InstObj>()->payload.set() && !is_buffer(a[1]) && !class_lookup(a[1], im) && !class_lookup(a[1], gi))) raise(E_TypeError, "can't extend bytearray with " + tname(a[1])); } std::string x; try { x = to_bytes(a[1], "byte"); } catch (PyExc& e) { if (exc_match(e.v, E_TypeError) && exc_str(e.v) == "cannot convert '" + tname(a[1]) + "' object to bytearray") raise(E_TypeError, "can't extend bytearray with " + tname(a[1])); throw; } if (!x.empty()) a[0].as<BytesObj>()->resizing(); a[0].as<BytesObj>()->s += x; return V::Nil(); });  reg(K_BYTES, "upper", FN { args_none(a, "upper"); std::string s = raw(a[0]); for (auto& c : s) if (c >= 'a' && c <= 'z') c ^= 32; return bytes_like(a[0], s); }); reg(K_BYTES, "lower", FN { args_none(a, "lower"); std::string s = raw(a[0]); for (auto& c : s) if (c >= 'A' && c <= 'Z') c ^= 32; return bytes_like(a[0], s); });
   
}
template <class C> static int64_t seq_index(const Args& a, C& v, const char* m) { static const char* W = "slice indices must be integers or have an __index__ method"; int64_t b = a.n > 2 ? clamp_of(a[2], W) : 0, e = a.n > 3 ? clamp_of(a[3], W) : INT64_MAX, n = (int64_t)v.size(); if (b < 0) b = std::max<int64_t>(0, b + n); if (e < 0) e += n; for (int64_t i = b; i < e && i < (int64_t)v.size(); ++i) { V x = v[i]; if (is_same(x, a[1]) || eq(x, a[1])) return i; } raise(E_ValueError, m[0] == '%' ? repr(a[1]) + (m + 1) : std::string(m)); }
static V dget(const Args& a, const char* n) { a.need(2, 3, n); V* p = a[0].as<DictObj>()->get(a[1]); return p ? *p : a.n > 2 ? a[2] : V::Nil(); }
static void init_coll() {
    reg(K_LIST, "append", FN { args_one(a, "append"); L(a[0]).push_back(a[1]); return V::Nil(); }); reg(K_LIST, "extend", FN { args_one(a, "extend"); if (a[1].is(K_LIST) || a[1].is(K_TUPLE)) { auto v = to_vec(a[1]); L(a[0]).insert(L(a[0]).end(), v.begin(), v.end()); } else { ForIter it(a[1]); V x; while (it.next(x)) L(a[0]).push_back(x); } return V::Nil(); });
    reg(K_LIST, "pop", FN { args_pos(a, 0, 1, "pop"); auto& l = L(a[0]); int64_t i = a.n > 1 ? index_of(a[1]) : -1, n = (int64_t)l.size(); if (!n) raise(E_IndexError, "pop from empty list"); if (i < 0) i += n; if (i < 0 || i >= n) raise(E_IndexError, "pop index out of range"); return cut1(l, i); });
    reg(K_LIST, "insert", FN { args_pos(a, 2, 2, "insert"); auto& l = L(a[0]); int64_t i = index_of(a[1]), n = (int64_t)l.size(); if (i < 0) i = std::max<int64_t>(0, i + n); if (i > n) i = n; put_in(l, i, a[2]); return V::Nil(); });
    reg(K_LIST, "remove", FN { args_one(a, "remove"); int64_t i = seq_index(a, L(a[0]), "list.remove(x): x not in list"); if (i >= (int64_t)L(a[0]).size()) return V::Nil(); V k = cut1(L(a[0]), i); return V::Nil(); }); reg(K_LIST, "clear", FN { args_none(a, "clear"); std::vector<V> o; o.swap(L(a[0])); return V::Nil(); }); reg(K_LIST, "reverse", FN { args_none(a, "reverse"); std::reverse(L(a[0]).begin(), L(a[0]).end()); return V::Nil(); }); reg(K_LIST, "copy", FN { args_none(a, "copy"); return list(L(a[0])); });
    reg(K_LIST, "sort", FN { args_kw(a, 0, 2, "sort", {"key", "reverse"}); if (a.n > 1) raise(E_TypeError, "sort() takes no positional arguments"); only_kw(a, "sort", {"key", "reverse"}); V r = a.kwget("reverse"); std::vector<V> v; v.swap(L(a[0])); try { sort_vec(v, a.kwget("key"), r.set() && truth(r)); } catch (...) { v.swap(L(a[0])); throw; } bool touched = L(a[0]).capacity() != 0; v.swap(L(a[0])); if (touched) raise(E_ValueError, "list modified during sort"); return V::Nil(); });
    reg(K_LIST, "index", FN { args_pos(a, 1, 3, "index"); return V::Int(seq_index(a, L(a[0]), "% is not in list")); }); reg(K_TUPLE, "index", FN { args_pos(a, 1, 3, "index"); return V::Int(seq_index(a, T(a[0]), "tuple.index(x): x not in tuple")); });
    for (Kind k : {K_LIST, K_TUPLE, K_RANGE}) reg(k, "count", FN { args_one(a, "count"); int64_t n = 0; if (a[0].is(K_RANGE) && is_int(a[1])) return V::Int(contains(a[0], a[1])); if (a[0].is(K_RANGE)) { ForIter it(a[0]); V x; while (it.next(x)) n += eq(x, a[1]); return V::Int(n); } auto all = [&](auto& v) { for (size_t i = 0; i < v.size(); ++i) { V x = v[i]; n += is_same(x, a[1]) || eq(x, a[1]); } }; if (a[0].is(K_LIST)) all(L(a[0])); else all(T(a[0])); return V::Int(n); }); reg(K_RANGE, "index", FN { args_one(a, "index"); if (is_int(a[1])) { auto r = a[0].as<RangeObj>(); if (!contains(a[0], a[1])) raise(E_ValueError, repr(a[1]) + " is not in range"); return fdiv(sub(pos(a[1]), r_start(r)), r_step(r)); } auto v = to_vec(a[0]); return V::Int(seq_index(a, v, "sequence.index(x): x not in sequence")); });
    reg(K_DICT, "get", FN { args_pos(a, 1, 2, "get"); return dget(a, "get"); }); reg(K_DICT, "setdefault", FN { args_pos(a, 1, 2, "setdefault"); auto o = a[0].as<DictObj>(); int64_t h = hash(a[1]), j = o->find(a[1], h); if (j >= 0) return o->es[j].v; V d = a.n > 2 ? a[2] : V::Nil(); o->add(a[1], d, h); return d; });
    reg(K_DICT, "pop", FN { args_pos(a, 1, 2, "pop"); V o; if (a[0].as<DictObj>()->live && a[0].as<DictObj>()->erase(a[1], &o)) return o; if (a.n > 2) return a[2]; raise_key(a[1]); }); reg(K_DICT, "popitem", FN { args_none(a, "popitem"); auto d = a[0].as<DictObj>(); if (!d->live) throw_exc(mkexc(E_KeyError, {str("popitem(): dictionary is empty")})); size_t i = d->es.size(); while (!d->es[--i].k.set()) {} V k = d->es[i].k, v = d->es[i].v; d->erase(k); return tuple({k, v}); });
    reg(K_DICT, "update", FN { if (a.n > 2) args_bad(Args{a.a, a.n, nullptr}, "update", 0, 1, 2); if (a.n > 1) merge_dict(a[0], a[1]); if (a.kw) for (auto& p : a.kw->v) a[0].as<DictObj>()->put(name_val(p.first), p.second); return V::Nil(); }); reg(K_DICT, "clear", FN { args_none(a, "clear"); a[0].as<DictObj>()->clear(); return V::Nil(); }); reg(K_DICT, "copy", FN { args_none(a, "copy"); V d = dict(); merge_dict(d, a[0]); return d; });
    reg(K_DICT, "keys", FN { args_none(a, "keys"); return V(new ViewObj(a[0], 0)); }); reg(K_DICT, "values", FN { args_none(a, "values"); return V(new ViewObj(a[0], 1)); }); reg(K_DICT, "items", FN { args_none(a, "items"); return V(new ViewObj(a[0], 2)); });
    reg(K_DICT, "fromkeys", FN { args_pos(a, 1, 2, "fromkeys"); auto c = cls_of(a); V d = c->builtin ? dict() : callv(V(c)); V x, v = a.n > 2 ? a[2] : V::Nil(); if (d.is(K_DICT) && a[1].is(K_SET)) { EACH_ENTRY(e, a[1].as<SetObj>()) d.as<DictObj>()->put(e.k, v, e.h); return d; } if (d.is(K_DICT) && a[1].is(K_DICT)) { for (auto& e : std::vector<DictObj::E>(a[1].as<DictObj>()->es)) if (e.k.set()) d.as<DictObj>()->put(e.k, v, e.h()); return d; } ForIter it(a[1]); while (it.next(x)) setitem(d, x, v); return d; });
#define FRZ if (a[0].as<SetObj>()->frozen) raise(E_AttributeError, "'frozenset' object has no such mutating method")
    reg(K_SET, "add", FN { args_one(a, "add"); FRZ; a[0].as<SetObj>()->add(a[1]); return V::Nil(); }); reg(K_SET, "discard", FN { args_one(a, "discard"); FRZ; a[0].as<SetObj>()->erase(a[1]); return V::Nil(); }); reg(K_SET, "remove", FN { args_one(a, "remove"); FRZ; if (!a[0].as<SetObj>()->erase(a[1])) raise_key(a[1]); return V::Nil(); });
    reg(K_SET, "pop", FN { args_none(a, "pop"); FRZ; auto s = a[0].as<SetObj>(); if (!s->used) throw_exc(mkexc(E_KeyError, {str("pop from an empty set")})); size_t m = s->tab.size() - 1, i = s->finger & m; while (!s->tab[i].k.set()) i = i + 1 > m ? 0 : i + 1; V k = std::move(s->tab[i].k); s->tab[i].k = V(); s->tab[i].h = -1; --s->used; s->finger = i + 1; return k; });
    reg(K_SET, "clear", FN { args_none(a, "clear"); FRZ; a[0].as<SetObj>()->clear(); return V::Nil(); }); reg(K_SET, "copy", FN { args_none(a, "copy"); return a[0].as<SetObj>()->frozen ? a[0] : copy_set(a[0], false); }); reg(K_SET, "update", FN { FRZ; for (int i = 1; i < a.n; ++i) set_update(a[0], a[i]); return V::Nil(); });
#define SETM(nm, op) reg(K_SET, nm, FN { V r = a[0]; for (int i = 1; i < a.n; ++i) r = set_op(op, r, a[i]); return a.n == 1 ? copy_set(r, r.as<SetObj>()->frozen) : r; })
    SETM("union", OR); SETM("intersection", AND); SETM("difference", SUB); reg(K_SET, "symmetric_difference", FN { args_one(a, "symmetric_difference"); return set_op(XOR, a[0], a[1]); });
#define SETU(nm, op) reg(K_SET, nm, FN { FRZ; V s = a[0]; for (int i = 1; i < a.n; ++i) iop(op, s, mkset(a[i], false)); return V::Nil(); })
    reg(K_SET, "intersection_update", FN { FRZ; V s = a[0], r = s; for (int i = 1; i < a.n; ++i) r = set_op(AND, r, a[i]); if (a.n > 1) iop(AND, s, r); return V::Nil(); }); reg(K_SET, "difference_update", FN { FRZ; for (int i = 1; i < a.n; ++i) { if (a[i].is(K_SET)) { iop(SUB, const_cast<V&>(a[0]), a[i]); continue; } ForIter it(a[i]); V x; while (it.next(x)) a[0].as<SetObj>()->erase(x); } return V::Nil(); }); reg(K_SET, "symmetric_difference_update", FN { FRZ; args_one(a, "symmetric_difference_update"); V s = a[0]; iop(XOR, s, mkset(a[1], false)); return V::Nil(); });
    reg(K_SET, "issubset", FN { args_one(a, "issubset"); if (a[1].is(K_SET)) return V::Bool(subset(a[0].as<SetObj>(), a[1].as<SetObj>())); V b = mkset(a[1], false); return V::Bool(subset(a[0].as<SetObj>(), b.as<SetObj>())); }); reg(K_SET, "issuperset", FN { args_one(a, "issuperset"); V b = mkset(a[1], false); return V::Bool(subset(b.as<SetObj>(), a[0].as<SetObj>())); }); reg(K_SET, "isdisjoint", FN { args_one(a, "isdisjoint"); ForIter it(a[1]); V x; while (it.next(x)) if (a[0].as<SetObj>()->has(x)) return V::Bool(false); return V::Bool(true); });
    for (Kind k : {K_FUNC, K_NATIVE, K_STATICM, K_CLASSM}) reg(k, "__get__", FN {
        a.need(2, 3, "__get__"); V owner = a.n > 2 ? a[2] : V::Nil(); if (a[1].none() && owner.none()) raise(E_TypeError, "__get__(None, None) is invalid");
        return a[0].is(K_CLASSM) || (a[0].is(K_NATIVE) && a[0].as<NativeObj>()->of_class) ? bind_attr(a[0], owner.none() ? type_of(a[1]) : owner) : a[1].none() && !a[0].is(K_STATICM) ? a[0] : bind_attr(a[0], a[1]); });
    reg(K_VIEW, "isdisjoint", FN { args_one(a, "isdisjoint"); ForIter it(a[1]); V x; while (it.next(x)) if (contains(a[0], x)) return V::Bool(false); return V::Bool(true); });
    for (auto c : {C_static, C_classm}) {                               // for the classes derived from them
        auto x = new NativeObj("__get__", FN {
            a.need(2, 3, "__get__"); V f = uw(a[0]), owner = a.n > 2 ? a[2] : V::Nil(); if (a[1].none() && owner.none()) raise(E_TypeError, "__get__(None, None) is invalid");
            return f.is(K_CLASSM) ? bind_attr(f, owner.none() ? type_of(a[1]) : owner) : bind_attr(f, a[1]); });
        x->meth = true; c->attrs.put(intern("__get__"), V(x)); if (c != C_static) continue;
        x = new NativeObj("__call__", FN { std::vector<V> b(a.a + 1, a.a + a.n); return call(uw(a[0]).as<WrapObj>()->fn, Args{b.data(), a.n - 1, a.kw}); }); x->meth = true; c->attrs.put(intern("__call__"), V(x));
    }
    init_proxy();
    // property: also in the class itself, for the classes derived from it
    reg(K_SUPER, "__get__", FN { auto s = a[0].as<SuperObj>(); return a.n < 2 || a[1].none() || !s->self.none() ? a[0] : super_bind(s->cls, a[1]); });
    reg(K_MEMBER, "__get__", FN { a.take(1, 3, ""); const V in = a.n > 1 ? a[1] : V(); if (a.n < 2) raise(E_TypeError, " expected at least 1 argument, got 0"); if (in.none()) { if (a.n < 3 || a[2].none()) raise(E_TypeError, "__get__(None, None) is invalid"); return a[0]; } return member_get(a[0], in); });
    reg(K_MEMBER, "__set__", FN { if (a.n != 3) raise(E_TypeError, " expected 2 arguments, got " + std::to_string(a.n - 1)); auto m = a[0].as<MemberObj>(); if (!a[1].is(K_INST) || !a[1].as<InstObj>()->c()->subof(m->cls.as<ClassObj>())) member_get(a[0], a[1]); if (is_getset(a[0])) setattr(a[1], m->id, a[2]); else a[1].as<InstObj>()->attrs.put_slot(m->id, a[2]); return V::Nil(); });
    reg(K_MEMBER, "__delete__", FN { if (a.n != 2) raise(E_TypeError, "expected 1 argument, got " + std::to_string(a.n - 1)); auto m = a[0].as<MemberObj>(); if (!a[1].is(K_INST) || !a[1].as<InstObj>()->c()->subof(m->cls.as<ClassObj>())) member_get(a[0], a[1]); if (!a[1].as<InstObj>()->attrs.erase(m->id)) raise(E_AttributeError, name_str(m->id)); return V::Nil(); });
    auto prop = [](const char* n, NF f) { reg(K_PROP, n, f); auto x = new NativeObj(n, f); x->meth = true; C_prop->attrs.put(intern(n), V(x)); };
#define PROP auto p = uw(a[0]).as<PropObj>()
    prop("__set_name__", FN { if (a.n != 3) raise(E_TypeError, "__set_name__() takes 2 positional arguments but " + std::to_string(a.n - 1) + " were given"); PROP; p->name = a[2]; return V::Nil(); });
    prop("__get__", FN { a.take(2, 3, "__get__"); PROP; if (a[1].none()) { if (a.n < 3 || a[2].none()) raise(E_TypeError, "__get__(None, None) is invalid"); return a[0]; } return bind_attr(V(p), a[1]); });
    prop("__set__", FN { a.need(3, 3, "__set__"); PROP; V f = p->set; if (!f.set() || f.none()) prop_error(p, a[1], "setter"); callv(f, a[1], a[2]); return V::Nil(); });
    prop("__delete__", FN { PROP; V f = p->del; if (!f.set() || f.none()) prop_error(p, a[1], "deleter"); callv(f, a[1]); return V::Nil(); });
    prop("getter", FN { return prop_with(a, 0); }); prop("setter", FN { return prop_with(a, 1); }); prop("deleter", FN { return prop_with(a, 2); });
    reg(K_ITER, "__length_hint__", FN { a.need(1, 1, "__length_hint__"); V r = uw(a[0]).as<IterObj>()->hint(); return r.set() ? r : V::Int(0); });
    reg(K_ITER, "__setstate__", FN { a.need(2, 2, "__setstate__"); uw(a[0]).as<IterObj>()->seek(a[1]); return V::Nil(); });
    reg(K_ITER, "__next__", FN { V o; if (iter_next(a[0], o)) return o; if (auto g = as_gen(a[0])) g->stop(); V r = a[0].is(K_ITER) ? a[0].as<IterObj>()->value() : V::Nil(); throw_exc(mkexc(E_StopIteration, r.none() ? std::vector<V>{} : std::vector<V>{r})); });
#define GEN if (V own; iter_own(a[0], name_of_gen, own)) return call(own, Args{a.a + 1, a.n - 1, a.kw}); auto g = as_gen(a[0]); if (!g) raise(E_AttributeError, "'" + tname(a[0]) + "' object has no such attribute")
    reg(K_ITER, "send", FN { static const int name_of_gen = intern("send"); GEN; a.need(2, 2, "send"); return g->send(a[1]); }); reg(K_ITER, "throw", FN { static const int name_of_gen = intern("throw"); GEN; if (a.n < 2 || a.n > 4) raise(E_TypeError, std::string("throw expected at ") + (a.n < 2 ? "least 1 argument" : "most 3 arguments") + ", got " + std::to_string(a.n - 1)); if (a.n > 2) warn_("DeprecationWarning", "the (type, exc, tb) signature of throw() is deprecated, use the single-arg signature instead."); if (a.n > 3 && !a[3].none() && tname(a[3]) != "traceback") raise(E_TypeError, "throw() third argument must be a traceback object"); return g->throw_(a[1], a.n > 2 ? a[2] : V()); }); reg(K_ITER, "close", FN { static const int name_of_gen = intern("close"); GEN; return g->close(); });
#define BA std::string& s = a[0].as<BytesObj>()->s; if (!a[0].as<BytesObj>()->mut) raise(E_AttributeError, "'bytes' object is immutable")
    reg(K_BYTES, "reverse", FN { args_none(a, "reverse"); BA; std::reverse(s.begin(), s.end()); return V::Nil(); }); reg(K_BYTES, "clear", FN { args_none(a, "clear"); BA; a[0].as<BytesObj>()->resizing(); s.clear(); return V::Nil(); }); reg(K_BYTES, "copy", FN { args_none(a, "copy"); BA; return V(new BytesObj(s, true)); });
    reg(K_BYTES, "pop", FN { args_pos(a, 0, 1, "pop"); BA; int64_t i = a.n > 1 ? index_of(a[1]) : -1; if (s.empty()) raise(E_IndexError, "pop from empty bytearray"); if (i < 0) i += s.size(); if (i < 0 || i >= (int64_t)s.size()) raise(E_IndexError, "pop index out of range"); a[0].as<BytesObj>()->resizing(); int c = (unsigned char)s[i]; s.erase(i, 1); return V::Int(c); });
    reg(K_BYTES, "insert", FN { args_pos(a, 2, 2, "insert"); BA; int64_t i = index_of(a[1]); char c = byte_of(a[2]); a[0].as<BytesObj>()->resizing(); int64_t n = s.size(); if (i < 0) i = std::max<int64_t>(0, i + n); s.insert(std::min(i, n), 1, c); return V::Nil(); });
    reg(K_BYTES, "remove", FN { args_one(a, "remove"); BA; size_t p = s.find(byte_of(a[1])); if (p == std::string::npos) raise(E_ValueError, "value not found in bytearray"); a[0].as<BytesObj>()->resizing(); s.erase(p, 1); return V::Nil(); });
    reg(K_BYTES, "translate", FN { args_kw(a, 1, 2, "translate", {"", "delete"}); V dv = a.opt(2, "delete"); std::string t = a[1].none() ? "" : buffer_of(a[1]), dl, o; if (!a[1].none() && t.size() != 256) raise(E_ValueError, "translation table must be 256 characters long"); if (dv.set()) dl = buffer_of(dv); for (unsigned char c : a[0].as<BytesObj>()->s) if (dl.find((char)c) == std::string::npos) o += t.empty() ? (char)c : t[c]; return V(new BytesObj(o, a[0].as<BytesObj>()->mut)); });
    reg(K_BYTES, "maketrans", FN { args_pos(a, 2, 2, "maketrans"); std::string f = buffer_of(a[a.n - 2]), t = buffer_of(a[a.n - 1]), r; if (f.size() != t.size()) raise(E_ValueError, "maketrans arguments must have same length"); for (int i = 0; i < 256; ++i) r += (char)i; for (size_t i = 0; i < f.size(); ++i) r[(unsigned char)f[i]] = t[i]; return bytes(r); });
    reg(K_NONOBJ, "from_bytes", FN { args_kw(a, 0, 3, "from_bytes", {"bytes", "byteorder", "signed"}); if (a.n > 3) raise(E_TypeError, "from_bytes() takes at most 2 positional arguments (" + std::to_string(a.n - 1) + " given)"); V o_ = a.opt(2, "byteorder"); str_named(o_, "from_bytes", "byteorder"); if (o_.set() && S(uw(o_)) != "big" && S(uw(o_)) != "little") raise(E_ValueError, "byteorder must be either 'little' or 'big'"); if (static int bm = intern("__bytes__"); a.n > 1 && ((is_int(uw(a[1])) && !(a[1].is(K_INST) && class_lookup(a[1], bm))) || (uw(a[1]).is(K_STR) && !(a[1].is(K_INST) && class_lookup(a[1], bm))))) raise(E_TypeError, "cannot convert '" + tname(a[1]) + "' object to bytes");                                     // called as int.from_bytes(b, order) or on an instance
        Args b{a.a + 1, a.n - 1, a.kw}; if (!b.n) raise(E_TypeError, "from_bytes() missing required argument 'bytes' (pos 1)"); V own; if (user_dunder(b[0], "__bytes__", own) && !uw(own).is(K_BYTES)) raise(E_TypeError, "__bytes__ returned non-bytes (type " + tname(own) + ")"); std::string d = to_bytes(own.set() ? own : b[0], "bytes"); V o = b.opt(1, "byteorder"), sg = b.kwget("signed"); bool big = !o.set() || S(o) == "big"; if (big) std::reverse(d.begin(), d.end());
        Big r; r.d.assign((d.size() + 3) / 4, 0); for (size_t i = 0; i < d.size(); ++i) r.d[i / 4] |= (uint32_t)(unsigned char)d[i] << (i % 4 * 8); while (!r.d.empty() && !r.d.back()) r.d.pop_back(); V v = from_big(r);
        if (sg.set() && truth(sg) && !d.empty() && (d.back() & 0x80)) v = sub(v, binop(LSH, V::Int(1), V::Int((int64_t)d.size() * 8))); return in_class(a, v); });
    reg(K_SLICE, "indices", FN { args_one(a, "indices"); static const char* W = "slice indices must be integers or None or have an __index__ method"; V big = as_int(a[1]); if (num_neg(big)) raise(E_ValueError, "length should not be negative"); auto sl = a[0].as<SliceObj>(); auto wide = [](const V& v) { return !v.none() && as_int(v, W).is(K_BIG); };
        if (big.is(K_BIG) || wide(sl->a) || wide(sl->b) || wide(sl->s)) {      // with numbers of any size
            V one = V::Int(1), sp = sl->s.none() ? one : as_int(sl->s, W); if (!truth(sp)) raise(E_ValueError, "slice step cannot be zero"); bool dn = num_neg(sp); V lo = V::Int(dn ? -1 : 0), hi = dn ? sub(big, one) : big; auto fit = [&](const V& v, const V& d) { if (v.none()) return d; V x = as_int(v, W); if (num_neg(x)) { x = add(x, big); return lt(x, lo) ? lo : x; } return gt(x, hi) ? hi : x; }; return tuple({fit(sl->a, dn ? hi : lo), fit(sl->b, dn ? lo : hi), sp});
        }
        int64_t n = index_of(big), st = sl->s.none() ? 1 : clamp_of(sl->s); if (!st) raise(E_ValueError, "slice step cannot be zero"); auto fx = [&](const V& v, int64_t d) { if (v.none()) return d; int64_t x = clamp_of(v), lo = st < 0 ? -1 : 0, hi = st < 0 ? n - 1 : n; if (x < 0) x += n; return std::min(std::max(x, lo), hi); }; return tuple({V::Int(fx(sl->a, st < 0 ? n - 1 : 0)), V::Int(fx(sl->b, st < 0 ? -1 : n)), V::Int(st)}); });
    reg(K_NONOBJ, "hex", FN { args_none(a, "hex"); double d = num(a[0]); if (std::isnan(d)) return str("nan"); if (std::isinf(d)) return str(d < 0 ? "-inf" : "inf"); if (d == 0) return str(std::signbit(d) ? "-0x0.0p+0" : "0x0.0p+0"); int e; double f = std::frexp(std::fabs(d), &e); int sh = std::max(-1021 - e, 0); if (std::fabs(d) < DBL_MIN) { f = std::ldexp(f, 1 - sh); e = -1022; f = std::ldexp(std::fabs(d), 1022); } else { f *= 2; --e; } std::string o = d < 0 ? "-0x" : "0x"; int g = (int)f; f -= g; o += (char)('0' + g); o += '.'; for (int i = 0; i < 13; ++i) { f *= 16; g = (int)f; f -= g; o += "0123456789abcdef"[g]; } return str(o + "p" + (e < 0 ? "-" : "+") + std::to_string(std::abs(e))); });
    reg(K_NONOBJ, "fromhex", FN { args_one(a, "fromhex");
        if (!uw(a[1]).is(K_STR)) raise(E_TypeError, "bad argument type for built-in operation"); std::string t = S(uw(a[1])); size_t b = t.find_first_not_of(" \t\n\r\f\v"), e = t.find_last_not_of(" \t\n\r\f\v"); t = b == std::string::npos ? "" : t.substr(b, e - b + 1); for (auto& c : t) c = (char)std::tolower((unsigned char)c);
        size_t p = !t.empty() && (t[0] == '-' || t[0] == '+'); std::string r = t.substr(p); bool word = r == "inf" || r == "infinity" || r == "nan"; if (!word && r.compare(0, 2, "0x") != 0) r = "0x" + r;       // hexadecimal also without 0x
        char* z; double d = std::strtod(r.c_str(), &z); if (*z || r.size() == 2 || t.find('\0') != std::string::npos || (!word && r.find_first_not_of("0123456789abcdefxp.+-") != std::string::npos)) raise(E_ValueError, "invalid hexadecimal floating-point string"); if (!word && std::isinf(d)) raise(E_OverflowError, "hexadecimal value too large to represent as a float"); return in_class(a, V::Flt(p && t[0] == '-' ? -d : d)); });
    reg(K_NONOBJ, "__getformat__", FN { args_one(a, "__getformat__"); str_arg(a[1], "__getformat__", 0); if (S(a[1]) != "double" && S(a[1]) != "float") raise(E_ValueError, "__getformat__() argument 1 must be 'double' or 'float'"); return str("IEEE, little-endian"); });
    reg(K_NONOBJ, "bit_length", FN { args_none(a, "bit_length"); return V::Int((int64_t)bbits(to_big(a[0]))); }); reg(K_BIG, "bit_length", FN { args_none(a, "bit_length"); return V::Int((int64_t)bbits(to_big(a[0]))); }); reg(K_NONOBJ, "is_integer", FN { args_none(a, "is_integer"); return V::Bool(a[0].t != FLOAT || (std::isfinite(a[0].f) && a[0].f == std::floor(a[0].f))); }); reg(K_NONOBJ, "conjugate", FN { args_none(a, "conjugate"); return a[0].t == BOOL ? V::Int(a[0].b) : a[0]; });
    NF bc = FN { args_none(a, "bit_count"); int64_t n = 0; for (auto w : to_big(a[0]).d) n += __builtin_popcount(w); return V::Int(n); }; reg(K_NONOBJ, "bit_count", bc); reg(K_BIG, "bit_count", bc);
    reg(K_NONOBJ, "as_integer_ratio", FN { args_none(a, "as_integer_ratio"); if (a[0].t != FLOAT) return tuple({pos(a[0]), V::Int(1)}); if (std::isnan(a[0].f)) raise(E_ValueError, "cannot convert NaN to integer ratio"); if (std::isinf(a[0].f)) raise(E_OverflowError, "cannot convert Infinity to integer ratio"); int e; double m = std::frexp(a[0].f, &e); while (m != std::floor(m)) { m *= 2; --e; } V n = int_from_double(m), d = V::Int(1); if (e > 0) n = binop(LSH, n, V::Int(e)); else d = binop(LSH, d, V::Int(-e)); return tuple({n, d}); });
    NF tb = FN { args_kw(a, 0, 3, "to_bytes", {"length", "byteorder", "signed"}); if (a.n > 3) raise(E_TypeError, "to_bytes() takes at most 2 positional arguments (" + std::to_string(a.n - 1) + " given)"); V nv = a.opt(1, "length"), ov = a.opt(2, "byteorder"); int64_t n = nv.set() ? index_of(nv) : 1; str_named(ov, "to_bytes", "byteorder"); bool big = !ov.set() || S(uw(ov)) == "big"; V sg = a.kwget("signed"); if (!big && S(uw(ov)) != "little") raise(E_ValueError, "byteorder must be either 'little' or 'big'"); if (n < 0) raise(E_ValueError, "length argument must be non-negative"); if (n > INT64_MAX / 64) raise(E_MemoryError); if (sg.set() && truth(sg)) { size_t bits = bbits(to_big(num_neg(a[0]) ? binop(SUB, neg(a[0]), V::Int(1)) : a[0])); if (truth(a[0]) && bits + 1 > (size_t)n * 8) raise(E_OverflowError, "int too big to convert"); } if (num_neg(a[0]) && !(sg.set() && truth(sg))) raise(E_OverflowError, "can't convert negative int to unsigned"); V m = binop(SUB, binop(LSH, V::Int(1), V::Int(8 * n)), V::Int(1)); if (!num_neg(a[0]) && gt(a[0], m)) raise(E_OverflowError, "int too big to convert"); Big b = to_big(binop(AND, a[0], m)); std::string s(n, '\0'); for (int64_t i = 0; i < n; ++i) if ((size_t)i / 4 < b.d.size()) s[big ? n - 1 - i : i] = (char)(b.d[i / 4] >> (i % 4 * 8)); return bytes(s); }; reg(K_NONOBJ, "to_bytes", tb); reg(K_BIG, "to_bytes", tb);
}
#include "rt_dunder.inc"
static bool plain_class(ClassObj* c) { for (auto k : c->mro) if (k->builtin && k != C_object) return false; return true; }        // nothing but classes of the program and object
static void slot_count(const Args& a, int n) { if (a.n - 1 != n) raise(E_TypeError, "expected " + std::to_string(n) + " argument" + (n == 1 ? "" : "s") + ", got " + std::to_string(a.n - 1)); }
static NF object_method(int id) {
    static std::unordered_map<int, NF>* m = nullptr;
    if (!m) { m = new std::unordered_map<int, NF>(); auto d = [&](const char* n, NF f) { (*m)[intern(n)] = f; };
        d("__init__", FN {
            if (a[0].is(K_INST) && (a.n > 1 || (a.kw && !a.kw->v.empty()))) if (auto c = a[0].as<InstObj>()->c(); plain_class(c)) { if (c->core().init) raise(E_TypeError, "object.__init__() takes exactly one argument (the instance to initialize)"); if (!c->core().neu) raise(E_TypeError, c->name + ".__init__() takes exactly one argument (the instance to initialize)"); }
            if (a[0].is(K_INST)) obj_init(a[0], Args{a.a + 1, a.n - 1, a.kw}); return V::Nil(); }); d("__init_subclass__", FN { if (a.kw && !a.kw->v.empty() && a.n && a[0].is(K_CLASS)) raise(E_TypeError, (a[0].as<ClassObj>()->qual.empty() ? a[0].as<ClassObj>()->name : a[0].as<ClassObj>()->qual) + ".__init_subclass__() takes no keyword arguments"); return V::Nil(); }); d("__reduce__", FN { return reduce_of(a[0], 0); });
        d("__reduce_ex__", FN { if (a.n != 2) raise(E_TypeError, "object.__reduce_ex__() takes exactly one argument (" + std::to_string(a.n - 1) + " given)"); static int id = intern("__reduce__"); if (a[0].is(K_INST)) if (const V *f = class_lookup(a[0], id), *own = C_object->attrs.get(id); f && (!own || f->o != own->o)) return call_unbound(*f, a[0]); return reduce_of(a[0], index_of(a[1])); });
        d("__getstate__", FN { need_reducer(); return callv(state_fn, a[0]); });
        d("__subclasshook__", FN { return NotImplemented; }); d("__instancecheck__", FN { a.need(2, 2, "__instancecheck__"); return V::Bool(issub(class_of(a[1]), a[0].as<ClassObj>())); }); d("__subclasscheck__", FN { a.need(2, 2, "__subclasscheck__"); if (!a[1].is(K_CLASS)) raise(E_TypeError, "issubclass() arg 1 must be a class"); return V::Bool(issub(a[1].as<ClassObj>(), a[0].as<ClassObj>())); });
        d("__new__", FN { if (!a.n) raise(E_TypeError, "object.__new__(): not enough arguments"); if ( !a[0].is(K_CLASS)) raise(E_TypeError, "object.__new__(X): X is not a type object (" + tname(a[0]) + ")"); auto c = a[0].as<ClassObj>();
            if ((a.n > 1 || (a.kw && !a.kw->v.empty())) && plain_class(c)) { if (c->core().neu) raise(E_TypeError, "object.__new__() takes exactly one argument (the type to instantiate)"); if (!c->core().init) raise(E_TypeError, c->name + "() takes no arguments"); } if (c->subof(C_type)) { AttrMap ns; if (a.n != 4) raise(E_TypeError, "type.__new__() takes exactly 3 arguments (" + std::to_string(a.n - 1) + " given)"); if (!uw(a[3]).is(K_DICT)) raise(E_TypeError, "type.__new__() argument 3 must be dict, not " + tname(a[3])); ns.set_dict(a[3]); return type_new(to_str(a[1]), to_vec(a[2]), ns, c == C_type ? V() : a[0], a.kw); } if (c->builtin && c->ctor && !c->is_exc && c != C_object && c->native != K_PROP && c->native != K_DEQUE) return c->ctor(Args{a.a + 1, a.n - 1, a.kw}); return obj_new(c, Args{a.a + 1, a.n - 1, a.kw}); });
        d("__setattr__", FN { raw_setattr(a[0], id_of(a[1]), a[2]); return V::Nil(); }); d("__getattribute__", FN { int id = id_of(a[1]); plain_get = a[0].is(K_INST) && a[0].as<InstObj>()->c()->own_get; if (a[0].t != OBJ) return getattr(a[0], id); BareOn b(a[0].o, id); return getattr(a[0], id); }); d("__delattr__", FN { raw_delattr(a[0], id_of(a[1])); return V::Nil(); });
        d("__eq__", FN { slot_count(a, 1); return is_same(a[0], a[1]) ? V::Bool(true) : NotImplemented; }); d("__ne__", FN { slot_count(a, 1); static int eqi = intern("__eq__"); if (a[0].is(K_INST)) if (const V *f = class_lookup(a[0], eqi), *own = C_object->attrs.get(eqi); f && (!own || f->o != own->o)) { V r = call_unbound(*f, a[0], a[1]); return is_same(r, NotImplemented) ? r : V::Bool(!truth(r)); } return is_same(a[0], a[1]) ? V::Bool(false) : NotImplemented; }); d("__hash__", FN { return V::Int((int64_t)((uintptr_t)a[0].o >> 4)); });
        d("__repr__", FN { slot_count(a, 0); if (a[0].is(K_CLASS)) return str(class_text(a[0].as<ClassObj>())); if (a[0].is(K_INST)) { auto i = a[0].as<InstObj>(); if (i->c()->is_exc) return str(i->c()->name + "(" + join_repr(T(i->payload)) + ")"); if (i->payload.set()) return str(repr(i->payload)); return str(object_text(i->c(), a[0])); } return str(repr(a[0])); });
        d("__str__", FN { slot_count(a, 0); return repr_v(a[0]); }); { auto x = new NativeObj("__str__", FN { a.need(1, 1, "__str__"); if (!is_exc_inst(a[0])) raise(E_TypeError, "descriptor '__str__' requires a 'BaseException' object but received a '" + tname(a[0]) + "'"); return str(exc_str(a[0])); }); x->meth = true; E_BaseException.as<ClassObj>()->attrs.put(intern("__str__"), V(x)); } d("__format__", FN { args_one(a, "__format__"); str_arg(a[1], "__format__", 0); if (!S(uw(a[1])).empty()) { std::string n = tname(a[0]); if (a[0].is(K_INST)) if (auto c = a[0].as<InstObj>()->c(); c->in_c && c->module.set()) n = to_str(c->module) + "." + c->name; raise(E_TypeError, "unsupported format string passed to " + n + ".__format__"); } return str(to_str(a[0])); });
        d("__call__", FN { if (a[0].is(K_CLASS)) return instantiate(a[0].as<ClassObj>(), Args{a.a + 1, a.n - 1, a.kw}); raise(E_TypeError, "object is not callable"); }); d("with_traceback", FN { a.need(2, 2, "with_traceback"); if (is_exc_inst(a[0])) exc_set(a[0], exc_ids().tb, a[1]); return a[0]; }); d("add_note", FN { static int nid = intern("__notes__"); if (!uw(a[1]).is(K_STR)) raise(E_TypeError, "note must be a str, not '" + tname(a[1]) + "'"); auto& at = a[0].as<InstObj>()->attrs; V* l = at.get(nid); if (!l) { at.put(nid, list({a[1]})); } else L(*l).push_back(a[1]); return V::Nil(); });
        #define CMPN(n) d(n, FN { slot_count(a, 1); return NotImplemented; })
        CMPN("__lt__"); CMPN("__le__"); CMPN("__gt__"); CMPN("__ge__"); d("__sizeof__", FN { return V::Int(size_of(a[0]).first); });
        #undef CMPN
        { auto x = new NativeObj("__setstate__", FN { a.need(2, 2, "__setstate__"); if (!a[1].none() && !uw(a[1]).is(K_DICT)) raise(E_TypeError, "state is not a dictionary"); if (!a[1].none()) for (auto& e : uw(a[1]).as<DictObj>()->es) if (e.k.set()) setattr(a[0], id_of(e.k), e.v); return V::Nil(); }); x->meth = true; E_BaseException.as<ClassObj>()->attrs.put(intern("__setstate__"), V(x)); }
        d("__dir__", FN { a.need(1, 1, "__dir__"); return dir_of(a[0]); }); d("__prepare__", FN { return dict(); }); d("mro", FN { std::vector<V> v; for (auto k : a[0].as<ClassObj>()->mro) v.push_back(V(k)); return list(v); }); d("__subclasses__", FN { std::vector<V> v; for (auto k : ClassObj::all()) for (auto& b : k->bases) if (b.o == a[0].o) { v.push_back(V(k)); break; } return list(v); });
    }
    auto it = m->find(id); return it == m->end() ? nullptr : it->second;
}

// ---------- native modules ----------
static std::string exe_path();
static std::string exc_name(ClassObj* c); static std::string exc_text(const V& v); static void show_error(const V& e); static void err_write(const std::string& s);
static V agen_hooks[2] = {V::Nil(), V::Nil()};     // sys.set_asyncgen_hooks
static V env_dict;                                // os.environ
static void sync_env();                           // gives the changes of os.environ to child processes
static V py_argv;
static void mset(const V& m, const char* n, const V& v) { m.as<ModuleObj>()->attrs.put(intern(n), v); }
static void mfn(const V& m, const char* n, NF f) { auto x = new NativeObj(n, f); x->mod = name_str(intern(m.as<ModuleObj>()->name)).c_str(); mset(m, n, V(x)); }
#define M1(nm, ex) mfn(m, nm, FN { a.need(1, 1, nm); double x = num(a[0]); double r = ex; if (std::isnan(r) && !std::isnan(x)) raise(E_ValueError, "math domain error"); if (std::isinf(r) && std::isfinite(x)) raise(E_OverflowError, "math range error"); return V::Flt(r); })
static V isqrt(const V& v0) { V v = as_int(v0); if (num_neg(v)) raise(E_ValueError, "isqrt() argument must be nonnegative"); if (!truth(v)) return V::Int(0); V x = binop(LSH, V::Int(1), V::Int((int64_t)(bbits(to_big(v)) + 1) / 2)); for (;;) { V y = fdiv(add(x, fdiv(v, x)), V::Int(2)); if (ge(y, x)) return x; x = y; } }
static V py_log(const V& v, double (*f)(double)) {        // integers too large for a float: the logarithm of the mantissa and of the power of two
    const V& u = uw(v); if (u.is(K_BIG) && num_neg(u)) raise(E_ValueError, "math domain error");
    if (u.is(K_BIG)) { Big b = to_big(u); int64_t bits = (int64_t)bbits(b); if (bits > 1023) {
        int64_t s = bits - 64; Big top = to_big(binop(RSH, u, V::Int(s))); if (truth(binop(AND, u, binop(SUB, binop(LSH, V::Int(1), V::Int(s)), V::Int(1))))) top.d[0] |= 1;
        int e; double m = std::frexp(bdbl(top), &e); if (bits + e - 64 <= 1024) { double x = std::ldexp(m, (int)(e + s)); if (std::isfinite(x)) return V::Flt(f(x)); }
        return V::Flt(f(m) + f(2.0) * (double)(e + s)); } }
    double x = num(v); if (x <= 0) raise(E_ValueError, "math domain error"); return V::Flt(f(x));
}
#define LOG(g) [](double x) -> double { return cm::g(x); }
// "name lo hi most" for each: how many arguments the functions of a module take (see bad_arity).
static void arity(const V& m, const char* spec) {
    std::istringstream in(spec); std::string n; int lo, hi, most;
    while (in >> n >> lo >> hi >> most) { const V* x = m.as<ModuleObj>()->attrs.get(intern(n)); if (!x || !x->is(K_NATIVE)) continue; auto f = x->as<NativeObj>(); f->lo = (int8_t)lo; f->hi = (int8_t)hi; f->most = (int8_t)most; }
}
static void builtin_arity() {
    for (const char* n : {"all", "any", "ascii", "bin", "hash", "hex", "id", "oct", "callable", "repr", "abs", "ord", "chr", "len"}) if (V f = builtins()[n]; f.is(K_NATIVE)) { auto g = f.as<NativeObj>(); g->lo = g->hi = g->most = 1; }
    struct { const char* n; int8_t lo, hi; } P[] = {{"format", 1, 2}, {"divmod", 2, 2}, {"isinstance", 2, 2}, {"issubclass", 2, 2}, {"hasattr", 2, 2}, {"setattr", 3, 3}, {"delattr", 2, 2}, {"getattr", 2, 3}, {"dir", 0, 1}, {"iter", 1, 2}};
    for (auto& x : P) if (V f = builtins()[x.n]; f.is(K_NATIVE)) { f.as<NativeObj>()->lo = x.lo; f.as<NativeObj>()->hi = x.hi; }
}
static V mod_math() {
    V m = new_module("math", {});
    mfn(m, "fma", FN { return V::Flt(std::fma(num(a[0]), num(a[1]), num(a[2]))); }); mfn(m, "nextafter", FN { only_kw(a, "nextafter", {"steps"}); return V::Flt(std::nextafter(num(a[0]), num(a[1]))); }); mfn(m, "remainder", FN { double x = num(a[0]), y = num(a[1]), r = std::remainder(x, y); if (std::isnan(r) && !std::isnan(x) && !std::isnan(y)) raise(E_ValueError, "math domain error"); return V::Flt(r); });
    mfn(m, "ulp", FN { double x = std::fabs(num(a[0])); if (!std::isfinite(x)) return V::Flt(x); double y = std::nextafter(x, INFINITY); return V::Flt(std::isinf(y) ? x - std::nextafter(x, 0.0) : y - x); });
    mfn(m, "sumprod", FN {                                              // exact dot product, rounded once, like CPython
        auto p = to_vec(a[0]), q = to_vec(a[1]); if (p.size() != q.size()) raise(E_ValueError, "Inputs are not the same length"); bool fl = false, other = false; for (auto* v : {&p, &q}) for (auto& x : *v) if (x.t == FLOAT) fl = true; else if (!is_int(x)) other = true;
        if (!fl || other) { V s = V::Int(0); for (size_t i = 0; i < p.size(); ++i) s = add(s, mul(p[i], q[i])); return s; }
        std::vector<V> t; for (size_t i = 0; i < p.size(); ++i) { double x = num(p[i]), y = num(q[i]), h = x * y; t.push_back(V::Flt(h)); if (std::isfinite(h)) t.push_back(V::Flt(std::fma(x, y, -h))); } static V fs = getattr(native_module("math"), intern("fsum")); return callv(fs, list(t)); }); mset(m, "pi", V::Flt(3.141592653589793)); mset(m, "e", V::Flt(2.718281828459045)); mset(m, "tau", V::Flt(6.283185307179586)); mset(m, "inf", V::Flt(INFINITY)); mset(m, "nan", V::Flt(NAN));
    mfn(m, "sqrt", FN { a.need(1, 1, "sqrt"); double x = num(a[0]); if (x < 0) raise(E_ValueError, "math domain error"); return V::Flt(std::sqrt(x)); });
    M1("sin", cm::sin(x)); M1("cos", cm::cos(x)); M1("tan", cm::tan(x)); M1("asin", cm::asin(x)); M1("acos", cm::acos(x)); M1("atan", cm::atan(x)); M1("sinh", cm::sinh(x)); M1("cosh", cm::cosh(x)); M1("tanh", cm::tanh(x)); M1("asinh", cm::asinh(x)); M1("acosh", cm::acosh(x)); M1("atanh", std::fabs(x) == 1 ? NAN : cm::atanh(x)); M1("exp", cm::exp(x)); M1("exp2", cm::exp2(x)); M1("expm1", cm::expm1(x)); mfn(m, "log1p", FN { a.need(1, 1, "log1p"); double x = num(a[0]); if (x <= -1) raise(E_ValueError, "math domain error"); return V::Flt(cm::log1p(x)); }); M1("fabs", std::fabs(x)); M1("degrees", x * (180.0 / 3.141592653589793)); M1("radians", x * (3.141592653589793 / 180.0)); M1("gamma", cm::gamma(x)); M1("lgamma", cm::lgamma(x)); M1("erf", cm::erf(x)); M1("erfc", cm::erfc(x)); M1("cbrt", cm::cbrt(x));
    mfn(m, "log", FN { a.need(1, 2, "log"); V r = py_log(a[0], LOG(log)); return a.n > 1 ? num_op(DIV, r, py_log(a[1], LOG(log))) : r; }); mfn(m, "log2", FN { a.need(1, 1, "log2"); return py_log(a[0], LOG(log2)); }); mfn(m, "log10", FN { a.need(1, 1, "log10"); return py_log(a[0], LOG(log10)); });
#define MR(nm, fn) mfn(m, nm, FN { a.need(1, 1, nm); const V& v = uw(a[0]); if (is_int(v)) return pos(v); V r; if (user_dunder(a[0], "__" nm "__", r)) return r; if (nm[0] == 't' && v.t != FLOAT) raise(E_TypeError, "type " + tname(a[0]) + " doesn't define __trunc__ method"); return int_from_double(fn(num(v))); })
    MR("floor", std::floor); MR("ceil", std::ceil); MR("trunc", std::trunc);
    mfn(m, "pow", FN { double x = num(a[0]), y = num(a[1]), r = cm::pow(x, y); if ((x == 0 && y < 0) || (std::isnan(r) && !std::isnan(x) && !std::isnan(y))) raise(E_ValueError, "math domain error"); if (std::isinf(r) && std::isfinite(x) && std::isfinite(y)) raise(E_OverflowError, "math range error"); return V::Flt(r); }); mfn(m, "atan2", FN { return V::Flt(cm::atan2(num(a[0]), num(a[1]))); }); mfn(m, "fmod", FN { if ((num(a[1]) == 0 && !std::isnan(num(a[0]))) || (std::isinf(num(a[0])) && !std::isnan(num(a[1])))) raise(E_ValueError, "math domain error"); return V::Flt(std::fmod(num(a[0]), num(a[1]))); }); mfn(m, "copysign", FN { return V::Flt(std::copysign(num(a[0]), num(a[1]))); });
    mfn(m, "hypot", FN { std::vector<double> v; for (int i = 0; i < a.n; ++i) v.push_back(num(a[i])); return V::Flt(cm::hypot_n(v)); }); mfn(m, "dist", FN { auto p = to_vec(a[0]), q = to_vec(a[1]); if (p.size() != q.size()) raise(E_ValueError, "both points must have the same number of dimensions"); std::vector<double> v; for (size_t i = 0; i < p.size(); ++i) v.push_back(num(p[i]) - num(q[i])); return V::Flt(cm::hypot_n(v)); });
    mfn(m, "isnan", FN { return V::Bool(std::isnan(num(a[0]))); }); mfn(m, "isinf", FN { return V::Bool(std::isinf(num(a[0]))); }); mfn(m, "isfinite", FN { return V::Bool(std::isfinite(num(a[0]))); });
    mfn(m, "isclose", FN { only_kw(a, "isclose", {"a", "b", "rel_tol", "abs_tol"}); const V p = a.opt(0, "a"), q = a.opt(1, "b"); if (!p.set() || !q.set()) raise(E_TypeError, std::string("isclose() missing required argument ") + (p.set() ? "'b' (pos 2)" : "'a' (pos 1)")); double x = num(p), y = num(q); V r = a.kwget("rel_tol"), t = a.kwget("abs_tol"); double rt = r.set() ? num(r) : 1e-9, at = t.set() ? num(t) : 0; if (rt < 0 || at < 0) raise(E_ValueError, "tolerances must be non-negative"); if (x == y) return V::Bool(true); if (std::isinf(x) || std::isinf(y)) return V::Bool(false); double d = std::fabs(x - y); return V::Bool(d <= std::fabs(rt * y) || d <= std::fabs(rt * x) || d <= at); });
    mfn(m, "gcd", FN { V r = V::Int(0); for (int i = 0; i < a.n; ++i) { const V w = as_int(a[i]); V x = num_neg(w) ? neg(w) : pos(w); while (truth(x)) { V t = mod(r, x); r = x; x = t; } } return r; }); mfn(m, "lcm", FN { V r = V::Int(1); for (int i = 0; i < a.n; ++i) { const V w = as_int(a[i]); V x = num_neg(w) ? neg(w) : pos(w); if (!truth(x)) { r = x; continue; } if (!truth(r)) continue; V p = r, q = x; while (truth(q)) { V t = mod(p, q); p = q; q = t; } r = mul(fdiv(r, p), x); } return r; });
    mfn(m, "isqrt", FN { return isqrt(a[0]); }); mfn(m, "factorial", FN { int64_t n = index_of(a[0]); if (n < 0) raise(E_ValueError, "factorial() not defined for negative values"); V r = V::Int(1); for (int64_t i = 2; i <= n; ++i) r = mul(r, V::Int(i)); return r; });
    mfn(m, "comb", FN {
        const V n = as_int(a[0]); V k = as_int(a[1]); if (num_neg(n)) raise(E_ValueError, "n must be a non-negative integer"); if (num_neg(k)) raise(E_ValueError, "k must be a non-negative integer");
        const V rest = sub(n, k); if (num_neg(rest)) return V::Int(0); if (compare(LT, rest, k).i) k = rest; if (k.t != INT) raise(E_OverflowError, "min(n - k, k) must not exceed 9223372036854775807");
        V r = V::Int(1); for (int64_t i = 0; i < k.i; ++i) r = fdiv(mul(r, sub(n, V::Int(i))), V::Int(i + 1)); return r; });
    mfn(m, "perm", FN {
        const V n = as_int(a[0]); if (a.n < 2 || a[1].none()) { static V fact = getattr(native_module("math"), intern("factorial")); return callv(fact, n); }
        const V k = as_int(a[1]); if (num_neg(n)) raise(E_ValueError, "n must be a non-negative integer"); if (num_neg(k)) raise(E_ValueError, "k must be a non-negative integer"); if (compare(LT, n, k).i) return V::Int(0); if (k.t != INT) raise(E_OverflowError, "k must not exceed 9223372036854775807");
        V r = V::Int(1); for (int64_t i = 0; i < k.i; ++i) r = mul(r, sub(n, V::Int(i))); return r; });
    mfn(m, "prod", FN { a.need(1, 1, "prod"); only_kw(a, "prod", {"start"}); V r = a.kwget("start"); if (!r.set()) r = V::Int(1); ForIter it(a[0]); V x; while (it.next(x)) r = mul(r, x); return r; }); mfn(m, "modf", FN { double i, f = std::copysign(std::modf(num(a[0]), &i), num(a[0])); return tuple({V::Flt(f), V::Flt(i)}); }); mfn(m, "frexp", FN { int e; double f = std::frexp(num(a[0]), &e); return tuple({V::Flt(f), V::Int(e)}); }); mfn(m, "ldexp", FN { if (!is_int(uw(a[1]))) raise(E_TypeError, "Expected an int as second argument to ldexp."); double x = num(a[0]); const V e = as_int(a[1]); int64_t n = e.t == INT ? e.i : num_neg(e) ? INT64_MIN : INT64_MAX; double r = std::ldexp(x, (int)std::clamp<int64_t>(n, -100000, 100000)); if (std::isinf(r) && std::isfinite(x)) raise(E_OverflowError, "math range error"); return V::Flt(r); });
    mfn(m, "fsum", FN { std::vector<double> p; ForIter it(a[0]); V v; while (it.next(v)) { double x = num(v); size_t i = 0; for (double y : p) { if (std::fabs(x) < std::fabs(y)) std::swap(x, y); double hi = x + y, lo = y - (hi - x); if (lo != 0) p[i++] = lo; x = hi; } p.resize(i); p.push_back(x); } double hi = 0; size_t n = p.size(); if (n) { hi = p[--n]; double lo = 0; while (n > 0) { double x = hi, y = p[--n]; hi = x + y; double yr = hi - x; lo = y - yr; if (lo != 0) break; } if (n > 0 && ((lo < 0 && p[n - 1] < 0) || (lo > 0 && p[n - 1] > 0))) { double y = lo * 2, x = hi + y; if (y == x - hi) hi = x; } } return V::Flt(hi); });
    arity(m, "acos 1 1 1 acosh 1 1 1 asin 1 1 1 asinh 1 1 1 atan 1 1 1 atanh 1 1 1 cbrt 1 1 1 ceil 1 1 1 cos 1 1 1 cosh 1 1 1 degrees 1 1 1 erf 1 1 1 erfc 1 1 1 exp 1 1 1 exp2 1 1 1 expm1 1 1 1 fabs 1 1 1 factorial 1 1 1 floor 1 1 1 frexp 1 1 1 fsum 1 1 1 gamma 1 1 1 isfinite 1 1 1 isinf 1 1 1 isnan 1 1 1 isqrt 1 1 1 lgamma 1 1 1 log10 1 1 1 log1p 1 1 1 log2 1 1 1 modf 1 1 1 radians 1 1 1 sin 1 1 1 sinh 1 1 1 sqrt 1 1 1 tan 1 1 1 tanh 1 1 1 trunc 1 1 1 ulp 1 1 1 atan2 2 2 0 comb 2 2 0 copysign 2 2 0 dist 2 2 0 fmod 2 2 0 ldexp 2 2 0 pow 2 2 0 remainder 2 2 0 sumprod 2 2 0 fma 3 3 0 perm 1 2 0 nextafter 2 2 3 prod 1 1 2 log 1 2 0 gcd 0 127 0 lcm 0 127 0 hypot 0 127 0");
    return m;
}
static V find_module(const std::string& n);
static V& modules() { static V* d = new V(dict()); return *d; }
static void add_module(const V& m) { modules().as<DictObj>()->put(str(m.as<ModuleObj>()->name), m); }
void forget_module(const V& m) { V keep, was = modules(); const V n = str(m.as<ModuleObj>()->name); V* p = was.as<DictObj>()->get(n); if (p && p->is(K_MODULE) && p->o == m.o) was.as<DictObj>()->erase(n, &keep); }      // its import failed: the next one tries again
void add_module(const V& m, int file, bool in_c) {
    auto& v = file_modules(); size_t f = (size_t)(file >> LINE_BITS); if (v.size() <= f) v.resize(f + 1); v[f] = {m, in_c}; add_module(m);
    if (auto x = m.as<ModuleObj>(); x->name == "__main__" && main_name != x->name) { x->name = main_name; add_module(m); }      // both names, as in CPython
}
void bind_submodule(const V& m) {
    const std::string& n = m.as<ModuleObj>()->name; size_t i = n.rfind('.'); V* p = i == std::string::npos ? nullptr : modules().as<DictObj>()->get(str(n.substr(0, i))); if (!p) return; V parent = *p; V* own = modules().as<DictObj>()->get(str(n)); setattr(parent, intern(n.substr(i + 1)), own ? V(*own) : m);      // a module can put something else in its place
}
const V& (*main_entry)() = nullptr;
bool mp_child() { auto& v = L(py_argv); if (v.size() < 3 || !v[1].is(K_STR) || S(v[1]).rfind("--multiprocessing-", 0) != 0) return false; std::strcpy(main_name, "__mp_main__"); return true; }
void star_rest(const V& m, const V& to) {
    static int al = intern("__all__"); V a, x, y; bool all = try_getattr(m, al, a);
    for (auto& k : to_vec(all ? a : getattr(m, intern("__dict__")))) {
        if (!uw(k).is(K_STR) || (!all && !S(uw(k)).empty() && S(uw(k))[0] == '_')) continue; int id = intern(S(uw(k)));
        if (try_getattr(m, id, x) && !(try_getattr(to, id, y) && y.t == x.t && y.i == x.i)) setattr(to, id, x);
    }
}
bool star_has(const V& m, int id) { static int al = intern("__all__"); V a; std::string n = name_str(id); return try_getattr(m, al, a) ? contains(a, str(n)) : n[0] != '_'; }
void halt(int id) {                                     // sys.modules["name"] = None: that import fails
    auto d = modules().as<DictObj>(); auto off = [&](const V& k) { V* p = d->get(k); return p && p->none(); }; static int nm = intern("name"); const std::string& n = name_str(id);
    if (off(name_val(id))) { V e = mkexc(E_ModuleNotFoundError, {str("import of " + n + " halted; None in sys.modules")}); exc_put(e, nm, name_val(id)); throw_exc(e); }
    for (size_t i = n.find('.'); i != std::string::npos; i = n.find('.', i + 1)) if (std::string a = n.substr(0, i); off(str(a))) no_module(n.substr(0, n.find('.', i + 1)).c_str(), ("; '" + a + "' is not a package").c_str());
}
V imported(const V& m) { V* p = modules().as<DictObj>()->get(str(m.as<ModuleObj>()->name)); return p ? V(*p) : m; }      // `import m`
bool from_replaced(const V& m, int id, V& out) { V* p = modules().as<DictObj>()->get(str(m.as<ModuleObj>()->name)); return p && p->o != m.o && try_getattr(V(*p), id, out); }

static int py_ver[3] = {3, 12, 0};
bool shows_docs = false;
void python_version(int a, int b, int c) { py_ver[0] = a; py_ver[1] = b; py_ver[2] = c; }
static int64_t switch_us = 5000;
static V record(const char* name, std::vector<std::pair<const char*, V>> fields) {      // tuple with named fields, such as sys.version_info
    static std::map<std::string, V> made; V& cls = made[name];
    if (!cls.set()) {
        auto rp = new NativeObj("__repr__", FN { auto o = uw(a[0]).is(K_TUPLE) && a[0].is(K_INST) ? a[0].as<InstObj>() : nullptr; if (!o) raise(E_TypeError, "a record is needed"); auto c = o->cls.as<ClassObj>();
            std::string r = (S(c->module) == "sys" ? "sys." : "") + c->name + "("; size_t i = 0, n = (size_t)len(o->payload); for (auto& e : o->attrs) { if (i == n) break; r += (i++ ? ", " : "") + name_str(e.id()) + "=" + repr(e.v); } return str(r + ")"); }); rp->meth = true;
        auto sa = new NativeObj("__setattr__", FN { a.need(3, 3, "__setattr__"); raise(E_AttributeError, "readonly attribute"); return V::Nil(); }); sa->meth = true;
        AttrMap ns; ns.put(intern("__repr__"), V(rp)); ns.put(intern("__setattr__"), V(sa)); ns.put(intern("__module__"), str(std::strcmp(name, "asyncgen_hooks") ? "sys" : "builtins")); 
        if (std::string n = name; n == "flags" || n == "version_info" || n == "getwindowsversion") { static std::string all[3]; std::string& t = all[n == "flags" ? 0 : n == "version_info" ? 1 : 2]; t = n; NF no[] = {FN { raise(E_TypeError, "cannot create 'sys.flags' instances"); return V(); }, FN { raise(E_TypeError, "cannot create 'sys.version_info' instances"); return V(); }, FN { raise(E_TypeError, "cannot create 'sys.getwindowsversion' instances"); return V(); }}; ns.put(intern("__new__"), V(new NativeObj("__new__", no[&t - all]))); }
        else {
            std::vector<V> names; for (auto& f : fields) names.push_back(str(f.first)); ns.put(intern(" fields"), tuple(names));
            ns.put(intern("__new__"), V(new NativeObj("__new__", FN {
                V q[2]; clinic(Args{a.a + 1, a.n - 1, a.kw}, "structseq", {"sequence", "dict"}, 1, q); auto c = a[0].as<ClassObj>(); static int fs = intern(" fields"); auto& names = T(*c->lookup(fs)); std::vector<V> v = to_vec(q[0]); std::string full = (S(c->module) == "sys" ? "sys." : "") + c->name;
                if (v.size() != names.size()) raise(E_TypeError, full + "() takes a " + std::to_string(names.size()) + "-sequence (" + std::to_string(v.size()) + "-sequence given)");
                auto o = new InstObj; V r(o); o->cls = a[0]; for (size_t i = 0; i < v.size(); ++i) o->attrs.put(intern(S(names[i])), v[i]); o->payload = tuple(std::move(v)); return r; })));
        }
        cls = make_class(name, {V(C_tuple)}, ns, nullptr, KW()); }
    auto o = new InstObj; V r(o); o->cls = cls; std::vector<V> v; for (auto& f : fields) { o->attrs.put(intern(f.first), f.second); v.push_back(f.second); }
    o->payload = tuple(std::move(v)); return r;
}
static V builtin_names_of() {      // sorted; the set also has those of the other system
    std::vector<std::string> n; for (auto& x : builtin_modules()) if (x.find("posix") == std::string::npos || !WINERR) n.push_back(x);
    std::sort(n.begin(), n.end()); std::vector<V> v; for (auto& x : n) v.push_back(str(x)); return tuple(v);
}
static V stdlib_names() {
    std::vector<V> v; std::istringstream in(
        "__future__ _abc _aix_support _android_support _apple_support _ast _asyncio _bisect _blake2 _bz2 _codecs _codecs_cn _codecs_hk _codecs_iso2022 _codecs_jp _codecs_kr "
        "_codecs_tw _collections _collections_abc _colorize _compat_pickle _compression _contextvars _csv _ctypes _curses _curses_panel _datetime _dbm _decimal _elementtree "
        "_frozen_importlib _frozen_importlib_external _functools _gdbm _hashlib _heapq _imp _interpchannels _interpqueues _interpreters _io _ios_support _json _locale _lsprof "
        "_lzma _markupbase _md5 _multibytecodec _multiprocessing _opcode _opcode_metadata _operator _osx_support _overlapped _pickle _posixshmem _posixsubprocess _py_abc "
        "_pydatetime _pydecimal _pyio _pylong _pyrepl _queue _random _scproxy _sha1 _sha2 _sha3 _signal _sitebuiltins _socket _sqlite3 _sre _ssl _stat _statistics _string "
        "_strptime _struct _suggestions _symtable _sysconfig _thread _threading_local _tkinter _tokenize _tracemalloc _typing _uuid _warnings _weakref _weakrefset _winapi _wmi "
        "_zoneinfo abc antigravity argparse array ast asyncio atexit base64 bdb binascii bisect builtins bz2 cProfile calendar cmath cmd code codecs codeop collections colorsys "
        "compileall concurrent configparser contextlib contextvars copy copyreg csv ctypes curses dataclasses datetime dbm decimal difflib dis doctest email encodings ensurepip "
        "enum errno faulthandler fcntl filecmp fileinput fnmatch fractions ftplib functools gc genericpath getopt getpass gettext glob graphlib grp gzip hashlib heapq hmac html "
        "http idlelib imaplib importlib inspect io ipaddress itertools json keyword linecache locale logging lzma mailbox marshal math mimetypes mmap modulefinder msvcrt "
        "multiprocessing netrc nt ntpath nturl2path numbers opcode operator optparse os pathlib pdb pickle pickletools pkgutil platform plistlib poplib posix posixpath pprint "
        "profile pstats pty pwd py_compile pyclbr pydoc pydoc_data pyexpat queue quopri random re readline reprlib resource rlcompleter runpy sched secrets select selectors shelve "
        "shlex shutil signal site smtplib socket socketserver sqlite3 sre_compile sre_constants sre_parse ssl stat statistics string stringprep struct subprocess symtable sys "
        "sysconfig syslog tabnanny tarfile tempfile termios textwrap this threading time timeit tkinter token tokenize tomllib trace traceback tracemalloc tty turtle turtledemo "
        "types typing unicodedata unittest urllib uuid venv warnings wave weakref webbrowser winreg winsound wsgiref xml xmlrpc zipapp zipfile zipimport zlib zoneinfo ");
    for (std::string x; in >> x;) v.push_back(str(x)); V s = callv(V(C_frozenset), list(v)); return s;
}
static V mod_sys() {
    V m = new_module("sys", {});
    { mset(m, "hash_info", record("hash_info", {{"width", V::Int(64)}, {"modulus", V::Int(((int64_t)1 << 61) - 1)}, {"inf", V::Int(314159)}, {"nan", V::Int(0)}, {"imag", V::Int(1000003)}, {"algorithm", str("siphash13")}, {"hash_bits", V::Int(64)}, {"seed_bits", V::Int(128)}, {"cutoff", V::Int(0)}}));
      mset(m, "float_info", record("float_info", {{"max", V::Flt(DBL_MAX)}, {"max_exp", V::Int(1024)}, {"max_10_exp", V::Int(308)}, {"min", V::Flt(DBL_MIN)}, {"min_exp", V::Int(-1021)}, {"min_10_exp", V::Int(-307)}, {"dig", V::Int(15)}, {"mant_dig", V::Int(53)}, {"epsilon", V::Flt(DBL_EPSILON)}, {"radix", V::Int(2)}, {"rounds", V::Int(1)}}));
      { V z = V::Int(0), no = V::Bool(false); mset(m, "flags", record("flags", {{"debug", z}, {"inspect", z}, {"interactive", z}, {"optimize", z}, {"dont_write_bytecode", z}, {"no_user_site", z}, {"no_site", z}, {"ignore_environment", z}, {"verbose", z}, {"bytes_warning", z}, {"quiet", z}, {"hash_randomization", V::Int(1)}, {"isolated", z}, {"dev_mode", no}, {"utf8_mode", z}, {"warn_default_encoding", z}, {"safe_path", no}, {"int_max_str_digits", V::Int(4300)}})); }
      V i = new_module("implementation", {}); mset(i, "name", str("viper")); mset(i, "cache_tag", V::Nil()); mset(m, "implementation", i); mset(m, "warnoptions", list({})); mfn(m, "excepthook", FN { if (a.n != 3) raise(E_TypeError, "excepthook expected 3 arguments, got " + std::to_string(a.n)); std::fflush(stdout); if (!is_exc_inst(a[1])) { err_write("TypeError: print_exception(): Exception expected for value, " + tname(a[1]) + " found\n"); return V::Nil(); } if (is_exc_inst(a[1]) && ex(a[1])->tb.empty() && !a[2].none()) exc_set(a[1], exc_ids().tb, a[2]); show_error(a[1]); return V::Nil(); }); { V h = getattr(m, intern("excepthook")); mset(m, "__excepthook__", h); } mset(m, "executable", str(exe_path())); mset(m, "_xoptions", dict()); mset(m, "maxunicode", V::Int(0x10ffff)); mset(m, "prefix", str("")); mset(m, "stdlib_module_names", stdlib_names());
      NF u = FN { return str("utf-8"); }; mfn(m, "getfilesystemencoding", u); mfn(m, "getdefaultencoding", u); mfn(m, "getfilesystemencodeerrors", FN { return str("strict"); }); static auto* hooks = new std::vector<V>;             // called for the events that translated code raises, not for those of the runtime
      mfn(m, "audit", FN { if (!a.n) raise(E_TypeError, "audit() missing 1 required positional argument: 'event'"); if (!uw(a[0]).is(K_STR)) raise(E_TypeError, "expected str for argument 'event', not " + tname(a[0])); if (hooks->empty()) return V::Nil();
        std::vector<V> x; for (int i = 1; i < a.n; ++i) x.push_back(a[i]); V t = tuple(std::move(x)); for (size_t i = 0; i < hooks->size(); ++i) { V h = (*hooks)[i]; callv(h, a[0], t); } return V::Nil(); });
      mfn(m, "addaudithook", FN { a.need(1, 1, "addaudithook"); V f = a[0]; try { for (size_t i = 0; i < hooks->size(); ++i) { V h = (*hooks)[i]; callv(h, str("sys.addaudithook"), tuple({})); } } catch (PyExc& e) { if (!exc_match(e.v, E_Exception)) throw; return V::Nil(); } hooks->push_back(f); return V::Nil(); }); mfn(m, "is_finalizing", FN { return V::Bool(false); }); } mset(m, "argv", py_argv); mset(m, "maxsize", V::Int(INT64_MAX)); mset(m, "stdout", py_stdout); mset(m, "stderr", py_stderr); mset(m, "stdin", py_stdin); mset(m, "__stdout__", py_stdout); mset(m, "__stderr__", py_stderr); mset(m, "__stdin__", py_stdin); mset(m, "version", str(std::to_string(py_ver[0]) + "." + std::to_string(py_ver[1]) + "." + std::to_string(py_ver[2]) + " (Viper) [C++]")); mset(m, "version_info", record("version_info", {{"major", V::Int(py_ver[0])}, {"minor", V::Int(py_ver[1])}, {"micro", V::Int(py_ver[2])}, {"releaselevel", str("final")}, {"serial", V::Int(0)}})); { static int im = intern("implementation"), vi = intern("version_info"); V i = getattr(m, im); mset(i, "version", getattr(m, vi)); mset(i, "hexversion", V::Int(py_ver[0] << 24 | py_ver[1] << 16 | py_ver[2] << 8 | 0xf0)); }
#ifdef _WIN32
    mfn(m, "getwindowsversion", FN {
        OSVERSIONINFOEXW v{}; v.dwOSVersionInfoSize = sizeof v;          // GetVersionEx reports an old version to programs without a manifest
        auto get = (LONG(WINAPI*)(OSVERSIONINFOEXW*))(void*)GetProcAddress(GetModuleHandleW(L"ntdll.dll"), "RtlGetVersion"); if (get) get(&v);
        V a1 = V::Int(v.dwMajorVersion), b = V::Int(v.dwMinorVersion), c = V::Int(v.dwBuildNumber);
        V r = record("getwindowsversion", {{"major", a1}, {"minor", b}, {"build", c}, {"platform", V::Int(v.dwPlatformId)}, {"service_pack", str("")}});
        auto& t = r.as<InstObj>()->attrs; t.put(intern("service_pack_major"), V::Int(v.wServicePackMajor)); t.put(intern("service_pack_minor"), V::Int(v.wServicePackMinor));
        t.put(intern("suite_mask"), V::Int(v.wSuiteMask)); t.put(intern("product_type"), V::Int(v.wProductType)); t.put(intern("platform_version"), tuple({a1, b, c})); return r; });
#endif
    mfn(m, "get_int_max_str_digits", FN { return V::Int(max_digits); });
    mfn(m, "set_int_max_str_digits", FN { int64_t n = index_of(a.n ? a[0] : a.kwget("maxdigits")); if (n && n < 640) raise(E_ValueError, "maxdigits must be 0 or larger than 640"); max_digits = n; return V::Nil(); });
    mfn(m, "getswitchinterval", FN { a.need(0, 0, "sys.getswitchinterval"); return V::Flt(1e-6 * (double)switch_us); }); mfn(m, "setswitchinterval", FN { a.need(1, 1, "sys.setswitchinterval"); double d = num(uw(a[0])); if (!(d > 0)) raise(E_ValueError, "switch interval must be strictly positive"); switch_us = (int64_t)(d * 1e6); return V::Nil(); });
    mfn(m, "_is_gil_enabled", FN { return V::Bool(true); }); mfn(m, "_is_interned", FN { return V::Bool(false); }); mfn(m, "getallocatedblocks", FN { return V::Int(0); }); 
    mfn(m, "_getframemodulename", FN { return V::Nil(); }); mfn(m, "displayhook", FN { a.need(1, 1, "displayhook"); if (a[0].none()) return V::Nil(); static int us = intern("_"); V b = native_module("builtins"); setattr(b, us, V::Nil()); callv(bi("print"), str(repr(a[0]))); setattr(b, us, a[0]); return V::Nil(); }); mset(m, "__displayhook__", getattr(m, intern("displayhook")));
    mfn(m, "unraisablehook", FN { a.need(1, 1, "unraisablehook"); std::fflush(stdout); static int et = intern("exc_type"), ev = intern("exc_value"), em = intern("err_msg"), ob = intern("object"); V m = getattr(a[0], em), o = getattr(a[0], ob), e = getattr(a[0], ev); std::string head = m.none() ? "Exception ignored in" : to_str(m);
        if (!o.none()) { std::string r; try { r = repr(o); } catch (PyExc&) { r = "<object repr() failed>"; } err_write(head + ": " + r + "\n"); } else if (!m.none()) err_write(head + ":\n"); if (is_exc_inst(e)) { V t = V::Nil(), c = ex(e)->cause, x = ex(e)->ctx; ex(e)->cause = ex(e)->ctx = V(); show_error(e); ex(e)->cause = c; ex(e)->ctx = x; } else err_write(exc_name(getattr(a[0], et).as<ClassObj>()) + "\n"); return V::Nil(); }); mset(m, "__unraisablehook__", getattr(m, intern("unraisablehook")));
    mset(m, "pycache_prefix", V::Nil()); mset(m, "orig_argv", py_argv); mset(m, "builtin_module_names", builtin_names_of()); mset(m, "_git", tuple({str("CPython"), str(""), str("")})); mset(m, "_framework", str("")); mset(m, "_home", V::Nil()); mset(m, "_base_executable", str(""));
#ifndef _WIN32
    mset(m, "platlibdir", str("lib")); mset(m, "abiflags", str(""));
#else
    mset(m, "platlibdir", str("DLLs")); mset(m, "_vpath", str("")); mset(m, "winver", str(std::to_string(py_ver[0]) + "." + std::to_string(py_ver[1])));
#endif
    mset(m, "byteorder", str("little")); mset(m, "path", list({})); mset(m, "modules", modules());
#ifdef _WIN32
    mset(m, "platform", str("win32"));
#elif defined(__APPLE__)
    mset(m, "platform", str("darwin"));
#else
    mset(m, "platform", str("linux"));
#endif
    mfn(m, "get_coroutine_origin_tracking_depth", FN { return V::Int(origin_depth); });      // kept for asyncio's debug mode; cr_origin stays None
    mfn(m, "set_coroutine_origin_tracking_depth", FN { int64_t n = index_of(a.n ? a[0] : a.kwget("depth")); if (n < 0) raise(E_ValueError, "depth must be >= 0"); origin_depth = n; return V::Nil(); });
    mfn(m, "_clear_type_cache", FN { return V::Nil(); }); mfn(m, "_clear_internal_caches", FN { return V::Nil(); }); mfn(m, "is_stack_trampoline_active", FN { return V::Bool(false); });
    mfn(m, "activate_stack_trampoline", FN { raise(E_ValueError, "perf trampoline not available"); }); mfn(m, "deactivate_stack_trampoline", FN { return V::Nil(); });
    mfn(m, "call_tracing", FN { a.need(2, 2, "call_tracing"); std::vector<V> v = to_vec(a[1]); return call(a[0], Args{v.data(), (int)v.size()}); });
    mfn(m, "breakpointhook", FN { V os, v; if (V* p = modules().as<DictObj>()->get(str("os"))) os = *p; if (os.is(K_MODULE)) v = callm(getattr(os, intern("environ")), intern("get"), str("PYTHONBREAKPOINT")); const char* e = os.set() ? nullptr : std::getenv("PYTHONBREAKPOINT"); if (v.is(K_STR) ? S(v) == "0" : e && !std::strcmp(e, "0")) return V::Nil(); raise(E_RuntimeError, "there is no debugger in a compiled program: sys.breakpointhook can be replaced, and PYTHONBREAKPOINT=0 ignores breakpoint()"); });
    mset(m, "__breakpointhook__", getattr(m, intern("breakpointhook")));
    {
#ifdef _WIN32
      constexpr bool on_windows = true; V lib = V::Nil();
#else
      constexpr bool on_windows = false;
      V lib = V::Nil(); char lv[64]; if (size_t k = confstr(_CS_GNU_LIBPTHREAD_VERSION, lv, sizeof lv); k > 1 && k <= sizeof lv) lib = str(lv);
#endif
      mset(m, "thread_info", record("thread_info", {{"name", str(on_windows ? "nt" : "pthread")}, {"lock", on_windows ? V::Nil() : str("semaphore")}, {"version", lib}})); }
    mfn(m, "_getframe", FN { a.need(0, 1, "_getframe"); return frame_at(a.n ? index_of(a[0]) : 0); });
    mfn(m, "_getframemodulename", FN { static int nm = intern("__name__"); V d = a.opt(0, "depth"), r; try { return try_getattr(module_of(calls_now(d.set() ? index_of(d) : 0, 1)->at(0).line), nm, r) ? r : V::Nil(); } catch (PyExc&) { return V::Nil(); } });
    mset(m, "hexversion", V::Int(py_ver[0] << 24 | py_ver[1] << 16 | py_ver[2] << 8 | 0xf0)); mset(m, "exec_prefix", str("")); mset(m, "base_prefix", str("")); mset(m, "base_exec_prefix", str("")); mset(m, "dont_write_bytecode", V::Bool(true));
    mset(m, "float_repr_style", str("short")); mset(m, "api_version", V::Int(1013)); mset(m, "meta_path", list({})); mset(m, "path_hooks", list({})); mset(m, "path_importer_cache", dict()); mset(m, "copyright", str(""));
    mset(m, "int_info", record("int_info", {{"bits_per_digit", V::Int(30)}, {"sizeof_digit", V::Int(4)}, {"default_max_str_digits", V::Int(4300)}, {"str_digits_check_threshold", V::Int(640)}}));
    { NF none = FN { return V::Nil(); }; mfn(m, "gettrace", none); mfn(m, "getprofile", none); mfn(m, "settrace", none); mfn(m, "setprofile", none); } mfn(m, "getrefcount", FN { return V::Int(a[0].t == OBJ ? a[0].o->rc : 1); });
    mfn(m, "exit", FN { a.need(0, 1, "exit"); throw_exc(mkexc(E_SystemExit, !a.n || a[0].none() ? std::vector<V>{} : a[0].is(K_TUPLE) ? T(a[0]) : std::vector<V>{a[0]})); return V::Nil(); }); mfn(m, "setrecursionlimit", FN { a.need(1, 1, "sys.setrecursionlimit"); if (index_of(a[0]) < 1) raise(E_ValueError, "recursion limit must be greater or equal than 1"); rec_limit = user_rec_limit = std::min<int64_t>(index_of(a[0]), 200000); return V::Nil(); }); mfn(m, "getrecursionlimit", FN { a.need(0, 0, "sys.getrecursionlimit"); return V::Int(user_rec_limit); }); mfn(m, "getsizeof", FN {
        V q[2]; clinic(a, "getsizeof", {"object", "default"}, 1, q); auto z = size_of(q[0]); static int id = intern("__sizeof__"); const V *f = q[0].is(K_INST) ? class_lookup(q[0], id) : nullptr, *own = C_object->attrs.get(id); if (!f || own && f->o == own->o) return V::Int(z.first + z.second);
        try { V n = call_unbound(*f, q[0]); if (!is_int(n)) raise(E_TypeError, "an integer is required"); int64_t k = index_of(n); if (k < 0) raise(E_ValueError, "__sizeof__() should return >= 0"); return V::Int(k + z.second); }
        catch (PyExc& e) { if (!q[1].set() || !isinstance(e.v, E_TypeError)) throw; return q[1]; } }); mfn(m, "intern", FN { a.need(1, 1, "sys.intern"); if (!uw(a[0]).is(K_STR)) raise(E_TypeError, "intern() argument must be str, not " + tname_none(a[0])); if (a[0].is(K_INST)) raise(E_TypeError, "can't intern " + tname(a[0])); return a[0]; });
    mfn(m, "exc_info", FN { V h = handled(); if (h.t != OBJ) return tuple({V::Nil(), V::Nil(), V::Nil()}); return tuple({type_of(h), h, traceback_of(h)}); }); mfn(m, "exception", FN { V h = handled(); return h.t == OBJ ? h : V::Nil(); });
    mfn(m, "get_asyncgen_hooks", FN { return record("asyncgen_hooks", {{"firstiter", agen_hooks[0]}, {"finalizer", agen_hooks[1]}}); }); mfn(m, "set_asyncgen_hooks", FN { if (a.kw) for (auto& p : a.kw->v) if (const std::string& k = name_str(p.first); k != "firstiter" && k != "finalizer") odd_keyword("this function", k, Names{"firstiter", "finalizer"}); V f = a.opt(0, "firstiter"), z = a.opt(1, "finalizer"); if (f.set()) agen_hooks[0] = f; if (z.set()) agen_hooks[1] = z; return V::Nil(); });
    arity(m, "_clear_internal_caches 0 0 1 _is_gil_enabled 0 0 1 _is_interned 1 1 1 deactivate_stack_trampoline 0 0 1 exc_info 0 0 1 exception 0 0 1 get_asyncgen_hooks 0 0 1 get_coroutine_origin_tracking_depth 0 0 1 get_int_max_str_digits 0 0 1 getdefaultencoding 0 0 1 getfilesystemencodeerrors 0 0 1 getfilesystemencoding 0 0 1 getprofile 0 0 1 getrecursionlimit 0 0 1 getswitchinterval 0 0 1 gettrace 0 0 1 is_finalizing 0 0 1 is_stack_trampoline_active 0 0 1 intern 1 1 1 setrecursionlimit 1 1 1 setswitchinterval 1 1 1 exit 0 1 0 _getframe 0 1 0"); return m;
}
static int64_t civil(int64_t y, int m, int d) { y -= m <= 2; int64_t e = (y >= 0 ? y : y - 399) / 400; int64_t yoe = y - e * 400, doy = (153 * (m + (m > 2 ? -3 : 9)) + 2) / 5 + d - 1; return e * 146097 + yoe * 365 + yoe / 4 - yoe / 100 + doy - 719468; }
static int64_t utc_off(const std::tm& t, std::time_t s) { return civil(t.tm_year + 1900, t.tm_mon + 1, t.tm_mday) * 86400 + t.tm_hour * 3600 + t.tm_min * 60 + t.tm_sec - (int64_t)s; }
// The program's locale: the C library stays in "C" (numbers must not change), except while a LocaleOn is alive.
static std::string& locale_name() { static std::string s = "C"; return s; }
struct LocaleOn { LocaleOn() { std::setlocale(LC_ALL, locale_name().c_str()); } ~LocaleOn() { std::setlocale(LC_ALL, "C"); std::setlocale(LC_CTYPE, ""); } LocaleOn(const LocaleOn&) = delete; };
ReLocale::ReLocale(ReProg* p) : on(p->locale) { if (on) { std::setlocale(LC_ALL, locale_name().c_str()); ReSets{p}.run(); } }
ReLocale::~ReLocale() { if (on) { std::setlocale(LC_ALL, "C"); std::setlocale(LC_CTYPE, ""); } }
static std::wstring to_wide(const std::string& s) {
#ifdef _WIN32
    return wide_name(s);
#else
    std::wstring w; for (uint32_t c : cps(s)) w += (wchar_t)c; return w;
#endif
}
static std::string from_wide(const std::wstring& w) { std::string r; for (size_t i = 0; i < w.size(); ++i) { uint32_t c = (uint32_t)w[i]; if (c >= 0xD800 && c < 0xDC00 && i + 1 < w.size() && ((uint32_t)w[i + 1] & 0xFC00) == 0xDC00) c = 0x10000 + ((c - 0xD800) << 10) + ((uint32_t)w[++i] - 0xDC00); put_u8(r, c); } return r; }
static std::string from_locale(const char* s);
static const NumLocale& num_locale() {
    static std::string of = "C"; static NumLocale n; if (of == locale_name()) return n;
    LocaleOn on; auto l = std::localeconv(); n.point = from_locale(l->decimal_point); n.sep = from_locale(l->thousands_sep); n.every = l->grouping; of = locale_name(); return n;
}
static std::string from_locale(const char* s) { std::wstring w(std::strlen(s) + 1, 0); size_t n = std::mbstowcs(&w[0], s, w.size()); if (n == (size_t)-1) return latin(s); w.resize(n); return from_wide(w); }
static std::tm tm_of(const V& v0, const char* fn) {      // a time tuple; the month, the day of the week and that of the year as C counts them
    const V& v = uw(v0); if (!v.is(K_TUPLE)) raise(E_TypeError, "Tuple or struct_time argument required"); auto& x = T(v); if (x.size() < 9 || (x.size() > 9 && !v0.is(K_INST))) raise(E_TypeError, std::string(fn) + "(): illegal time tuple argument");
    auto g = [&](int i) { const V& n = uw(x[i]); if (!is_int(n) && !n.is(K_INST)) raise(E_TypeError, "'" + tname(x[i]) + "' object cannot be interpreted as an integer"); int64_t r = 0; bool big = n.is(K_BIG); if (!big) r = index_of(n); if (big || (sizeof(long) == 4 && (r > INT32_MAX || r < INT32_MIN))) raise(E_OverflowError, "Python int too large to convert to C long"); if (r > INT32_MAX) raise(E_OverflowError, "signed integer is greater than maximum"); if (r < INT32_MIN) raise(E_OverflowError, "signed integer is less than minimum"); return (int)r; };
    std::tm t{}; int y = g(0); t.tm_mon = g(1) - 1; t.tm_mday = g(2); t.tm_hour = g(3); t.tm_min = g(4); t.tm_sec = g(5); t.tm_wday = (int)(((int64_t)g(6) + 1) % 7); t.tm_yday = g(7) - 1; t.tm_isdst = g(8);
    if (y < INT32_MIN + 1900) raise(E_OverflowError, "year out of range"); t.tm_year = y - 1900; return t;
}
static std::tm tm_checked(const V& v, const char* fn) {      // for strftime and asctime
    std::tm t = tm_of(v, fn); auto need = [](bool ok, const char* what) { if (!ok) raise(E_ValueError, std::string(what) + " out of range"); };
    if (t.tm_mon == -1) t.tm_mon = 0; need(t.tm_mon >= 0 && t.tm_mon <= 11, "month"); if (!t.tm_mday) t.tm_mday = 1; need(t.tm_mday > 0 && t.tm_mday <= 31, "day of month");
    need(t.tm_hour >= 0 && t.tm_hour <= 23, "hour"); need(t.tm_min >= 0 && t.tm_min <= 59, "minute"); need(t.tm_sec >= 0 && t.tm_sec <= 61, "seconds"); need(t.tm_wday >= 0, "day of week"); if (t.tm_yday == -1) t.tm_yday = 0; need(t.tm_yday >= 0 && t.tm_yday <= 365, "day of year");
    return t;
}
static std::time_t time_arg(const V& v0) {        // seconds since the epoch, rounded down
    const V& v = uw(v0); if (v.t != FLOAT) { if (!is_int(v) && !v0.is(K_INST)) raise(E_TypeError, "'" + tname(v0) + "' object cannot be interpreted as an integer"); if (v.is(K_BIG)) raise(E_OverflowError, "timestamp out of range for platform time_t"); return (std::time_t)index_of(v0); }
    if (std::isnan(v.f)) raise(E_ValueError, "Invalid value NaN (not a number)"); double d = std::floor(v.f); if (!(d >= -9223372036854775808.0 && d < 9223372036854775808.0)) raise(E_OverflowError, "timestamp out of range for platform time_t"); return (std::time_t)d;
}
static std::tm tm_at(std::time_t t, bool local) {
    std::tm r{};
#ifdef _WIN32
    bool ok = !(local ? localtime_s(&r, &t) : gmtime_s(&r, &t));
#else
    bool ok = local ? localtime_r(&t, &r) : gmtime_r(&t, &r);
#endif
    if (!ok) throw_exc(mkexc(E_OSError, {V::Int(22), str("Invalid argument")})); return r;
}
// strftime. The codes that depend on nothing but the numbers are done here, alike on every system (the C library that goes
// into the programs on Windows knows only those of 1989); the names of days and months come from the locale, if the program chose one.
std::string format_time(const std::string& f, const std::tm& t) {
    static const char *DAYS[] = {"Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"}, *MONTHS[] = {"January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"};
    std::string o; const bool plain = locale_name() == "C"; const int64_t y = (int64_t)t.tm_year + 1900;
    auto num = [&](int64_t x, int width, char pad = '0') { std::string s = std::to_string(x < 0 ? -x : x); if (x < 0) o += '-'; if ((int)s.size() < width) o.append(width - s.size(), pad); o += s; };
    auto year = [&](int64_t x) {
#ifdef _WIN32
        num(x, 4);
#else
        num(x, 0);
#endif
    };
    auto system = [&](const std::string& code) {
        char b[512]; if (plain) { o.append(b, std::strftime(b, sizeof b, code.c_str(), &t)); return; }
        LocaleOn on; std::wstring w(512, 0); w.resize(std::wcsftime(&w[0], w.size(), to_wide(code).c_str(), &t)); o += from_wide(w); };
    auto leap = [](int64_t x) { return x % 4 == 0 && (x % 100 || x % 400 == 0); }; const int wd = (t.tm_wday + 6) % 7;       // Monday: 0
    auto iso = [&](int64_t& iy) { iy = y; int w = (t.tm_yday - wd + 10) / 7; auto weeks = [&](int64_t x, int first) { return first == 3 || (first == 2 && leap(x)) ? 53 : 52; }; int first = ((wd - t.tm_yday) % 7 + 7) % 7;
        if (w < 1) { --iy; return weeks(iy, ((first - (leap(iy) ? 366 : 365)) % 7 + 7) % 7); } if (w > weeks(y, first)) { ++iy; return 1; } return w; };
    for (size_t i = 0; i < f.size(); ++i) {
        if (f[i] != '%') { o += f[i]; continue; }
        size_t start = i++; char c = i < f.size() ? f[i] : 0; int64_t iy; size_t from = o.size(); bool sharp = false;
#ifdef _WIN32
        if (c == '#') { sharp = true; c = ++i < f.size() ? f[i] : 0; }
#endif
        if (!sharp && (c == 'E' || c == 'O') && i + 1 < f.size() && std::strchr(c == 'E' ? "cCxXyY" : "deHImMSuUVwWy", f[i + 1]) && (plain || c == 'O')) c = f[++i];
        if (plain) switch (c) {
            case 'a': o.append(DAYS[t.tm_wday], 3); continue; case 'A': o += DAYS[t.tm_wday]; continue; case 'b': case 'h': o.append(MONTHS[t.tm_mon], 3); continue; case 'B': o += MONTHS[t.tm_mon]; continue; case 'p': o += t.tm_hour < 12 ? "AM" : "PM"; continue;
            case 'c': o += format_time(sharp ? "%A, %B %d, %Y %H:%M:%S" : "%a %b %e %H:%M:%S %Y", t); continue; case 'x': o += format_time(sharp ? "%A, %B %d, %Y" : "%m/%d/%y", t); continue; case 'X': o += format_time("%H:%M:%S", t); continue; case 'r': o += format_time("%I:%M:%S %p", t); continue;
        }
        switch (c) {
            case '%': o += '%'; break; case 'n': o += '\n'; break; case 't': o += '\t'; break;
            case 'd': num(t.tm_mday, 2); break; case 'e': num(t.tm_mday, 2, ' '); break; case 'H': num(t.tm_hour, 2); break; case 'I': num((t.tm_hour + 11) % 12 + 1, 2); break; case 'j': num(t.tm_yday + 1, 3); break;
            case 'm': num(t.tm_mon + 1, 2); break; case 'M': num(t.tm_min, 2); break; case 'S': num(t.tm_sec, 2); break; case 'y': num(((y % 100) + 100) % 100, 2); break; case 'Y': year(y); break; case 'C': num(y / 100, 2); break;
            case 'u': num(wd + 1, 1); break; case 'w': num(t.tm_wday, 1); break; case 'U': num((t.tm_yday + 7 - t.tm_wday) / 7, 2); break; case 'W': num((t.tm_yday + 7 - wd) / 7, 2); break;
            case 'V': num(iso(iy), 2); break; case 'G': iso(iy); year(iy); break; case 'g': iso(iy); num(((iy % 100) + 100) % 100, 2); break;
            case 'D': o += format_time("%m/%d/%y", t); break; case 'F': o += format_time("%Y-%m-%d", t); break; case 'R': o += format_time("%H:%M", t); break; case 'T': o += format_time("%H:%M:%S", t); break;
#ifdef _WIN32
            case 'h': system("%b"); break; case 'a': case 'A': case 'b': case 'B': case 'c': case 'p': case 'x': case 'X': case 'z': case 'Z': system(std::string(sharp ? "%#" : "%") + c); continue; case 'r': o += format_time("%I:%M:%S %p", t); break;
            default: raise(E_ValueError, "Invalid format string");
#else
            default: {                             // flags and widths of glibc, unknown codes
                i = start + 1; while (i < f.size() && std::strchr("_-0^#+", f[i])) ++i; while (i < f.size() && f[i] >= '0' && f[i] <= '9') ++i; if (i + 1 < f.size() && (f[i] == 'E' || f[i] == 'O')) ++i;
                if (i >= f.size()) { o.append(f, start, std::string::npos); return o; } size_t q = i; while (q + 1 < f.size() && (f[q + 1] & 0xC0) == 0x80) ++q; i = q; if (f[start + 1] & 0x80) o.append(f, start, i + 1 - start); else system(f.substr(start, i + 1 - start)); }
#endif
        }
        if (sharp && c != '%') { size_t k = from; while (k + 1 < o.size() && (o[k] == '0' || o[k] == ' ')) ++k; o.erase(from, k - from); }
    }
    return o;
}
static V tm_tuple(const std::tm& t, std::time_t s, bool local) {
#ifdef _WIN32
    char z[64] = "UTC";
#else
    char z[64] = "GMT";
#endif
    if (local) std::strftime(z, 64, "%Z", &t); auto o = TupleObj::make(11); V r(o); int i = 0; for (int x : {t.tm_year + 1900, t.tm_mon + 1, t.tm_mday, t.tm_hour, t.tm_min, t.tm_sec, (t.tm_wday + 6) % 7, t.tm_yday + 1, t.tm_isdst}) o->v[i++] = V::Int(x); o->v[9] = str(z); o->v[10] = V::Int(utc_off(t, s)); return r; }
static std::vector<V> atexit_fns; static V shutdown_fn;     // shutdown_fn waits for the threads
static std::unordered_map<std::string, V (*)()>& natives();
static V find_module(const std::string& n) {                            // by name, at run time
    auto i = compiled().find(n); if (i != compiled().end()) { if (size_t p = n.rfind('.'); p != std::string::npos && !modules().as<DictObj>()->get(str(n))) find_module(n.substr(0, p)); return i->second.get(); }      // the package first
    if (n == "sys" || n == "math" || n == "builtins") return native_module(n.c_str());
    if (size_t p = n.rfind('.'); p != std::string::npos && natives().count(n)) { if (!modules().as<DictObj>()->get(str(n.substr(0, p)))) find_module(n.substr(0, p)); return native_module(n.c_str()); }      // written in C, in a package
    V* p = modules().as<DictObj>()->get(str(n)); return p ? *p : V();
}
static bool module_spec(const V& m, V& out) {                          // made when it is asked: programs that name it have importlib.util
    static bool busy = false; const std::string n = m.as<ModuleObj>()->name; if (busy || compiled().find("importlib.util") == compiled().end()) return false;
    struct On { On() { busy = true; } ~On() { busy = false; } } on; static int fs = intern("find_spec"), sp = intern("__spec__"); out = n == main_name ? V::Nil() : callm(find_module("importlib.util"), fs, str(n)); setattr(m, sp, out); return true;
}
static V dunder_import(const Args& a0) {
    V got[5]; clinic(a0, "__import__", {"name", "globals", "locals", "fromlist", "level"}, 1, got); const Args a{got, 5, nullptr}; if (!uw(a[0]).is(K_STR)) raise(E_TypeError, "module name must be a string"); std::string n = S(uw(a[0])), rel; V from = a.opt(3, "fromlist"), g = a.opt(1, "globals"), lv = a.opt(4, "level"), r, top; int64_t level = lv.set() ? index_of(lv) : 0;
    if (level < 0) raise(E_ValueError, "level must be >= 0"); if (n.empty() && !level) raise(E_ValueError, "Empty module name");
    if (level) {                                       // relative to the package of `globals`
        auto get = [&](const char* k) { V x; if (g.set() && !g.none()) try { x = getitem(g, str(k)); } catch (PyExc&) {} return x; }; V p = get("__package__"), nm = get("__name__"); std::string b;
        if (p.is(K_STR)) b = S(p); else if (nm.is(K_STR)) { b = S(nm); if (!get("__path__").set()) b = b.rfind('.') == std::string::npos ? "" : b.substr(0, b.rfind('.')); } else raise(E_KeyError, "'__name__' not in globals"); if (b.empty()) raise(E_ImportError, "attempted relative import with no known parent package");
        for (int64_t i = 1; i < level; ++i) { size_t d = b.rfind('.'); if (d == std::string::npos) raise(E_ImportError, "attempted relative import beyond top-level package"); b.resize(d); } rel = b; n = n.empty() ? b : b + "." + n;
    }
    std::string part, why; for (size_t p = 0; p != std::string::npos;) { p = n.find('.', p ? p + 1 : 0); part = n.substr(0, p); V up = r; r = find_module(part); if (!r.set()) { static int pt = intern("__path__"); V x; if (up.set() && !try_getattr(up, pt, x)) why = "; " + str_repr(part.substr(0, part.rfind('.'))) + " is not a package"; break; } if (!top.set()) top = r; }
    if (!r.set()) { KW kw; kw.v.emplace_back(intern("name"), str(part)); V msg = str("No module named " + str_repr(part) + why); throw_exc(call(E_ModuleNotFoundError, Args{&msg, 1, &kw})); }
    if (from.set() && truth(from)) { if (r.is(K_MODULE)) for (auto& x : to_vec(from)) if (V o; x.is(K_STR) && S(x) != "*" && !try_getattr(r, intern(S(x)), o)) find_module(n + "." + S(x)); return r; }
    return level ? find_module(n.substr(0, n.find('.', rel.size() + (n.size() > rel.size())))) : top;
}
static V code_object(const char* file, const char* qual, int line, const FuncInfo* fi, const V& made = V());
static const V& inner_type(int i) { static V t[3]; if (!t[0].set()) { V O(C_object); const char* N[] = {"code", "traceback", "frame"}; for (int k = 0; k < 3; ++k) { auto c = mkcls(N[k], {O}, K_NONOBJ, nullptr); c->module = str("builtins"); t[k] = V(c); }
    auto n = new NativeObj("replace", FN {
        a.need(1, 1, "replace"); auto o = new InstObj; V r(o); auto from = a[0].as<InstObj>(); o->cls = from->cls; o->attrs = from->attrs; if (!a.kw) return r;
        static const std::map<std::string, char> known = {{"co_argcount", 'i'}, {"co_posonlyargcount", 'i'}, {"co_kwonlyargcount", 'i'}, {"co_nlocals", 'i'}, {"co_stacksize", 'i'}, {"co_flags", 'i'}, {"co_firstlineno", 'i'}, {"co_code", 'b'}, {"co_linetable", 'b'},
            {"co_exceptiontable", 'b'}, {"co_consts", 't'}, {"co_names", 't'}, {"co_varnames", 't'}, {"co_freevars", 't'}, {"co_cellvars", 't'}, {"co_filename", 's'}, {"co_name", 's'}, {"co_qualname", 's'}};
        for (auto& x : a.kw->v) {
            std::string name = name_str(x.first); auto k = known.find(name); if (k == known.end()) raise(E_TypeError, "replace() got an unexpected keyword argument '" + name + "'");
            char want = k->second; const V& v = x.second; if (want == 'i' ? !is_int(v) : !v.is(want == 'b' ? K_BYTES : want == 't' ? K_TUPLE : K_STR)) raise(E_TypeError, "replace() argument '" + name + "' must be " + (want == 'b' ? "bytes" : want == 't' ? "tuple" : want == 's' ? "str" : "int") + ", not " + tname(v));
            o->attrs.put(x.first, v);
        } return r; });
    V keep(n); n->meth = true; t[0].as<ClassObj>()->attrs.put(intern("replace"), keep);
    static const auto first_line = [](const V& c) { return getattr(c, intern("co_firstlineno")); };      // there are no instructions: one stands for all of them
    auto cp = new NativeObj("co_positions", FN { a.need(1, 1, "co_positions"); return iter(list({tuple({first_line(a[0]), V::Nil(), V::Nil(), V::Nil()})})); }); V k3(cp); cp->meth = true; t[0].as<ClassObj>()->attrs.put(intern("co_positions"), k3);
    auto cl = new NativeObj("co_lines", FN { a.need(1, 1, "co_lines"); return iter(list({tuple({V::Int(0), V::Int(2), first_line(a[0])})})); }); V k4(cl); cl->meth = true; t[0].as<ClassObj>()->attrs.put(intern("co_lines"), k4);
    for (auto n : {"co_argcount", "co_posonlyargcount", "co_kwonlyargcount", "co_flags", "co_firstlineno", "co_varnames", "co_filename", "co_name", "co_qualname"}) t[0].as<ClassObj>()->attrs.put(intern(n), V(new NativeObj(n, nullptr)));      // every code has them; unittest.mock asks the class
    auto nw = new NativeObj("__new__", FN {       // one without instructions to run: what C modules describe their functions with
        static const std::pair<const char*, char> P[] = {{"co_argcount", 'i'}, {"co_posonlyargcount", 'i'}, {"co_kwonlyargcount", 'i'}, {"co_nlocals", 'i'}, {"co_stacksize", 'i'}, {"co_flags", 'i'}, {"co_code", 'b'}, {"co_consts", 't'}, {"co_names", 't'}, {"co_varnames", 't'}, {"co_filename", 's'},
            {"co_name", 's'}, {"co_qualname", 's'}, {"co_firstlineno", 'i'}, {"co_linetable", 'b'}, {"co_exceptiontable", 'b'}, {"co_freevars", 't'}, {"co_cellvars", 't'}};
        int n = a.n - 1; if (a.named()) raise(E_TypeError, "code() takes no keyword arguments"); if (n < 16) raise(E_TypeError, "code() takes at least 16 arguments (" + std::to_string(n) + " given)"); if (n > 18) raise(E_TypeError, "code() takes at most 18 arguments (" + std::to_string(n) + " given)");
        auto o = new InstObj; V r(o); o->cls = a[0]; for (int i = 0; i < 18; ++i) { V v = i < n ? a[i + 1] : tuple({}); char want = P[i].second;
            if (want == 'i' && !is_int(v)) raise(E_TypeError, "'" + tname(v) + "' object cannot be interpreted as an integer"); if (want != 'i' && !v.is(want == 'b' ? K_BYTES : want == 't' ? K_TUPLE : K_STR)) raise(E_TypeError, "code() argument " + std::to_string(i + 1) + " must be " + (want == 'b' ? "bytes" : want == 't' ? "tuple" : "str") + ", not " + tname_none(v));
            o->attrs.put(intern(P[i].first), v); } return r; }); V k0(nw); t[0].as<ClassObj>()->attrs.put(intern("__new__"), V(new WrapObj(K_STATICM, k0)));
    // Two codes that compile() made from the same text are equal
    static const auto same = [](const V& c) { static int id = intern("_viper_same"); const V* k = c.is(K_INST) ? c.as<InstObj>()->attrs.get(id) : nullptr; return k ? *k : V(); };
    auto eqn = new NativeObj("__eq__", FN { a.need(2, 2, "__eq__"); if (a[0].o == a[1].o) return V::Bool(true); if (!a[1].is(K_INST) || a[1].as<InstObj>()->cls.o != a[0].as<InstObj>()->cls.o) return bi("NotImplemented"); V x = same(a[0]), y = same(a[1]); return V::Bool(x.set() && y.set() && eq(x, y)); });
    V k1(eqn); eqn->meth = true; auto hn = new NativeObj("__hash__", FN { V x = same(a[0]); return V::Int(x.set() ? vp::hash(x) : (int64_t)((uintptr_t)a[0].o >> 4)); }); V k2(hn); hn->meth = true;
    t[0].as<ClassObj>()->attrs.put(intern("__eq__"), k1); t[0].as<ClassObj>()->attrs.put(intern("__hash__"), k2); } return t[i]; }
static ClassObj* C_modict;                             // the live dictionary of a module
static const V& cell_type();
struct ChainIter : IterObj {                                          // itertools.chain
    V src; std::optional<ForIter> cur; explicit ChainIter(const V& s) : src(s) { tname = "itertools.chain"; gc_track(this); }
    void gc_visit(const Visitor& g) override { g(src); if (cur) g(cur->src); }
    bool next(V& o) override {
        for (;;) {
            if (cur) { V keep(this); if (cur->next(o)) return true; cur.reset(); }
            if (!src.set()) return false; V s = src, x; struct Drop { V& v; bool on = true; ~Drop() { if (on) v = V(); } } drop{src};       // an error ends it, as in CPython
            if (!iter_next(s, x)) return false; ForIter f(x); drop.on = false; cur.emplace(std::move(f));
        }
    }
};
static V chain_class() {
    static V c; if (c.set()) return c; auto k = mkcls("chain", {V(C_object)}, K_ITER, FN { a.nokw("chain"); return V(new ChainIter(iter(tuple(std::vector<V>(a.a, a.a + a.n))))); });
    c = V(k); k->module = str("itertools"); iter_classes()["itertools.chain"] = k; auto f = new NativeObj("from_iterable", FN { a.need(2, 2, "from_iterable"); a.nokw("from_iterable"); V r = callv(a[0]); uw(r).as<ChainIter>()->src = iter(a[1]); return r; }); f->meth = true;
    k->attrs.put(intern("from_iterable"), V(new WrapObj(K_CLASSM, V(f)))); ++class_ver; return c;
}
static V lru_call(const Args& a) {                                    // _lru_cache_wrapper.__call__ of pylib/_functools.py
    static const int F = intern("_f"), MAX = intern("_max"), TYPED = intern("_typed"), CACHE = intern("_cache"), HITS = intern("_hits"), MISSES = intern("_misses"), SLOW = intern("_call"); auto& at = a[0].as<InstObj>()->attrs;
    V *max = at.get(MAX, 1), *typed = at.get(TYPED, 2), *cache = at.get(CACHE, 3); const bool kw = a.kw && !a.kw->v.empty();
    if (!typed || !max || !(max->none() || (max->t == INT && max->i > 0)) || !cache || !cache->is(K_DICT)) { V f = getattr(a[0], SLOW); return call(f, Args{a.a + 1, a.n - 1, a.kw}); }
    V self = a[0], keep = *cache, key, limit = *max;
    const bool ty = truth(*typed);                 // then the types of the values come after them all
    if (kw || ty) { static V* mark = new V(callv(V(C_object))); std::vector<V> k; size_t m = kw ? a.kw->v.size() : 0; k.reserve(2 * (size_t)a.n + 3 * m); for (int i = 1; i < a.n; ++i) k.push_back(a.a[i]); if (kw) { k.push_back(*mark); for (auto& p : a.kw->v) { k.push_back(name_val(p.first)); k.push_back(p.second); } } if (ty) { for (int i = 1; i < a.n; ++i) k.push_back(type_of(a.a[i])); if (kw) for (auto& p : a.kw->v) k.push_back(type_of(p.second)); } key = tuple(std::move(k)); }      // the mark is equal to no argument
    else key = a.n == 2 && (a[1].t == INT || a[1].is(K_STR)) ? a[1] : tuple(std::vector<V>(a.a + 1, a.a + a.n));
    auto d = keep.as<DictObj>(); auto add = [&](int id, size_t place) { V* x = at.get(id, place); if (x && x->t == INT) ++x->i; };
    const int64_t h = hash(key); if (int64_t j = d->find(key, h); j >= 0) { V r = d->es[j].v; add(HITS, 4); if (!limit.none() && d->live > 1 && j + 1 < (int64_t)d->es.size()) d->to_back(j); return r; }       // the most recent one goes last
    add(MISSES, 5); V f = *at.get(F, 0), r = call(f, Args{a.a + 1, a.n - 1, a.kw});
    if (!limit.none() && d->live >= limit.i && d->find(key, h) < 0) { V k = d->es[d->head].k; d->erase(k); }
    d->put(key, r, h); return r;
}
// functools.partial(...), its __new__ for the class itself and its __call__; the versions in pylib/_functools.py do the rest
static V partial_new(const Args& a) {
    static const int F = intern("_func"), A = intern("_args"), K = intern("_keywords"), SLOW = intern("_new"); static V* cls = nullptr;
    if (a.n > 1 && a[0].is(K_CLASS)) {
        if (!cls && a[0].as<ClassObj>()->name == "partial" && a[0].as<ClassObj>()->module.set() && a[0].as<ClassObj>()->mro.size() == 2 && to_str(a[0].as<ClassObj>()->module) == "functools") cls = new V(a[0]);
        if (cls && a[0].o == cls->o && callable(a[1]) && !(a[1].is(K_INST) && a[1].as<InstObj>()->c()->subof(cls->as<ClassObj>()))) {
            auto i = new InstObj; V r(i); i->cls = a[0]; V kw = dict(); if (a.kw) for (auto& p : a.kw->v) kw.as<DictObj>()->put(name_val(p.first), p.second); i->attrs.start({F, A, K}, {a[1], tuple(std::vector<V>(a.a + 2, a.a + a.n)), kw}); return r;
        }
    }
    if (!a.n || !a[0].is(K_CLASS)) raise(E_TypeError, "functools.partial.__new__(): not enough arguments"); return call(getattr(a[0], SLOW), a);
}
static V partial_call(const Args& a) {
    static const int F = intern("_func"), A = intern("_args"), K = intern("_keywords"); auto& at = a[0].as<InstObj>()->attrs; V *f = at.get(F), *p = at.get(A), *k = at.get(K); if (!f || !p || !p->is(K_TUPLE) || !k || !k->is(K_DICT)) raise(E_TypeError, "invalid partial state");
    V fn = *f, held = *p, kd = *k; auto& first = T(held); std::vector<V> v; v.reserve(first.size() + (size_t)a.n); v.assign(first.begin(), first.end()); v.insert(v.end(), a.a + 1, a.a + a.n);
    if (!kd.as<DictObj>()->live) return call(fn, Args{v.data(), (int)v.size(), a.kw}); KW kw; const size_t mine = (size_t)kd.as<DictObj>()->live;
    for (auto& e : kd.as<DictObj>()->es) if (e.k.set()) { if (!e.k.is(K_STR)) raise(E_TypeError, "keywords must be strings"); kw.v.emplace_back(id_of(e.k), e.v); }
    if (a.kw) for (auto& q : a.kw->v) { size_t i = 0; while (i < mine && kw.v[i].first != q.first) ++i; if (i < mine) kw.v[i].second = q.second; else kw.v.push_back(q); }
    return call(fn, Args{v.data(), (int)v.size(), &kw});
}
static void one_object(const Args& a, const char* n) { if (a.kw && !a.kw->v.empty()) raise(E_TypeError, std::string(n) + "() takes no keyword arguments"); if (a.n != 2) raise(E_TypeError, std::string(n) + " expected 1 argument, got " + std::to_string(a.n - 1)); }
static V attr_get(const Args& a) {                                    // operator.attrgetter
    one_object(a, "attrgetter"); static const int P = intern("_attrs"), ONE = intern("_one"); auto& at = a[0].as<InstObj>()->attrs; V paths = *at.get(P); const bool one = truth(*at.get(ONE)); std::vector<V> r;
    for (size_t i = 0; i < T(paths).size(); ++i) { V o = a[1]; for (auto& n : T(T(paths)[i])) o = getattr(o, name_id(n)); if (one) return o; r.push_back(std::move(o)); } return tuple(std::move(r));
}
static V item_get(const Args& a) {                                    // operator.itemgetter
    one_object(a, "itemgetter"); static const int I = intern("_items"), ONE = intern("_one"); auto& at = a[0].as<InstObj>()->attrs; V items = *at.get(I); if (truth(*at.get(ONE))) return getitem(a[1], T(items)[0]);
    std::vector<V> r; for (auto& k : T(items)) r.push_back(getitem(a[1], k)); return tuple(std::move(r));
}
static V method_call(const Args& a) {                                 // operator.methodcaller
    static const int N = intern("_name"), A = intern("_args"), K = intern("_kw"); if (a.n != 2 || (a.kw && !a.kw->v.empty())) raise(E_TypeError, "methodcaller expected 1 argument, got " + std::to_string(a.n - 1));
    auto& at = a[0].as<InstObj>()->attrs; V name = *at.get(N), held = *at.get(A), kd = *at.get(K); KW kw; for (auto& e : kd.as<DictObj>()->es) if (e.k.set()) kw.v.emplace_back(id_of(e.k), e.v); return call(getattr(a[1], name_id(name)), Args{T(held).data(), (int)T(held).size(), &kw});
}
// copy.copy of an object that leaves everything to `object` (but for __getstate__), or None: _viper.copy_plain(object, copy._reconstruct, copyreg.__newobj__)
static V copy_plain(const Args& a) {
    static const int no[] = {intern("__reduce_ex__"), intern("__reduce__"), intern("__getnewargs_ex__"), intern("__getnewargs__"), intern("__setstate__"), intern("__getattr__")}; static const int GS = intern("__getstate__");
    if (!a[0].is(K_INST)) return V::Nil(); V x = a[0]; auto i = x.as<InstObj>(); auto c = i->c(); if (i->payload.set() || c->in_c || c->is_exc || c->own_get || c->native_scalar || c->native != K_NONOBJ || c->core().neu || c->core().abs || !plain_class(c)) return V::Nil();
    for (auto k : c->mro) if (!k->slots.empty() || (k->slotted && k != C_object)) return V::Nil(); auto own = [&](int id) { const V* f = c->lookup(id); if (!f) return (const V*)nullptr; const V* o = C_object->attrs.get(id); return o && o->o == f->o ? nullptr : f; }; for (int id : no) if (own(id)) return V::Nil();
    V state; if (const V* f = own(GS)) { state = call_unbound(*f, x); if (!state.none() && !state.is(K_DICT)) return callv(a[1], x, V::Nil(), a[2], tuple({V(c)}), state); }
    else if (i->attrs.has_dict()) { state = i->attrs.d(); if (!state.is(K_DICT)) return V::Nil(); }
    V r = obj_new(c, Args{nullptr, 0, nullptr}); auto y = r.as<InstObj>(); if (!state.set()) { y->attrs = i->attrs; return r; } if (state.none()) return r;
    auto& es = state.as<DictObj>()->es; for (auto& e : es) if (e.k.set() && !e.k.is(K_STR)) { V d = dict(); merge_dict(d, state); y->attrs.set_dict(d); return r; }
    y->attrs.reserve((size_t)std::max(state.as<DictObj>()->live, 1)); for (auto& e : es) if (e.k.set()) y->attrs.add(id_of(e.k), e.v); return r;
}
// The heap of heapq, with the comparisons in the order of CPython; Max: _heappop_max and the like
template <bool Max> static bool heap_less(ListObj* l, const V& a, const V& b, size_t n) {
    const V &x = Max ? b : a, &y = Max ? a : b; if (x.t == INT && y.t == INT) return x.i < y.i;
    V p = x, q = y; bool r = truth(compare(LT, p, q)); if (l->v.size() != n) raise(E_RuntimeError, "list changed size during iteration"); return r;
}
template <bool Max> static void heap_down(ListObj* l, size_t start, size_t pos) {
    size_t n = l->v.size(); while (pos > start) { size_t up = (pos - 1) >> 1; if (!heap_less<Max>(l, l->v[pos], l->v[up], n)) return; std::swap(l->v[pos], l->v[up]); pos = up; }
}
template <bool Max> static void heap_up(ListObj* l, size_t pos) {
    size_t n = l->v.size(), start = pos, half = n >> 1;
    while (pos < half) { size_t c = 2 * pos + 1; if (c + 1 < n && !heap_less<Max>(l, l->v[c], l->v[c + 1], n)) ++c; std::swap(l->v[pos], l->v[c]); pos = c; }
    heap_down<Max>(l, start, pos);
}
static void heap_functions(const V& m) {               // the list is one already; what each does with `max` last
#define HEAP(NAME, N, BODY) mfn(m, NAME, FN { ListObj* l = uw(a[0]).as<ListObj>(); V keep(l); const bool mx = truth(a[N]); auto up = [&](size_t i) { mx ? heap_up<true>(l, i) : heap_up<false>(l, i); }; BODY })
    mfn(m, "heap_push", FN { ListObj* l = uw(a[0]).as<ListObj>(); V keep(l); l->v.push_back(a[1]); heap_down<false>(l, 0, l->v.size() - 1); return V::Nil(); });
    HEAP("heap_pop", 1, if (l->v.empty()) raise(E_IndexError, "index out of range"); V last = std::move(l->v.back()); l->v.pop_back(); if (l->v.empty()) return last; std::swap(l->v[0], last); up(0); return last;);
    HEAP("heap_replace", 2, if (l->v.empty()) raise(E_IndexError, "index out of range"); V old = a[1]; std::swap(l->v[0], old); up(0); return old;);
    HEAP("heap_make", 1, for (size_t i = l->v.size() / 2; i-- > 0;) up(i); return V::Nil(););
    mfn(m, "heap_push_pop", FN { ListObj* l = uw(a[0]).as<ListObj>(); V keep(l), x = a[1]; if (l->v.empty()) return x; if (!heap_less<false>(l, l->v[0], x, l->v.size())) return x; std::swap(l->v[0], x); heap_up<false>(l, 0); return x; });
#undef HEAP
}
static V mod_viper() {                                                 // hooks for pylib
    V m = new_module("_viper", {}); heap_functions(m); mfn(m, "partial_new", partial_new);  mfn(m, "copy_plain", copy_plain); mfn(m, "digits", FN { std::vector<V> r; for (char c : S(uw(a[0]))) { if (c < '0' || c > '9') return tuple(to_vec(callv(bi("map"), bi("int"), a[0]))); r.push_back(V::Int(c - '0')); } return tuple(std::move(r)); }); mfn(m, "import_main", FN { if (main_entry) main_entry(); return V::Nil(); }); m.as<ModuleObj>()->attrs.put(intern("chain"), chain_class()); for (auto& [n, fn] : std::initializer_list<std::pair<const char*, NF>>{{"lru_call", lru_call}, {"partial_call", partial_call}, {"attr_get", attr_get}, {"item_get", item_get}, {"method_call", method_call}}) { auto f = new NativeObj("__call__", fn); f->meth = true; m.as<ModuleObj>()->attrs.put(intern(n), V(f)); }
    mfn(m, "isinst", FN { return V::Bool(issub(class_of(a[0]), a[1].as<ClassObj>())); }); mfn(m, "issub", FN { return V::Bool(issub(a[0].as<ClassObj>(), a[1].as<ClassObj>())); });
    mfn(m, "abc_inst", FN {                            // ABCMeta.__instancecheck__; a[2]: ABCMeta.__subclasscheck__
        static int cl = intern("__class__"), sc = intern("__subclasscheck__"); auto c = a[0].as<ClassObj>(); V t = type_of(a[1]), k = a[1].is(K_INST) ? getattr(a[1], cl) : t; const V* f = c->meta.as<ClassObj>()->lookup(sc);
        auto ask = [&](const V& x) { return f && is_same(*f, a[2]) && x.is(K_CLASS) ? abc_check(c, x) : issubclass(x, a[0]); }; return V::Bool(ask(t) || (!is_same(k, t) && ask(k))); });
    mfn(m, "abc_check", FN { if (!a[1].is(K_CLASS)) raise(E_TypeError, "issubclass() arg 1 must be a class"); return V::Bool(abc_check(a[0].as<ClassObj>(), a[1])); });
    mfn(m, "new_code", FN { static std::deque<std::string> keep; keep.push_back(to_str(a[0])); keep.push_back(to_str(a[1])); return code_object(keep[keep.size() - 2].c_str(), keep.back().c_str(), (int)index_of(a[2]), nullptr); });
    mfn(m, "is_module_dict", FN { return V::Bool(a[0].is(K_INST) && a[0].as<InstObj>()->c() == C_modict); });
    mfn(m, "od_move", FN {                             // OrderedDict.move_to_end
        auto d = uw(a[0]).as<DictObj>(); int64_t j = d->live ? d->find(a[1], hash(a[1])) : -1; if (j < 0) { if (uw(a[1]).is(K_TUPLE)) throw_exc(mkexc(E_KeyError, T(uw(a[1])))); raise_key(a[1]); } if (truth(a[2])) d->to_back(j); else d->to_front(j); return V::Nil(); });
    mfn(m, "od_view", FN { auto w = new ViewObj(uw(a[0]), (int)index_of(a[1])); w->od = true; return V(w); });
    mfn(m, "od_popitem", FN {                          // of an OrderedDict that is not of a subclass
        auto d = uw(a[0]).as<DictObj>(); if (!d->live) throw_exc(mkexc(E_KeyError, {str("dictionary is empty")})); auto& e = truth(a[1]) ? d->es.back() : d->es[d->head]; V k = e.k, r = tuple({e.k, e.v}); d->erase(k); return r; });
    mfn(m, "special", FN { int id = id_of(a[1]); ClassObj* c = class_of(a[0]); V f; if (const V* p = c->lookup(id)) return bind_attr(V(*p), a[0]); return c->builtin || a[0].is(K_CLASS) ? try_getattr(a[0], id, f) ? f : V::Nil() : class_attr(c, V(c), id, f) ? bind_attr(f, a[0]) : V::Nil(); });      // the method that the class has, or None
    mfn(m, "function_globals", FN { static int gl = intern("__globals__"); a[0].as<FuncObj>()->own.put(gl, a[1]); return V::Nil(); });
    mfn(m, "new_function", FN {                        // pylib/_pyexec.py: name, qualname, parameters, npos, nposonly, nkw, *args, **kwargs, kind, defaults, keyword defaults, what stands for no default, f(list)
        static std::deque<std::string> text; static std::deque<std::vector<int>> ids; static std::map<std::string, FuncInfo> made; std::string key; for (int i = 0; i < 9; ++i) key += repr(a[i]) + ";";
        auto it = made.find(key);
        if (it == made.end()) {
            text.push_back(S(a[0])); const char* n = text.back().c_str(); text.push_back(S(a[1])); const char* q = text.back().c_str(); ids.emplace_back(); for (auto& x : T(a[2])) ids.back().push_back(intern(S(x)));
            FuncInfo fi{}; fi.name = n; fi.names = ids.back().data(); fi.npos = (int)index_of(a[3]); fi.nposonly = (int)index_of(a[4]); fi.nkw = (int)index_of(a[5]); fi.vararg = truth(a[6]); fi.kwarg = truth(a[7]); fi.gen = (int)index_of(a[8]); fi.qual = q; fi.module = "builtins"; fi.line = 0; it = made.emplace(key, fi).first;
        }
        auto f = new FuncObj; V r(f); f->fi = &it->second; size_t n = T(a[2]).size(); f->defs = T(a[9]); for (auto& x : L(a[10])) f->kwdefs.push_back(is_same(x, a[11]) ? V() : x);
        V run = a[12]; f->body = [run, n](const V* p) { return callv(run, list(std::vector<V>(p, p + n))); }; return r; });
    mfn(m, "text_key", FN {                            // as fingerprint in templates.py
        const std::string& s = S(a[0]); unsigned __int128 h = (unsigned __int128)0x6C62272E07BB0142ull << 64 | 0x62B821756295C58Dull, p = (unsigned __int128)0x1000000ull << 64 | 0x13B;
        for (unsigned char c : s) h = (h ^ c) * p; char t[64]; std::snprintf(t, 64, ":%016llx%016llx", (unsigned long long)(h >> 64), (unsigned long long)h); return str(std::to_string(len(a[0])) + t); });
    mfn(m, "field_docs", FN { V* p = field_docs().as<DictObj>()->get(docs_key(a[0], a[1])); V d = dict(); if (p) merge_dict(d, *p); return d; });      // for pydantic
    mfn(m, "caller_names", FN { return caller_names((int)index_of(a[0])); });
    mfn(m, "shows_docs", FN { return V::Bool(shows_docs); });
    mfn(m, "never_awaited", FN { never_awaited(S(a[1]), ("coroutine method '" + S(a[0]) + "' of").c_str()); return V::Nil(); });
    mfn(m, "warn", FN { warn_(S(a[0]).c_str(), S(a[1])); return V::Nil(); }); mfn(m, "class_put", FN { a[0].as<ClassObj>()->attrs.put(id_of(a[1]), a[2]); ++class_ver; return V::Nil(); });
    mfn(m, "match_abc", FN { abc_seq = a[0].as<ClassObj>(); abc_map = a[1].as<ClassObj>(); ++a[0].o->rc; ++a[1].o->rc; return V::Nil(); });
    mfn(m, "submodules", FN {                                           // [(name, is it a package)] of the modules compiled from a folder, or None
        std::string s = S(a[0]); for (char& c : s) if (c == '\\') c = '/'; while (!s.empty() && s.back() == '/') s.pop_back(); const auto& root = virtual_root();
        if (s.compare(0, root.size(), root) && s + "/" != root) return V::Nil(); s = s.size() < root.size() ? "" : s.substr(root.size()) + "."; for (char& c : s) if (c == '/') c = '.';
        std::vector<V> r; for (auto& e : compiled()) if (e.first.size() > s.size() && !e.first.compare(0, s.size(), s) && e.first.find('.', s.size()) == std::string::npos) r.push_back(tuple({str(e.first.substr(s.size())), V::Bool(e.second.package)}));
        return list(std::move(r));
    });
    mfn(m, "run_again", FN { auto i = runs().find(a[0].o); if (i == runs().end()) return V::Bool(false); i->second(); return V::Bool(true); });
    mfn(m, "is_package", FN { auto i = compiled().find(S(a[0])); return i == compiled().end() ? V::Nil() : V::Int(i->second.package); });      // 0 or as in add_compiled; None: not a compiled module
    mfn(m, "virtual_path", FN { return virtual_path(S(a[0]).c_str()); });
    mset(m, "cell_type", cell_type());
    traceback_type(); mset(m, "inner_types", tuple({inner_type(0), inner_type(1), inner_type(2)}));
    mfn(m, "showing", FN { int n = 0; for (auto g = ReprGuard::top; g; g = g->up) n += g->o == a[0].o; return V::Bool(n > 1); });      // whether repr() of this object is already going on
    mfn(m, "iter_reduce", FN { V r = a[0].is(K_ITER) ? a[0].as<IterObj>()->reduce() : V(); return r.set() ? r : V::Nil(); });
    // The layers of `io`: classes, and new layers over an open file.
    mset(m, "UnsupportedOperation", E_Unsupported);
#ifdef _WIN32
    mset(m, "linesep", str("\r\n"));
#else
    mset(m, "linesep", str("\n"));
#endif
    mfn(m, "file_types", FN { ClassObj** at[] = {&C_raw, &C_reader, &C_writer, &C_random, &C_file}; for (int i = 0; i < 5; ++i) { ++a[i].o->rc; *at[i] = a[i].as<ClassObj>(); } return V::Nil(); });
    mfn(m, "file_layer", FN { return a[0].is(K_FILE) && !a[0].as<FileObj>()->gone ? V::Int(a[0].as<FileObj>()->level) : V::Int(0); });
    mfn(m, "file_buffer", FN { V r = file_over(a[0], L_BUF); r.as<FileObj>()->c->size = (size_t)index_of(a[1]); return r; });
    mfn(m, "file_codec", FN { return V::Bool(a[0].none() || S(uw(a[0])) == "locale" || !enc_canon(S(uw(a[0]))).empty()); });
    mfn(m, "file_text", FN {                 // buffer, encoding, errors, newline, line_buffering, write_through
        V r = file_over(a[0], L_TEXT); auto f = r.as<FileObj>(); f->set_newline(a[3]); f->set_encoding(S(a[1])); f->errs = S(a[2]); f->line_buf = truth(a[4]); f->through = truth(a[5]); return r; });
    mfn(m, "group_class", FN { E_Group = a[0]; return V::Nil(); }); mfn(m, "group_fields", FN { static int ms = intern("message"), es = intern("exceptions"); exc_put(a[0], ms, a[1]); exc_put(a[0], es, a[2]); return V::Nil(); });
    mfn(m, "abc_meta", FN { ++a[0].o->rc; abc_meta = a[0].as<ClassObj>(); return V::Nil(); }); mfn(m, "abc_token", FN { return V::Int((int64_t)abc_registry.size()); });
    mfn(m, "register", FN { a.need(2, 2, "register"); if (!a[1].is(K_CLASS)) raise(E_TypeError, "Can only register classes"); ++a[0].o->rc; ++a[1].o->rc; abc_registry.push_back({a[0].as<ClassObj>(), a[1].as<ClassObj>()}); return a[1]; });
    mfn(m, "weak_new", FN { if (a[0].t != OBJ) raise(E_TypeError, "cannot create weak reference to '" + class_of(a[0])->name + "' object"); Kind k = a[0].kind(); if (k == K_STR || k == K_BIG || k == K_BYTES || k == K_LIST || k == K_TUPLE || k == K_DICT || k == K_RANGE || k == K_SLICE || k == K_CPLX || (a[0].is(K_INST) && a[0].as<InstObj>()->c()->native == K_NONOBJ && (a[0].as<InstObj>()->c()->slotted || !a[0].as<InstObj>()->c()->builtin) && !weakable(a[0].as<InstObj>()->c()))) raise(E_TypeError, "cannot create weak reference to '" + tname(a[0]) + "' object");
        auto w = new WeakObj(a[0].o, a[1]); V r(w); if (a.n > 2) w->owner = a[2].o; weaks().insert({a[0].o, w}); a[0].o->state |= 4; ++weak_n; return r; });
    mfn(m, "class_mro", FN { a.need(1, 1, "class_mro"); std::vector<V> r; for (auto k : a[0].as<ClassObj>()->mro) r.push_back(V(k)); return tuple(std::move(r)); });
    mfn(m, "class_dict", FN { a.need(1, 1, "class_dict"); return proxy(a[0]); });
    mfn(m, "func_info", FN {                                             // for inspect
        if (!a[0].is(K_FUNC)) raise(E_TypeError, "not a Python function"); auto f = a[0].as<FuncObj>(); auto fi = f->fi; int n = fi->npos + fi->nkw + fi->vararg + fi->kwarg;
        std::vector<V> names; for (int i = 0; i < n; ++i) names.push_back(name_val(fi->names[i])); V kd = dict(); for (int i = 0; i < fi->nkw; ++i) if (V d = kwdefault(f, i); d.set()) kd.as<DictObj>()->put(names[fi->npos + i], d);
        return tuple({tuple(names), V::Int(fi->npos), V::Int(fi->nposonly), V::Int(fi->nkw), V::Bool(fi->vararg), V::Bool(fi->kwarg), V::Int(fi->gen), tuple(f->defs), kd}); });
    mfn(m, "import_module", FN { V r = find_module(S(a[0])); return r.set() ? r : V::Nil(); });
    mfn(m, "resource", FN { std::string p = to_str(a[0]); auto i = resources().find(p); if (i != resources().end()) return bytes(i->second); auto r = resource_at(p); return r ? bytes(*r) : V::Nil(); });
    mfn(m, "add_error", FN { if (a[1].none()) err_handlers().erase(S(a[0])); else err_handlers()[S(a[0])] = a[1]; return V::Nil(); });
    mfn(m, "codec_search", FN { codec_text = a[0]; return V::Nil(); });
    mfn(m, "codec_module", FN { auto i = compiled().find("encodings." + S(a[0])); if (i == compiled().end()) return V::Nil(); auto p = compiled().find("encodings"); if (p != compiled().end()) p->second.get(); return V(i->second.get()); });      // the package first, so that it gets the name of the module
#ifdef _WIN32                                      // code pages of Windows: None when something has no place in the other encoding
    mfn(m, "code_pages", FN { return V::Bool(true); });
    mfn(m, "code_page_lead", FN { UINT cp = (UINT)index_of(a[0]); const std::string& s = a[1].as<BytesObj>()->s; if (!IsDBCSLeadByteEx(cp, (BYTE)s.back())) return V::Bool(false); size_t k = s.size() - 1; while (k > 0 && IsDBCSLeadByteEx(cp, (BYTE)s[k - 1])) --k; return V::Bool((s.size() - k) % 2 == 1); });
    mfn(m, "code_page_encode", FN {
        UINT cp = (UINT)index_of(a[0]); std::wstring w; for (uint32_t c : cps(S(a[1]))) if (c > 0xFFFF) { w += (wchar_t)(0xD800 + ((c - 0x10000) >> 10)); w += (wchar_t)(0xDC00 + ((c - 0x10000) & 1023)); } else w += (wchar_t)c; if (w.empty()) return bytes("");
        CPINFO info; if (!GetCPInfo(cp, &info)) ext::win_error((int)GetLastError()); bool wide = cp == 65000 || cp == 65001; DWORD flags = cp == 65001 ? WC_ERR_INVALID_CHARS : wide ? 0 : WC_NO_BEST_FIT_CHARS; int lost = 0, *pl = wide ? nullptr : &lost;
        int n = WideCharToMultiByte(cp, flags, w.data(), (int)w.size(), nullptr, 0, nullptr, pl); if (!n) { if (GetLastError() != ERROR_INVALID_FLAGS) return V::Nil(); flags = 0; pl = nullptr; n = WideCharToMultiByte(cp, 0, w.data(), (int)w.size(), nullptr, 0, nullptr, nullptr); } if (!n || lost) return V::Nil();
        std::string o((size_t)n, 0); WideCharToMultiByte(cp, flags, w.data(), (int)w.size(), &o[0], n, nullptr, nullptr); return bytes(o); });
    mfn(m, "code_page_decode", FN {
        UINT cp = (UINT)index_of(a[0]); const std::string& s = a[1].as<BytesObj>()->s; if (s.empty()) return str(""); CPINFO info; if (!GetCPInfo(cp, &info)) ext::win_error((int)GetLastError()); DWORD flags = MB_ERR_INVALID_CHARS;
        int n = MultiByteToWideChar(cp, flags, s.data(), (int)s.size(), nullptr, 0); if (!n && GetLastError() == ERROR_INVALID_FLAGS) n = MultiByteToWideChar(cp, flags = 0, s.data(), (int)s.size(), nullptr, 0); if (!n) return V::Nil();
        std::wstring w((size_t)n, 0); MultiByteToWideChar(cp, flags, s.data(), (int)s.size(), &w[0], n); std::string o; for (int i = 0; i < n; ++i) { uint32_t c = w[i]; if (c >= 0xD800 && c < 0xDC00 && i + 1 < n && (w[i + 1] & 0xFC00) == 0xDC00) c = 0x10000 + ((c - 0xD800) << 10) + (w[++i] - 0xDC00); put_u8(o, c); } return str(o); });
#else
    mfn(m, "code_pages", FN { return V::Bool(false); });
#endif
    mfn(m, "add_codec", FN { hooks()[S(a[0])] = Hook{a[2], a[3], S(a[1])}; return V::Nil(); });
    mfn(m, "enc_name", FN { std::string n = enc_canon(S(a[0])); return n.empty() ? V::Nil() : str(n); });
    mfn(m, "hypot", FN { return V::Flt(cm::hypot(num(a[0]), num(a[1]))); });      // of the C library: math.hypot is more exact
    mfn(m, "set_reduce", FN { reduce_fn = a[0]; state_fn = a[1]; return V::Nil(); });      // pylib/_reduce.py
    mset(m, "deque", V(C_deque)); mfn(m, "sig_set", FN { int s = (int)index_of(a[0]); if (!on_main) raise(E_ValueError, "signal only works in main thread of the main interpreter"); bool dfl = is_int(a[1]) && index_of(a[1]) == 0, ign = is_int(a[1]) && !dfl; V f = dfl || ign ? V() : a[1]; run_signals(); sig_install(s, dfl, ign); sig_fn[s] = f; return V::Nil(); });
    mfn(m, "sig_raise", FN { int r; { Unlocked u; r = std::raise((int)index_of(a[0])); } if (r) ext::os_error(errno); run_signals(); return V::Nil(); });
    mfn(m, "free_str", FN { return is_int(a[0]) && a[0].t == OBJ ? str(int_str(a[0], 10, true)) : str(to_str(a[0])); });
    mfn(m, "free_int", FN { V r; if (a[0].is(K_STR) && parse_int(S(a[0]), 10, r)) return r; return callv(V(C_int), a[0]); });
    // Locales: chosen by the program, in force only during the calls below and strftime.
#ifdef _WIN32
#ifdef _WIN32
    mfn(m, "find_first", FN { std::string p = fs_path(a[0]); WIN32_FIND_DATAW d; HANDLE h = FindFirstFileW(upath(p).c_str(), &d); if (h == INVALID_HANDLE_VALUE) win_err(p); FindClose(h); return str(pathstr(std::filesystem::path(d.cFileName))); });
#ifdef _WIN32
    mfn(m, "full_path", FN { std::string p = S(a[0]); if (p.find('\0') != std::string::npos) raise(E_ValueError, "embedded null character"); std::wstring w = to_wide(p), r(512, L'\0'); DWORD n = GetFullPathNameW(w.c_str(), (DWORD)r.size(), &r[0], nullptr); if (n > r.size()) { r.resize(n); n = GetFullPathNameW(w.c_str(), n, &r[0], nullptr); } if (!n) win_err(); r.resize(n); return str(from_wide(r)); });
#endif
    mfn(m, "final_path", FN {                          // for ntpath.realpath
        std::string p = fs_path(a[0]); std::wstring w = upath(p).wstring(); HANDLE h = CreateFileW(w.c_str(), 0, 0, nullptr, OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS, nullptr); if (h == INVALID_HANDLE_VALUE) win_err(p);
        std::wstring r(512, L'\0'); DWORD n = GetFinalPathNameByHandleW(h, &r[0], (DWORD)r.size(), 0); if (n > r.size()) { r.resize(n); n = GetFinalPathNameByHandleW(h, &r[0], n, 0); } DWORD e = GetLastError(); CloseHandle(h); if (!n) { SetLastError(e); win_err(p); } r.resize(n); return str(pathstr(std::filesystem::path(r))); });
#endif
    mfn(m, "disk_usage", FN { std::string p = fs_path(a[0]); ULARGE_INTEGER all, left; bool ok = GetDiskFreeSpaceExW(upath(p).c_str(), nullptr, &all, &left);
        if (!ok && GetLastError() == ERROR_DIRECTORY) ok = GetDiskFreeSpaceExW(upath(p).parent_path().c_str(), nullptr, &all, &left); if (!ok) win_err(); return tuple({V::Int((int64_t)all.QuadPart), V::Int((int64_t)left.QuadPart)}); });
#endif
    mfn(m, "locale_set", FN {
        int c = (int)index_of(a[0]); std::string want = a[1].none() ? "" : to_str(a[1]); LocaleOn on; const char* r = std::setlocale(c, a[1].none() ? nullptr : want.c_str()); if (!r) return V::Nil();
        std::string s = r; if (!a[1].none()) { const char* all = std::setlocale(LC_ALL, nullptr); locale_name() = all ? all : "C"; } return str(s); });
    mfn(m, "locale_conv", FN {
        LocaleOn on; auto l = std::localeconv(); V d = dict(); auto t = [&](const char* k, const char* v) { setitem(d, str(k), str(from_locale(v))); }; auto n = [&](const char* k, char v) { setitem(d, str(k), V::Int(v)); };
        auto g = [&](const char* k, const char* v) { std::vector<V> x; for (; *v; ++v) { x.push_back(V::Int(*v)); if (*v == CHAR_MAX) break; if (!v[1]) { x.push_back(V::Int(0)); } } setitem(d, str(k), list(std::move(x))); };
        n("int_frac_digits", l->int_frac_digits); n("frac_digits", l->frac_digits); n("p_cs_precedes", l->p_cs_precedes); n("p_sep_by_space", l->p_sep_by_space); n("n_cs_precedes", l->n_cs_precedes); n("n_sep_by_space", l->n_sep_by_space); n("p_sign_posn", l->p_sign_posn); n("n_sign_posn", l->n_sign_posn);
        t("decimal_point", l->decimal_point); t("thousands_sep", l->thousands_sep); g("grouping", l->grouping); t("int_curr_symbol", l->int_curr_symbol); t("currency_symbol", l->currency_symbol); t("mon_decimal_point", l->mon_decimal_point); t("mon_thousands_sep", l->mon_thousands_sep); g("mon_grouping", l->mon_grouping); t("positive_sign", l->positive_sign); t("negative_sign", l->negative_sign); return d; });
    mfn(m, "locale_coll", FN { LocaleOn on; return V::Int(std::wcscoll(to_wide(S(a[0])).c_str(), to_wide(S(a[1])).c_str())); });
    mfn(m, "locale_xfrm", FN { LocaleOn on; std::wstring w = to_wide(S(a[0])); size_t n = std::wcsxfrm(nullptr, w.c_str(), 0); if (n == (size_t)-1) raise(E_OSError, "strxfrm failed"); std::wstring o(n + 1, 0); std::wcsxfrm(&o[0], w.c_str(), n + 1); o.resize(n); std::string r; for (wchar_t c : o) put_u8(r, (uint32_t)c); return str(r); });
    mfn(m, "locale_encoding", FN {
#ifdef _WIN32
        return str("cp" + std::to_string(GetACP())); });
    mfn(m, "locale_default", FN { wchar_t w[LOCALE_NAME_MAX_LENGTH]; int n = GetUserDefaultLocaleName(w, LOCALE_NAME_MAX_LENGTH); std::string s; for (int i = 0; i + 1 < n; ++i) s += w[i] == L'-' ? '_' : (char)w[i]; return str(s); });
#else
        return str("utf-8"); });
#endif
    mfn(m, "nt_new", nt_new); mfn(m, "dc_init", dc_init); mfn(m, "dc_repr", dc_repr); mfn(m, "dc_eq", dc_eq); mfn(m, "dc_order", dc_order); mfn(m, "dc_hash", dc_hash); mfn(m, "dc_frozen", dc_frozen);
    mfn(m, "structseq", FN {                           // (class, tuple, k): an object of the class, a structseq of pylib, with the first k values as items
        static const int extra[] = {intern("_extra")}; auto& v = T(a[1]); const size_t k = (size_t)a[2].i; auto p = TupleObj::make(k), q = TupleObj::make(v.size() - k); V items(p), more(q); for (size_t i = 0; i < v.size(); ++i) (i < k ? p->v[i] : q->v[i - k]) = v[i];
        auto o = new InstObj; V r(o); o->cls = a[0]; o->payload = std::move(items); o->attrs.start(extra, {std::move(more)}); return r; });
    mfn(m, "tuplegetter", FN { auto p = new PropObj; V r(p); int64_t i = index_of(a[0]); p->get = mkfunc(new FuncInfo{"<lambda>", new int[1]{intern("self")}, 1, 0, 0, false, false, 0, "<lambda>", "collections", 0}, [i](const V* v) { const V& t = uw(v[0]); if (!t.is(K_TUPLE)) raise(E_TypeError, "descriptor for index '" + std::to_string(i) + "' for tuple subclasses doesn't apply to '" + tname(v[0]) + "' object"); if (i >= (int64_t)T(t).size()) raise(E_IndexError, "tuple index out of range"); return T(t)[i]; }, {}, {}); p->get.as<FuncObj>()->own.put(intern("__doc__"), a[1]); p->set = V(new NativeObj("set", FN { raise(E_AttributeError, "can't set attribute"); return V(); })); return r; });
    mfn(m, "index", FN { a.need(1, 1, "index"); return as_int(a[0]); });
    mfn(m, "buffer", FN {                              // the bytes of a bytes-like object, and of nothing else; the second argument: the message, with %s for the type
        if (a[0].is(K_MEM)) return bytes(ext::data(a[0])); const V& v = uw(a[0]); if (v.is(K_BYTES)) return v.as<BytesObj>()->mut ? bytes(v.as<BytesObj>()->s) : v; static int bu = intern("__buffer__"); if (a[0].is(K_INST) && class_lookup(a[0], bu)) return bytes(ext::data(a[0]));
        std::string t = a.n > 1 ? S(a[1]) : "a bytes-like object is required, not '%s'"; size_t p = t.find("%s"); if (p != std::string::npos) t.replace(p, 2, tname(a[0])); raise(E_TypeError, t); });
    mfn(m, "nobind", FN { if (a[0].is(K_FUNC)) a[0].as<FuncObj>()->nobind = true; return V::Nil(); });
    mfn(m, "weak_count", FN { auto r = weaks().equal_range(a[0].o); return V::Int(a[0].t == OBJ ? std::distance(r.first, r.second) : 0); }); mfn(m, "weak_list", FN { std::vector<V> v; if (a[0].t == OBJ) { auto r = weaks().equal_range(a[0].o); for (auto i = r.first; i != r.second; ++i) if (i->second->owner) v.push_back(V(i->second->owner)); } return list(v); });
    mfn(m, "gc_collect", FN { return V::Int(gc::collect()); }); mfn(m, "gc_enable", FN { gc_on = truth(a[0]); gc_due = false; gc_next = std::max(gc_next, gc_n + 20000); gc_arm(); return V::Nil(); }); mfn(m, "gc_enabled", FN { return V::Bool(gc_on); });
    mfn(m, "gc_stats", FN { return tuple({V::Int(gc_runs), V::Int(gc_freed), V::Int(gc_n - 1)}); }); mfn(m, "gc_finalized", FN { return V::Bool(a[0].t == OBJ && a[0].o->state & GC_FINAL); });
    mfn(m, "gc_objects", FN { std::vector<V> r; uint32_t n = gc_n; r.reserve(n); for (uint32_t i = 1; i < n; ++i) { Obj* o = gc_tab[i]; if (!gc::busy_object(o) && o->kind != K_ELLIPSIS) r.push_back(V(o)); } return list(std::move(r)); });
    mfn(m, "gc_inside", FN { static std::vector<V>* to; std::vector<V> r; to = &r; Visitor g; g.obj = [](Obj* o) { if (o->kind != K_ELLIPSIS) to->push_back(V(o)); }; g.cell = [](CellBox* b) { if (b->v.t == OBJ) to->push_back(b->v); }; if (a[0].t == OBJ) a[0].o->gc_visit(g); return list(std::move(r)); });
    mfn(m, "gc_referrers", FN {
        static std::vector<Obj*> want; static bool hit; want.clear(); for (auto& x : to_vec(a[0])) if (x.t == OBJ) want.push_back(x.o); std::vector<V> r; Visitor g; g.obj = [](Obj* o) { for (auto w : want) hit |= w == o; }; g.cell = [](CellBox* b) { if (b->v.t == OBJ) for (auto w : want) hit |= w == b->v.o; };
        for (uint32_t i = 1, n = gc_n; i < n; ++i) { Obj* o = gc_tab[i]; if (gc::busy_object(o) || o == a[0].o || o->kind == K_ELLIPSIS) continue; hit = false; o->gc_visit(g); if (hit) r.push_back(V(o)); } return list(std::move(r)); });
    mfn(m, "weak_same", FN {                          // the reference of that type without a callback that the object already has
        if (a[0].t != OBJ || !(a[0].o->state & 4)) return V::Nil(); auto r = weaks().equal_range(a[0].o);
        for (auto i = r.first; i != r.second; ++i) { Obj* o = i->second->owner; if (o && i->second->cb.none() && o->kind == K_INST && o->rc > 0 && o->rc < 1 << 29 && static_cast<InstObj*>(o)->cls.o == a[1].o) return V(o); } return V::Nil(); });
    mfn(m, "weak_callback", FN { auto w = static_cast<WeakObj*>(a[0].o); return w->target ? w->cb : V::Nil(); });
    mfn(m, "weak_get", FN { auto w = static_cast<WeakObj*>(a[0].o); return w->target ? V(w->target) : V::Nil(); });
    mfn(m, "set_asyncgen", FN { agen_class = a[0]; return V::Nil(); }); mfn(m, "is_agen_value", FN { return V::Bool(as_agen_value(a[0])); }); mfn(m, "agen_value", FN { return as_agen_value(a[0])->v; });
    mfn(m, "coroutine_code", FN {                    // the code that a generator function shows after types.coroutine
        static int co = intern("__code__"), fl = intern("co_flags"); auto from = a[1].as<InstObj>(); auto o = new InstObj; V r(o); o->cls = from->cls; o->attrs = from->attrs; o->attrs.put(fl, binop(OR, getattr(a[1], fl), V::Int(0x100))); a[0].as<FuncObj>()->own.put(co, r); return V::Nil(); });
    mfn(m, "mark_awaitable", FN { if (auto g = as_gen(a[0])) g->awaitable = true; return a[0]; }); mfn(m, "is_awaitable", FN { auto g = as_gen(a[0]); return V::Bool(g && g->awaitable); });
    mfn(m, "at_shutdown", FN { shutdown_fn = a[0]; return V::Nil(); }); mfn(m, "atexit", FN { atexit_fns.push_back(a[0]); return V::Nil(); });
    mfn(m, "float_bits", FN {
        double d = num(a[0]); int n = (int)index_of(a[1]); if (n == 8) { uint64_t u; std::memcpy(&u, &d, 8); return u >> 63 ? binop(ADD, V::Int((int64_t)(u & INT64_MAX)), binop(LSH, V::Int(1), V::Int(63))) : V::Int((int64_t)u); }
        if (n == 4) { float f = (float)d; if (std::isinf(f) && !std::isinf(d)) raise(E_OverflowError, "float too large to pack with f format"); uint32_t u; std::memcpy(&u, &f, 4); return V::Int(u); }
        int64_t s = std::signbit(d) ? 0x8000 : 0; d = std::fabs(d); if (std::isnan(d)) return V::Int(s | 0x7e00); if (std::isinf(d)) return V::Int(s | 0x7c00); if (d == 0) return V::Int(s);
        int e; std::frexp(d, &e); e = std::max(e + 14, 1); double q = std::nearbyint(std::ldexp(d, 25 - e)); int64_t r = (int64_t)q + ((int64_t)(e - 1) << 10); if (r >= 0x7c00) raise(E_OverflowError, "float too large to pack with e format"); return V::Int(s | r); });
    mfn(m, "bits_float", FN {
        int n = (int)index_of(a[1]); if (n == 8) { uint64_t u = 0; for (int i = 0; i < 2; ++i) u |= (uint64_t)index_of(binop(AND, binop(RSH, a[0], V::Int(32 * i)), V::Int(0xffffffffll))) << (32 * i); double d; std::memcpy(&d, &u, 8); return V::Flt(d); }
        int64_t x = index_of(a[0]); if (n == 4) { uint32_t u = (uint32_t)x; float f; std::memcpy(&f, &u, 4); return V::Flt(f); }
        int e = (int)(x >> 10 & 31); double f = (double)(x & 1023), d = e == 31 ? (f ? std::nan("") : INFINITY) : e ? std::ldexp(1024 + f, e - 25) : std::ldexp(f, -24); return V::Flt(x & 0x8000 ? -d : d); });
    return m;
}
static V mod_builtins() { V m = new_module("builtins", {}); for (auto& p : builtins()) mset(m, p.first.c_str(), p.second); mset(m, "None", V::Nil()); mset(m, "True", V::Bool(true)); mset(m, "False", V::Bool(false)); mset(m, "__debug__", V::Bool(true));
#define NO(nm) mfn(m, nm, FN { raise(E_NotImplementedError, "builtin '" nm "' is not supported by Viper"); return V(); });
    NO("eval") NO("exec") NO("compile") NO("globals") NO("locals")
#undef NO
    return m; }
static V mod_time() {
    V m = new_module("_time", {}); mfn(m, "time", FN { return V::Flt(std::chrono::duration<double>(std::chrono::system_clock::now().time_since_epoch()).count()); }); mfn(m, "time_ns", FN { return V::Int(std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::system_clock::now().time_since_epoch()).count()); });
    NF pc = FN { return V::Flt(std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count()); }; mfn(m, "perf_counter", pc); mfn(m, "monotonic", pc);  mfn(m, "perf_counter_ns", FN { return V::Int(std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now().time_since_epoch()).count()); });
    mfn(m, "process_time", FN {
#ifdef _WIN32
        FILETIME c, e, k, u; GetProcessTimes(GetCurrentProcess(), &c, &e, &k, &u); auto t = [](FILETIME f) { return ((uint64_t)f.dwHighDateTime << 32 | f.dwLowDateTime) * 1e-7; }; return V::Flt(t(k) + t(u)); });
#else
        timespec t; clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &t); return V::Flt(t.tv_sec + t.tv_nsec * 1e-9); });
#endif
    mfn(m, "thread_time", FN {
#ifdef _WIN32
        FILETIME c, e, k, u; GetThreadTimes(GetCurrentThread(), &c, &e, &k, &u); auto t = [](FILETIME f) { return ((uint64_t)f.dwHighDateTime << 32 | f.dwLowDateTime) * 1e-7; }; return V::Flt(t(k) + t(u)); });
#else
        timespec t; clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t); return V::Flt(t.tv_sec + t.tv_nsec * 1e-9); });
#endif
    mfn(m, "sleep", FN { std::fflush(stdout); if (!is_num(uw(a[0])) && !a[0].is(K_INST)) raise(E_TypeError, "'" + tname(a[0]) + "' object cannot be interpreted as an integer"); double s = num(a[0]); if (std::isnan(s)) raise(E_ValueError, "Invalid value NaN (not a number)"); if (s < 0) raise(E_ValueError, "sleep length must be non-negative"); wait_seconds(s); return V::Nil(); }); mfn(m, "strftime", FN { if (!uw(a[0]).is(K_STR)) raise(E_TypeError, "strftime() argument 1 must be str, not " + tname(a[0])); std::tm t = tm_checked(a[1], "strftime"); const std::string& f = S(uw(a[0]));
#ifdef _WIN32
        if (t.tm_year < -1899 || t.tm_year > 8099) raise(E_ValueError, "strftime() requires year in [1; 9999]");
        if (size_t p = f.find("%y"); t.tm_year < 0 && p != std::string::npos) raise(E_ValueError, "format %y requires year >= 1900 on Windows");
#endif
        return str(format_time(f, t)); });
    mfn(m, "localtime", FN { std::time_t t = time_arg(a[0]); return tm_tuple(tm_at(t, true), t, true); });
    mfn(m, "gmtime", FN { std::time_t t = time_arg(a[0]); return tm_tuple(tm_at(t, false), t, false); });
    mfn(m, "asctime", FN { static const char *D[] = {"Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"}, *M[] = {"Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"}; std::tm t = tm_checked(a[0], "asctime"); char b[64]; std::snprintf(b, 64, "%s %s%3d %.2d:%.2d:%.2d %lld", D[t.tm_wday], M[t.tm_mon], t.tm_mday, t.tm_hour, t.tm_min, t.tm_sec, 1900 + (long long)t.tm_year); return str(b); });
    mfn(m, "mktime", FN { std::tm t = tm_of(a[0], "mktime"); t.tm_wday = -1; auto r = std::mktime(&t); if (r == (std::time_t)-1 && t.tm_wday == -1) raise(E_OverflowError, "mktime argument out of range"); return V::Flt((double)r); });
    std::time_t j = 1704067200, u = 1719792000; int64_t oj = utc_off(*std::localtime(&j), j), ou = utc_off(*std::localtime(&u), u); mset(m, "timezone", V::Int(-std::min(oj, ou))); mset(m, "altzone", V::Int(-std::max(oj, ou))); mset(m, "daylight", V::Int(oj != ou));
    char z[2][64]; std::strftime(z[0], 64, "%Z", std::localtime(oj <= ou ? &j : &u)); std::strftime(z[1], 64, "%Z", std::localtime(oj <= ou ? &u : &j)); mset(m, "tzname", tuple({str(z[0]), str(z[1])})); arity(m, "asctime 0 1 0 ctime 0 1 0 gmtime 0 1 0 localtime 0 1 0 monotonic 0 0 1 monotonic_ns 0 0 1 perf_counter 0 0 1 perf_counter_ns 0 0 1 process_time 0 0 1 process_time_ns 0 0 1 thread_time 0 0 1 thread_time_ns 0 0 1 time 0 0 1 time_ns 0 0 1"); return m;
}
static std::string exe_path() {
#ifdef _WIN32
    std::wstring w(32768, 0); w.resize(GetModuleFileNameW(nullptr, &w[0], (DWORD)w.size())); return pathstr(std::filesystem::path(w));
#else
    std::error_code e; return pathstr(std::filesystem::read_symlink("/proc/self/exe", e));
#endif
}
// Data files of packages are embedded, and found at the path they would have next to the executable.
static const std::string& virtual_root() { static const std::string r = [] { std::string s = exe_path(); for (char& c : s) if (c == '\\') c = '/'; return s.substr(0, s.rfind('/') + 1); }(); return r; }
V virtual_path(const char* rel) {
    std::string s = virtual_root() + rel;
#ifdef _WIN32
    for (char& c : s) if (c == '/') c = '\\';
#endif
    return str(s);
}
static std::string resource_key(std::string p) {      // "" if the path is somewhere else
    if (resources().empty()) return "";
#ifdef _WIN32
    for (char& c : p) if (c == '\\') c = '/'; if (p.compare(0, 4, "//?/") == 0) p.erase(0, 4);
#endif
    if (p.find("/.") != std::string::npos || p.find("//") != std::string::npos) p = std::filesystem::path(std::u8string((const char8_t*)p.c_str())).lexically_normal().generic_string(); const auto& r = virtual_root(); if (p.size() + 1 < r.size() || p.compare(0, r.size() - 1, r, 0, r.size() - 1)) return ""; p.erase(0, std::min(p.size(), r.size())); while (!p.empty() && p.back() == '/') p.pop_back(); return p;
}
static const std::string* resource_at(const std::string& path) { std::string k = resource_key(path); if (k.empty()) return nullptr; auto i = resources().find(k); return i == resources().end() ? nullptr : &i->second; }
namespace ext { const std::string* embedded_file(const std::string& path); const std::string* embedded_file(const std::string& path) { return resource_at(path); } }
static std::vector<std::string> resource_dir(const std::string& path) {      // the names in an embedded folder
    std::string k = resource_key(path); std::set<std::string> n; if (k.empty()) return {}; k += '/'; for (auto& e : resources()) if (e.first.compare(0, k.size(), k) == 0) n.insert(e.first.substr(k.size(), e.first.find('/', k.size()) - k.size())); return {n.begin(), n.end()};
}
static const V& os_class(int n) { auto c = errno_class(n); return c ? *c : E_OSError; }
[[noreturn]] static void fs_err(const std::error_code& e, const std::string& p) {
#ifdef _WIN32
    if (e.category() == std::system_category()) { SetLastError((DWORD)e.value()); win_err(p); }
#endif
    int n = e.default_error_condition().value(); V x = mkexc(os_class(n), {V::Int(n), str(n == 2 ? "No such file or directory" : n == 17 ? "File exists" : e.message()), name_given(p)}); throw_exc(x);
}
[[noreturn]] static void fs_err2(const std::error_code& e, const std::string& p, const std::string& q) { static int f2 = intern("filename2"); try { fs_err(e, p); } catch (PyExc& x) { setattr(x.v, f2, name_given(q)); throw; } }
// os.stat(): (mode, ino, dev, nlink, uid, gid, size, 3 times in seconds, 3 as floats, 3 in nanoseconds, what only this system has...).
static V stat_row(std::vector<V> v, const int64_t* t, int more) {
    auto sec = [](int64_t n) { return n >= 0 ? n / 1000000000 : -((-n + 999999999) / 1000000000); }; auto flt = [&](int64_t n) { int64_t q = sec(n); return V::Flt((double)q + 1e-9 * (double)(n - q * 1000000000)); };
    for (int i = 0; i < 3; ++i) v.push_back(V::Int(sec(t[i]))); for (int i = 0; i < 3; ++i) v.push_back(flt(t[i])); for (int i = 0; i < 3; ++i) v.push_back(V::Int(t[i])); if (more) { v.push_back(flt(t[3])); v.push_back(V::Int(t[3])); } return tuple(std::move(v));
}
#ifdef _WIN32
static int64_t win_ns(int64_t t) { return (t - 116444736000000000LL) * 100; }
static HANDLE open_meta(const std::string& p, DWORD access, bool follow) { HANDLE h = CreateFileW(upath(p).c_str(), access, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, nullptr, OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS | (follow ? 0 : FILE_FLAG_OPEN_REPARSE_POINT), nullptr); return h; }
static V stat_result(const std::string& p, int fd, const WIN32_FILE_ATTRIBUTE_DATA& d, DWORD links, ULONGLONG volume, const BYTE* file, DWORD tag) {
    auto ns = [](FILETIME f) { return win_ns((int64_t)((uint64_t)f.dwHighDateTime << 32 | f.dwLowDateTime)); }; int64_t t[4] = {ns(d.ftLastAccessTime), ns(d.ftLastWriteTime), ns(d.ftCreationTime), ns(d.ftCreationTime)};
    DWORD at = d.dwFileAttributes; int mode = at & FILE_ATTRIBUTE_DIRECTORY ? 0040111 : 0100000; mode |= at & FILE_ATTRIBUTE_READONLY ? 0444 : 0666; if (tag == IO_REPARSE_TAG_SYMLINK) mode = (mode & 07777) | 0120000;
    if (fd < 0 && !(at & FILE_ATTRIBUTE_DIRECTORY) && p.size() > 4) { std::string x = p.substr(p.size() - 4); for (char& c : x) c = (char)std::tolower((unsigned char)c); if (x == ".exe" || x == ".bat" || x == ".com" || x == ".cmd") mode |= 0111; }
    uint64_t ino; std::memcpy(&ino, file, 8); auto big = [](uint64_t n) { return n >> 63 ? binop(ADD, binop(MUL, V::Int((int64_t)(n >> 1)), V::Int(2)), V::Int((int64_t)(n & 1))) : V::Int((int64_t)n); };
    V r = stat_row({V::Int(mode), big(ino), big(volume), V::Int(links), V::Int(0), V::Int(0), V::Int((int64_t)((uint64_t)d.nFileSizeHigh << 32 | d.nFileSizeLow))}, t, 1); auto x = to_vec(r); x.push_back(V::Int(at)); x.push_back(V::Int(tag)); return tuple(std::move(x));
}
static V file_stat(const std::string& p, int fd, bool follow) {
    HANDLE h; DWORD tag = 0; WIN32_FILE_ATTRIBUTE_DATA d{}; BY_HANDLE_FILE_INFORMATION bi{}; struct { ULONGLONG VolumeSerialNumber; BYTE FileId[16]; } id{};
    if (fd >= 0) {
        h = (HANDLE)_get_osfhandle(fd); if (h == INVALID_HANDLE_VALUE) { errno = EBADF; fd_err(); }
    } else {
        // Windows 11 answers from the name alone, without opening the file.
        struct ByName { LARGE_INTEGER id, created, accessed, written, changed, allocated, size; ULONG attributes, tag, links, type, traits, unused; LARGE_INTEGER volume; BYTE id128[16]; } n;
        typedef int(WINAPI * F)(PCWSTR, int, PVOID, ULONG); static const F by_name = [] { HMODULE m = GetModuleHandleW(L"kernelbase.dll"); return m ? (F)(void*)GetProcAddress(m, "GetFileInformationByName") : (F)nullptr; }();
        bool named = by_name && by_name(upath(p).c_str(), 3 /* FileStatBasicByNameInfo */, &n, sizeof n); DWORD lost = by_name && !named ? GetLastError() : 0;
        if (named && !(n.attributes & FILE_ATTRIBUTE_REPARSE_POINT) && (n.type == 7 || n.type == 0x24 || (n.type >= 4 && n.type <= 6) || n.type == 2 /* disks */)) {
            auto ft = [](LARGE_INTEGER x) { FILETIME f; f.dwLowDateTime = x.LowPart; f.dwHighDateTime = (DWORD)x.HighPart; return f; };
            d.dwFileAttributes = n.attributes; d.ftCreationTime = ft(n.created); d.ftLastAccessTime = ft(n.accessed); d.ftLastWriteTime = ft(n.written); d.nFileSizeHigh = (DWORD)n.size.HighPart; d.nFileSizeLow = n.size.LowPart;
            bi.nNumberOfLinks = n.links; id.VolumeSerialNumber = (ULONGLONG)n.volume.QuadPart; std::memcpy(id.FileId, n.id128, 16); return stat_result(p, fd, d, bi.nNumberOfLinks, id.VolumeSerialNumber, id.FileId, 0);
        }
        if ((lost == ERROR_FILE_NOT_FOUND || lost == ERROR_PATH_NOT_FOUND || lost == ERROR_NOT_READY || lost == ERROR_BAD_NET_NAME)) win_err(p);
        h = open_meta(p, FILE_READ_ATTRIBUTES, follow);
        if (h == INVALID_HANDLE_VALUE && follow && GetLastError() == ERROR_CANT_ACCESS_FILE) h = open_meta(p, FILE_READ_ATTRIBUTES, false);
        if (h == INVALID_HANDLE_VALUE) { DWORD e = GetLastError(); if ((e != ERROR_ACCESS_DENIED && e != ERROR_SHARING_VIOLATION) || !GetFileAttributesExW(upath(p).c_str(), GetFileExInfoStandard, &d)) { SetLastError(e); win_err(p); } }
    }
    if (h != INVALID_HANDLE_VALUE) {
        DWORD t = GetFileType(h);
        if (t != FILE_TYPE_DISK) { if (fd < 0) CloseHandle(h); std::vector<V> v(7, V::Int(0)); v[0] = V::Int(t == FILE_TYPE_PIPE ? 0010000 : 0020000); int64_t z[4] = {0, 0, 0, 0}; V r = stat_row(v, z, 1); auto x = to_vec(r); x.push_back(V::Int(0)); x.push_back(V::Int(0)); return tuple(std::move(x)); }
        FILE_ATTRIBUTE_TAG_INFO ti{}; bool ok = GetFileInformationByHandle(h, &bi); DWORD e = GetLastError(); if (ok && (bi.dwFileAttributes & FILE_ATTRIBUTE_REPARSE_POINT) && GetFileInformationByHandleEx(h, FileAttributeTagInfo, &ti, sizeof ti)) tag = ti.ReparseTag;
        if (!GetFileInformationByHandleEx(h, (FILE_INFO_BY_HANDLE_CLASS)18 /* FileIdInfo */, &id, sizeof id)) { id.VolumeSerialNumber = bi.dwVolumeSerialNumber; uint64_t n = (uint64_t)bi.nFileIndexHigh << 32 | bi.nFileIndexLow; std::memcpy(id.FileId, &n, 8); }
        if (fd < 0) CloseHandle(h); if (!ok) { SetLastError(e); win_err(p); }
        d.dwFileAttributes = bi.dwFileAttributes; d.ftCreationTime = bi.ftCreationTime; d.ftLastAccessTime = bi.ftLastAccessTime; d.ftLastWriteTime = bi.ftLastWriteTime; d.nFileSizeHigh = bi.nFileSizeHigh; d.nFileSizeLow = bi.nFileSizeLow;
    }
    return stat_result(p, fd, d, bi.nNumberOfLinks, id.VolumeSerialNumber, id.FileId, tag);
}
static void set_times(const std::string& p, int fd, bool now, int64_t at, int64_t mt, bool follow) {
    HANDLE h = fd >= 0 ? (HANDLE)_get_osfhandle(fd) : open_meta(p, FILE_WRITE_ATTRIBUTES, follow); if (h == INVALID_HANDLE_VALUE) { if (fd >= 0) { errno = EBADF; fd_err(); } win_err(p); }
    FILETIME a, m; if (now) { GetSystemTimeAsFileTime(&a); m = a; } else { auto f = [](int64_t n) { uint64_t t = (uint64_t)((n >= 0 ? n / 100 : -((-n + 99) / 100)) + 116444736000000000LL); FILETIME x; x.dwHighDateTime = (DWORD)(t >> 32); x.dwLowDateTime = (DWORD)t; return x; }; a = f(at); m = f(mt); }
    bool ok = SetFileTime(h, nullptr, &a, &m); DWORD e = GetLastError(); if (fd < 0) CloseHandle(h); if (!ok) { SetLastError(e); win_err(p); }
}
#else
static V file_stat(const std::string& p, int fd, bool follow) {
    struct stat st; if (fd < 0) no_nul(p); if (fd >= 0 ? ::fstat(fd, &st) : follow ? ::stat(p.c_str(), &st) : ::lstat(p.c_str(), &st)) { if (fd >= 0) fd_err(); fs_err(std::error_code(errno, std::generic_category()), p); }
#ifdef __APPLE__
    auto ns = [](const timespec& t) { return (int64_t)t.tv_sec * 1000000000 + t.tv_nsec; }; int64_t t[3] = {ns(st.st_atimespec), ns(st.st_mtimespec), ns(st.st_ctimespec)};
#else
    auto ns = [](const timespec& t) { return (int64_t)t.tv_sec * 1000000000 + t.tv_nsec; }; int64_t t[3] = {ns(st.st_atim), ns(st.st_mtim), ns(st.st_ctim)};
#endif
    V r = stat_row({V::Int((int64_t)st.st_mode), V::Int((int64_t)st.st_ino), V::Int((int64_t)st.st_dev), V::Int((int64_t)st.st_nlink), V::Int((int64_t)st.st_uid), V::Int((int64_t)st.st_gid), V::Int((int64_t)st.st_size)}, t, 0);
    auto x = to_vec(r); x.push_back(V::Int((int64_t)st.st_blksize)); x.push_back(V::Int((int64_t)st.st_blocks)); x.push_back(V::Int((int64_t)st.st_rdev)); return tuple(std::move(x));
}
static void set_times(const std::string& p, int fd, bool now, int64_t at, int64_t mt, bool follow) {
    auto f = [](int64_t n) { timespec t; t.tv_sec = (time_t)(n >= 0 ? n / 1000000000 : -((-n + 999999999) / 1000000000)); t.tv_nsec = (long)(n - (int64_t)t.tv_sec * 1000000000); return t; }; timespec t[2] = {f(at), f(mt)};
    if (fd >= 0 ? ::futimens(fd, now ? nullptr : t) : ::utimensat(AT_FDCWD, p.c_str(), now ? nullptr : t, follow ? 0 : AT_SYMLINK_NOFOLLOW)) { if (fd >= 0) fd_err(); fs_err(std::error_code(errno, std::generic_category()), p); }
}
#endif
static size_t slash(const std::string& s) {
#ifdef _WIN32
    return s.find_last_of("/\\");
#else
    return s.rfind('/');
#endif
}
static std::string env_key(std::string s) {
#ifdef _WIN32
    for (auto& c : s) c = (char)std::toupper((unsigned char)c);
#endif
    return s;
}
// exec and spawn: mode < 0 takes the place of this program. The result is an exit code (mode 0) or a process.
static V start_program(Args a) {
    int mode = (int)index_of(a[0]); std::string path = fs_path(a[1]); std::vector<V> args = to_vec(a[2]), env = to_vec(a[3]); bool say = truth(a[4]);
#ifdef _WIN32
    auto wide = [](const std::vector<V>& v) { std::vector<std::wstring> r; for (auto& x : v) r.push_back(upath(to_str(x)).wstring()); return r; };
    auto ptrs = [](const std::vector<std::wstring>& v) { std::vector<const wchar_t*> r; for (auto& x : v) r.push_back(x.c_str()); r.push_back(nullptr); return r; };
    auto wa = wide(args), we = wide(env); auto pa = ptrs(wa), pe = ptrs(we); std::wstring file = upath(path).wstring(); intptr_t r;
    if (mode < 0) r = _wexecve(file.c_str(), pa.data(), pe.data()); else { Unlocked u; r = _wspawnve(mode, file.c_str(), pa.data(), pe.data()); }
#else
    std::vector<std::string> sa, se; for (auto& x : args) sa.push_back(to_str(x)); for (auto& x : env) se.push_back(to_str(x));
    auto ptrs = [](std::vector<std::string>& v) { std::vector<char*> r; for (auto& x : v) r.push_back(&x[0]); r.push_back(nullptr); return r; };
    auto pa = ptrs(sa), pe = ptrs(se); int64_t r = -1;
    if (mode < 0) ::execve(path.c_str(), pa.data(), pe.data());
    else {
        pid_t pid = ::fork(); if (!pid) { ::execve(path.c_str(), pa.data(), pe.data()); ::_exit(127); }
        r = pid; if (pid > 0 && mode == 0) { int st = 0; { Unlocked u; while (::waitpid(pid, &st, 0) < 0 && errno == EINTR) {} } return V::Int(WIFSIGNALED(st) ? -WTERMSIG(st) : WEXITSTATUS(st)); }
    }
#endif
    if (r == -1) { if (say) fs_err(std::error_code(errno, std::generic_category()), path); fd_err(); } return V::Int((int64_t)r);
}
#ifdef _WIN32
static V wide_list(const wchar_t* b, size_t n) { std::vector<V> r; for (size_t i = 0; i < n && b[i];) { std::wstring w(b + i); i += w.size() + 1; r.push_back(str(from_wide(w))); } return list(std::move(r)); }      // strings that end in 0, one after the other
#endif
static V mod_os() {
    namespace fs = std::filesystem; V m = new_module("_os", {}); mset(m, "sep", str(std::string(1, (char)fs::path::preferred_separator)));
#ifdef _WIN32
    mset(m, "name", str("nt")); mset(m, "linesep", str("\r\n")); char** env = _environ;
#else
    mset(m, "name", str("posix")); mset(m, "linesep", str("\n")); char** env = environ;
#endif
    V ev = dict(); auto put = [&](const std::string& s) { size_t p = s.find('=', 1); if (p != std::string::npos) ev.as<DictObj>()->put(str(env_key(s.substr(0, p))), str(s.substr(p + 1))); };
#ifdef _WIN32
    (void)env; if (wchar_t* w = GetEnvironmentStringsW()) { for (wchar_t* e = w; *e; e += wcslen(e) + 1) if (*e != L'=') put(pathstr(std::filesystem::path(e))); FreeEnvironmentStringsW(w); }
#else
    for (char** e = env; e && *e; ++e) put(*e);
#endif
    env_dict = ev; mset(m, "environ", ev);
    mfn(m, "getenv", FN { const V* e = env_dict.as<DictObj>()->get(str(env_key(S(a[0])))); return e ? *e : a.n > 1 ? a[1] : V::Nil(); }); mfn(m, "getcwd", FN { return str(pathstr(fs::current_path())); }); mfn(m, "chdir", FN {
#ifdef _WIN32
        if (std::string p = fs_path(a[0]); !SetCurrentDirectoryW(upath(p).c_str())) win_err(p);
        { std::wstring at(32768, L'\0'); DWORD n = GetCurrentDirectoryW((DWORD)at.size(), &at[0]); at.resize(n); if (n > 1 && at[1] == L':') { wchar_t name[] = {L'=', at[0], L':', 0}; SetEnvironmentVariableW(name, at.c_str()); } }      // the current directory of each drive
        return V::Nil();
#endif
        std::error_code e; fs::current_path(upath(fs_path(a[0])), e); if (e) fs_err(e, fs_path(a[0])); return V::Nil(); });
    mfn(m, "listdir", FN { std::string p = a.n ? fs_path(a[0]) : "."; std::error_code e; std::vector<V> r;
#ifdef _WIN32
        { WIN32_FIND_DATAW d; HANDLE h = p.empty() ? INVALID_HANDLE_VALUE : FindFirstFileW((upath(p) / L"*.*").c_str(), &d); DWORD bad = GetLastError();
          if (h != INVALID_HANDLE_VALUE) { do if (std::wcscmp(d.cFileName, L".") && std::wcscmp(d.cFileName, L"..")) r.push_back(str(from_wide(d.cFileName))); while (FindNextFileW(h, &d)); FindClose(h); return list(r); }
          if (p.empty()) { SetLastError(ERROR_PATH_NOT_FOUND); try { win_err(); } catch (PyExc& e) { setattr(e.v, intern("filename"), str("")); throw; } }
          if (bad == ERROR_FILE_NOT_FOUND) return list(r); for (auto& n : resource_dir(p)) r.push_back(str(n)); if (!r.empty()) return list(r); SetLastError(bad); win_err(p); }
#endif
        fs::directory_iterator it(upath(p), e); if (e) { for (auto& n : resource_dir(p)) r.push_back(str(n)); if (!r.empty()) return list(r); fs_err(e, p); } for (auto& x : it) r.push_back(str(pathstr(x.path().filename()))); return list(r); });
#ifdef _WIN32
    mfn(m, "remove", FN {                          // a link to a folder is a folder for Windows
        std::string p = fs_path(a[0]); std::wstring w = upath(p).wstring(); WIN32_FIND_DATAW d; bool link = false; DWORD at = GetFileAttributesW(w.c_str());
        if (at != INVALID_FILE_ATTRIBUTES && (at & FILE_ATTRIBUTE_DIRECTORY) && (at & FILE_ATTRIBUTE_REPARSE_POINT)) { HANDLE h = FindFirstFileW(w.c_str(), &d); if (h != INVALID_HANDLE_VALUE) { link = d.dwReserved0 == IO_REPARSE_TAG_SYMLINK || d.dwReserved0 == IO_REPARSE_TAG_MOUNT_POINT; FindClose(h); } }
        if (!(link ? RemoveDirectoryW(w.c_str()) : DeleteFileW(w.c_str()))) win_err(p); return V::Nil(); });
    mfn(m, "rmdir", FN { std::string p = fs_path(a[0]); if (!RemoveDirectoryW(upath(p).c_str())) win_err(p); return V::Nil(); });
    mfn(m, "mkdir", FN {
        std::string p = fs_path(a[0]); std::wstring w = upath(p).wstring(); SECURITY_ATTRIBUTES sa{sizeof sa, nullptr, FALSE};
        if (index_of(a[1]) == 0700 && !ConvertStringSecurityDescriptorToSecurityDescriptorW(L"D:P(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)(A;OICI;FA;;;OW)", 1, &sa.lpSecurityDescriptor, nullptr)) win_err(p);      // only for its owner, as CPython
        bool ok = CreateDirectoryW(w.c_str(), sa.lpSecurityDescriptor ? &sa : nullptr); DWORD e = GetLastError(); if (sa.lpSecurityDescriptor) LocalFree(sa.lpSecurityDescriptor); if (!ok) { SetLastError(e); win_err(p); } return V::Nil(); });
    mfn(m, "rename", FN { std::string p = fs_path(a[0]); std::wstring to = upath(fs_path(a[1])).wstring(); if (!MoveFileExW(upath(p).c_str(), to.c_str(), truth(a[2]) ? MOVEFILE_REPLACE_EXISTING : 0)) win_err2(p, fs_path(a[1])); return V::Nil(); });
#else
    mfn(m, "remove", FN { std::string p = fs_path(a[0]); if (::unlink(no_nul(p).c_str())) fs_err(std::error_code(errno, std::generic_category()), p); return V::Nil(); });
    mfn(m, "rmdir", FN { std::string p = fs_path(a[0]); if (::rmdir(no_nul(p).c_str())) fs_err(std::error_code(errno, std::generic_category()), p); return V::Nil(); });
    mfn(m, "mkdir", FN { std::string p = fs_path(a[0]); if (::mkdir(no_nul(p).c_str(), (mode_t)index_of(a[1]))) fs_err(std::error_code(errno, std::generic_category()), p); return V::Nil(); });
    mfn(m, "rename", FN { std::string p = fs_path(a[0]), to = fs_path(a[1]); if (::rename(no_nul(p).c_str(), no_nul(to).c_str())) fs_err2(std::error_code(errno, std::generic_category()), p, to); return V::Nil(); });
#endif
    mfn(m, "cpu_count", FN { return V::Int(std::thread::hardware_concurrency()); });
    mfn(m, "strerror", FN { return str(std::strerror((int)index_of(a[0]))); }); mfn(m, "abort", FN { std::fflush(stdout); std::signal(SIGABRT, SIG_DFL); std::abort(); return V::Nil(); });
    mfn(m, "umask", FN { return V::Int((int64_t)::umask((int)index_of(a[0]))); }); mfn(m, "fd_dup2", FN { int f = (int)index_of(a[0]), g = (int)index_of(a[1]); if (::dup2(f, g) < 0) fd_err(); return V::Int(g); });
#ifdef _WIN32
    mfn(m, "getppid", FN { return V::Int((int64_t)parent_pid()); }); mfn(m, "getlogin", FN { wchar_t b[257]; DWORD n = 257; if (!GetUserNameW(b, &n)) win_err(); return str(pathstr(std::filesystem::path(b))); });
    mfn(m, "kill", FN { if (int64_t s = index_of(a[1]); s == CTRL_C_EVENT || s == CTRL_BREAK_EVENT) { if (!GenerateConsoleCtrlEvent((DWORD)s, (DWORD)index_of(a[0]))) win_err(); return V::Nil(); }
        HANDLE h = OpenProcess(PROCESS_TERMINATE, FALSE, (DWORD)index_of(a[0])); if (!h) win_err(); bool ok = TerminateProcess(h, (UINT)index_of(a[1])); DWORD e = GetLastError(); CloseHandle(h); if (!ok) { SetLastError(e); win_err(); } return V::Nil(); });
    mfn(m, "waitpid", FN { int st = 0; intptr_t p = (intptr_t)index_of(a[0]), r; int o = (int)index_of(a[1]); { Unlocked u; r = _cwait(&st, p, o); } if (r < 0) fd_err(); return tuple({V::Int((int64_t)r), V::Int((int64_t)(unsigned)st << 8)}); });
    mfn(m, "device_encoding", FN { int f = (int)index_of(a[0]); UINT cp = !_isatty(f) ? 0 : f == 0 ? GetConsoleCP() : f == 1 || f == 2 ? GetConsoleOutputCP() : 0; return cp ? str("cp" + std::to_string(cp)) : V::Nil(); });
    mfn(m, "drives", FN { wchar_t b[256]; DWORD n = GetLogicalDriveStringsW(256, b); if (!n) win_err(); return wide_list(b, n); });
    mfn(m, "volumes", FN { wchar_t b[MAX_PATH + 1]; std::vector<V> r; HANDLE h = FindFirstVolumeW(b, MAX_PATH + 1); if (h == INVALID_HANDLE_VALUE) win_err(); do r.push_back(str(from_wide(b))); while (FindNextVolumeW(h, b, MAX_PATH + 1)); DWORD e = GetLastError(); FindVolumeClose(h); if (e != ERROR_NO_MORE_FILES) ext::win_error((int)e); return list(std::move(r)); });
    mfn(m, "mounts", FN { std::wstring v = wide_name(fs_path(a[0])), b(MAX_PATH + 1, 0); DWORD n = 0; while (!GetVolumePathNamesForVolumeNameW(v.c_str(), b.data(), (DWORD)b.size(), &n)) { if (GetLastError() != ERROR_MORE_DATA) win_err(); b.resize(n); } return wide_list(b.c_str(), n); });
    mfn(m, "fd_chmod", FN { HANDLE h = (HANDLE)_get_osfhandle((int)index_of(a[0])); FILE_BASIC_INFO i; if (h == INVALID_HANDLE_VALUE) ext::win_error(ERROR_INVALID_HANDLE); if (!GetFileInformationByHandleEx(h, FileBasicInfo, &i, sizeof i)) win_err(); if (index_of(a[1]) & 0200) i.FileAttributes &= ~FILE_ATTRIBUTE_READONLY; else i.FileAttributes |= FILE_ATTRIBUTE_READONLY; if (!SetFileInformationByHandle(h, FileBasicInfo, &i, sizeof i)) win_err(); return V::Nil(); });
    mfn(m, "get_blocking", FN { HANDLE h = (HANDLE)_get_osfhandle((int)index_of(a[0])); DWORD mode; if (h == INVALID_HANDLE_VALUE) fd_err(); if (!GetNamedPipeHandleStateW(h, &mode, nullptr, nullptr, nullptr, nullptr, 0)) win_err(); return V::Bool(!(mode & PIPE_NOWAIT)); });
    mfn(m, "set_blocking", FN { HANDLE h = (HANDLE)_get_osfhandle((int)index_of(a[0])); DWORD mode; if (h == INVALID_HANDLE_VALUE) fd_err(); if (!GetNamedPipeHandleStateW(h, &mode, nullptr, nullptr, nullptr, nullptr, 0)) win_err(); mode = truth(a[1]) ? mode & ~PIPE_NOWAIT : mode | PIPE_NOWAIT; if (!SetNamedPipeHandleState(h, &mode, nullptr, nullptr)) win_err(); return V::Nil(); });
    mfn(m, "add_dll", FN { std::wstring p = wide_name(fs_path(a[0])); auto k = AddDllDirectory(p.c_str()); if (!k) { DWORD e = GetLastError(); ext::win_error((int)e); } return V::Int((int64_t)(intptr_t)k); });
    mfn(m, "remove_dll", FN { if (!RemoveDllDirectory((DLL_DIRECTORY_COOKIE)(intptr_t)index_of(a[0]))) win_err(); return V::Nil(); });
    mfn(m, "get_inheritable", FN { DWORD f; HANDLE h = (HANDLE)_get_osfhandle((int)index_of(a[0])); if (h == INVALID_HANDLE_VALUE) fd_err(); if (!GetHandleInformation(h, &f)) win_err(); return V::Bool(f & HANDLE_FLAG_INHERIT); });
    mfn(m, "set_inheritable", FN { HANDLE h = (HANDLE)_get_osfhandle((int)index_of(a[0])); if (h == INVALID_HANDLE_VALUE) fd_err(); if (!SetHandleInformation(h, HANDLE_FLAG_INHERIT, truth(a[1]) ? HANDLE_FLAG_INHERIT : 0)) win_err(); return V::Nil(); });
    mfn(m, "get_handle_inheritable", FN { DWORD f; if (!GetHandleInformation((HANDLE)(intptr_t)index_of(a[0]), &f)) win_err(); return V::Bool(f & HANDLE_FLAG_INHERIT); });
    mfn(m, "set_handle_inheritable", FN { if (!SetHandleInformation((HANDLE)(intptr_t)index_of(a[0]), HANDLE_FLAG_INHERIT, truth(a[1]) ? HANDLE_FLAG_INHERIT : 0)) win_err(); return V::Nil(); });
    mfn(m, "startfile", FN { std::wstring p = upath(fs_path(a[0])).wstring(), op = upath(fs_path(a[1])).wstring(); typedef HINSTANCE(WINAPI * F)(HWND, LPCWSTR, LPCWSTR, LPCWSTR, LPCWSTR, int); static F f = (F)(void*)GetProcAddress(LoadLibraryExW(L"shell32.dll", nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32), "ShellExecuteW"); if ((intptr_t)f(nullptr, op.empty() ? nullptr : op.c_str(), p.c_str(), nullptr, nullptr, SW_SHOWNORMAL) <= 32) win_err(); return V::Nil(); });
#else
    mfn(m, "getppid", FN { return V::Int((int64_t)::getppid()); }); mfn(m, "getlogin", FN { const char* n = ::getlogin(); if (!n) fd_err(); return str(n); });
    mfn(m, "kill", FN { if (::kill((pid_t)index_of(a[0]), (int)index_of(a[1]))) fd_err(); return V::Nil(); });
    mfn(m, "get_inheritable", FN { int f = fcntl((int)index_of(a[0]), F_GETFD); if (f < 0) fd_err(); return V::Bool(!(f & FD_CLOEXEC)); });
    mfn(m, "fd_chmod", FN { if (::fchmod((int)index_of(a[0]), (mode_t)index_of(a[1]))) fd_err(); return V::Nil(); });
    mfn(m, "device_encoding", FN { return ::isatty((int)index_of(a[0])) ? str("UTF-8") : V::Nil(); });
    mfn(m, "set_blocking", FN { int d = (int)index_of(a[0]), f = fcntl(d, F_GETFL); if (f < 0 || fcntl(d, F_SETFL, truth(a[1]) ? f & ~O_NONBLOCK : f | O_NONBLOCK) < 0) fd_err(); return V::Nil(); });
    mfn(m, "get_blocking", FN { int f = fcntl((int)index_of(a[0]), F_GETFL); if (f < 0) fd_err(); return V::Bool(!(f & O_NONBLOCK)); });
    mfn(m, "sysconf", FN { errno = 0; long r = ::sysconf((int)index_of(a[0])); if (r < 0 && errno) fd_err(); return V::Int((int64_t)r); });
    mfn(m, "chown", FN { std::string p = fs_path(a[0]); auto u = (uid_t)index_of(a[1]); auto g = (gid_t)index_of(a[2]); no_nul(p); if (truth(a[3]) ? ::chown(p.c_str(), u, g) : ::lchown(p.c_str(), u, g)) fs_err(std::error_code(errno, std::generic_category()), p); return V::Nil(); });
    mfn(m, "mkfifo", FN { std::string p = fs_path(a[0]); if (::mkfifo(no_nul(p).c_str(), (mode_t)index_of(a[1]))) fs_err(std::error_code(errno, std::generic_category()), p); return V::Nil(); });
    mfn(m, "alarm", FN { return V::Int((int64_t)::alarm((unsigned)index_of(a[0]))); });
    mfn(m, "wake_fd", FN { int old = wake_fd; wake_fd = (int)index_of(a[0]); return V::Int(old); });
    mfn(m, "fork", FN { pid_t p = ::fork(); if (p < 0) fd_err(); if (!p) forked(); return V::Int((int64_t)p); });
    mfn(m, "waitpid", FN { pid_t p = (pid_t)index_of(a[0]), r; int o = (int)index_of(a[1]), st = 0; for (;;) { { Unlocked u; r = ::waitpid(p, &st, o); } if (r >= 0) break; if (errno != EINTR) fd_err(); run_signals(); } return tuple({V::Int((int64_t)r), V::Int(st)}); });
    mfn(m, "ids", FN { return tuple({V::Int((int64_t)::getuid()), V::Int((int64_t)::geteuid()), V::Int((int64_t)::getgid()), V::Int((int64_t)::getegid()), V::Int((int64_t)::getpgrp())}); });
    mfn(m, "getpgid", FN { pid_t r = ::getpgid((pid_t)index_of(a[0])); if (r < 0) fd_err(); return V::Int((int64_t)r); }); mfn(m, "getsid", FN { pid_t r = ::getsid((pid_t)index_of(a[0])); if (r < 0) fd_err(); return V::Int((int64_t)r); });
    mfn(m, "setsid", FN { if (::setsid() < 0) fd_err(); return V::Nil(); }); mfn(m, "setpgid", FN { if (::setpgid((pid_t)index_of(a[0]), (pid_t)index_of(a[1]))) fd_err(); return V::Nil(); });
    mfn(m, "killpg", FN { if (::killpg((pid_t)index_of(a[0]), (int)index_of(a[1]))) fd_err(); return V::Nil(); });
    mfn(m, "uname", FN { struct utsname u; if (::uname(&u)) fd_err(); return tuple({str(u.sysname), str(u.nodename), str(u.release), str(u.version), str(u.machine)}); });
    mfn(m, "statvfs", FN { struct statvfs s; int r; std::string p; if (is_int(a[0])) r = ::fstatvfs((int)index_of(a[0]), &s); else { p = fs_path(a[0]); r = ::statvfs(no_nul(p).c_str(), &s); } if (r) { if (is_int(a[0])) fd_err(); fs_err(std::error_code(errno, std::generic_category()), p); }
        std::vector<V> v; for (uint64_t x : {(uint64_t)s.f_bsize, (uint64_t)s.f_frsize, (uint64_t)s.f_blocks, (uint64_t)s.f_bfree, (uint64_t)s.f_bavail, (uint64_t)s.f_files, (uint64_t)s.f_ffree, (uint64_t)s.f_favail, (uint64_t)s.f_flag, (uint64_t)s.f_namemax}) v.push_back(V::Int((int64_t)x)); return tuple(std::move(v)); });
    mfn(m, "set_inheritable", FN { if (fcntl((int)index_of(a[0]), F_SETFD, truth(a[1]) ? 0 : FD_CLOEXEC) < 0) fd_err(); return V::Nil(); });
#endif
    // File descriptors
    mfn(m, "fd_open", FN {
        std::string p = fs_path(a[0]); int fl = (int)index_of(a[1]), mode = (int)index_of(a[2]);
#ifdef _WIN32
        int fd = _wopen(upath(p).c_str(), fl | _O_NOINHERIT, mode & 0600 ? (mode & 0200 ? _S_IREAD | _S_IWRITE : _S_IREAD) : 0);
#else
        int fd = ::open(no_nul(p).c_str(), fl | O_CLOEXEC, mode);
#endif
        if (fd < 0) fs_err(std::error_code(errno, std::generic_category()), p); return V::Int(fd); });
    mfn(m, "fd_read", FN { int64_t n = index_of(a[1]); if (n < 0) { errno = EINVAL; fd_err(); } std::string s((size_t)std::min<int64_t>(n, INT32_MAX), 0); int fd = (int)index_of(a[0]); int64_t k; { Unlocked u; k = ::read(fd, &s[0], (unsigned)s.size()); no_data(k); } if (k < 0) fd_err(); s.resize((size_t)k); return bytes(s); });
    mfn(m, "fd_write", FN { const V& b = uw(a[1]); if (!b.is(K_BYTES) && !is_buffer(a[1])) raise(E_TypeError, "a bytes-like object is required, not '" + tname(a[1]) + "'"); std::string c = b.is(K_BYTES) ? gl_used ? b.as<BytesObj>()->s : std::string() : buffer_of(a[1]); const std::string& s = b.is(K_BYTES) && !gl_used ? b.as<BytesObj>()->s : c;
        int fd = (int)index_of(a[0]); int64_t k; { Unlocked u; k = os_write(fd, s.data(), std::min<size_t>(s.size(), INT32_MAX)); } if (k < 0) fd_err(); return V::Int(k); });
    mfn(m, "fd_close", FN { if (::close((int)index_of(a[0]))) fd_err(); return V::Nil(); }); mfn(m, "fd_dup", FN { int f = ::dup((int)index_of(a[0])); if (f < 0) fd_err(); return V::Int(f); });
    mfn(m, "fd_isatty", FN { return V::Bool(isatty((int)index_of(a[0])) != 0); });
#ifdef _WIN32
    mfn(m, "fd_pipe", FN { int f[2]; if (_pipe(f, 65536, _O_BINARY | _O_NOINHERIT)) fd_err(); return tuple({V::Int(f[0]), V::Int(f[1])}); });
    mfn(m, "fd_seek", FN { int64_t r = _lseeki64((int)index_of(a[0]), index_of(a[1]), (int)index_of(a[2])); if (r < 0) fd_err(); return V::Int(r); });
    mfn(m, "fd_truncate", FN { int e = _chsize_s((int)index_of(a[0]), index_of(a[1])); if (e) { errno = e; fd_err(); } return V::Nil(); });
    mfn(m, "fd_sync", FN { if (_commit((int)index_of(a[0]))) fd_err(); return V::Nil(); });
#else
    mfn(m, "fd_pipe", FN { int f[2]; if (::pipe2(f, O_CLOEXEC)) fd_err(); return tuple({V::Int(f[0]), V::Int(f[1])}); });
    mfn(m, "fd_seek", FN { int64_t r = ::lseek((int)index_of(a[0]), index_of(a[1]), (int)index_of(a[2])); if (r < 0) fd_err(); return V::Int(r); });
    mfn(m, "fd_truncate", FN { if (::ftruncate((int)index_of(a[0]), index_of(a[1]))) fd_err(); return V::Nil(); });
    mfn(m, "fd_sync", FN { if (::fsync((int)index_of(a[0]))) fd_err(); return V::Nil(); });
#endif
    mfn(m, "stat", FN {
        if (is_int(a[0])) return file_stat("", (int)index_of(a[0]), true); std::string p = fs_path(a[0]);
        try { return file_stat(p, -1, truth(a[1])); } catch (PyExc&) {
            auto r = resource_at(p); if (!r && resource_dir(p).empty()) throw; auto x = to_vec(file_stat(exe_path(), -1, true)); x[0] = V::Int(r ? 0100444 : 0040555); x[6] = V::Int(r ? (int64_t)r->size() : 0);
#ifdef _WIN32
            if (x.size() > 2) x[x.size() - 2] = V::Int(r ? FILE_ATTRIBUTE_READONLY : FILE_ATTRIBUTE_DIRECTORY);
#endif
            return tuple(std::move(x)); } });
    mfn(m, "chmod", FN {     // False: the links of this system have no permissions
        std::string p = fs_path(a[0]); int64_t mode = index_of(a[1]); bool follow = truth(a[2]);
#ifdef _WIN32
        if (follow) {
            HANDLE h = open_meta(p, FILE_READ_ATTRIBUTES | FILE_WRITE_ATTRIBUTES, true); if (h == INVALID_HANDLE_VALUE) win_err(p); FILE_BASIC_INFO i; bool ok = GetFileInformationByHandleEx(h, FileBasicInfo, &i, sizeof i);
            if (ok) { if (mode & 0200) i.FileAttributes &= ~FILE_ATTRIBUTE_READONLY; else i.FileAttributes |= FILE_ATTRIBUTE_READONLY; ok = SetFileInformationByHandle(h, FileBasicInfo, &i, sizeof i); }
            DWORD e = GetLastError(); CloseHandle(h); if (!ok) { SetLastError(e); win_err(p); } return V::Bool(true);
        }
        std::wstring w = upath(p).wstring(); DWORD at = GetFileAttributesW(w.c_str()); if (at == INVALID_FILE_ATTRIBUTES || !SetFileAttributesW(w.c_str(), mode & 0200 ? at & ~FILE_ATTRIBUTE_READONLY : at | FILE_ATTRIBUTE_READONLY)) win_err(p);
#else
        if (follow ? ::chmod(p.c_str(), (mode_t)mode) : ::fchmodat(AT_FDCWD, p.c_str(), (mode_t)mode, AT_SYMLINK_NOFOLLOW)) { if (!follow && (errno == ENOTSUP || errno == EOPNOTSUPP)) return V::Bool(false); fs_err(std::error_code(errno, std::generic_category()), p); }
#endif
        return V::Bool(true); });
    mfn(m, "access", FN {
        std::string p = fs_path(a[0]); int mode = (int)index_of(a[1]);
#ifdef _WIN32
        DWORD at = GetFileAttributesW(upath(p).c_str()); if (at != INVALID_FILE_ATTRIBUTES) return V::Bool(!(mode & 2) || !(at & FILE_ATTRIBUTE_READONLY) || (at & FILE_ATTRIBUTE_DIRECTORY));
#else
        if (!::faccessat(AT_FDCWD, p.c_str(), mode, (truth(a[2]) ? AT_EACCESS : 0) | (truth(a[3]) ? 0 : AT_SYMLINK_NOFOLLOW))) return V::Bool(true); if (errno != ENOENT && errno != ENOTDIR) return V::Bool(false);
#endif
        return V::Bool(!(mode & 3) && (resource_at(p) || !resource_dir(p).empty())); });
    mfn(m, "utime", FN { bool now = a[1].none(); int64_t at = now ? 0 : index_of(a[1]), mt = now ? 0 : index_of(a[2]); set_times(is_int(a[0]) ? "" : fs_path(a[0]), is_int(a[0]) ? (int)index_of(a[0]) : -1, now, at, mt, truth(a[3])); return V::Nil(); });
#ifdef _WIN32
    mfn(m, "junction", FN {                        // _winapi.CreateJunction
        std::string p = fs_path(a[0]), q = fs_path(a[1]); std::wstring src = to_wide(p), dst = to_wide(q); if (src.compare(0, 4, L"\\??\\") == 0) { SetLastError(ERROR_INVALID_PARAMETER); win_err(); }
        if (GetFileAttributesW(src.c_str()) == INVALID_FILE_ATTRIBUTES) win_err(); DWORD n = GetFullPathNameW(src.c_str(), 0, nullptr, nullptr); if (!n) win_err();
        std::wstring full(n, L'\0'); full.resize(GetFullPathNameW(src.c_str(), n, &full[0], nullptr)); std::wstring real = L"\\??\\" + full, names = real + L'\0' + full + L'\0';
        if (names.size() * 2 + 16 > MAXIMUM_REPARSE_DATA_BUFFER_SIZE) { SetLastError(ERROR_FILENAME_EXCED_RANGE); win_err(); }
        WORD head[8] = {0, 0, (WORD)(names.size() * 2 + 8), 0, 0, (WORD)(real.size() * 2), (WORD)(real.size() * 2 + 2), (WORD)(full.size() * 2)}; DWORD tag = IO_REPARSE_TAG_MOUNT_POINT; std::memcpy(head, &tag, 4);
        std::string b((char*)head, 16); b.append((const char*)names.data(), names.size() * 2);
        if (!CreateDirectoryW(dst.c_str(), nullptr)) win_err();
        HANDLE h = CreateFileW(dst.c_str(), GENERIC_READ | GENERIC_WRITE, 0, nullptr, OPEN_EXISTING, FILE_FLAG_OPEN_REPARSE_POINT | FILE_FLAG_BACKUP_SEMANTICS, nullptr); if (h == INVALID_HANDLE_VALUE) win_err();
        bool ok = DeviceIoControl(h, FSCTL_SET_REPARSE_POINT, &b[0], (DWORD)b.size(), nullptr, 0, &n, nullptr); DWORD e = GetLastError(); CloseHandle(h); if (!ok) { SetLastError(e); win_err(); } return V::Nil(); });
    mfn(m, "symlink", FN {
        std::string p = fs_path(a[0]), q = fs_path(a[1]); fs::path src = upath(p), dst = upath(q); std::error_code e; std::wstring w = to_wide(p);
        DWORD fl = truth(a[2]) || fs::is_directory(src.is_absolute() || w.compare(0, 2, L"\\\\") == 0 /* \\?\C:\... is not absolute for the library */ ? src : dst.parent_path() / src, e) ? SYMBOLIC_LINK_FLAG_DIRECTORY : 0;
        if (!CreateSymbolicLinkW(dst.c_str(), w.c_str(), fl | 2 /* without being administrator */) && (GetLastError() != ERROR_INVALID_PARAMETER || !CreateSymbolicLinkW(dst.c_str(), w.c_str(), fl))) win_err2(p, q); return V::Nil(); });
    mfn(m, "readlink", FN {
        std::string p = fs_path(a[0]); HANDLE h = open_meta(p, 0, false); if (h == INVALID_HANDLE_VALUE) win_err(p); alignas(8) char b[16384]; DWORD n = 0;
        bool ok = DeviceIoControl(h, FSCTL_GET_REPARSE_POINT, nullptr, 0, b, sizeof b, &n, nullptr); DWORD e = GetLastError(); CloseHandle(h); if (!ok) { SetLastError(e); win_err(p); }
        DWORD tag; WORD off, len; std::memcpy(&tag, b, 4); std::memcpy(&off, b + 8, 2); std::memcpy(&len, b + 10, 2); size_t at = tag == IO_REPARSE_TAG_SYMLINK ? 20 : 16;
        if (tag != IO_REPARSE_TAG_SYMLINK && tag != IO_REPARSE_TAG_MOUNT_POINT) raise(E_ValueError, "not a symbolic link"); if (at + off + len > n) { SetLastError(ERROR_INVALID_REPARSE_DATA); win_err(p); }
        std::wstring w(len / 2, 0); std::memcpy(&w[0], b + at + off, len / 2 * 2); if (w.compare(0, 4, L"\\??\\") == 0) w[1] = L'\\'; return str(from_wide(w)); });
#else
    mfn(m, "symlink", FN { std::string p = fs_path(a[0]); if (::symlink(no_nul(p).c_str(), no_nul(fs_path(a[1])).c_str())) fs_err2(std::error_code(errno, std::generic_category()), p, fs_path(a[1])); return V::Nil(); });
    mfn(m, "readlink", FN { std::error_code e; auto p = fs::read_symlink(upath(fs_path(a[0])), e); if (e) fs_err(e, fs_path(a[0])); return str(pathstr(p)); });
#endif
    mfn(m, "link", FN { std::error_code e; fs::create_hard_link(upath(fs_path(a[0])), upath(fs_path(a[1])), e); if (e) fs_err2(e, fs_path(a[0]), fs_path(a[1])); return V::Nil(); });
    mfn(m, "truncate", FN { std::error_code e; fs::resize_file(upath(fs_path(a[0])), (uintmax_t)index_of(a[1]), e); if (e) fs_err(e, fs_path(a[0])); return V::Nil(); });
    mfn(m, "system", FN { std::fflush(stdout); sync_env(); 
#ifdef _WIN32
        return V::Int(_wsystem(upath(S(a[0])).c_str()));
#else
        return V::Int(std::system(no_nul(S(a[0])).c_str()));
#endif
        }); mfn(m, "start", FN { return start_program(a); }); mfn(m, "_exit", FN { std::_Exit((int)index_of(a[0])); return V::Nil(); });
    mfn(m, "urandom", FN { static std::random_device rd; std::string r; for (int64_t i = 0, n = index_of(a[0]); i < n; ++i) r += (char)rd(); return V(new BytesObj(r)); });
#ifdef _WIN32
    mfn(m, "getpid", FN { return V::Int((int64_t)GetCurrentProcessId()); });
    mfn(m, "terminal_size", FN { CONSOLE_SCREEN_BUFFER_INFO i; if (!GetConsoleScreenBufferInfo(GetStdHandle(STD_OUTPUT_HANDLE), &i)) return V::Nil(); return tuple({V::Int(i.srWindow.Right - i.srWindow.Left + 1), V::Int(i.srWindow.Bottom - i.srWindow.Top + 1)}); });
#else
    mfn(m, "getpid", FN { return V::Int((int64_t)::getpid()); });
    mfn(m, "terminal_size", FN { struct winsize w; if (ioctl(1, TIOCGWINSZ, &w)) return V::Nil(); return tuple({V::Int(w.ws_col), V::Int(w.ws_row)}); });
#endif
    return m;
}
struct MT { uint32_t s[624]; int i = 625;                       // Mersenne Twister, same streams as CPython
    void gen(uint32_t v) { s[0] = v; for (int k = 1; k < 624; ++k) s[k] = 1812433253u * (s[k - 1] ^ (s[k - 1] >> 30)) + k; i = 624; }
    void arr(const std::vector<uint32_t>& key) { gen(19650218u); int a = 1, b = 0, n = (int)key.size(); for (int k = std::max(624, n); k; --k) { s[a] = (s[a] ^ ((s[a - 1] ^ (s[a - 1] >> 30)) * 1664525u)) + key[b] + b; if (++a >= 624) { s[0] = s[623]; a = 1; } if (++b >= n) b = 0; } for (int k = 623; k; --k) { s[a] = (s[a] ^ ((s[a - 1] ^ (s[a - 1] >> 30)) * 1566083941u)) - a; if (++a >= 624) { s[0] = s[623]; a = 1; } } s[0] = 0x80000000u; }
    uint32_t next() { if (i > 624) { std::random_device r; arr({r(), r(), r(), r()}); } if (i >= 624) { for (int k = 0; k < 624; ++k) { uint32_t y = (s[k] & 0x80000000u) | (s[(k + 1) % 624] & 0x7fffffffu); s[k] = s[(k + 397) % 624] ^ (y >> 1) ^ (y & 1 ? 0x9908b0dfu : 0); } i = 0; } uint32_t y = s[i++]; y ^= y >> 11; y ^= (y << 7) & 0x9d2c5680u; y ^= (y << 15) & 0xefc60000u; return y ^ (y >> 18); }
};
struct MTObj : Obj { MT mt; MTObj() : Obj(K_ELLIPSIS) {} };
static V mod_re() { V m = new_module("_re", {}); mfn(m, "compile", re_compile); mfn(m, "words", re_words); mfn(m, "lower", re_lower); mfn(m, "cased", re_cased); mfn(m, "run", re_run); mfn(m, "setup", re_setup); mfn(m, "findall", re_findall); mfn(m, "split", re_split); mfn(m, "sub", re_sub); mfn(m, "slice", re_slice); mfn(m, "finditer", re_finditer); mfn(m, "sub_calls", re_sub_calls); return m; }
// random.Random: the usual calls; the Python versions in pylib/_random.py (names with an underscore more) say what is wrong with the others
static MT* mt_of(const Args& a) {
    static const int M = intern("_mt"); if (a.n < 1) raise(E_TypeError, "unbound method of Random needs an argument"); if (!a[0].is(K_INST) || (a.kw && !a.kw->v.empty())) return nullptr;
    V* p = a[0].as<InstObj>()->attrs.get(M, 0); auto m = p && p->is(K_ELLIPSIS) ? dynamic_cast<MTObj*>(p->o) : nullptr; return m ? &m->mt : nullptr;
}
static V slow_method(const Args& a, int id) { return call(getattr(a[0], id), Args{a.a + 1, a.n - 1, a.kw}); }
static V mt_random(const Args& a) {
    static const int SLOW = intern("_random_"); MT* mt = mt_of(a); if (mt && a.n != 1) raise(E_TypeError, "Random.random() takes no arguments (" + std::to_string(a.n - 1) + " given)"); if (!mt || a.n != 1) return slow_method(a, SLOW); uint32_t x = mt->next() >> 5, y = mt->next() >> 6; return V::Flt((x * 67108864.0 + y) * (1.0 / 9007199254740992.0));
}
static V mt_bits(const Args& a) {
    static const int SLOW = intern("_getrandbits_"); MT* mt = mt_of(a); if (mt && a.n != 2) raise(E_TypeError, "Random.getrandbits() takes exactly one argument (" + std::to_string(a.n - 1) + " given)"); if (!mt || a.n != 2 || a[1].t != INT || a[1].i < 1 || a[1].i > 32) return slow_method(a, SLOW); return V::Int(mt->next() >> (32 - a[1].i));
}
static V mt_below(const Args& a) {                   // random.Random._randbelow_with_getrandbits
    static const int BITS = intern("getrandbits"), SLOW = intern("_below_"); MT* mt = mt_of(a); if (!mt || a.n != 2 || a[1].t != INT || a[1].i < 1 || a[1].i > INT32_MAX) return slow_method(a, SLOW);
    const V* f = class_lookup(a[0], BITS); if (!f || !f->is(K_NATIVE) || f->as<NativeObj>()->fn != mt_bits || a[0].as<InstObj>()->attrs.get(BITS)) return slow_method(a, SLOW);
    int k = 32 - __builtin_clz((uint32_t)a[1].i); int64_t r; do r = mt->next() >> (32 - k); while (r >= a[1].i); return V::Int(r);
}
static V mod_random() {                                               // every function takes the generator first
    V m = new_module("_mt", {}); for (auto& [n, name, fn] : std::initializer_list<std::tuple<const char*, const char*, NF>>{{"m_random", "random", mt_random}, {"m_bits", "getrandbits", mt_bits}, {"m_below", "_randbelow_with_getrandbits", mt_below}}) { auto f = new NativeObj(name, fn); f->meth = true; m.as<ModuleObj>()->attrs.put(intern(n), V(f)); } mfn(m, "new", FN { return V(new MTObj); });
#define MT_ MT& mt = static_cast<MTObj*>(a[0].o)->mt
    mfn(m, "seed", FN { MT_; if (a[1].none()) { mt.i = 625; return V::Nil(); } const V& x = uw(a[1]); Big b; if (is_int(x)) b = to_big(x); else { uint64_t h = (uint64_t)hash(a[1]); b.d = {(uint32_t)h, (uint32_t)(h >> 32)}; if (!b.d[1]) b.d.pop_back(); if (!b.d[0] && b.d.size() == 1) b.d.clear(); } b.neg = false; if (b.d.empty()) b.d.push_back(0); mt.arr(b.d); return V::Nil(); });
    mfn(m, "random", FN { MT_; uint32_t x = mt.next() >> 5, y = mt.next() >> 6; return V::Flt((x * 67108864.0 + y) * (1.0 / 9007199254740992.0)); });
    mfn(m, "getrandbits", FN { MT_; int64_t k = index_of(a[1]); if (k < 0) raise(E_ValueError, "number of bits must be non-negative"); if (k <= 32) return V::Int(k ? mt.next() >> (32 - k) : 0); Big b; for (; k > 0; k -= 32) { uint32_t r = mt.next(); if (k < 32) r >>= 32 - k; b.d.push_back(r); } return from_big(b); });
    mfn(m, "getstate", FN { MT_; if (mt.i > 624) { mt.next(); --mt.i; } std::vector<V> r; for (uint32_t x : mt.s) r.push_back(V::Int(x)); r.push_back(V::Int(mt.i)); return tuple(r); });
    mfn(m, "setstate", FN { MT_; auto v = to_vec(a[1]); if (v.size() != 625) raise(E_ValueError, "state vector is the wrong size"); for (auto& x : v) if (!is_int(x)) raise(E_TypeError, "an integer is required"); int64_t at = index_of(v[624]); if (at < 0 || at > 624) raise(E_ValueError, "invalid state"); for (int i = 0; i < 624; ++i) mt.s[i] = (uint32_t)index_of(v[i]); mt.i = (int)index_of(v[624]); return V::Nil(); }); return m;
}
V absent(const char* n) { auto m = new ModuleObj; m->name = n; m->absent = true; return V(m); }
V left_out(const char* name) { raise(E_NotImplementedError, std::string("the library function ") + name + "() was left out because nothing in the program names it; mention its name in your code to include it"); return V(); }
static std::unordered_map<std::string, V (*)()>& natives() { static std::unordered_map<std::string, V (*)()> m; return m; }
void add_native(const char* n, V (*make)()) { natives()[n] = make; }
void runs_again(const V& m, void (*run)()) { runs()[m.o] = run; }
void add_compiled(const char* n, const V& (*get)(), int package) { compiled()[n] = {get, package}; }
namespace ext {
V*& this_context() { return own.context; }
V*& this_loop() { return own.loop; }
const V& unwrapped(const V& v) { return uw(v); }
std::string text(const V& v, const char* error) { std::string s = data(v); if (s.find((char)0) != std::string::npos) raise(E_ValueError, error); return s; }
std::string data(const V& v) { if (v.is(K_MEM)) if (auto m = v.as<MemObj>(); m->open && m->flat && m->n > 1 && m->step != m->size1) raise(E_BufferError, "memoryview: underlying buffer is not C-contiguous"); static int bu = intern("__buffer__"); if (v.is(K_INST)) if (const V* f = class_lookup(v, bu)) return data(call_unbound(*f, v, V::Int(0))); const V& x = uw(v); return x.is(K_STR) ? S(x) : x.is(K_BYTES) ? x.as<BytesObj>()->s : (raise(E_TypeError, "a bytes-like object is required, not '" + tname(v) + "'"), ""); }
V writable(const V& v, const std::string& who) {      // the bytes of a writable buffer
    V m = v.is(K_STR) || v.none() ? V() : mem_of(v); if (!m.set() || m.as<MemObj>()->ro) raise(E_TypeError, who + " must be read-write bytes-like object, not " + tname(v));
    if (m.as<MemObj>()->size1 == 1 && m.as<MemObj>()->flat) return m; V b = str("B"), t[2] = {m, b}; return mem_cast(Args{t, 2, nullptr});
}
int64_t integer(const V& v) { return index_of(v); }
double number(const V& v) { return num(v); }
void def(const V& m, const char* n, NF f) { mfn(m, n, f); }
void def(const V& m, const char* n, const V& v) { mset(m, n, v); }
[[noreturn]] void os_error(int code) {
#ifdef _WIN32
    char b[512]; DWORD n = 0; wchar_t w[512]; std::string s; if (code >= 10000 && (n = FormatMessageW(FORMAT_MESSAGE_FROM_SYSTEM | FORMAT_MESSAGE_IGNORE_INSERTS, nullptr, code, 0, w, 512, nullptr))) { while (n && (w[n - 1] <= L' ' || w[n - 1] == L'.')) --n; s = pathstr(std::filesystem::path(std::wstring(w, n))); } else s = code ? std::strerror(code) : "Error";
    if (code >= 10000) throw_exc(callv(E_OSError, V::Int(code), str(s), V::Nil(), V::Int(code)));
#else
    std::string s = code ? std::strerror(code) : "Error";                       // errno was not set
#endif
    throw_exc(callv(E_OSError, V::Int(code), str(s)));
}
}
V native_module(const char* n) {
    static std::unordered_map<std::string, V>* c = new std::unordered_map<std::string, V>(); std::string s = n; auto it = c->find(s); if (it != c->end()) return it->second;
    V m; if (s == "math") m = mod_math(); else if (s == "sys") m = mod_sys(); else if (s == "_time") m = mod_time(); else if (s == "_viper") m = mod_viper(); else if (s == "builtins") m = mod_builtins(); else if (s == "_os") m = mod_os(); else if (s == "_mt") m = mod_random(); else if (s == "_re") m = mod_re(); else if (natives().count(s)) m = natives()[s](); (*c)[s] = m; if (s[0] != '_') add_module(m); return m;
}
static void sync_env() {
    static std::map<std::string, std::string> now; static bool first = true; std::map<std::string, std::string> want; std::vector<V> it = to_vec(env_dict); for (auto& k : it) want[to_str(k)] = to_str(*env_dict.as<DictObj>()->get(k));
    auto set = [](const std::string& k, const std::string* v) {
#ifdef _WIN32
        _wputenv_s(upath(k).c_str(), v ? upath(*v).c_str() : L"");
#else
        if (v) setenv(k.c_str(), v->c_str(), 1); else unsetenv(k.c_str());
#endif
    };
    if (first) { first = false; for (auto& p : want) set(p.first, &p.second); } else { for (auto& p : now) if (!want.count(p.first)) set(p.first, nullptr); for (auto& p : want) { auto f = now.find(p.first); if (f == now.end() || f->second != p.second) set(p.first, &p.second); } }
    now = want;
}
#ifdef _WIN32
extern "C" int __cdecl __wgetmainargs(int*, wchar_t***, wchar_t***, int, int*);     // the arguments as Unicode
#endif
static const char* file_name(int line);
static void on_crash(int sig);
[[noreturn]] static void on_terminate() {              // an error of the runtime itself: say where the program was
    const char* what = "unknown error"; try { if (auto e = std::current_exception()) std::rethrow_exception(e); } catch (std::exception& e) { what = e.what(); } catch (...) {}
    std::fflush(stdout); std::fprintf(stderr, "Viper: internal error at %s, line %d: %s (this is a Viper bug, please report it)\n", file_name(cur_line), cur_line & LINE_MASK, what); std::_Exit(134);
}
void rt_init(int argc, char** argv) {
    std::set_new_handler([] {                          // no memory left, or somebody asked for more than there can be: MemoryError
        static thread_local bool busy = false; if (busy || !E_MemoryError.set()) throw std::bad_alloc(); struct On { On() { busy = true; } ~On() { busy = false; } } on; raise(E_MemoryError); });
    std::set_terminate(on_terminate); std::signal(SIGSEGV, [](int) { if (on_fault) { std::signal(SIGSEGV, on_crash); on_fault(); } std::fprintf(stderr, "Viper: segmentation fault at %s, line %d (this is a Viper bug, please report it)\n", file_name(cur_line), cur_line & LINE_MASK); std::_Exit(139); });
#ifdef _WIN32
    _setmode(_fileno(stdout), _O_BINARY); _setmode(0, _O_BINARY); SetConsoleOutputCP(65001); SetConsoleCP(65001);
#endif
    std::setlocale(LC_CTYPE, ""); std::setvbuf(stdout, nullptr, _IOFBF, 1 << 16);
    init_builtins(); init_str(); init_coll(); init_dunders(); builtin_arity();
    init_files();
    std::vector<V> av;
#ifdef _WIN32
    (void)argv; (void)argc; int n = 0, info = 0; wchar_t **w = nullptr, **we = nullptr; __wgetmainargs(&n, &w, &we, 0, &info); for (int i = 0; i < n; ++i) av.push_back(str(pathstr(std::filesystem::path(w[i]))));
#else
    for (int i = 0; i < argc; ++i) av.push_back(str(argv[i]));
#endif
    py_argv = list(av);
}
static const char* file_name(int line) { auto& f = file_names(); return line >> LINE_BITS < (int)f.size() ? f[line >> LINE_BITS] : "?"; }
static std::string last_name(const char* q) { std::string s = q; size_t i = s.rfind('.'); return i == std::string::npos ? s : s.substr(i + 1); }
static std::unordered_map<CellBox*, Obj*>& cell_objects() { static auto* m = new std::unordered_map<CellBox*, Obj*>(); return *m; }      // one object for each cell
struct CellInst : InstObj { Cell c; explicit CellInst(const Cell& x) : c(x) { cell_objects()[c.p] = this; } ~CellInst() { cell_objects().erase(c.p); } void gc_visit(const Visitor& g) override { InstObj::gc_visit(g); g(c); } };
static const V& cell_type();
static const Cell* cell_of(const V& v) { return v.is(K_INST) && is_same(V(v.as<InstObj>()->c()), cell_type()) ? &static_cast<CellInst*>(v.as<InstObj>())->c : nullptr; }
static V cell_object(const Cell& c) { auto& m = cell_objects(); auto it = m.find(c.p); if (it != m.end()) return V(it->second); auto o = new CellInst(c); V r(o); o->cls = cell_type(); return r; }
static V cells_compare(const Args& a, int op) {                      // the empty one comes first
    const Cell *x = cell_of(a[0]), *y = cell_of(a[1]); if (!x || !y) return NotImplemented; const V &p = **x, &q = **y;
    if (!p.set() || !q.set()) { int d = (int)p.set() - (int)q.set(); return V::Bool(op == 0 ? !d : op == 1 ? d != 0 : op == 2 ? d < 0 : op == 3 ? d <= 0 : op == 4 ? d > 0 : d >= 0); }
    return V::Bool(op == 0 ? eq(p, q) : op == 1 ? !eq(p, q) : op == 2 ? lt(p, q) : op == 3 ? le(p, q) : op == 4 ? gt(p, q) : ge(p, q));
}
static const V& cell_type() {
    static V t; if (!t.set()) {
        V O(C_object); auto c = mkcls("cell", {O}, K_NONOBJ, [](const Args& a) -> V { if (a.named()) raise(E_TypeError, "cell() takes no keyword arguments"); if (a.n > 1) raise(E_TypeError, "cell expected at most 1 argument, got " + std::to_string(a.n)); return cell_object(a.n ? Cell(a[0]) : Cell()); }); t = V(c); auto p = new PropObj; V keep(p); auto fn = [](const char* n, NF f) { return V(new NativeObj(n, f)); };
        p->get = fn("cell_contents", [](const Args& a) -> V { V x = *static_cast<CellInst*>(a[0].as<InstObj>())->c; if (!x.set()) raise(E_ValueError, "Cell is empty"); return x; });
        p->set = fn("cell_contents", [](const Args& a) -> V { *static_cast<CellInst*>(a[0].as<InstObj>())->c = a[1]; return V::Nil(); }); p->del = fn("cell_contents", [](const Args& a) -> V { *static_cast<CellInst*>(a[0].as<InstObj>())->c = V(); return V::Nil(); });
        c->attrs.put(intern("cell_contents"), keep); static const char* ops[] = {"__eq__", "__ne__", "__lt__", "__le__", "__gt__", "__ge__"}; c->attrs.put(intern("__hash__"), V::Nil());
        static const NF cmp[] = {[](const Args& a) { return cells_compare(a, 0); }, [](const Args& a) { return cells_compare(a, 1); }, [](const Args& a) { return cells_compare(a, 2); }, [](const Args& a) { return cells_compare(a, 3); }, [](const Args& a) { return cells_compare(a, 4); }, [](const Args& a) { return cells_compare(a, 5); }}; for (int i = 0; i < 6; ++i) c->attrs.put(intern(ops[i]), fn(ops[i], cmp[i]));
        c->attrs.put(intern("__repr__"), fn("__repr__", [](const Args& a) -> V { const V& x = *static_cast<CellInst*>(a[0].as<InstObj>())->c; return str("<cell at " + addr(a[0]) + ": " + (x.set() ? tname(x) + " object at " + addr(x) : std::string("empty")) + ">"); })); }
    return t;
}
void set_closure(const V& f, const int* free) { f.as<FuncObj>()->free = free; }      // only in programs that mention __closure__ or co_freevars
void FuncObj::closure() {
    static int cl = intern("__closure__"), fv = intern("co_freevars"); const int* p = std::exchange(free, nullptr); if (!p || cells.empty()) return; std::vector<V> v, names;
    for (int i = 0; i < *p; ++i) { names.push_back(name_val(p[1 + 2 * i])); v.push_back(cell_object(cells[p[2 + 2 * i]])); } own.put(cl, tuple(std::move(v))); own.put(fv, tuple(std::move(names)));
}
static V code_named(const std::string& n) { return code_object("", n.c_str(), 0, nullptr); }
static V code_object(const char* file, const char* qual, int line, const FuncInfo* fi, const V& made) {        // made: one to fill in
    V r = made; if (!r.set()) { r = V(new InstObj); r.as<InstObj>()->cls = inner_type(0); } auto o = r.as<InstObj>(); std::vector<V> names; int n = fi ? fi->npos + fi->nkw + fi->vararg + fi->kwarg : 0; for (int i = 0; i < n; ++i) names.push_back(name_val(fi->names[i]));
    auto put = [&](const char* k, const V& v) { o->attrs.put(intern(k), v); }; put("co_filename", str(file)); put("co_name", str(last_name(qual))); put("co_qualname", str(qual)); put("co_firstlineno", V::Int(line));
    put("co_argcount", V::Int(fi ? fi->npos : 0)); put("co_posonlyargcount", V::Int(fi ? fi->nposonly : 0)); put("co_kwonlyargcount", V::Int(fi ? fi->nkw : 0)); put("co_varnames", tuple(names));      // co_varnames: only the parameters
    int flags = 3; if (fi) flags |= (fi->vararg ? 4 : 0) | (fi->kwarg ? 8 : 0) | (fi->gen == 1 ? 32 : fi->gen == 2 ? 128 : fi->gen == 3 ? 512 : 0); put("co_flags", V::Int(flags));
    return r;
}
static std::string file_path(int line) { static int fi = intern("__file__"); V m = module_of(line), f; return m.set() && try_getattr(m, fi, f) && f.is(K_STR) ? S(f) : file_name(line); }
// A function has one code, the same for its frames. A frame knows only where the function starts and its name: a code it asks for first waits for its FuncInfo.
struct CodeKnown { V code; const FuncInfo* fi; }; static std::map<std::pair<int, std::string>, CodeKnown>& codes_known() { static auto* m = new std::map<std::pair<int, std::string>, CodeKnown>; return *m; }
static V code_of(const FuncInfo* fi) {
    static auto* made = new std::unordered_map<const FuncInfo*, V>; auto i = made->find(fi); if (i != made->end()) return i->second;
    auto& k = codes_known()[{fi->line, fi->qual}]; bool free = !k.fi; V r = code_object(file_path(fi->line).c_str(), fi->qual, fi->line & LINE_MASK, fi, free ? k.code : V()); if (free) k = {r, fi}; return made->emplace(fi, r).first->second;
}
// types.FunctionType(): another function with a code that some function showed
struct CodeRuns { FnCode run; const FuncInfo* fi; std::vector<int> place; };        // place: of each cell in __closure__
static std::unordered_map<Obj*, CodeRuns>& code_runs() { static auto* m = new std::unordered_map<Obj*, CodeRuns>; return *m; }
static void code_seen(FuncObj* f, const V& code) {
    if (!f->code || code_runs().count(code.o)) return; static int cl = intern("__closure__"); std::vector<int> at; f->closure(); V* t = f->own.get(cl);
    for (auto& c : f->cells) { int k = -1; if (t && t->is(K_TUPLE)) for (size_t i = 0; i < T(*t).size(); ++i) if (cell_of(T(*t)[i])->p == c.p) k = (int)i; at.push_back(k); }
    code_runs()[code.o] = {f->code, f->fi, at};
}
static V new_function(const Args& a) {
    V q[6]; clinic(a, "function", {"code", "globals", "name", "argdefs", "closure", "kwdefaults"}, 2, q); static int nm = intern("__name__"), qn = intern("__qualname__"), cl = intern("__closure__"), gl = intern("__globals__"), df = intern("__defaults__"), kd = intern("__kwdefaults__"), fv = intern("co_freevars");
    auto given = [&](int i) { return q[i].set() && !q[i].none(); };
    if (!q[0].is(K_INST) || q[0].as<InstObj>()->cls.o != inner_type(0).o) raise(E_TypeError, "function() argument 'code' must be code, not " + tname_none(q[0])); if (!uw(q[1]).is(K_DICT) && class_of(q[1]) != C_modict) raise(E_TypeError, "function() argument 'globals' must be dict, not " + tname_none(q[1]));
    if (given(2) && !uw(q[2]).is(K_STR)) raise(E_TypeError, "arg 3 (name) must be None or string"); if (given(3) && !uw(q[3]).is(K_TUPLE)) raise(E_TypeError, "arg 4 (defaults) must be None or tuple");
    V free = getattr(q[0], fv); size_t n = T(free).size(); if (n ? !given(4) || !q[4].is(K_TUPLE) : given(4) && !q[4].is(K_TUPLE)) raise(E_TypeError, n ? "arg 5 (closure) must be tuple" : "arg 5 (closure) must be None or tuple");
    size_t have = given(4) ? T(q[4]).size() : 0; auto i = code_runs().find(q[0].o); if (have != n) raise(E_ValueError, to_str(getattr(q[0], intern("co_name"))) + " requires closure of length " + std::to_string(n) + ", not " + std::to_string(have));
    if (have) for (auto& c : T(q[4])) if (!cell_of(c)) raise(E_TypeError, "arg 5 (closure) expected cell, found " + tname(c)); if (given(5) && !uw(q[5]).is(K_DICT)) raise(E_TypeError, "arg 6 (kwdefaults) must be None or dict");
    if (i == code_runs().end()) raise(E_NotImplementedError, "Viper can make a function only from the code of another function");
    auto& r = i->second; V* m = modules().as<DictObj>()->get(str(r.fi->module)); if (!m || !is_same(module_dict(*m), q[1])) raise(E_NotImplementedError, "Viper cannot give a function the globals of another module");
    auto f = new FuncObj; V keep(f); f->fi = r.fi; f->code = r.run; f->kwdefs.assign(r.fi->nkw, V());
    for (int p : r.place) { if (p < 0) raise(E_NotImplementedError, "Viper cannot find the closure of this code"); f->cells.push_back(*cell_of(T(q[4])[p])); }
    if (given(2)) setattr(keep, nm, q[2]); if (given(3)) setattr(keep, df, q[3]); if (given(5)) setattr(keep, kd, q[5]); if (have) f->own.put(cl, q[4]); f->own.put(fv, free); (void)qn; (void)gl; return keep;
}
static std::unordered_map<int, const FuncInfo*>& code_infos() { static std::unordered_map<int, const FuncInfo*> m; return m; }
void code_info(int fn, const FuncInfo* fi) { code_infos()[fn] = fi; }
static V code_at(int line, int fn) {               // of the function fn, which is running at this line
    auto i = code_infos().find(fn); if (i != code_infos().end()) return code_of(i->second); int first = (line & ~LINE_MASK) | function_lines()[fn];
    auto& k = codes_known()[{first, function_names()[fn]}]; if (!k.code.set()) k.code = code_object(file_path(line).c_str(), function_names()[fn], first & LINE_MASK, nullptr); return k.code;
}
// The calls going on, from the innermost: functions that CPython has in C are left out.
static std::shared_ptr<std::vector<TbEntry>> calls_now(int64_t skip, size_t most) {
    auto r = std::make_shared<std::vector<TbEntry>>(); auto& files = file_modules(); int line = cur_line; if (skip < 0) skip = 0; unfold();
    for (Frame* f = Frame::top; f && r->size() < most; f = f->prev) { size_t i = (size_t)(line >> LINE_BITS); if (f->fn && !(i < files.size() && files[i].in_c) && --skip < 0) { auto lo = LocalsOf::of(f); r->push_back({line, f->fn, lo ? lo->id : 0, V()}); } line = f->saved; }
    if (r->empty()) raise(E_ValueError, "call stack is not deep enough"); return r;
}
struct FrameInst : InstObj {
    V gen, names;      // of a generator; the names of a call that is over
    std::shared_ptr<std::vector<TbEntry>> calls; size_t k = 0; bool running = true; uint64_t watched = 0;        // running: false in a traceback
    ~FrameInst() override; void gc_visit(const Visitor& g) override { InstObj::gc_visit(g); g(gen); g(names); } void gc_clear() override { InstObj::gc_clear(); V a, b; std::swap(a, gen); std::swap(b, names); }
};
static std::unordered_map<Frame*, LocalsOf*>& locals_of() { static auto* m = new std::unordered_map<Frame*, LocalsOf*>; return *m; }
static std::unordered_map<uint64_t, LocalsOf*>& locals_by_id() { static auto* m = new std::unordered_map<uint64_t, LocalsOf*>; return *m; }
static std::unordered_map<uint64_t, std::vector<FrameInst*>>& watchers() { static auto* m = new std::unordered_map<uint64_t, std::vector<FrameInst*>>; return *m; }        // the frame objects of running functions
LocalsOf::LocalsOf(Frame* f) : at(f) { static uint64_t n = 0; id = ++n; if (f) locals_of()[f] = this; locals_by_id()[id] = this; }
LocalsOf::~LocalsOf() { if (at) locals_of().erase(at); locals_by_id().erase(id); }
LocalsOf* LocalsOf::of(uint64_t id) { auto i = locals_by_id().find(id); return i == locals_by_id().end() ? nullptr : i->second; }
LocalsOf* LocalsOf::of(Frame* f) { unfold(); for (GenObj* g = cur_gen; g; g = g->below) if (g->at == f) return g->pr().locals; auto i = locals_of().find(f); return i == locals_of().end() ? nullptr : i->second; }
void LocalsOf::ends(uint64_t id, const V& names) {
    if (std::uncaught_exceptions()) lost_names = names;
    auto i = watchers().find(id); if (i == watchers().end()) return; auto w = std::move(i->second); watchers().erase(i); for (auto f : w) { f->names = names; f->watched = 0; }
}
FrameInst::~FrameInst() { if (!watched) return; auto i = watchers().find(watched); if (i == watchers().end()) return; auto& w = i->second; w.erase(std::remove(w.begin(), w.end(), this), w.end()); if (w.empty()) watchers().erase(i); }
static V caller_names(int skip) {                  // (module, locals or None if they are not known) of the code that called eval() or exec(), which are the first `skip` calls
    auto& files = file_modules(); int line = cur_line; unfold();
    for (Frame* f = Frame::top; f; f = f->prev) {
        size_t i = (size_t)(line >> LINE_BITS); if (f->fn && --skip < 0 && !(i < files.size() && files[i].in_c)) {
            V m = module_of(line); if (!m.set()) break; V d = module_dict(m); if (m.as<ModuleObj>()->name == "_pyexec") break; if (!std::strcmp(function_names()[f->fn], "<module>")) return tuple({d, d});
            auto x = LocalsOf::of(f); return tuple({d, x ? x->names() : V::Nil()});
        }
        line = f->saved;
    }
    return V::Nil();
}
static V frame_names(FrameInst* f, const TbEntry& e) {      // f_locals of a call; {} where the program does not keep them
    if (f->names.set()) return f->names; if (e.names.set()) return e.names;
    if (f->gen.set()) { auto lo = f->gen.as<GenObj>()->pr().locals; return lo ? lo->names() : dict(); }
    auto lo = e.lo ? LocalsOf::of(e.lo) : nullptr; return lo ? lo->names() : dict();
}
static V new_frame(std::shared_ptr<std::vector<TbEntry>> calls, size_t k, bool running) {
    static bool ready = false; const V& FR = inner_type(2);
    if (!ready) {
        ready = true; auto prop = [&](const char* n, NF get) { auto p = new PropObj; V keep(p); p->get = V(new NativeObj(n, get)); FR.as<ClassObj>()->attrs.put(intern(n), keep); };
#define FRAME auto f = static_cast<FrameInst*>(a[0].as<InstObj>()); const TbEntry& e = (*f->calls)[f->k]; (void)e
        prop("f_lineno", FN { FRAME; return V::Int(e.line & LINE_MASK); });
        prop("f_code", FN { FRAME; static int gc = intern("gi_code"), cc = intern("cr_code"); if (f->gen.set()) return getattr(f->gen, f->gen.as<GenObj>()->kind == 2 ? cc : gc); if (f->running) return code_at(e.line, e.fn); auto i = code_infos().find(e.fn); return i == code_infos().end() ? code_at(e.line, e.fn) : code_of(i->second); });
        prop("f_back", FN { FRAME; return f->running && f->k + 1 < f->calls->size() ? new_frame(f->calls, f->k + 1, true) : V::Nil(); });
        NF globals = FN { FRAME; static int d = intern("__dict__"); V m = module_of(e.line); return m.set() ? getattr(m, d) : dict(); };
        prop("f_globals", globals); prop("f_builtins", FN { static int d = intern("__dict__"); return getattr(native_module("builtins"), d); });
        prop("f_locals", FN { FRAME; static int d = intern("__dict__"); V m = module_of(e.line); return m.set() && !std::strcmp(function_names()[e.fn], "<module>") ? getattr(m, d) : frame_names(f, e); });
        prop("f_lasti", FN { return V::Int(0); }); prop("f_trace", FN { return V::Nil(); });
        { static NativeObj* cl = new NativeObj("clear", FN { FRAME; if (f->gen.set()) { auto g = f->gen.as<GenObj>(); unfold(); if (g->running) raise(E_RuntimeError, "cannot clear an executing frame"); if (g->started && !g->done) raise(E_RuntimeError, "cannot clear a suspended frame"); if (!g->finalize()) g->close(); return V::Nil(); } if (f->running) raise(E_RuntimeError, "cannot clear an executing frame"); return V::Nil(); }); cl->meth = true; FR.as<ClassObj>()->attrs.put(intern("clear"), V(cl)); }      // it holds no variables
        { static NativeObj* rp = new NativeObj("__repr__", FN { FRAME; char t[40]; std::snprintf(t, 40, "<frame at 0x%016llX, file ", (unsigned long long)(uintptr_t)a[0].o); return str(t + str_repr(file_path(e.line)) + ", line " + std::to_string(e.line & LINE_MASK) + ", code " + function_names()[e.fn] + ">"); }); rp->meth = true; FR.as<ClassObj>()->attrs.put(intern("__repr__"), V(rp)); }
#undef FRAME
    }
    auto o = new FrameInst; V r(o); o->cls = FR; o->calls = std::move(calls); o->k = k; o->running = running; if (uint64_t lo = (*o->calls)[k].lo; lo && LocalsOf::of(lo)) watchers()[o->watched = lo].push_back(o); return r;
}
static V gen_code(GenObj* g) { return g->first ? code_object(file_path(g->first).c_str(), g->fn ? function_names()[g->fn] : g->name, g->first & LINE_MASK, nullptr) : code_named(g->fn ? function_names()[g->fn] : g->name); }
static V gen_frame(GenObj* g) {
    unfold();    int at = g->line; if (g->running) { int line = cur_line; for (Frame* f = Frame::top; f; f = f->prev) { if (f->fn == g->fn) { at = line; break; } line = f->saved; } }
    V r = new_frame(std::make_shared<std::vector<TbEntry>>(std::vector<TbEntry>{{at, g->fn, 0, V()}}), 0, true); static_cast<FrameInst*>(r.as<InstObj>())->gen = V(static_cast<Obj*>(g)); return r;
}
static V coro_origin() {
    std::vector<V> v; try { auto calls = calls_now(0, (size_t)origin_depth); for (auto& e : *calls) v.push_back(tuple({str(file_path(e.line)), V::Int(e.line & LINE_MASK), str(last_name(function_names()[e.fn]))})); } catch (PyExc& e) { if (!exc_match(e.v, E_ValueError)) throw; } return tuple(std::move(v));
}
static V frame_at(int64_t depth) { return new_frame(calls_now(depth, SIZE_MAX), 0, true); }
static V make_traceback(const TbEntry& at, const V& frame, int64_t lasti, const V& next) {
    static int fr = intern("tb_frame"), ln = intern("tb_lineno"), la = intern("tb_lasti"), nx = intern("tb_next"); auto o = new TbInst; V r(o); o->cls = inner_type(1); o->e = at;
    o->attrs.put(fr, frame); o->attrs.put(ln, V::Int(at.line & LINE_MASK)); o->attrs.put(la, V::Int(lasti)); o->attrs.put(nx, next); return r;
}
static bool is_traceback(const V& v) { return v.is(K_INST) && v.as<InstObj>()->cls.o == inner_type(1).o; }
static void traceback_type() {                     // types.TracebackType(), and tb_next that can be changed
    auto c = inner_type(1).as<ClassObj>(); if (c->ctor) return;
    c->ctor = FN {
        V q[4]; clinic(a, "traceback", {"tb_next", "tb_frame", "tb_lasti", "tb_lineno"}, 4, q);
        if (!q[1].is(K_INST) || q[1].as<InstObj>()->cls.o != inner_type(2).o) raise(E_TypeError, "traceback() argument 'tb_frame' must be frame, not " + tname_none(q[1]));
        int64_t la = index_of(q[2]), ln = index_of(q[3]); if (!q[0].none() && !is_traceback(q[0])) raise(E_TypeError, "expected traceback object or None, got '" + tname(q[0]) + "'");
        auto f = static_cast<FrameInst*>(q[1].as<InstObj>()); TbEntry e = (*f->calls)[f->k]; e.line = (e.line & ~LINE_MASK) | (int)(ln & LINE_MASK); return make_traceback(e, q[1], la, q[0]);
    };
    auto p = new PropObj; V keep(p); p->get = V(new NativeObj("tb_next", FN { static int nx = intern("tb_next"); return *a[0].as<InstObj>()->attrs.get(nx); }));
    p->set = V(new NativeObj("tb_next", FN {
        static int nx = intern("tb_next"); if (!a[1].none() && !is_traceback(a[1])) raise(E_TypeError, "expected traceback object, got '" + tname(a[1]) + "'");
        for (V x = a[1]; x.is(K_INST); x = V(*x.as<InstObj>()->attrs.get(nx))) if (x.o == a[0].o) raise(E_ValueError, "traceback loop detected");
        a[0].as<InstObj>()->attrs.put(nx, a[1]); return V::Nil(); }));
    p->del = V(new NativeObj("tb_next", FN { raise(E_TypeError, "can't delete tb_next attribute"); return V(); })); c->attrs.put(intern("tb_next"), keep); ++class_ver;
}
V traceback_of(const V& e) {                       // objects with tb_frame, tb_lineno and tb_next
    traceback_type(); auto t = trace_of(e); V next = V::Nil(); if (!t) return next; auto x = ex(e); size_t from = 0;
    if (x->tbn && x->tbn <= t->size() && x->tbv.is(K_INST)) if (auto top = dynamic_cast<TbInst*>(x->tbv.as<InstObj>()); top && top->e.line == (*t)[x->tbn - 1].line && top->e.fn == (*t)[x->tbn - 1].fn) { next = x->tbv; from = x->tbn; }      // grown since the last time
    for (size_t i = from; i < t->size(); ++i) {
        auto& at = (*t)[i]; next = make_traceback(at, new_frame(std::make_shared<std::vector<TbEntry>>(1, at), 0, false), -1, next);
    }
    x->tbn = t->size(); x->tbv = next.none() ? V() : next;
    return next;
}
static std::string exc_name(ClassObj* c) { std::string n = c->qual.empty() ? c->name : c->qual, m = c->module.set() ? to_str(c->module) : "builtins"; return m == "builtins" || m == "__main__" ? n : m + "." + n; }
static std::string exc_text(const V& v) { std::string n = exc_name(v.as<InstObj>()->c()), s; try { s = to_str(v); } catch (PyExc&) { s = "<exception str() failed>"; } return s.empty() ? n : n + ": " + s; }
static std::string syntax_text(const V& e) {                           // where the error is, then what it is
    auto at = [&](const char* n) { V r; return try_getattr(e, intern(n), r) ? r : V::Nil(); }; V line = at("lineno"), file = at("filename"), text = at("text"), off = at("offset"), eo = at("end_offset"), el = at("end_lineno"), msg = at("msg"); std::string r, tail;
    if (!line.none()) r = "  File \"" + (truth(file) ? to_str(file) : "<string>") + "\", line " + to_str(line) + "\n"; else if (!file.none()) tail = " (" + to_str(file) + ")";
    if (uw(text).is(K_STR)) {
        static int rs = intern("rstrip"), ls = intern("lstrip"); V rt = callm(text, rs, str("\n")), lt = callm(rt, ls, str(" \n\f")); int64_t all = len(text), n = len(rt), sp = n - len(lt); r += "    " + to_str(lt) + "\n";
        if (is_int(uw(off))) {
            int64_t o = index_of(off), z = eq(line, el) ? is_int(uw(eo)) && index_of(eo) ? index_of(eo) : o : n + 1; if (all && o > all) o = n + 1; if (all && z > all) z = n + 1; if (o >= z || z < 0) z = o + 1;
            int64_t c = o - 1 - sp; if (c >= 0) { r += "    "; for (int64_t i = 0; i < c && i < n - sp; ++i) { std::string ch = to_str(getitem(lt, V::Int(i))); r += ch.size() == 1 && std::isspace((unsigned char)ch[0]) ? ch : " "; } r += std::string((size_t)(z - o), '^') + "\n"; }
        }
    }
    return r + exc_name(e.as<InstObj>()->c()) + ": " + (truth(msg) ? to_str(msg) : "<no detail available>") + tail;
}
static void put_error(std::string& r, const V& e, std::vector<Obj*>& seen) {      // as the interpreter does, but without the source lines
    static int xs = intern("exceptions"); auto o = ex(e); seen.push_back(o); auto fresh = [&](const V& p) { return p.is(K_INST) && std::find(seen.begin(), seen.end(), p.o) == seen.end(); };
    if (fresh(o->cause)) { put_error(r, V(o->cause), seen); r += "\nThe above exception was the direct cause of the following exception:\n\n"; }
    else if (!o->hide && fresh(o->ctx)) { put_error(r, V(o->ctx), seen); r += "\nDuring handling of the above exception, another exception occurred:\n\n"; }
    auto t = trace_of(e);
    static int tl = intern("tracebacklimit"); V lim; size_t most = SIZE_MAX; if (try_getattr(native_module("sys"), tl, lim) && is_int(lim)) { int64_t k = lim.t == INT ? lim.i : lt(lim, V::Int(0)) ? 0 : INT64_MAX; most = k > 0 ? (size_t)k : 0; }
    if (t && !t->empty() && most) {
        r += "Traceback (most recent call last):\n"; int same = 0; auto rep = [&] { if (same > 3) r += "  [Previous line repeated " + std::to_string(same - 3) + " more time" + (same == 4 ? "" : "s") + "]\n"; };
        for (size_t i = std::min(t->size(), most); i--;) { auto& x = (*t)[i]; bool eq = i + 1 < t->size() && (*t)[i + 1].line == x.line && (*t)[i + 1].fn == x.fn; if (!eq) { rep(); same = 0; } if (++same <= 3) r += std::string("  File \"") + file_name(x.line) + "\", line " + std::to_string(x.line & LINE_MASK) + ", in " + last_name(function_names()[x.fn]) + "\n"; }
        rep();
    }
    std::string last; if (exc_match(e, E_SyntaxError)) try { last = syntax_text(e); } catch (PyExc&) {} r += (last.empty() ? exc_text(e) : last) + "\n";
    static int nt = intern("__notes__"); if (const V* n = o->attrs.get(nt)) if (n->is(K_LIST)) for (auto& x : to_vec(*n)) { std::string s; try { s = to_str(x); } catch (PyExc&) { s = "<note str() failed>"; } r += s + "\n"; }
    V sub; static int sp = intern("split"); if (class_lookup(e, sp) && try_getattr(e, xs, sub) && sub.is(K_TUPLE)) { int k = 0; for (auto& x : to_vec(sub)) if (is_exc_inst(x)) { r += "---------------- " + std::to_string(++k) + " ----------------\n"; put_error(r, x, seen); } }
}
static void err_write(const std::string& s) {                          // to sys.stderr, which the program may have replaced
    static int er = intern("stderr"), own = intern("__stderr__"), wr = intern("write"); V sys = native_module("sys"), f, o; bool plain = !try_getattr(sys, er, f) || !try_getattr(sys, own, o) || is_same(f, o);
    if (!plain) { if (f.none()) return; try { callm(f, wr, str(s)); return; } catch (PyExc&) {} } std::fwrite(s.data(), 1, s.size(), stderr); std::fflush(stderr);
}
static void show_error(const V& e) { std::string r; std::vector<Obj*> seen; put_error(r, e, seen); err_write(r); }
static void unraisable(const V& e, const V& what, const char* msg) {      // an error nobody can catch: sys.unraisablehook gets it
    static int hk = intern("unraisablehook"); static int busy = 0; if (busy > 8) return; ++busy; V keep = std::move(cur_exc); cur_exc = V(); std::optional<TbSaved> ts; if (tb_on) ts.emplace();
    try { V sys = native_module("sys"), h; if (try_getattr(sys, hk, h) && !h.none()) callv(h, record("UnraisableHookArgs", {{"exc_type", type_of(e)}, {"exc_value", e}, {"exc_traceback", traceback_of(e)}, {"err_msg", msg ? str(msg) : V::Nil()}, {"object", what}})); }
    catch (PyExc& x) { V y = caught(x, 0); try { err_write("Exception ignored in sys.unraisablehook:\n"); show_error(y); } catch (PyExc&) {} }
    cur_exc = std::move(keep); --busy;
}
#ifdef _WIN32
static const int KEYBOARD_EXIT = (int)0xC000013A;
#else
static const int KEYBOARD_EXIT = 130;
#endif
static int body_guard(void (*body)(), const std::vector<const char*>& files) {
    int rc = 0; V v; int line = 0;
    auto show = [&](const V& x, int) { show_error(x); }; (void)files;
    auto exits = [&](const V& x) { if (!exc_match(x, E_SystemExit)) return false; V c = getattr(x, intern("code")); if (c.none()) rc = 0; else if (is_int(c)) rc = (int)index_of(c); else { std::fprintf(stderr, "%s\n", to_str(c).c_str()); rc = 1; } return true; };
    try { body(); run_signals(); } catch (PyExc& e) { v = caught(e, 0); line = e.line; }
    if (v.set()) {
        std::fflush(stdout); rec_depth = 0; cur_exc = V();
        if (!exits(v)) {
            rc = exc_match(v, E_KeyboardInterrupt) ? KEYBOARD_EXIT : 1; V sys = native_module("sys"), hook = getattr(sys, intern("excepthook"));
            if (hook.is(K_NATIVE)) show(v, line); else try { callv(hook, type_of(v), v, traceback_of(v)); } catch (PyExc& e) { V w = caught(e, 0); int l = e.line; std::fflush(stdout); if (!exits(w)) { std::fprintf(stderr, "Error in sys.excepthook:\n"); show(w, l); std::fprintf(stderr, "\nOriginal exception was:\n"); show(v, line); } }
        }
    }
    std::fflush(stdout); std::fflush(stderr); return rc;
}
static void on_crash(int sig) {
    if (sig == SIGSEGV && on_fault) { std::signal(SIGSEGV, on_crash); on_fault(); }
    int f = cur_line >> LINE_BITS; std::fflush(stdout); std::fprintf(stderr, "Viper: the program crashed (signal %d) near file \"%s\", line %d. This is a Viper bug, please report it.\n", sig, f < (int)file_names().size() ? file_names()[f] : "?", cur_line & 0xfffff); std::fflush(stderr); std::_Exit(139);
}
#ifdef VIPER_COUNTING          // --train: see Profile in build.py
extern "C" void __gcov_dump();
static void write_counts() { __gcov_dump(); }
#else
static void write_counts() {}
#endif
int run_main(int argc, char** argv, void (*body)()) {
    std::signal(SIGSEGV, on_crash); std::signal(SIGILL, on_crash); std::signal(SIGFPE, on_crash);
    static int rc; static void (*start)(); static int n_args; static char** args; rc = 0; start = body; n_args = argc; args = argv;        // static: a child of os.fork() may not have the stack of the first thread
    static auto go = [] { sig_start(); rt_init(n_args, args); rc = body_guard(start, file_names()); if (shutdown_fn.set()) try { callv(shutdown_fn); } catch (PyExc& e) { std::fprintf(stderr, "%s\n", exc_text(e.v).c_str()); } while (!atexit_fns.empty()) { V f = atexit_fns.back(); atexit_fns.pop_back(); try { callv(f); } catch (PyExc& e) { unraisable(caught(e, 0), f, "Exception ignored in atexit callback"); } } };
#ifdef _WIN32
    go();                                                              // stack size is set by the linker
#else
    pthread_attr_t at; pthread_attr_init(&at); pthread_attr_setstacksize(&at, 512u << 20); pthread_t th; static std::function<void()> f = [] { go(); flush_files(); std::fflush(stdout); write_counts(); std::_Exit(rc); };       // here, for the children of os.fork() have only this thread
    pthread_create(&th, &at, [](void* p) -> void* { (*static_cast<std::function<void()>*>(p))(); return nullptr; }, &f); pthread_join(th, nullptr);
#endif
    flush_files(); std::fflush(stdout); write_counts(); std::_Exit(rc);
}
