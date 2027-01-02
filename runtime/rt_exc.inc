// Exceptions: what CPython keeps in the struct of each kind is kept in fields here too, and not in the __dict__ of the instance.
enum ExcKind : int8_t { X_ASK = -1, X_PLAIN, X_OS, X_SYNTAX, X_IMPORT, X_NAME, X_ATTR, X_EXIT, X_STOP, X_GROUP, X_ENC, X_DEC, X_TRANS };
struct ExcObj : InstObj {
    bool bare = false;                             // thrown last by a bare `raise`
    std::vector<TbEntry> tb; V tbv; size_t tbn = 0;                      // tbv: the traceback object for the first tbn entries of tb
    V cause, ctx; bool hide = false; std::vector<V> f;                   // hide: __suppress_context__; f: the fields of its kind
    std::vector<TbEntry>* trace() override { return &tb; }
    void gc_visit(const Visitor& g) override { InstObj::gc_visit(g); g(tbv); g(cause); g(ctx); for (auto& x : f) g(x); for (auto& e : tb) if (e.names.set()) g(e.names); }
    void gc_clear() override { InstObj::gc_clear(); V a = std::move(tbv), b = std::move(cause), c = std::move(ctx); tbv = V(); cause = V(); ctx = V(); std::vector<V> old; old.swap(f); std::vector<TbEntry> t; t.swap(tb); }
};
static V E_Group;                                  // BaseExceptionGroup, once its module has run
static ExcObj* ex(const V& e) { return static_cast<ExcObj*>(e.o); }
static bool is_exc_inst(const V& v) { return v.is(K_INST) && v.as<InstObj>()->c()->is_exc; }
static ExcKind exc_kind(ClassObj* c) {
    if (c->exc_kind == X_ASK) {
        c->exc_kind = X_PLAIN; const std::pair<const V*, ExcKind> K[] = {{&E_Group, X_GROUP}, {&E_OSError, X_OS}, {&E_SyntaxError, X_SYNTAX}, {&E_ImportError, X_IMPORT}, {&E_NameError, X_NAME}, {&E_AttributeError, X_ATTR}, {&E_SystemExit, X_EXIT}, {&E_StopIteration, X_STOP}, {&E_UnicodeEncodeError, X_ENC}, {&E_UnicodeDecodeError, X_DEC}, {&E_UnicodeTranslateError, X_TRANS}};
        for (auto k : c->mro) for (auto& p : K) if (p.first->set() && p.first->o == k && c->exc_kind == X_PLAIN) c->exc_kind = p.second;
    }
    return (ExcKind)c->exc_kind;
}
#ifdef _WIN32
static const bool WINERR = true;
#else
static const bool WINERR = false;
#endif
enum { OS_errno, OS_text, OS_file, OS_file2, OS_win, OS_written };
enum { UN_enc, UN_obj, UN_start, UN_end, UN_why };
static const std::vector<int>& exc_fields(ExcKind k) {
    static const auto ids = [](std::initializer_list<const char*> n) { std::vector<int> v; for (auto x : n) v.push_back(intern(x)); return v; };
    static const std::vector<int> F[] = {{}, ids({"errno", "strerror", "filename", "filename2", WINERR ? "winerror" : " winerror", "characters_written"}), ids({"msg", "filename", "lineno", "offset", "text", "end_lineno", "end_offset", "print_file_and_line"}),
        ids({"msg", "name", "path", "name_from"}), ids({"name"}), ids({"name", "obj"}), ids({"code"}), ids({"value"}), ids({"message", "exceptions"}), ids({"encoding", "object", "start", "end", "reason"}), ids({"encoding", "object", "start", "end", "reason"}), ids({"encoding", "object", "start", "end", "reason"})};
    return F[k];
}
static V field(const V& v) { return v.set() ? v : V::Nil(); }
static void exc_put(const V& e, int id, const V& v) { auto o = ex(e); auto& ids = exc_fields(exc_kind(o->c())); if (o->f.size() < ids.size()) o->f.resize(ids.size()); for (size_t i = 0; i < ids.size(); ++i) if (ids[i] == id) o->f[i] = v; }

// ---- the fields as the constructor of each kind fills them; may change the arguments that are kept
static void os_fields(ExcObj* o, std::vector<V>& a) {
    size_t n = a.size(); auto& f = o->f; f.assign(6, V()); if (n < 2 || n > 5) return;
    if (WINERR && n > 3) { f[OS_win] = a[3]; if (is_int(uw(a[3]))) a[0] = V::Int(win_errno(index_of(uw(a[3])))); }
    f[OS_errno] = a[0]; f[OS_text] = a[1]; if (n < 3 || a[2].none()) return;
    if (o->cls.o == E_BlockingIOError.o && is_num(uw(a[2]))) { f[OS_written] = V::Int(index_of(a[2])); return; }
    f[OS_file] = a[2]; if (n == 5 && !a[4].none()) f[OS_file2] = a[4]; a.resize(2);
}
static void exc_fill(ExcObj* o, ExcKind k, std::vector<V>& a) {
    auto& f = o->f; size_t n = a.size();
    switch (k) {
        case X_PLAIN: break;
        case X_OS: os_fields(o, a); break;
        case X_STOP: f.assign(1, n ? a[0] : V::Nil()); break;
        case X_EXIT: if (n) f.assign(1, n == 1 ? a[0] : tuple(a)); else f.resize(1); break;
        case X_IMPORT: f.assign(4, V()); if (n == 1) f[0] = a[0]; break;
        case X_NAME: f.assign(1, V()); break;
        case X_ATTR: f.assign(2, V()); break;
        case X_SYNTAX: {
            f.resize(8); if (n) f[0] = a[0]; if (n != 2) break;
            auto t = to_vec(a[1]); if (t.size() < 4 || t.size() > 6) raise(E_TypeError, "function takes at " + std::string(t.size() < 4 ? "least 4" : "most 6") + " arguments (" + std::to_string(t.size()) + " given)");
            f[5] = f[6] = V(); for (size_t i = 0; i < t.size(); ++i) f[i + 1] = t[i]; if (t.size() == 5) raise(E_TypeError, "end_offset must be provided when end_lineno is provided"); break;
        }
        case X_ENC: case X_DEC: case X_TRANS: {
            f.assign(5, V()); size_t skip = k == X_TRANS, want = 5 - skip; if (n != want) raise(E_TypeError, "function takes exactly " + std::to_string(want) + " arguments (" + std::to_string(n) + " given)");
            auto text = [&](size_t i) { if (!uw(a[i]).is(K_STR)) raise(E_TypeError, "argument " + std::to_string(i + 1) + " must be str, not " + tname(a[i])); };
            if (!skip) text(0); if (k != X_DEC) text(1 - skip); V s = V::Int(index_of(a[2 - skip])), e = V::Int(index_of(a[3 - skip])); text(4 - skip);
            V obj = a[1 - skip]; if (k == X_DEC && !(uw(obj).is(K_BYTES) && !uw(obj).as<BytesObj>()->mut)) obj = callv(V(C_bytes), callv(builtins()["memoryview"], obj));
            if (!skip) f[UN_enc] = a[0]; f[UN_obj] = obj; f[UN_start] = s; f[UN_end] = e; f[UN_why] = a[4 - skip]; break;
        }
        default: break;
    }
}
static V mkexc(const V& cls, std::vector<V> args) {
    auto o = new ExcObj; V r(o); o->cls = cls; if (ExcKind k = exc_kind(cls.as<ClassObj>())) exc_fill(o, k, args); o->payload = tuple(std::move(args)); return r;
}
// An OSError whose class has its own __init__ but not its own __new__ is filled in by OSError.__init__, any other by OSError.__new__.
static bool os_later(ClassObj* c) { return c->core().init && !c->core().neu; }
static void no_keywords(ClassObj* c, const Args& a) { if (a.named()) raise(E_TypeError, c->name + "() takes no keyword arguments"); }
static V exc_new(ClassObj* c, const Args& a) {      // BaseException.__new__ and OSError.__new__
    auto o = new ExcObj; V r(o); o->cls = V(c); std::vector<V> v(a.a, a.a + a.n);
    if (exc_kind(c) == X_OS) { if (os_later(c)) v.clear(); else { no_keywords(c, a); os_fields(o, v); } }
    o->payload = tuple(std::move(v)); return r;
}
static void exc_init(const V& self, const Args& a) {      // the __init__ of the built-in classes
    auto o = ex(self); auto c = o->c(); ExcKind k = exc_kind(c); if (k == X_OS && !os_later(c)) return;
    if (k != X_IMPORT && k != X_NAME && k != X_ATTR) no_keywords(c, a);
    { bool same = o->payload.is(K_TUPLE) && (int)T(o->payload).size() == a.n; for (int i = 0; same && i < a.n; ++i) same = is_same(T(o->payload)[i], a[i]); if (!same) o->payload = tuple(std::vector<V>(a.a, a.a + a.n)); }
    if (!k) return; std::vector<V> v(a.a, a.a + a.n); exc_fill(o, k, v); if (k == X_OS) o->payload = tuple(std::move(v));
    if (a.named()) { auto& ids = exc_fields(k); const char* N = k == X_IMPORT ? "ImportError" : k == X_NAME ? "NameError" : "AttributeError"; static int ms = intern("msg"); size_t most = k == X_IMPORT ? 3 : ids.size();
        if (a.kw->v.size() > most) raise(E_TypeError, std::string(N) + "() takes at most " + std::to_string(most) + " keyword argument" + (most > 1 ? "s" : "") + " (" + std::to_string(a.kw->v.size()) + " given)");
        for (auto& p : a.kw->v) { size_t i = 0; while (i < ids.size() && (ids[i] != p.first || p.first == ms)) ++i; if (i == ids.size()) { Names known; for (int x : ids) if (x != ms) known.push_back(name_str(x)); odd_keyword(std::string(N) + "()", name_str(p.first), known); } o->f[i] = p.second; } }
}

// ---- attributes
struct TbInst : InstObj { TbEntry e; };               // a traceback object: the entry it stands for
static void set_traceback(ExcObj* o, const V& t) {
    std::vector<TbEntry> v; static int nx = intern("tb_next");
    for (V x = t; x.is(K_INST);) { if (auto i = dynamic_cast<TbInst*>(x.as<InstObj>())) v.push_back(i->e); V* n = x.as<InstObj>()->attrs.get(nx); x = n ? *n : V::Nil(); }
    std::reverse(v.begin(), v.end()); o->tb.swap(v); o->tbn = o->tb.size(); o->tbv = t.none() ? V() : t;
}
struct ExcIds { int args, tb, cause, ctx, hide; };
static const ExcIds& exc_ids() { static const ExcIds i{intern("args"), intern("__traceback__"), intern("__cause__"), intern("__context__"), intern("__suppress_context__")}; return i; }
static bool exc_get(const V& e, int id, V& out) {
    auto o = ex(e); auto& I = exc_ids();
    if (id == I.args) { out = o->payload; return true; } if (id == I.tb) { out = traceback_of(e); return true; }
    if (id == I.cause) { out = field(o->cause); return true; } if (id == I.ctx) { out = field(o->ctx); return true; } if (id == I.hide) { out = V::Bool(o->hide); return true; }
    ExcKind k = exc_kind(o->c()); if (!k) return false; auto& ids = exc_fields(k);
    for (size_t i = 0; i < ids.size(); ++i) if (ids[i] == id) {
        const V* v = i < o->f.size() && o->f[i].set() ? &o->f[i] : nullptr; if (!v && k == X_OS && i == OS_written) raise(E_AttributeError, "characters_written");
        out = v ? *v : k >= X_ENC && (i == UN_start || i == UN_end) ? V::Int(0) : V::Nil(); return true;
    }
    return false;
}
static const V& inner_type(int i);
static bool exc_set(const V& e, int id, const V& v) {      // v unset: del
    auto o = ex(e); auto& I = exc_ids(); bool del = !v.set(); auto keep = [&](const char* n) { if (del) raise(E_TypeError, std::string(n) + " may not be deleted"); };
    if (id == I.args) { keep("args"); o->payload = tuple(to_vec(v)); return true; }
    if (id == I.tb) { keep("__traceback__"); if (!v.none() && !(v.is(K_INST) && v.as<InstObj>()->cls.o == inner_type(1).o)) raise(E_TypeError, "__traceback__ must be a traceback or None"); set_traceback(o, v); return true; }
    if (id == I.cause || id == I.ctx) {
        keep(id == I.cause ? "__cause__" : "__context__"); if (!v.none() && !is_exc_inst(v)) raise(E_TypeError, std::string("exception ") + (id == I.cause ? "cause" : "context") + " must be None or derive from BaseException");
        (id == I.cause ? o->cause : o->ctx) = v; if (id == I.cause) o->hide = true; return true;
    }
    if (id == I.hide) { if (del) raise(E_TypeError, "can't delete numeric/char attribute"); if (v.t != BOOL) raise(E_TypeError, "attribute value type must be bool"); o->hide = truth(v); return true; }
    ExcKind k = exc_kind(o->c()); if (!k) return false; auto& ids = exc_fields(k);
    for (size_t i = 0; i < ids.size(); ++i) if (ids[i] == id) {
        if (k == X_GROUP) raise(E_AttributeError, "readonly attribute"); if (o->f.size() < ids.size()) o->f.resize(ids.size()); V x = v;
        if (k >= X_ENC && (i == UN_start || i == UN_end)) { if (del) raise(E_TypeError, "can't delete numeric/char attribute"); if (!is_int(uw(v))) raise(E_TypeError, "an integer is required"); x = V::Int(index_of(v)); }
        if (k == X_OS && i == OS_written) { if (del && !o->f[i].set()) raise(E_AttributeError, "characters_written"); if (!del) x = V::Int(index_of(v)); }
        o->f[i] = x; return true;
    }
    return false;
}

// ---- str()
static std::string unicode_str(ExcObj* o, ExcKind k) {
    auto& f = o->f; if (f.size() < 5 || !f[UN_obj].set()) return "";
    std::string why = to_str(field(f[UN_why])), h = k == X_TRANS ? "can't translate " : "'" + to_str(field(f[UN_enc])) + "' codec can't " + (k == X_ENC ? "encode " : "decode "); const V& ob = uw(f[UN_obj]); if (!ob.is(k == X_DEC ? K_BYTES : K_STR)) return "";
    int64_t s = index_of(f[UN_start]), e = index_of(f[UN_end]), n = len(ob); char t[16];
    if (s >= 0 && s < n && e >= 0 && e <= n && e == s + 1) {
        if (k == X_DEC) { std::snprintf(t, 16, "0x%02x", (unsigned char)ob.as<BytesObj>()->s[s]); h += std::string("byte ") + t; }
        else { uint32_t c = cps(S(ob))[s]; std::snprintf(t, 16, c < 0x100 ? "\\x%02x" : c < 0x10000 ? "\\u%04x" : "\\U%08x", c); h += std::string("character '") + t + "'"; }
        return h + " in position " + std::to_string(s) + ": " + why;
    }
    return h + (k == X_DEC ? "bytes" : "characters") + " in position " + std::to_string(s) + "-" + std::to_string(e - 1) + ": " + why;
}
static std::string exc_str(const V& v) {              // BaseException.__str__ and those of its subclasses
    auto o = ex(v); auto& a = T(o->payload); auto& f = o->f; ExcKind k = exc_kind(o->c());
    if (k >= X_ENC) return unicode_str(o, k);
    if (k == X_OS && f.size()) {
        auto s = [&](int i) { return to_str(field(f[i])); }; bool win = f[OS_win].set();
        if (f[OS_file].set() || (f[OS_text].set() && (win || f[OS_errno].set()))) { std::string r = (win ? "[WinError " + s(OS_win) : "[Errno " + s(OS_errno)) + "] " + s(OS_text); if (f[OS_file].set()) r += ": " + repr(f[OS_file]); if (f[OS_file].set() && f[OS_file2].set()) r += " -> " + repr(f[OS_file2]); return r; }
    }
    if (k == X_SYNTAX) {
        V m, n, l; if (f.size()) { m = f[0]; n = f[1]; l = f[2]; } std::string r = to_str(field(m)), in; if (n.set() && uw(n).is(K_STR)) in = S(uw(n)).substr(S(uw(n)).find_last_of(WINERR ? "\\" : "/") + 1); else n = V();
        if (l.set() && is_int(l)) in += (n.set() ? ", line " : "line ") + to_str(l); else if (!n.set()) return r; return r + " (" + in + ")";
    }
    if (k == X_IMPORT && f.size() && f[0].is(K_STR)) return S(f[0]);
    if (a.empty()) return ""; if (a.size() == 1) return o->c()->subof(E_KeyError.as<ClassObj>()) ? repr(a[0]) : to_str(a[0]); return repr(o->payload);
}

// ---- raising
static const V& link_exc(const V& e) {               // what was being handled becomes its __context__
    ex(e)->bare = false;
    const V& h = handled();
    if (h.t == OBJ && h.o != e.o) {      // the chain of contexts must not become a ring
        ExcObj *x = ex(h), *slow = x; bool odd = false;
        while (is_exc_inst(x->ctx)) { if (x->ctx.o == e.o) { x->ctx = V(); break; } x = ex(x->ctx); if (odd) { slow = ex(slow->ctx); if (slow == x) break; } odd = !odd; }
        ex(e)->ctx = h;
    }
    return e;
}
void add_context(const V& e) { if (is_exc_inst(e)) link_exc(e); }
[[noreturn]] static void throw_exc(const V& e) { throw PyExc(link_exc(e)); }
