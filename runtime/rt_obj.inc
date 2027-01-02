// Classes, attributes, calls, exceptions, iteration, generators.
#define X(n, p) V E_##n;
VP_EXC(X)
#undef X
V NotImplemented, EllipsisV;
Frame* Frame::top = nullptr; int cur_line = 0; int64_t rec_depth = 0, rec_limit = 1000;
static std::unordered_map<std::string, V>& builtins() { static auto* m = new std::unordered_map<std::string, V>(); return *m; }
static ClassObj* C_complex; static ClassObj* C_deque; static V deque_iter(const V& v, bool rev); static void deque_init(DequeObj* d, const Args& a); 
static ClassObj* file_class(const V& f); static bool file_attr(const V& f, int id, V& out); static AttrMap& file_attrs(const V& f); static bool file_method(const V& f, int id); static bool file_set(const V& f, int id, const V& v); static bool file_unname(const V& f, int id);
static void builtin_changed(int id, const V& v); static bool builtin_now(int id, V& out); static bool mod_erase(const V& m, const V& k);
static ClassObj *C_object, *C_type, *C_int, *C_float, *C_bool, *C_str, *C_bytes, *C_bytearray, *C_list, *C_tuple, *C_dict, *C_set, *C_frozenset, *C_range, *C_slice, *C_member, *C_getset, *C_proxy, *C_none, *C_func, *C_native, *C_method, *C_prop, *C_static, *C_classm, *C_super, *C_module, *C_iter, *C_gen, *C_coro, *C_file, *C_notimpl, *C_ellipsis, *C_mem, *C_view[6], *C_methd, *C_slotd, *C_slotm, *C_clsd;
static ClassObj* class_of(const V& v);
static bool slot_name(const char* name, const ClassObj* c) {     // int.__add__ is a slot of the type, int.__format__ a method
    if (std::strncmp(name, "__", 2) || !std::strcmp(name, "__new__")) return false; std::string n = name;
    static const std::unordered_set<std::string> M = {"__alloc__", "__bytes__", "__ceil__", "__complex__", "__dir__", "__enter__", "__exit__", "__floor__", "__format__", "__getnewargs__", "__getstate__", "__instancecheck__", "__length_hint__", "__prepare__", "__reduce__", "__reduce_ex__", "__reversed__", "__round__", "__setstate__", "__sizeof__", "__subclasscheck__", "__subclasses__", "__subclasshook__", "__init_subclass__", "__trunc__", "__class_getitem__", "__getformat__"};
    return !M.count(n) && !(n == "__contains__" && (c == C_dict || c == C_set || c == C_frozenset)) && !(n == "__getitem__" && (c == C_dict || c == C_list));
}
// What `str.upper` or `int.__add__` are: 0 a function, 1 a method descriptor, 2 a slot wrapper.
static int descriptor(const NativeObj* f) { return !f->meth || !f->owner || !std::strcmp(f->name, "__new__") ? 0 : f->of_class ? 3 : slot_name(f->name, static_cast<ClassObj*>(f->owner)) ? 2 : 1; }
static bool slot_method(const V& v) { auto b = v.as<BoundObj>(); return b->fn.is(K_NATIVE) && !b->self.is(K_MODULE) && slot_name(b->fn.as<NativeObj>()->name, class_of(b->self)); }     // (1).__add__
int64_t class_ver = 0;
static V cur_exc;                                  // the exception being handled here
static ExcBase* exc_base = nullptr;                // and by the callers of the running generators
static const V& handled() { if (cur_exc.t == OBJ) return cur_exc; for (auto b = exc_base; b; b = b->up) if (b->exc.t == OBJ) return b->exc; return cur_exc; }
V current_exc() { return cur_exc; }
void set_current_exc(const V& e) { cur_exc = e; }
ExcScope::ExcScope(const V& e) : prev(cur_exc) { cur_exc = e; }
ExcScope::~ExcScope() { cur_exc = prev; }

static bool is_getset(const V& m); static bool keeps_self(int id, const V& payload); static V first_weak(Obj* o);
static ClassObj* kind_class(Kind k) {
    switch (k) { case K_STR: return C_str; case K_BYTES: return C_bytes; case K_LIST: return C_list; case K_TUPLE: return C_tuple; case K_DICT: return C_dict; case K_SET: return C_set; case K_DEQUE: return C_deque; default: return nullptr; }
}
static ClassObj* iter_class(const char* n); static bool iter_own(const V& o, int id, V& out);
static ClassObj* class_of(const V& v) {
    switch (v.t) { case NONE: return C_none; case BOOL: return C_bool; case INT: return C_int; case FLOAT: return C_float; case UNDEF: return C_none; default: break; }
    switch (v.kind()) {
        case K_STR: return C_str; case K_BIG: return C_int; case K_BYTES: return v.as<BytesObj>()->mut ? C_bytearray : C_bytes; case K_LIST: return C_list; case K_TUPLE: return C_tuple; case K_DICT: return C_dict;
        case K_SET: return v.as<SetObj>()->frozen ? C_frozenset : C_set; case K_RANGE: return C_range; case K_SLICE: return C_slice; case K_FUNC: return v.as<FuncObj>()->nobind ? C_native : C_func; case K_NATIVE: { int d = descriptor(v.as<NativeObj>()); return d == 2 ? C_slotd : d == 3 ? C_clsd : d ? C_methd : C_native; } case K_BOUND: { const V& f = v.as<BoundObj>()->fn; return f.is(K_NATIVE) ? slot_method(v) ? C_slotm : C_native : C_method; }
        case K_CLASS: return v.as<ClassObj>()->meta.set() ? v.as<ClassObj>()->meta.as<ClassObj>() : C_type; case K_INST: return v.as<InstObj>()->c(); case K_ITER: { const char* n = v.as<IterObj>()->tname; return !std::strcmp(n, "generator") ? C_gen : !std::strcmp(n, "coroutine") ? C_coro : iter_class(n); }
        case K_DEQUE: return C_deque; case K_CPLX: return C_complex; case K_MODULE: return C_module; case K_PROP: return C_prop; case K_MEMBER: return is_getset(v) ? C_getset : C_member; case K_STATICM: return C_static; case K_CLASSM: return C_classm; case K_SUPER: return C_super; case K_NOTIMPL: return C_notimpl; case K_ELLIPSIS: return C_ellipsis; case K_FILE: return file_class(v); case K_MEM: return C_mem; case K_VIEW: return C_view[v.as<ViewObj>()->what + (v.as<ViewObj>()->od ? 3 : 0)];
        default: return C_object;
    }
}
// Types that CPython writes in C call themselves by module and name in error messages.
AttrMap& FuncObj::of(int id) {
    static const std::vector<bool> has = [] { std::vector<bool> r; for (const char* n : {"__annotations__", "__closure__", "__code__", "co_freevars", "__defaults__", "__kwdefaults__", "__doc__", "__globals__", "__module__", "__name__", "__qualname__", "__type_params__", "__builtins__"}) { size_t k = intern(n); if (k >= r.size()) r.resize(k + 1); r[k] = true; } return r; }();
    if ((size_t)id >= has.size() || !has[id]) return attrs; if (__builtin_expect(free != nullptr, 0)) closure(); return own;
}
static std::string c_name(ClassObj* c) {
    static const std::unordered_set<std::string> known = {"_thread._local", "datetime.datetime", "datetime.date", "datetime.time", "datetime.timedelta", "datetime.timezone", "decimal.Decimal", "decimal.Context", "collections.OrderedDict", "collections.defaultdict",
        "functools.partial", "functools._lru_cache_wrapper", "functools.KeyWrapper", "re.Pattern", "re.Match", "_io.BytesIO", "_io.StringIO", "_io.TextIOWrapper", "_io.BufferedReader", "_io.BufferedWriter", "_io.FileIO", "array.array", "_struct.Struct", "itertools.count",
        "itertools.chain", "itertools.cycle", "itertools.repeat", "_thread.lock", "_thread.RLock", "operator.itemgetter", "operator.attrgetter", "operator.methodcaller", "types.SimpleNamespace", "_contextvars.ContextVar", "_contextvars.Context", "_hashlib.HASH", "sqlite3.Connection", "sqlite3.Cursor", "sqlite3.Row", "zlib.Decompress", "zlib.Compress"};
    if (c->tp_name) return c->tp_name; if (!c->module.is(K_STR)) return c->name; std::string m = to_str(c->module); if (m == "numpy" && !c->builtin) return "numpy." + c->name; if (m == "uuid_utils") return "uuid_utils." + c->name; if (m.rfind("cryptography.hazmat.", 0) == 0 && !c->builtin && (m.compare(20, 14, "bindings._rust") == 0 || c->name.ends_with("Numbers"))) return m + "." + c->name;      // its Rust half
    std::string full = (m == "io" ? "_io" : m) + "." + c->name; return known.count(full) ? full : c->name;
}
static std::string tname(const V& v) { if (v.is(K_ITER)) return v.as<IterObj>()->tname; if (v.is(K_DEQUE)) return "collections.deque"; return c_name(class_of(v)); }
V type_of(const V& v) { return V(class_of(v)); }
static const V& uw_slow(const V& v) { if (v.is(K_MEM)) return mem_snap(v); if (v.is(K_INST)) { auto o = v.as<InstObj>(); if (o->payload.set() && !o->c()->is_exc) return o->payload; } return v; }
SMALL const V& uw(const V& v) { return v.t == OBJ && (v.o->kind == K_INST || v.o->kind == K_MEM) ? uw_slow(v) : v; }
SMALL bool is_same(const V& a, const V& b) { if (a.t == OBJ && b.t == OBJ) return a.o == b.o; if (a.t == FLOAT && b.t == FLOAT) return std::memcmp(&a.f, &b.f, 8) == 0; if (a.t != b.t) return false; if (a.t == OBJ) return a.o == b.o; if (a.t == NONE) return true; return a.t == BOOL ? a.b == b.b : a.i == b.i; }
static bool defines(const char* type, int id); static bool defines(ClassObj* c, int id);
const V* ClassObj::lookup_slow(int id) {
    Fast& q = fast[id & 63];
    if (cache_ver != class_ver) { cache.clear(); for (auto& f : fast) f.id = -1; cache_ver = class_ver; }
    auto it = cache.find(id); if (it != cache.end()) { q.id = id; return q.p = it->second.set() ? &it->second : nullptr; }
    V r; for (auto c : mro) { if (V* p = c->attrs.get(id)) { r = *p; break; } if (c->builtin && !builtin && c != C_object && defines(c, id)) break; }      // class I(int, Mixin): the methods of int come first
    auto& s = cache[id]; s = r; q.id = id; return q.p = s.set() ? &s : nullptr;
}
void ClassObj::fill_core() {
    static int i = intern("__init__"), n = intern("__new__"), d = intern("__del__"), s = intern("__setattr__"), a = intern("__abstractmethods__");
    core_.init = lookup(i); core_.neu = lookup(n); core_.del = lookup(d); core_.seta = lookup(s);
    static int gv = intern("getvalue"); if (V* own = core_.del ? attrs.get(gv) : nullptr; own && own->is(K_NATIVE)) core_.del = nullptr;       // these have nothing to write when they go: closing them would only take time
    // hashed: 0 the instance may hold a built-in value, 1 its address, 2 calls `hash`, 3 cannot be hashed
    static int h = intern("__hash__"), e = intern("__eq__"); core_.hash = nullptr; core_.hashed = native == K_NONOBJ && !native_scalar ? 1 : 0;
    if (core_.hashed) for (auto k : mro) { if (V* f = k->attrs.get(h)) { core_.hash = f; core_.hashed = f->none() ? 3 : 2; break; } if (k->attrs.get(e)) { core_.hashed = 3; break; } }
    V* ab = attrs.get(a); core_.abs = ab && truth(*ab); core_.ver = class_ver;
    core_.simple = !builtin && !core_.abs && (!core_.init || core_.init->is(K_FUNC)) && !core_.neu && !is_exc && native == K_NONOBJ && !native_scalar && !subof(C_type);
}
[[noreturn]] static void not_translated(const V& m, const std::string& what);
SMALL bool has_class(const V& v) { return v.is(K_INST) || (v.is(K_CLASS) && v.as<ClassObj>()->meta.set()); }
static const V* class_lookup(const V& v, int id) { if (v.is(K_INST)) return v.as<InstObj>()->c()->lookup(id); if (v.is(K_CLASS) && v.as<ClassObj>()->meta.set()) return v.as<ClassObj>()->meta.as<ClassObj>()->lookup(id); return nullptr; }
template <class... A> static V call_unbound(const V& f0, const V& self, const A&... a) {
    V f = f0;
    if (f.is(K_FUNC) || f.is(K_NATIVE)) return callv(f, self, a...);
    return callv(bind_attr(f, self), a...);
}
static bool iter_has(const char* n, bool hint);
static bool user_dunder_id(const V& v, int id, V& out) { if (!has_class(v)) return false; const V* f = class_lookup(v, id); if (!f) return false; if (f->none()) { static int it = intern("__iter__"), rv = intern("__reversed__"), hs = intern("__hash__"); if (id == it || id == rv || id == hs) return false; none_called(); } out = call_unbound(*f, v); return true; }
SMALL bool binds(const V& f) { return f.is(K_FUNC) ? !f.as<FuncObj>()->nobind : f.is(K_NATIVE) && f.as<NativeObj>()->meth; }
static std::string class_qual(ClassObj* c);
static std::string long_name(ClassObj* c) { std::string m = c->module.is(K_STR) ? to_str(c->module) : ""; return (m.empty() || m == "builtins" || m == "__main__" ? "" : m + ".") + class_qual(c); }      // as %T of CPython
static V proxy(const V& m);
static V member_get(const V& f, const V& self) {         // the value that an instance has for a name in __slots__
    auto m = f.as<MemberObj>(); static int di = intern("__dict__"); if (self.is(K_CLASS) && m->cls.o == C_type) return proxy(self); if (!self.is(K_INST) || !self.as<InstObj>()->c()->subof(m->cls.as<ClassObj>())) raise(E_TypeError, "descriptor '" + name_str(m->id) + "' for '" + m->cls.as<ClassObj>()->name + "' objects doesn't apply to a '" + tname(self) + "' object");
    if (auto i = self.as<InstObj>(); m->id == di && !i->c()->slotted) return i->attrs.live(i->c()->slots.empty() ? nullptr : &i->c()->slots);      // even if the class has another __dict__
    if (is_getset(f)) return getattr(self, m->id); if (V* x = self.as<InstObj>()->attrs.get(m->id)) return *x; raise(E_AttributeError, "'" + long_name(self.as<InstObj>()->c()) + "' object has no attribute '" + name_str(m->id) + "'");
}
// The class where super(start, self) begins to look: that of self, which may be a proxy, or self when it is a class. Null: self has nothing to do with start.
static ClassObj* super_kind(ClassObj* start, const V& self) {
    if (self.is(K_CLASS) && self.as<ClassObj>()->subof(start)) return self.as<ClassObj>(); auto c = class_of(self); if (c->subof(start)) return c;
    static int cl = intern("__class__"); V k; return self.is(K_INST) && try_getattr(self, cl, k) && k.is(K_CLASS) && k.as<ClassObj>()->subof(start) ? k.as<ClassObj>() : nullptr;
}
static V super_bind(const V& cls, const V& self) {
    auto c = cls.as<ClassObj>(); if (!super_kind(c, self)) raise(E_TypeError, "super(type, obj): obj (" + (self.is(K_CLASS) ? "type " + self.as<ClassObj>()->name : "instance of " + tname(self)) + ") is not an instance or subtype of type (" + c->name + ").");
    return super_(cls, self);
}
static bool prop_name(const PropObj* p, V& out) { static int nm = intern("__name__"); if (p->name.set()) { out = p->name; return true; } return p->get.set() && !p->get.none() && try_getattr(p->get, nm, out); }
[[noreturn]] static void prop_error(const PropObj* p, const V& o, const char* what) { V n; raise(E_AttributeError, "property " + (prop_name(p, n) ? repr(n) + " " : std::string()) + "of " + str_repr(class_qual(class_of(o))) + " object has no " + what); }
static V bind_attr(const V& f, const V& self) {
    switch (f.kind()) {
        case K_FUNC: case K_NATIVE: if (!binds(f)) return f; return V(new BoundObj(f.is(K_NATIVE) && f.as<NativeObj>()->of_class && !self.is(K_CLASS) ? V(class_of(self)) : self, f)); case K_STATICM: return f.as<WrapObj>()->fn;
        case K_CLASSM: return V(new BoundObj(V(self.is(K_CLASS) ? self.as<ClassObj>() : class_of(self)), f.as<WrapObj>()->fn));
        case K_PROP: { auto p = f.as<PropObj>(); if (p->get.none() || !p->get.set()) prop_error(p, self, "getter"); return callv(p->get, self); }
        case K_INST: { static int gid = intern("__get__"); if (const V* g = class_lookup(f, gid)) return call_unbound(*g, f, self, type_of(self)); return f; }
        case K_MEMBER: return member_get(f, self); case K_SUPER: return f.as<SuperObj>()->self.none() ? super_bind(f.as<SuperObj>()->cls, self) : f;
        default: return f;
    }
}

// ---------- exceptions ----------
static int64_t win_errno(int64_t w) {                 // the errno Python gives to a Windows error
    if (w >= 10000 && w < 12000) switch (w) { case 10004: return 4; case 10009: return 9; case 10013: return 13; case 10014: return 14; case 10022: return 22; case 10024: return 24; default: return w; }
    if ((w >= 19 && w <= 36)) return 13; if (w >= 188 && w <= 202) return 8;
    switch (w) {
        case 2: case 3: case 15: case 18: case 53: case 67: case 161: case 206: return 2; case 4: return 24; case 5: case 16: case 65: case 82: case 83: case 108: case 132: case 158: case 167: return 13;
        case 6: case 114: case 130: return 9; case 7: case 8: case 9: case 1816: return 12; case 10: return 7; case 11: return 8; case 17: return 18; case 80: case 183: return 17; case 89: case 164: case 215: return 11;
        case 109: case 232: return 32; case 112: return 28; case 128: case 129: return 10; case 145: return 41; case 258: return 138; case 267: return 20; case 1113: return 42;
    }
    return 22;
}
#include "rt_exc.inc"
void raise(const V& cls, const std::string& msg) { throw_exc(mkexc(cls, {str(msg)})); }
void raise(const V& cls) { throw_exc(mkexc(cls, {})); }
void raise_key(const V& k) { throw_exc(mkexc(E_KeyError, {k})); }
static V new_exc(const V& cls) { V e = callv(cls); if (!is_exc_inst(e)) raise(E_TypeError, "calling " + repr(cls) + " should have returned an instance of BaseException, not " + repr(type_of(e))); return e; }
static V to_raise(const V& e) { if (e.is(K_CLASS) && e.as<ClassObj>()->is_exc) return new_exc(e); if (!is_exc_inst(e)) raise(E_TypeError, "exceptions must derive from BaseException"); return e; }
void raise_stmt(const V& e) { throw_exc(to_raise(e)); }
bool raise_near(const V& x, V& out, int& line, int fn) { V e = to_raise(x); PyExc p(link_exc(e)); out = caught(p, fn); line = p.line; return false; }
void raise_from(const V& e0, const V& cause) { V e = e0.is(K_CLASS) && e0.as<ClassObj>()->is_exc ? new_exc(e0) : e0; if (!is_exc_inst(e)) raise(E_TypeError, "exceptions must derive from BaseException"); V c = cause.is(K_CLASS) && cause.as<ClassObj>()->is_exc ? new_exc(cause) : cause; if (!c.none() && !is_exc_inst(c)) raise(E_TypeError, "exception causes must derive from BaseException"); ex(e)->cause = c; ex(e)->hide = true; throw_exc(e); }
bool bare_raise(const V& e) { return is_exc_inst(e) && ex(e)->bare; }
void reraise() { V h = handled(); if (h.t != OBJ) raise(E_RuntimeError, "No active exception to reraise"); ex(h)->bare = true; throw PyExc(h, cur_line); }
bool exc_match(const V& e, const V& s) {
    if (s.is(K_TUPLE)) {
        for (auto& x : T(s)) if (!x.is(K_CLASS) || !x.as<ClassObj>()->is_exc) raise(E_TypeError, "catching classes that do not inherit from BaseException is not allowed");
        for (auto& x : T(s)) if (exc_match(e, x)) return true; return false;
    }
    if (!s.is(K_CLASS) || !s.as<ClassObj>()->is_exc) raise(E_TypeError, "catching classes that do not inherit from BaseException is not allowed");
    bool r = e.as<InstObj>()->c()->subof(s.as<ClassObj>()); if (r) tb_on = false; return r;
}
void unbound(const char* n, bool local) { if (local) raise(E_UnboundLocalError, std::string("cannot access local variable '") + n + "' where it is not associated with a value"); V e = mkexc(E_NameError, {str(std::string("name '") + n + "' is not defined")}); exc_put(e, intern("name"), str(n)); throw_exc(e); }
void unbound_free(const char* n) { V e = mkexc(E_NameError, {str(std::string("cannot access free variable '") + n + "' where it is not associated with a value in enclosing scope")}); exc_put(e, intern("name"), str(n)); throw PyExc(e); }
void too_deep() { raise(E_RecursionError, "maximum recursion depth exceeded"); }

// ---------- tracebacks ----------
bool tb_on = false; static bool tb_skip = false; static V lost_names;       /* of the function that an exception is leaving */ static std::vector<TbEntry> tb_now;     // from the innermost call outwards
static std::vector<const char*>& function_names() { static std::vector<const char*> n{""}; return n; }
static std::vector<int>& function_lines() { static std::vector<int> n{0}; return n; }
int add_functions(std::initializer_list<const char*> names, std::initializer_list<int> lines) { auto &n = function_names(); auto& l = function_lines(); int k = (int)n.size(); n.insert(n.end(), names); l.insert(l.end(), lines); return k; }
static std::vector<TbEntry>* trace_of(const V& e) { return e.is(K_INST) ? e.as<InstObj>()->trace() : nullptr; }
void tb_start(const V& e, bool again) {
    auto t = trace_of(e); tb_now.clear(); if (t) tb_now.swap(*t);
    tb_on = true; tb_skip = again && !tb_now.empty();
}
void tb_add(int fn) {
    if (!lost_names.set() && fn) if (auto lo = LocalsOf::of(Frame::top)) lost_names = lo->names();      // caught where it can still change them
    if (tb_skip) { tb_skip = false; if (lost_names.set() && !tb_now.empty()) tb_now.back().names = std::move(lost_names); } else if (fn && tb_now.size() < 100000) tb_now.push_back({cur_line, fn, 0, std::move(lost_names)}); lost_names = V(); }
static const V& caught(const V& e, int fn) { if (tb_on) { tb_add(fn); tb_on = false; if (auto t = trace_of(e)) t->swap(tb_now); } return e; }
const V& caught(const PyExc& e, int fn) { return caught(e.v, fn); }
TbKept::TbKept() : on(tb_on), skip(tb_skip), t(std::move(tb_now)) { tb_on = false; tb_now.clear(); } TbKept::~TbKept() { tb_on = on; tb_skip = skip; tb_now = std::move(t); }
typedef TbKept TbSaved;
// ---------- calls ----------
V Args::kwfind(const char* name) const { int id = intern(name); for (auto& p : kw->v) if (p.first == id) return p.second; return V(); }
V Args::opt(int i, const char* name) const { return i < n ? a[i] : kwget(name); }
void Args::missing(int i) const { raise(E_TypeError, "expected at least " + std::to_string(i + 1) + " argument" + (i ? "s" : "") + ", got " + std::to_string(n)); }
void Args::take(int lo, int hi, const char* f) const { if (__builtin_expect(n < lo || n > hi, 0)) raise(E_TypeError, std::string(f) + " expected " + (lo == hi ? "" : n < lo ? "at least " : "at most ") + std::to_string(n < lo ? lo : hi) + ((n < lo ? lo : hi) == 1 ? " argument" : " arguments") + ", got " + std::to_string(n)); }
void Args::bad_count(int lo, int hi, const char* f) const {
    std::string s = std::string(f) + "() "; int d = 0;
    if (lo == hi) s += lo == 0 ? "takes no arguments" : "takes exactly " + std::to_string(lo - d) + " argument" + (lo == 1 ? "" : "s"); else s += n < lo ? "expected at least " + std::to_string(lo) + " argument" + (lo == 1 ? "" : "s") + "," : "expected at most " + std::to_string(hi) + " argument" + (hi == 1 ? "" : "s") + ",";
    raise(E_TypeError, s + (lo == hi ? " (" + std::to_string(n) + " given)" : " got " + std::to_string(n)));
}
void Args::nokw(const char* f) const { if (kw && !kw->v.empty()) raise(E_TypeError, std::string(f) + "() takes no keyword arguments"); }
static V kwdefault(FuncObj* f, int i) {                 // of its keyword-only parameter i; unset: there is none
    if (!f->kwlive) return i < (int)f->kwdefs.size() ? f->kwdefs[i] : V();
    static int kd = intern("__kwdefaults__"); V* d = f->own.get(kd); V* p = d ? uw(*d).as<DictObj>()->get(name_val(f->fi->names[f->fi->npos + i])) : nullptr; return p ? *p : V();
}
V mkfunc(const FuncInfo* fi, Body b, std::vector<V> d, std::vector<V> k) { auto f = new FuncObj; f->fi = fi; f->body = std::move(b); f->defs = std::move(d); f->kwdefs = std::move(k); return V(f); }      // plain stays -1: there is no code
V mkfunc(const FuncInfo* fi, int fn, FnCode c) { auto f = new FuncObj; f->fi = fi; f->fn = fn; f->code = c; f->of_python(); return V(f); }
V mkfunc(const FuncInfo* fi, int fn, FnCode c, std::initializer_list<Cell> cells, std::vector<V> d, std::vector<V> k) { auto f = new FuncObj; f->fi = fi; f->fn = fn; f->code = c; f->of_python(); f->cells = cells; f->defs = std::move(d); f->kwdefs = std::move(k); return V(f); }
static std::string and_list(const std::vector<std::string>& m) { std::string s; for (size_t i = 0; i < m.size(); ++i) { if (i) s += m.size() == 2 ? " and " : i + 1 == m.size() ? ", and " : ", "; s += "'" + m[i] + "'"; } return s; }
static std::string kwgiven(const FuncInfo* fi, const Args& a) {
    int k = 0; if (a.kw) for (auto& p : a.kw->v) for (int i = 0; i < fi->nkw; ++i) k += fi->names[fi->npos + i] == p.first;
    return k ? std::string(" positional argument") + (a.n == 1 ? "" : "s") + " (and " + std::to_string(k) + " keyword-only argument" + (k == 1 ? "" : "s") + ")" : "";
}
struct Room {                                      // n unset values, on the stack when they are few
    int n; V* v; alignas(V) char here[12 * sizeof(V)];
    explicit Room(int k) : n(k), v(k <= 12 ? (V*)here : (V*)::operator new(k * sizeof(V))) { for (int i = 0; i < n; ++i) new (v + i) V; }
    Room(const Room&) = delete; Room& operator=(const Room&) = delete;
    ~Room() { for (int i = n; i--;) v[i].~V(); if ((char*)v != here) ::operator delete(v); }
};
struct Placed { V* v; int n; ~Placed() { for (int i = n; i--;) v[i].~V(); } };      // values that were made one by one in a place without any
// The arguments of a function that is written in C in CPython, with its messages.
static void c_count(FuncObj* f, const Args& a) {
    auto fi = f->fi; int hi = fi->npos, lo = hi - (int)f->defs.size(); std::string n = fi->name; auto args = [](int k) { return std::to_string(k) + " argument" + (k == 1 ? "" : "s"); }; std::string m = fi->module; if (m == "operator") m = "_operator";
    if (a.named()) raise(E_TypeError, m + "." + n + "() takes no keyword arguments"); if (a.n >= lo && a.n <= hi) return;
    if (hi == 1 && lo == 1) raise(E_TypeError, m + "." + n + "() takes exactly one argument (" + std::to_string(a.n) + " given)");
    raise(E_TypeError, n + " expected " + (lo == hi ? args(lo) : a.n < lo ? "at least " + args(lo) : "at most " + args(hi)) + ", got " + std::to_string(a.n));
}
// The same for the methods of classes that are written in C there. named: positional parameters can have names in the call
static bool line_in_c(int line); static std::string tname_none(const V& v);
static void c_method_count(FuncObj* f, const Args& a) {
    auto fi = f->fi; std::string n = fi->name; int k = a.n - 1, hi = fi->npos - 1, lo = hi - (int)f->defs.size(); if (k < 0 || !std::strchr(fi->qual, '.') || std::strchr(fi->qual, '<') || !line_in_c(fi->line)) return;
    static const std::unordered_set<std::string> PLAIN = {"__init__", "__new__", "__copy__", "__deepcopy__", "__missing__", "__reversed__", "__sizeof__", "__reduce__", "__reduce_ex__", "__getstate__", "__setstate__", "__enter__", "__exit__", "__format__", "__round__", "__ceil__", "__floor__", "__trunc__", "__complex__", "__bytes__", "__dir__", "__replace__", "__class_getitem__"};
    auto args = [](int x) { return std::to_string(x) + " argument" + (x == 1 ? "" : "s"); }; bool slot = n.size() > 4 && n.compare(0, 2, "__") == 0 && !PLAIN.count(n); std::string own = a[0].is(K_CLASS) ? a[0].as<ClassObj>()->name : tname(a[0]); own = own.substr(own.rfind('.') + 1);
    if (slot && lo == hi) raise(E_TypeError, "expected " + args(lo) + ", got " + std::to_string(k)); if (n == "__init__" || n == "__new__") return;
    if (hi == 0) raise(E_TypeError, own + "." + n + "() takes no arguments (" + std::to_string(k) + " given)"); if (hi == 1 && lo == 1) raise(E_TypeError, own + "." + n + "() takes exactly one argument (" + std::to_string(k) + " given)");
    if (fi->nposonly == fi->npos) raise(E_TypeError, n + " expected " + (lo == hi ? args(lo) : k < lo ? "at least " + args(lo) : "at most " + args(hi)) + ", got " + std::to_string(k));
    if (k > hi) raise(E_TypeError, n + "() takes " + (lo == hi ? "exactly " : "at most ") + args(hi) + " (" + std::to_string(k) + " given)"); raise(E_TypeError, n + "() missing required argument '" + name_str(fi->names[k + 1]) + "' (pos " + std::to_string(k + 1) + ")");
}
static void gen_made(const V& r, FuncObj* f);
__attribute__((noinline)) static V call_args(FuncObj* f, const Args& a) {
    const FuncInfo* fi = f->fi;
    int total = fi->npos + fi->nkw; Room room(total + fi->vararg + fi->kwarg); V* s = room.v; auto fname = [&] { static int q = intern("__qualname__"); V* own = f->of(q).get(q); return (own ? to_str(*own) : std::string(fi->qual)) + "()"; };
    if (f->nobind && fi->nposonly == fi->npos && !fi->nkw && !fi->vararg && !fi->kwarg) c_count(f, a);
    for (int i = 0; i < a.n && i < fi->npos; ++i) s[i] = a.a[i];
    if (a.n > fi->npos && !fi->vararg) c_method_count(f, a);
    if (fi->vararg) { if (const int k = a.n - fi->npos; k > 0) { auto t = TupleObj::make((size_t)k); s[total] = V(t); for (int i = 0; i < k; ++i) t->v[i] = a.a[fi->npos + i]; } else s[total] = no_items(); }
    V kd; if (fi->kwarg) s[total + fi->vararg] = kd = dict();
    if (a.kw) for (auto& p : a.kw->v) {
        int j = -1; for (int i = fi->nposonly; i < total; ++i) if (fi->names[i] == p.first) { j = i; break; }
        if (j < 0 && !fi->kwarg) { std::string only; for (auto& q : a.kw->v) for (int i = 0; i < fi->nposonly; ++i) if (fi->names[i] == q.first) only += (only.empty() ? "" : ", ") + name_str(q.first); if (!only.empty()) raise(E_TypeError, fname() + " got some positional-only arguments passed as keyword arguments: '" + only + "'"); }
        if (j < 0) { if (!fi->kwarg) { Names known; for (int i = fi->nposonly; i < total; ++i) known.push_back(name_str(fi->names[i])); odd_keyword(fname(), name_str(p.first), known); } kd.as<DictObj>()->put(name_val(p.first), p.second); continue; }
        if (s[j].set()) raise(E_TypeError, fname() + " got multiple values for argument '" + name_str(p.first) + "'"); s[j] = p.second;
    }
    if (a.n > fi->npos && !fi->vararg) {
        int lo = fi->npos - (int)f->defs.size(); std::string t = lo == fi->npos ? std::to_string(lo) : "from " + std::to_string(lo) + " to " + std::to_string(fi->npos);
        raise(E_TypeError, fname() + " takes " + t + " positional argument" + (fi->npos == 1 && lo == 1 ? "" : "s") + " but " + std::to_string(a.n) + kwgiven(fi, a) + (a.n == 1 && kwgiven(fi, a).empty() ? " was given" : " were given"));
    }
    std::vector<std::string> miss; int nd = (int)f->defs.size();
    for (int i = 0; i < fi->npos; ++i) if (!s[i].set()) { int d = i - (fi->npos - nd); if (d >= 0) s[i] = f->defs[d]; else miss.push_back(name_str(fi->names[i])); }
    if (!miss.empty() && !a.named()) c_method_count(f, a);
    if (!miss.empty()) raise(E_TypeError, fname() + " missing " + std::to_string(miss.size()) + " required positional argument" + (miss.size() == 1 ? "" : "s") + ": " + and_list(miss));
    for (int i = 0; i < fi->nkw; ++i) if (!s[fi->npos + i].set()) { if (V d = kwdefault(f, i); d.set()) s[fi->npos + i] = d; else miss.push_back(name_str(fi->names[fi->npos + i])); }
    if (!miss.empty()) raise(E_TypeError, fname() + " missing " + std::to_string(miss.size()) + " required keyword-only argument" + (miss.size() == 1 ? "" : "s") + ": " + and_list(miss));
    if (fi->gen && f->code) { V r = f->run(s); gen_made(r, f); return r; } return f->run(s);
}
SMALL V go(FuncObj* f, const V* a) { V keep(f); Frame fr(f->fn); return f->code(f->cells.data(), a); }      // when a has f->plain values
SMALL bool goes(const V& f, int n, const KW* kw) { return f.is(K_FUNC) && f.as<FuncObj>()->plain == n && (!kw || kw->v.empty()); }
SMALL V call_func(FuncObj* f, const Args& a) {
    if (__builtin_expect(f->plain == a.n && (!a.kw || a.kw->v.empty()), 1)) return go(f, a.a);
    const FuncInfo* fi = f->fi; V keep(f);
    if (__builtin_expect(a.n == fi->npos && !fi->nkw && !fi->vararg && !fi->kwarg && (!a.kw || a.kw->v.empty()) && !fi->gen, 1)) return f->run(a.a);
    if (a.n <= fi->npos && fi->npos - a.n <= (int)f->defs.size() && !fi->vararg && !fi->kwarg && (!a.kw || a.kw->v.empty()) && !f->kwlive && fi->nkw == (int)f->kwdefs.size()) {      // the other parameters have their defaults
        bool all = true; for (const V& d : f->kwdefs) all = all && d.set();
        if (all) {
            const int total = fi->npos + fi->nkw; if (total > 12) return call_args(f, a);
            alignas(V) char here[12 * sizeof(V)]; Placed room{(V*)here, total}; int i = 0; for (; i < a.n; ++i) new (room.v + i) V(a.a[i]); for (const V* d = f->defs.data() + f->defs.size() - fi->npos; i < fi->npos; ++i) new (room.v + i) V(d[i]); for (const V& d : f->kwdefs) new (room.v + i++) V(d);
            if (__builtin_expect(fi->gen && f->code, 0)) { V r = f->run(room.v); gen_made(r, f); return r; } return f->run(room.v);
        }
    }
    return call_args(f, a);
}
static std::vector<std::string> abstract_names(ClassObj* c) {
    static int ab = intern("__abstractmethods__"); std::vector<std::string> m; if (V* v = c->attrs.get(ab)) for (auto& x : to_vec(*v)) m.push_back(to_str(x)); std::sort(m.begin(), m.end()); return m;
}
static ClassObj* abc_meta = nullptr;               // abc.ABCMeta
static void find_abstract(ClassObj* c) {           // as _abc_init: the names of the class itself, and those of its bases that are still abstract
    static int ab = intern("__abstractmethods__"), is = intern("__isabstractmethod__"); V r = set_(true); auto s = r.as<SetObj>();
    static const auto found = [](const V& v, V& x) { try { return try_getattr(v, is, x); } catch (PyExc& e) { if (!exc_match(e.v, E_AttributeError)) throw; return false; } };
    auto yes = [](const V& v) { V x; return (v.is(K_FUNC) ? v.as<FuncObj>()->attrs.get(is) != nullptr : v.t == OBJ && !v.is(K_STR) && !v.is(K_CLASS)) && found(v, x) && truth(x); };
    for (auto& e : AttrMap(c->attrs)) if (yes(e.v)) s->add(name_val(e.id()));
    for (auto& b : c->bases) if (b.is(K_CLASS)) if (V* v = b.as<ClassObj>()->attrs.get(ab)) for (auto& n : to_vec(*v)) if (const V* p = c->lookup(id_of(n)); p && yes(V(*p))) s->add(n);
    c->attrs.put(ab, r); ++class_ver;
}
static V getter_doc(const PropObj* p) {                // what the getter says of itself, or None
    static int dc = intern("__doc__"); V x; if (!p->get.set() || p->get.none()) return V::Nil(); try { if (try_getattr(p->get, dc, x)) return x; } catch (PyExc& e) { if (!exc_match(e.v, E_AttributeError)) throw; } return V::Nil();
}
static V prop_with(const Args& a, int which) {                       // getter, setter and deleter: a copy with one function changed
    a.need(2, 2, "property"); auto old = uw(a[0]).as<PropObj>(); auto p = new PropObj; V r(p); p->get = old->get; p->set = old->set; p->del = old->del; p->own_doc = old->own_doc; if (old->own_doc) p->doc = old->doc; else if (old->doc.set() && !old->doc.none()) if (getter_doc(old).none()) { p->doc = old->doc; p->own_doc = true; } p->name = old->name; (which == 0 ? p->get : which == 1 ? p->set : p->del) = a[1]; if (!a[0].is(K_INST)) return r;
    auto v = [](const V& x) { return x.set() ? x : V::Nil(); }; V n = callv(type_of(a[0]), v(p->get), v(p->set), v(p->del), v(p->doc)); if (uw(n).is(K_PROP)) uw(n).as<PropObj>()->name = old->name; return n;
}
static void prop_init(const V& self, const Args& a) {
    static int dc = intern("__doc__"); auto p = self.as<InstObj>()->payload.as<PropObj>(); p->get = a.opt(0, "fget"); p->set = a.opt(1, "fset"); p->del = a.opt(2, "fdel"); V d = a.opt(3, "doc");
    p->own_doc = d.set() && !d.none(); if (!p->own_doc) d = getter_doc(p);
    try { setattr(self, dc, d); } catch (PyExc& e) { if ((!p->own_doc && !d.none()) || !exc_match(e.v, E_AttributeError)) throw; }      // a class with __slots__ has no room for it
}
static bool restarts(const V& p);
static V obj_new(ClassObj* c, const Args& a) {                       // object.__new__ including builtin payloads; a excludes cls
    if (c->core().abs && c->native == K_NONOBJ && !c->native_scalar && !c->is_exc) {      // the check is that of object.__new__
        auto m = abstract_names(c);
        if (!m.empty()) { std::string s; for (auto& x : m) s += (s.empty() ? "'" : ", '") + x + "'"; raise(E_TypeError, "Can't instantiate abstract class " + c->name + " without an implementation for abstract method" + (m.size() > 1 ? "s " : " ") + s); }
    }
    if (c->is_exc) return exc_new(c, a); InstObj* o = new InstObj; V r(o); o->cls = V(c);
    Args b{a.a, a.n, a.kw}; if (a.named() && (c->subof(C_tuple) || c->subof(C_frozenset) || c->subof(C_float))) { if (!c->core().init) raise(E_TypeError, std::string(c->subof(C_tuple) ? "tuple" : c->subof(C_float) ? "float" : "frozenset") + "() takes no keyword arguments"); b.kw = nullptr; }      // they are for its own __init__
    if (c->subof(C_bytearray)) o->payload = V(new BytesObj("", true));                  // obj_init gives it the value
    else if (c->native_scalar || c->native == K_CPLX || c->native == K_ITER || c->native == K_STR || c->native == K_TUPLE || c->native == K_BYTES) { for (auto k : c->mro) if (k->builtin && k->ctor && k != C_object) { o->payload = V(uw(k->ctor(b))); break; } }
    else if (c->native == K_PROP) o->payload = V(new PropObj); else if (c->native == K_DEQUE) o->payload = V(new DequeObj); else if (c->native == K_LIST) o->payload = list({}); else if (c->native == K_DICT) o->payload = dict(); else if (c->native == K_SET) { for (auto k : c->mro) if (k == C_frozenset) { b.take(0, 1, c->name.c_str()); o->payload = C_frozenset->ctor(b); return r; } o->payload = set_(); }
    return r;
}
void no_module(const char* name, const char* why) { static int nm = intern("name"); V e = mkexc(E_ModuleNotFoundError, {str("No module named " + str_repr(name) + why)}); exc_put(e, nm, str(name)); throw_exc(e); }
static void module_args(const Args& a, V* q);
static void obj_init(const V& self, const Args& a) {                 // object.__init__ and friends; a excludes self
    auto o = self.as<InstObj>(); auto c = o->c();
    if (c->is_exc) return exc_init(self, a);
    if (c->native == K_MODULE) { V q[2]; module_args(a, q); o->attrs.put(intern("__name__"), q[0]); o->attrs.put(intern("__doc__"), q[1]); return; }
    if (c->native == K_PROP) return prop_init(self, a);
    if (c->native == K_SUPER) { o->payload = C_super->ctor(a); return; }
    if (c->native == K_STATICM || c->native == K_CLASSM) { a.need(1, 1, c->native == K_STATICM ? "staticmethod" : "classmethod"); o->payload = V(new WrapObj(c->native, a[0])); return; }
    if (c->native == K_DEQUE) return deque_init(o->payload.as<DequeObj>(), a);
    if ((c->native == K_LIST || c->native == K_SET) && !(c->native == K_SET && o->payload.as<SetObj>()->frozen)) {
        bool set = c->native == K_SET; if (a.named() && (set || !c->core().neu)) raise(E_TypeError, std::string(set ? "set" : "list") + "() takes no keyword arguments"); Args{a.a, a.n, nullptr}.take(0, 1, set ? c->name.c_str() : "list");
        if (!set) { std::vector<V> v; if (a.n) v = to_vec(a[0]); L(o->payload) = std::move(v); return; }
        auto s = o->payload.as<SetObj>(); if (s->used) s->clear(); if (a.n) set_update(o->payload, a[0]); return;
    }
    if (c->native == K_BYTES) { if (o->payload.as<BytesObj>()->mut) { V v = uw(C_bytearray->ctor(a)); o->payload.as<BytesObj>()->resizing(); o->payload.as<BytesObj>()->s = v.as<BytesObj>()->s; } return; }
    if (c->native == K_DICT) { if (a.n) merge_dict(o->payload, a[0]); if (a.kw) for (auto& p : a.kw->v) o->payload.as<DictObj>()->put(name_val(p.first), p.second); return; }
}
// list.__init__ and the like: the value starts again with what it is given.
static bool restarts(const V& p) { return p.is(K_LIST) || p.is(K_DICT) || (p.is(K_SET) && !p.as<SetObj>()->frozen) || (p.is(K_BYTES) && p.as<BytesObj>()->mut); }
static V builtin_init(const Args& a) {
    a.need(1, -1, "__init__"); V p = uw(a[0]); Args r{a.a + 1, a.n - 1, a.kw}; if (!restarts(p)) { if (a[0].is(K_INST)) obj_init(a[0], r); return V::Nil(); }
    const std::string t = class_of(p)->name; if (!p.is(K_DICT) && !p.is(K_BYTES) && a.named()) raise(E_TypeError, t + "() takes no keyword arguments");
    if (r.n > 1 && !p.is(K_BYTES)) raise(E_TypeError, t + " expected at most 1 argument, got " + std::to_string(r.n));
    if (p.is(K_LIST)) { std::vector<V> v; if (r.n) v = to_vec(r[0]); L(p) = std::move(v); }
    else if (p.is(K_DICT)) { if (r.n) merge_dict(p, r[0]); if (a.kw) for (auto& x : a.kw->v) p.as<DictObj>()->put(name_val(x.first), x.second); }
    else if (p.is(K_SET)) { V v = set_(); if (r.n) set_update(v, r[0]); auto s = p.as<SetObj>(); s->tab = v.as<SetObj>()->tab; s->used = v.as<SetObj>()->used; s->fill = v.as<SetObj>()->fill; s->finger = 0; }
    else { V v = uw(C_bytearray->ctor(r)); p.as<BytesObj>()->resizing(); p.as<BytesObj>()->s = v.as<BytesObj>()->s; }
    return V::Nil();
}
V make_class(const char* name, const std::vector<V>& bases0, AttrMap& ns, const Cell* cell, const KW& kw0); static bool no_base(ClassObj* c);
static void only_kw(const Args& a, const char* fn, std::initializer_list<const char*> ok) {
    if (a.kw) for (auto& p : a.kw->v) { bool found = false; for (auto n : ok) found = found || name_str(p.first) == n; if (!found) { if (!ok.size()) raise(E_TypeError, std::string(fn) + "() takes no keyword arguments"); odd_keyword(std::string(fn) + "()", name_str(p.first), Names(ok.begin(), ok.end())); } }
}
static const V* errno_class(int code) {                              // OSError(errno, message) is an instance of this subclass, if any
    static const std::map<int, const V*> M = {{ENOENT, &E_FileNotFoundError}, {EEXIST, &E_FileExistsError}, {EPERM, &E_PermissionError}, {EACCES, &E_PermissionError}, {ENOTDIR, &E_NotADirectoryError}, {EISDIR, &E_IsADirectoryError}, {EINTR, &E_InterruptedError}, {ECHILD, &E_ChildProcessError}, {ESRCH, &E_ProcessLookupError}, {EPIPE, &E_BrokenPipeError}, {EAGAIN, &E_BlockingIOError},
#ifdef _WIN32
            {138, &E_TimeoutError}, {10035, &E_BlockingIOError}, {10036, &E_BlockingIOError}, {10037, &E_BlockingIOError}, {10053, &E_ConnectionAbortedError}, {10054, &E_ConnectionResetError}, {10058, &E_BrokenPipeError}, {10060, &E_TimeoutError}, {10061, &E_ConnectionRefusedError}, {10013, &E_PermissionError}, {10004, &E_InterruptedError}};
#else
            {EINPROGRESS, &E_BlockingIOError}, {EALREADY, &E_BlockingIOError}, {ESHUTDOWN, &E_BrokenPipeError}, {ETIMEDOUT, &E_TimeoutError}, {ECONNABORTED, &E_ConnectionAbortedError}, {ECONNRESET, &E_ConnectionResetError}, {ECONNREFUSED, &E_ConnectionRefusedError}};
#endif
    auto hit = M.find(code); return hit == M.end() ? nullptr : hit->second;
}
static void name_ok(const V& v) {                       // a class name: it must have a form in UTF-8 and no NUL
    static int en = intern("encode"); callm(uw(v), en); if (S(uw(v)).find('\0') != std::string::npos) raise(E_ValueError, "type name must not contain null characters");
}
static void type_args(const Args& a) {                  // type.__new__(name, bases, namespace)
    if (!uw(a[0]).is(K_STR)) raise(E_TypeError, "type.__new__() argument 1 must be str, not " + (a[0].none() ? "None" : tname(a[0]))); if (!uw(a[1]).is(K_TUPLE)) raise(E_TypeError, "type.__new__() argument 2 must be tuple, not " + (a[1].none() ? "None" : tname(a[1])));
    if (!uw(a[2]).is(K_DICT)) raise(E_TypeError, "type.__new__() argument 3 must be dict, not " + (a[2].none() ? "None" : tname(a[2]))); static int en = intern("__mro_entries__"); V f;
    for (auto& b : T(uw(a[1]))) if (!b.is(K_CLASS)) raise(E_TypeError, try_getattr(b, en, f) ? "type() doesn't support MRO entry resolution; use types.new_class()" : "metaclass conflict: the metaclass of a derived class must be a (non-strict) subclass of the metaclasses of all its bases");
    name_ok(a[0]); if (V* d = uw(a[2]).as<DictObj>()->get(str("__doc__")); d && uw(*d).is(K_STR)) { static int enc = intern("encode"); callm(uw(*d), enc); }
}
__attribute__((noinline)) static V call_self(V g, const V& self, const Args& a);
static V module_of(int line);
static V caller_name() { static int nm = intern("__name__"); V m = module_of(cur_line), n; if (m.is(K_MODULE) && try_getattr(m, nm, n)) return n; return str("__main__"); }       // __name__ where the running code is
static V instantiate(ClassObj* c, const Args& a) {
    if (c->core().simple && (c->core().init || (!a.n && !a.named()))) {                        // a class of the program with an ordinary __init__, where nothing else has a say
        auto o = new InstObj; V r(o); o->cls = V(c); if (!c->core().init) return r; const int n = a.n + 1; const V f = *c->core().init; V i;
        if (n <= 8) { alignas(V) char here[8 * sizeof(V)]; V* b = (V*)here; Placed all{b, n}; new (b) V(r); for (int k = 1; k < n; ++k) new (b + k) V(a.a[k - 1]); i = goes(f, n, a.kw) ? go(f.as<FuncObj>(), b) : call(f, Args{b, n, a.kw}); } else i = call_self(f, r, a);
        if (__builtin_expect(!i.none(), 0)) raise(E_TypeError, "__init__() should return None, not '" + tname(i) + "'"); return r;
    }
    if (!c->builtin && a.n == 3 && c->subof(C_type)) {   // Meta(name, bases, namespace)
        type_args(a); AttrMap ns; ns.set_dict(a[2]);
        KW kw; if (a.kw) kw = *a.kw; kw.v.emplace_back(intern("metaclass"), V(c)); return make_class(name_str(intern(S(a[0]))).c_str(), to_vec(a[1]), ns, nullptr, kw);
    }
    if (!c->builtin && a.n != 3 && c->subof(C_type) && !c->core().neu) raise(E_TypeError, "type.__new__() takes exactly 3 arguments (" + std::to_string(a.n) + " given)");
    if (c->builtin && !c->ctor && !c->is_exc && no_base(c)) { static const std::unordered_set<std::string> N = {"dict_keys", "dict_values", "dict_items", "builtin_function_or_method", "method_descriptor", "wrapper_descriptor", "method-wrapper", "generator", "coroutine", "async_generator", "frame", "member_descriptor", "getset_descriptor"}; if (N.count(c->name)) raise(E_TypeError, "cannot create '" + c->name + "' instances"); }
    if (c->builtin && !c->ctor && c->native == K_ITER) { std::string m = c->module.is(K_STR) ? to_str(c->module) + "." : ""; raise(E_TypeError, "cannot create '" + (m == "builtins." ? "" : m) + c->name + "' instances"); }
    if (c->builtin && !c->is_exc && c->ctor) {
        if (__builtin_expect(a.kw != nullptr, 0)) { for (auto k : {C_list, C_tuple, C_set, C_frozenset, C_bool, C_float, C_range, C_slice}) if (c == k) only_kw(a, c->name.c_str(), {}); if (c == C_int) only_kw(a, "int", {"base"}); }
        return c->ctor(a);
    }
    int64_t code = a.n && a[0].t == INT ? a[0].i : -1;
#ifdef _WIN32
    if (a.n >= 4 && a[3].t == INT && c->is_exc) code = win_errno(a[3].i);
#endif
    if (c == E_OSError.as<ClassObj>() && a.n >= 2 && a.n <= 5 && code >= 0) {      // OSError(errno, msg) picks the specific subclass
        const V* s = nullptr; 
        s = errno_class((int)code);
        if (s) c = s->as<ClassObj>();
    }
    const V *nw = c->core().neu, *in; V o;
    if (nw) { V f = nw->is(K_STATICM) ? nw->as<WrapObj>()->fn : nw->is(K_CLASSM) ? bind_attr(V(*nw), V(c)) : *nw; Room b(a.n + 1); b.v[0] = V(c); for (int i = 0; i < a.n; ++i) b.v[i + 1] = a.a[i]; o = call(f, Args{b.v, a.n + 1, a.kw}); if (!o.is(K_INST) || !o.as<InstObj>()->c()->subof(c)) return o; c = o.as<InstObj>()->c(); if (!c->core().init) { if (c->is_exc) exc_init(o, a); else if (o.as<InstObj>()->payload.set() && restarts(o.as<InstObj>()->payload)) obj_init(o, a); return o; } }
    else o = obj_new(c, a);
    in = c->core().init;
    if (in) { V f = *in; V sb[8]; std::vector<V> hb; V* b = sb; if (a.n + 1 > 8) { hb.resize(a.n + 1); b = hb.data(); } b[0] = o; for (int i = 0; i < a.n; ++i) b[i + 1] = a.a[i]; V r = f.is(K_FUNC) || f.is(K_NATIVE) ? call(f, Args{b, a.n + 1, a.kw}) : call(bind_attr(f, o), a); if (!r.none()) raise(E_TypeError, "__init__() should return None, not '" + tname(r) + "'"); }
    else { if ((a.n || (a.kw && !a.kw->v.empty())) && !nw && !c->is_exc && c->native == K_NONOBJ && !c->native_scalar) raise(E_TypeError, c->name + "() takes no arguments"); if (c->is_exc) exc_init(o, a); else if (!c->native_scalar && c->native != K_NONOBJ) obj_init(o, a); }
    return o;
}
__attribute__((noinline)) static V call_self(V g, const V& self, const Args& a) {
    const int n = a.n + 1; if (n > 8) { std::vector<V> b(n); b[0] = self; for (int i = 1; i < n; ++i) b[i] = a.a[i - 1]; return call(g, Args{b.data(), n, a.kw}); }
    alignas(V) char here[8 * sizeof(V)]; V* b = (V*)here; Placed all{b, n}; new (b) V(self); for (int i = 1; i < n; ++i) new (b + i) V(a.a[i - 1]); return goes(g, n, a.kw) ? go(g.as<FuncObj>(), b) : call(g, Args{b, n, a.kw});
}
__attribute__((noinline)) static V call_other(const V& f, const Args& a);
static void native_names(const NativeObj* f, const Args& a);
// Functions of modules written in C, in the words of CPython. most: 0 one that takes a tuple of arguments, 1 METH_O and METH_NOARGS, more: the count with the keyword ones.
__attribute__((noinline)) static void bad_arity(NativeObj* f, const Args& a) {
    std::string n = f->name, got = std::to_string(a.n); std::string where = f->mod && std::strcmp(f->mod, "builtins") ? std::string(f->mod) + "." + n : n; int lo = f->lo, hi = f->hi, k = a.kw ? (int)a.kw->v.size() : 0;
    if (hi == 127 && !k) return; if (f->most < 2) {
        if (k) raise(E_TypeError, where + "() takes no keyword arguments");
        if (f->most) raise(E_TypeError, where + (hi ? "() takes exactly one argument (" : "() takes no arguments (") + got + " given)");
        int w = a.n < lo ? lo : hi; raise(E_TypeError, n + " expected " + (lo == hi ? "" : a.n < lo ? "at least " : "at most ") + std::to_string(w) + " argument" + (w == 1 ? "" : "s") + ", got " + got);
    }
    if (a.n + k > f->most) raise(E_TypeError, n + "() takes at most " + std::to_string((int)f->most) + " arguments (" + std::to_string(a.n + k) + " given)");
    if (a.n > hi || (a.n < lo && !k)) { int w = a.n < lo ? lo : hi; raise(E_TypeError, n + "() takes " + (lo == hi ? "exactly " : a.n < lo ? "at least " : "at most ") + std::to_string(w) + " positional argument" + (w == 1 ? "" : "s") + " (" + got + " given)"); }
}
static inline void check_arity(NativeObj* f, const Args& a) { if (__builtin_expect(a.n < f->lo || a.n > f->hi || (a.kw && !a.kw->v.empty()), 0)) bad_arity(f, a); }
V call(const V& f, const Args& a) {                // the two common cases first: the others need more room on the stack
    if (f.is(K_FUNC)) return call_func(f.as<FuncObj>(), a);
    if (f.is(K_NATIVE)) { auto nf = f.as<NativeObj>(); if (nf->lo >= 0) check_arity(nf, a); else if (__builtin_expect(a.kw != nullptr, 0)) native_names(nf, a); if (nf->fn && (nf->kind ? a.n && a.a[0].kind() == nf->kind : a.n || !nf->meth)) return nf->fn(a); }
    if (f.is(K_BOUND)) { auto b = f.as<BoundObj>(); V keep(b); return call_self(b->fn, b->self, a); }
    if (f.is(K_CLASS)) { auto c = f.as<ClassObj>(); if (c->builtin && c->ctor && !a.kw && !c->is_exc && !c->meta.set() && c != C_type) return c->ctor(a); }      // it stays
    return call_other(f, a);
}
static V call_other(const V& f, const Args& a) {
    switch (f.kind()) {
        case K_NATIVE: { auto nf = f.as<NativeObj>(); if (nf->meth && !a.n && !std::strcmp(nf->name, "__new__")) raise(E_TypeError, "object.__new__(): not enough arguments"); if (nf->meth && !a.n) raise(E_TypeError, std::string("unbound method ") + nf->name + "() needs an argument"); if (!nf->fn) raise(E_NotImplementedError, std::string("Viper does not implement ") + nf->name + "()");
            static const std::unordered_set<int> NOSELF = {intern("fromkeys"), intern("maketrans"), intern("fromhex"), intern("__getformat__"), intern("__new__")};
            if (nf->kind && a.n && a[0].kind() != nf->kind && !NOSELF.count(intern(nf->name))) {         // dict.pop(x, key)
                const V& p = uw(a[0]); if (p.is(K_INST) && nf->kind == K_DICT && p.as<InstObj>()->c()->builtin && p.as<InstObj>()->c()->name == "dict") { V m = getattr(p, intern(nf->name)); return call(m, Args{a.a + 1, a.n - 1, a.kw}); }      // the names of a module
                if (p.kind() != nf->kind) raise(E_TypeError, std::string("descriptor '") + nf->name + "' requires a '" + kind_class(nf->kind)->name + "' object but received a '" + tname(a[0]) + "'");
                if (!keeps_self(intern(nf->name), p)) { std::vector<V> b(a.a, a.a + a.n); b[0] = p; return nf->fn(Args{b.data(), a.n, a.kw}); }
            }
            return nf->fn(a); }

        case K_CLASS: {
            auto c = f.as<ClassObj>(); V keep = f;
            if (c == C_type && a.n == 1 && a.named()) raise(E_TypeError, "type() takes no keyword arguments"); if (c == C_type && a.n == 1) return type_of(a[0]);
            if (c->meta.set()) { static int cid = intern("__call__"); const V* m = c->meta.as<ClassObj>()->lookup(cid); if (m && !m->is(K_FUNC) && !m->is(K_NATIVE)) return call(bind_attr(V(*m), f), a); if (m) { V g = *m; return call_self(g, f, a); } }
            return instantiate(c, a);
        }
        case K_STATICM: case K_CLASSM: return call(f.as<WrapObj>()->fn, a);
        case K_INST: { static int cid = intern("__call__"); const V* m = class_lookup(f, cid); if (m && m->is(K_FUNC) && !m->as<FuncObj>()->nobind) return call_self(*m, f, a); if (m) { V g = *m; struct Deeper { Deeper() { if (++rec_depth > rec_limit) Frame::deep(); } ~Deeper() { --rec_depth; } } deeper; return call(bind_attr(g, f), a); } break; }      // going deeper may start the collector, and *m is in a cache
        default: break;
    }
    if (f.is(K_MODULE) && f.as<ModuleObj>()->absent) not_translated(f, "");
    raise(E_TypeError, "'" + tname(f) + "' object is not callable");
}
static std::vector<NF> mtab[K_COUNT];
static bool defines(const char* type, int id); static bool defines(ClassObj* c, int id); static bool has_builtin_name(ClassObj* c, int id);      // rt_dunder.inc
static bool num_has(bool flt, int id) {                             // ints and floats share one method table
    static std::vector<char> known[2]; auto& k = known[flt]; if (id >= (int)k.size()) k.resize(id + 256); if (!k[id]) k[id] = 1 + (defines(flt ? "float" : "int", id) || defines("object", id)); return k[id] == 2;
}
static V not_done(int id) {                                         // the type has it, Viper does not: an error when called
    static std::unordered_map<int, V> m; V& v = m[id]; if (v.set()) return v; auto n = new NativeObj(name_str(id).c_str(), nullptr); n->meth = true; v = V(n); return v;
}
static bool is_coro(const V& v); static bool warn_(const char* cat, const std::string& text); static bool is_gen(const V& v); static void gen_named(const V& o, bool qual, const V& v);
static NF native_method_slow(const V& v, int id);
SMALL NF native_method(const V& v, int id) {
    if (v.t == OBJ && (v.o->kind == K_STR || v.o->kind == K_DICT || v.o->kind == K_LIST || v.o->kind == K_TUPLE)) { auto& t = mtab[v.o->kind]; return id < (int)t.size() ? t[id] : nullptr; }
    return native_method_slow(v, id);
}
static NF native_method_slow(const V& v, int id) {
    Kind k = v.kind(); auto& t = mtab[k]; NF f = id < (int)t.size() ? t[id] : nullptr;
    if (k == K_BIG && !f && id < (int)mtab[0].size()) f = mtab[0][id];
    if (k == K_FILE && f && !file_method(v, id)) return nullptr;
    if (f && k == K_BYTES && !v.as<BytesObj>()->mut) { static std::vector<bool> mu; if (mu.empty()) for (auto n : {"append", "extend", "insert", "pop", "remove", "reverse", "clear", "copy", "__setitem__", "__delitem__", "__iadd__", "__imul__"}) { size_t i = (size_t)intern(n); if (i >= mu.size()) mu.resize(i + 1); mu[i] = true; } if ((size_t)id < mu.size() && mu[(size_t)id]) return nullptr; }
    if (f && k == K_SET && v.as<SetObj>()->frozen && !defines("frozenset", id) && !defines("object", id)) return nullptr;
    if (f && k == K_ITER) { static int gm[] = {intern("send"), intern("throw"), intern("close")}; for (int g : gm) if (id == g && class_of(v) != C_gen && !is_coro(v) && std::strcmp(v.as<IterObj>()->tname, "coroutine_wrapper")) return nullptr; static int lh = intern("__length_hint__"), ss = intern("__setstate__"); if ((id == lh || id == ss) && !iter_has(v.as<IterObj>()->tname, id == lh)) return nullptr; }
    if (f && (k == K_BIG || k == K_NONOBJ) && (v.t == NONE ? !defines("NoneType", id) && !defines("object", id) : !num_has(v.t == FLOAT, id))) return nullptr;
    return f;
}
static V class_native(ClassObj* c, int id, NF f) {                   // one object per method, so that `dict.__repr__ is dict.__repr__`
    static std::map<std::pair<ClassObj*, int>, V> m; for (auto k : c->mro) if (k->builtin) { c = k; break; } if (c == C_bool) { static const std::unordered_set<int> own = {intern("__and__"), intern("__or__"), intern("__xor__"), intern("__rand__"), intern("__ror__"), intern("__rxor__"), intern("__repr__"), intern("__invert__"), intern("__new__")}; if (!own.count(id)) c = C_int; } V& v = m[{c, id}]; if (!v.set()) { auto n = new NativeObj(name_str(id).c_str(), f); n->meth = true; n->owner = c; if (kind_class(c->native) && c->native != K_ITER) n->kind = c->native; v = V(n); } return v;
}
// Whether a method of the built-in type wants the instance of the subclass and not the value inside it.
static bool class_fn(int id) { static const std::unordered_set<int> N = {intern("fromkeys"), intern("maketrans"), intern("fromhex"), intern("__getformat__"), intern("from_bytes")}; return N.count(id) != 0; }      // class methods: a[0] is the class or an instance of it
static bool keeps_self(int id, const V& payload) {
    if (class_fn(id)) return true;
    static int gi = intern("__getitem__"), rd = intern("__reduce__"), rx = intern("__reduce_ex__"), cp = intern("copy"), c2 = intern("__copy__"), fm = intern("__format__"); return id == gi || id == fm || id == rd || id == rx || ((id == cp || id == c2) && payload.is(K_DEQUE));
}
// The methods of the built-in types that take arguments by name; the others refuse them, as the ones of CPython do.
static bool named_ok(Kind k, int id) {
    static const std::map<Kind, std::set<int>> T = [] { std::map<Kind, std::set<int>> r; auto add = [&](Kind k, std::initializer_list<const char*> names) { for (auto n : names) r[k].insert(intern(n)); for (auto n : {"__init__", "__call__", "__new__", "__init_subclass__", "__subclasshook__"}) r[k].insert(intern(n)); };
        add(K_STR, {"encode", "replace", "split", "rsplit", "expandtabs", "splitlines", "format"}); add(K_BYTES, {"decode", "expandtabs", "fromhex", "hex", "rsplit", "split", "splitlines", "translate"}); add(K_LIST, {"sort"}); add(K_DICT, {"update", "fromkeys"}); add(K_NONOBJ, {"to_bytes", "from_bytes", "fromhex", "__getformat__"}); add(K_BIG, {"to_bytes", "from_bytes"});
        add(K_MEM, {"tobytes", "hex", "cast", "_from_flags"}); for (Kind k : {K_TUPLE, K_SET, K_DEQUE, K_CPLX, K_RANGE, K_SLICE, K_PROP}) add(k, {}); return r; }();
    auto t = T.find(k); return t == T.end() || t->second.count(id);
}
static const V& method_self(const V& v) { return v.is(K_MEM) ? v : uw(v); }      // uw() makes bytes of a memoryview
__attribute__((noinline)) static void no_names(const V& self, int id, const KW* kw) {
    const V& v = method_self(self); if (kw->v.empty() || named_ok(v.kind(), id)) return; ClassObj* c = class_of(v); const std::string& n = name_str(id);
    raise(E_TypeError, (slot_name(n.c_str(), c) ? "wrapper " + n : c->name + "." + n) + "() takes no keyword arguments");
}
__attribute__((noinline)) static void native_names(const NativeObj* f, const Args& a) {      // f may be such a method
    if (a.kw->v.empty() || !a.n || !f->fn) return; int id = intern(f->name); const V& v = method_self(a[0]); auto& t = mtab[v.kind()]; if (id < (int)t.size() && t[id] == f->fn) no_names(v, id, a.kw);
}
static bool kind_method(const V& v, int id) { return native_method(v, id) != nullptr; }
ModulePlace module_places[256];
V* ModuleObj::place(int id) {
    auto& x = module_places[((uintptr_t)this >> 6 ^ (uintptr_t)id) & 255]; if (x.m == this && x.id == id) return x.p; auto it = ext.find(id); if (it == ext.end()) return nullptr; x = {this, id, it->second}; return x.p;
}
// What module o has for a name, without asking its __getattr__; or null
static const V* module_attr(const V& o, int id) { auto m = o.as<ModuleObj>(); if (V* x = m->place(id); x && x->set()) return x;
    static uint32_t recent[1024]; uint32_t& k = recent[id & 1023]; V* x = m->attrs.get(id, k); if (x && !m->attrs.has_dict()) k = (uint32_t)(reinterpret_cast<Attr*>(x) - m->attrs.begin()); return x;      // recent: the place of the name the last time: a module written in C++ has many
}
// The method that super() finds for its instance, when a class of the program has it and it only wants the instance first; else null.
static const V* super_method(const SuperObj* s, int id) {
    if (!s->self.is(K_INST) || !s->cls.is(K_CLASS)) return nullptr; auto start = s->cls.as<ClassObj>(); auto& mro = s->self.as<InstObj>()->c()->mro; size_t i = 0; while (i < mro.size() && mro[i] != start) ++i;
    for (++i; i < mro.size(); ++i) { if (mro[i]->builtin) return nullptr; if (const V* p = mro[i]->attrs.get(id)) return binds(*p) ? p : nullptr; } return nullptr;
}
static bool plain_get = false;                     // the next lookup is object.__getattribute__ itself
static Bare& bare = own.bare;      // object.__getattribute__() is looking for this one: the class's __getattr__ is not asked
struct BareOn { Bare old = bare; BareOn(Obj* o, int id) { bare = {o, id}; } ~BareOn() { bare = old; } };
// After the class of this super() there is only object: no class of the program has the name.
static bool plain_super(const SuperObj* s, int id) {
    if (!s->self.is(K_INST) || !s->cls.is(K_CLASS) || s->self.as<InstObj>()->payload.set()) return false; auto start = s->cls.as<ClassObj>(); auto& mro = s->self.as<InstObj>()->c()->mro; size_t i = 0; while (i < mro.size() && mro[i] != start) ++i;
    for (++i; i < mro.size(); ++i) if (mro[i]->builtin ? mro[i] != C_object : mro[i]->attrs.get(id) != nullptr) return false;
    return true;
}
static NF new_of(ClassObj* c);
// What super().__new__ is, when it is that of a class of the language.
static NF super_new(const SuperObj* s, int id) {
    if (!s->self.is(K_CLASS) || !s->cls.is(K_CLASS)) return nullptr; auto start = s->cls.as<ClassObj>(); auto& mro = s->self.as<ClassObj>()->mro; size_t i = 0; while (i < mro.size() && mro[i] != start) ++i;
    for (++i; i < mro.size(); ++i) { if (mro[i]->attrs.get(id)) return nullptr; if (mro[i]->builtin) return mro[i] == C_object ? nullptr : new_of(mro[i]); } return nullptr;
}
template <ClassObj** OWN> static V new_checked(const Args& a);
static const V* lazy_inner(const V& o, int id); static const V* lazy_method(const V& w, int id); static const V* class_way(const V& o, int id);
__attribute__((noinline)) static V call_kept(const V& f0, const Args& a) { V f = f0; return call(f, a); }
__attribute__((noinline)) static V call_method_slow(const V* a, int n, int id, const KW* kw);
V call_method(const V* a, int n, int id, const KW* kw) {      // the commonest first, without the room that the others need
    const V& o = a[0]; if (o.t == OBJ) switch (o.o->kind) {
        case K_INST: {
            auto i = o.as<InstObj>(); auto k = i->c(); if (k->own_get) break; const V* c = k->lookup(id);
            if (c && binds(*c) && !i->attrs.get(id)) return goes(*c, n, kw) ? go(c->as<FuncObj>(), a) : call_kept(*c, Args{a, n, kw}); break;
        }
        case K_STR: case K_DICT: case K_LIST: case K_TUPLE: if (!kw) { auto& t = mtab[o.o->kind]; if (NF m = id < (int)t.size() ? t[id] : nullptr) return m(Args{a, n, nullptr}); } break;
        case K_BYTES: if (!kw) if (NF m = native_method_slow(o, id)) return m(Args{a, n, nullptr}); break;
        case K_MODULE: if (const V* x = module_attr(o, id)) { V f = *x; return call(f, Args{a + 1, n - 1, kw}); } break;
        default: break;
    }
    return call_method_slow(a, n, id, kw);
}
static V call_method_slow(const V* a, int n, int id, const KW* kw) {
    const V& o = a[0];
    switch (o.kind()) {
        case K_INST: {
            auto i = o.as<InstObj>(); if (i->c()->own_get) { if (const V* w = lazy_inner(o, id)) if (const V* m = lazy_method(*w, id)) { const V self = *w; return call_self(*m, self, Args{a + 1, n - 1, kw}); } break; } const V* c = i->c()->lookup(id);
            if (c && c->is(K_CLASSM) && !i->attrs.get(id)) { const V f = c->as<WrapObj>()->fn, k = i->cls; return call_self(f, k, Args{a + 1, n - 1, kw}); }
            if (c && binds(*c) && !i->attrs.get(id)) { V f = *c; return call(f, Args{a, n, kw}); }
            if (!c && i->payload.set() && !i->c()->is_exc && !i->attrs.get(id)) { NF m = kind_method(i->payload, id) ? native_method(i->payload, id) : nullptr; if (m) { if (kw) no_names(o, id, kw); std::vector<V> b(a, a + n); if (!keeps_self(id, i->payload)) b[0] = i->payload; return m(Args{b.data(), n, kw}); } }
            break;
        }
        case K_SUPER: if (static const int in = intern("__init__"); id == in && n == 1 && !kw && plain_super(o.as<SuperObj>(), id) && !o.as<SuperObj>()->self.as<InstObj>()->c()->is_exc) return V::Nil();      // that of object
            if (static const int nw = intern("__new__"); id == nw) { if (NF f = super_new(o.as<SuperObj>(), id)) return f(Args{a + 1, n - 1, kw}); } else if (n <= 8) if (const V* p = super_method(o.as<SuperObj>(), id)) { V f = *p, b[8]; b[0] = o.as<SuperObj>()->self; for (int i = 1; i < n; ++i) b[i] = a[i]; return call(f, Args{b, n, kw}); }
            if (static const int gt = intern("__getattribute__"); id == gt && n == 2 && !kw && a[1].is(K_STR) && plain_super(o.as<SuperObj>(), id)) { V self = o.as<SuperObj>()->self; const int name = id_of(a[1]); plain_get = self.as<InstObj>()->c()->own_get; BareOn b(self.o, name); return getattr(self, name); } break;      // as object.__getattribute__ does
        case K_CLASS: if (static const int nw = intern("__new__"); id == nw && o.o == C_object) return new_checked<&C_object>(Args{a + 1, n - 1, kw}); if (const V* p = class_way(o, id)) { const V f = p->is(K_FUNC) ? *p : p->as<WrapObj>()->fn; return p->is(K_CLASSM) ? call(f, Args{a, n, kw}) : call(f, Args{a + 1, n - 1, kw}); } break;
        case K_FUNC: case K_NATIVE: case K_BOUND: break;
        case K_FILE: if (file_attrs(o).get(id)) break; [[fallthrough]];
        default: { NF m = native_method(o, id); if (m) { if (__builtin_expect(kw != nullptr, 0)) no_names(o, id, kw); return m(Args{a, n, kw}); } }
    }
    return call(getattr(o, id), Args{a + 1, n - 1, kw});
}
Meth method_of(const V& o, int id) {
    switch (o.kind()) {
        case K_INST: {
            auto i = o.as<InstObj>(); if (i->c()->own_get) { if (const V* w = lazy_inner(o, id)) if (const V* m = lazy_method(*w, id)) return {V(new BoundObj(*w, *m)), nullptr, 0}; break; } const V* c = i->c()->lookup(id);
            if (c && binds(*c) && !i->attrs.get(id)) return {*c, nullptr, 1};
            if (!c && i->payload.set() && !i->c()->is_exc && !i->attrs.get(id) && kind_method(i->payload, id)) return {V(), native_method(i->payload, id), (char)(keeps_self(id, i->payload) ? 1 : 2)};
            break;
        }
        case K_SUPER: if (static const int nw = intern("__new__"); id != nw) if (const V* p = super_method(o.as<SuperObj>(), id)) return {*p, nullptr, 3}; break;
        case K_MODULE: if (const V* x = module_attr(o, id)) return {*x, nullptr, 0}; break;
        case K_CLASS: if (const V* p = class_way(o, id)) return {p->is(K_FUNC) ? *p : p->as<WrapObj>()->fn, nullptr, (char)p->is(K_CLASSM)}; break;
        case K_FUNC: case K_NATIVE: case K_BOUND: break;
        case K_FILE: if (file_attrs(o).get(id)) break; [[fallthrough]];
        default: { NF m = native_method(o, id); if (m) return {V(), m, 1}; }
    }
    return {getattr(o, id), nullptr, 0};
}
Meth exit_of(const V& cm) {
    static int en = intern("__enter__"), ex = intern("__exit__"); Meth m;
    try { m = method_of(cm, ex); method_of(cm, en); } catch (PyExc& e) { if (!exc_match(e.v, E_AttributeError)) throw; V x; bool miss = !try_getattr(cm, ex, x) && try_getattr(cm, en, x); raise(E_TypeError, "'" + tname(cm) + "' object does not support the context manager protocol" + (miss ? " (missed __exit__ method)" : "")); }
    return m;
}
V call_meth(const Meth& m, const V* a, int n, const KW* kw) {
    if (m.self < 2 && m.f.t == OBJ) { const int skip = !m.self; return goes(m.f, n - skip, kw) ? go(m.f.as<FuncObj>(), a + skip) : call(m.f, Args{a + skip, n - skip, kw}); }
    if (m.nf) { if (__builtin_expect(kw && !kw->v.empty(), 0)) { auto& t = mtab[method_self(a[0]).kind()]; for (int id = 0; id < (int)t.size(); ++id) if (t[id] == m.nf) { no_names(a[0], id, kw); break; } } if (m.self == 1) return m.nf(Args{a, n, kw}); std::vector<V> b(a, a + n); b[0] = a[0].as<InstObj>()->payload; return m.nf(Args{b.data(), n, kw}); }
    if (m.self == 3) { Room b(n); b.v[0] = a[0].as<SuperObj>()->self; for (int i = 1; i < n; ++i) b.v[i] = a[i]; return call(m.f, Args{b.v, n, kw}); }
    return m.self ? call(m.f, Args{a, n, kw}) : call(m.f, Args{a + 1, n - 1, kw});
}
void iop_at(Op op, V& at, V& old, const V& b) {
    if (at.t == OBJ && old.t == OBJ && at.o == old.o) { old = V(); iop(op, at, b); return; }          // nobody touched it: in place, as with a plain variable
    iop(op, old, b); at = std::move(old);
}
static KW named_ones(V* a, int n, const int* k) { KW r; r.v.reserve(*k); for (int i = 0; i < *k; ++i) r.v.emplace_back(k[i + 1], std::move(a[n - *k + i])); return r; }
// Straight to the parameters of f, the first of which may be `self`. False: nothing was done, and call_args() has to look at it (also for what is wrong).
static bool call_named(FuncObj* f, const V* self, V* a, int n, const int* k, V& out) {
    const FuncInfo* fi = f->fi; const int first = self != nullptr, given = first + n - *k, total = fi->npos + fi->nkw, late = fi->npos - (int)f->defs.size();
    if (given > fi->npos || total > 12 || fi->vararg || fi->kwarg || fi->gen || f->kwlive) return false;
    signed char from[12]; for (int i = given; i < total; ++i) from[i] = -1;          // which argument each parameter gets
    const int* names = fi->names; const int low = std::max(given, fi->nposonly);
    for (int i = 0, at = low; i < *k; ++i) {
        const int id = k[i + 1]; int j = at; while (j < total && names[j] != id) ++j;                      // mostly in their order
        if (j == total) { for (j = low; j < at && names[j] != id; ++j) {} if (j == at) return false; }
        if (from[j] >= 0) return false; from[j] = (signed char)(n - *k + i); at = j + 1;
    }
    for (int i = given; i < total; ++i) if (from[i] < 0 && !(i < fi->npos ? i >= late : i - fi->npos < (int)f->kwdefs.size() && f->kwdefs[i - fi->npos].set())) return false;
    V keep(f); alignas(V) char here[12 * sizeof(V)]; V* s = (V*)here; Placed room{s, total}; if (first) new (s) V(*self);
    for (int i = first; i < given; ++i) new (s + i) V(std::move(a[i - first]));
    for (int i = given; i < total; ++i) if (from[i] >= 0) new (s + i) V(std::move(a[from[i]])); else new (s + i) V(i < fi->npos ? f->defs[i - late] : f->kwdefs[i - fi->npos]);
    out = f->run(s); return true;
}
V call_keys(const V& f, V* a, int n, const int* k) {
    V r; if (f.is(K_FUNC)) { if (call_named(f.as<FuncObj>(), nullptr, a, n, k, r)) return r; }
    else if (f.is(K_BOUND)) { V h(f); auto b = f.as<BoundObj>(); if (b->fn.is(K_FUNC) && call_named(b->fn.as<FuncObj>(), &b->self, a, n, k, r)) return r; }
    KW kw = named_ones(a, n, k); return call(f, Args{a, n - *k, &kw});
}
V method_keys(V* a, int n, int id, const int* k) {
    if (a[0].is(K_INST)) { auto i = a[0].as<InstObj>(); if (!i->c()->own_get) if (const V* c = i->c()->lookup(id); c && c->is(K_FUNC) && binds(*c) && !i->attrs.get(id)) { V r; if (call_named(c->as<FuncObj>(), nullptr, a, n, k, r)) return r; } }
    KW kw = named_ones(a, n, k); return call_method(a, n - *k, id, &kw);
}
V meth_keys(const Meth& m, V* a, int n, const int* k) {
    if (!m.nf && m.self < 2 && m.f.is(K_FUNC)) { V r; const int skip = !m.self; if (call_named(m.f.as<FuncObj>(), nullptr, a + skip, n - skip, k, r)) return r; }
    KW kw = named_ones(a, n, k); return call_meth(m, a, n - *k, &kw);
}
void let_go(V& v) noexcept { V old = std::move(v); }
void let_go(V* v, int n) noexcept { for (int i = 0; i < n; ++i) v[i].~V(); }
void clear_all(V* v, int n) noexcept { for (int i = 0; i < n; ++i) new (v + i) V; }
void put(V& to, V& x) noexcept { V old = std::move(to); to.t = x.t; to.i = x.i; }
bool truth_of(V& x) { V v = std::move(x); return truth(v); }
std::string CallBuf::who() const {
    static int qn = intern("__qualname__"), md = intern("__module__"); V f, q, m; if (called.f) f = *called.f; else if (called.id < 0 || a.empty() || !find_attr(a[0], called.id, f)) return "";
    if (!find_attr(f, qn, q)) return to_str(f) + " "; return (find_attr(f, md, m) && !m.none() && !(m.is(K_STR) && to_str(m) == "builtins") ? to_str(m) + "." : "") + to_str(q) + "() ";
}
void CallBuf::star(const V& v) { static int it = intern("__iter__"), gi = intern("__getitem__"); if (v.t != OBJ || (v.is(K_INST) && !class_lookup(v, it) && !class_lookup(v, gi) && &uw(v) == &v)) raise(E_TypeError, who() + "argument after * must be an iterable, not " + tname(v)); auto x = to_vec(v); a.insert(a.end(), x.begin(), x.end()); }
void CallBuf::kw(int id, const V& v) { for (auto& p : k.v) if (p.first == id) raise(E_TypeError, who() + "got multiple values for keyword argument '" + name_str(id) + "'"); k.v.emplace_back(id, v); }
void CallBuf::dstar(const V& v0) { V v = uw(v0); if (!v.is(K_DICT)) { static int ks = intern("keys"); V k; if (!find_attr(v0, ks, k)) raise(E_TypeError, who() + "argument after ** must be a mapping, not " + tname(v)); V d = dict(); merge_dict(d, v0); v = d; } for (auto& e : v.as<DictObj>()->es) if (e.k.set()) { if (!e.k.is(K_STR)) raise(E_TypeError, "keywords must be strings"); kw(id_of(e.k), e.v); } }

// ---------- attributes ----------
static V n_ctor_as_unbound(const V& cls, int id);
V* AttrMap::live_get(int id) const {              // recent: where the name was the last time, in whatever object: those that have it have it nearly always in the same place
    static uint32_t recent[1024]; uint32_t& k = recent[id & 1023]; const V& n = name_val(id); auto m = uw(d()).as<DictObj>(); auto& es = m->es;
    if (k < es.size() && es[k].k.t == OBJ && es[k].k.o == n.o) return &es[k].v; V* p = m->get(n); if (p) k = (uint32_t)(reinterpret_cast<DictObj::E*>(reinterpret_cast<char*>(p) - offsetof(DictObj::E, v)) - es.data()); return p;
}
void AttrMap::live_put(int id, const V& x) { V m = d(); if (m.is(K_INST)) setitem(m, name_val(id), x); else m.as<DictObj>()->put(name_val(id), x); }
void AttrMap::reserve(size_t cap) {
    if (p && cap <= p->cap) return; auto q = (Block*)operator new(sizeof(Block) + cap * sizeof(Attr)); q->n = size(); q->cap = (uint32_t)cap; q->seen = p ? p->seen : 0;
    if (p) { std::memcpy((void*)q->at(), (void*)p->at(), p->n * sizeof(Attr)); operator delete(p); } p = q;      // the values just move
}
void AttrMap::drop() {
    Block* b = std::exchange(p, nullptr); if (!b) return;      // first: destructors may look here
    for (Attr *e = b->at(), *z = e + b->n + !b->cap; e != z; ++e) e->~Attr(); operator delete(b);
}
void AttrMap::set_dict(const V& x, const std::vector<int>* slots) {
    V d = x; std::vector<std::pair<int, V>> keep; for (auto& e : *this) if (slots && std::find(slots->begin(), slots->end(), e.id()) != slots->end()) keep.push_back({e.id(), e.v});
    drop(); reserve(keep.size() + 1); for (auto& e : keep) add(e.first, e.second); new (p->at() + p->n) Attr{d}; p->cap = 0; p->seen = ~uint64_t(0);
}
void AttrMap::put_slot(int id, const V& x) {
    if (!has_dict()) return put(id, x);
    for (auto& e : *this) if (e.id() == id) { e.v = x; return; }
    V m = d(); auto q = (Block*)operator new(sizeof(Block) + (p->n + 2) * sizeof(Attr)); q->n = p->n + 1; q->cap = 0; q->seen = p->seen; std::memcpy((void*)q->at(), (void*)p->at(), p->n * sizeof(Attr));
    Attr* e = new (q->at() + p->n) Attr{x}; e->v.aux = (uint32_t)id; new (e + 1) Attr{m}; Block* old = p; p = q; old->at()[old->n].~Attr(); operator delete(old);
}
void AttrMap::copy(const AttrMap& m) { if (m.size()) { reserve(m.size()); for (auto& e : m) add(e.id(), e.v); } if (m.has_dict()) { std::vector<int> ids; for (auto& e : m) ids.push_back(e.id()); set_dict(m.d(), &ids); } }
bool AttrMap::erase(int id) {
    V* q = nullptr; for (auto& e : *this) if (e.id() == id) q = &e.v; if (!q && has_dict()) { V keep, m = d(); return uw(m).as<DictObj>()->erase(name_val(id), &keep); }
    if (!q) return false; V old = std::move(*q); Attr* e = reinterpret_cast<Attr*>(q); std::memmove((void*)e, (void*)(e + 1), (size_t)((char*)(end() + has_dict()) - (char*)(e + 1))); --p->n; return true;
}
const V& AttrMap::live(const std::vector<int>* slots) { if (!has_dict()) { V n = dict(); for (auto& e : *this) if (!slots || std::find(slots->begin(), slots->end(), e.id()) == slots->end()) n.as<DictObj>()->put(name_val(e.id()), e.v); set_dict(n, slots); } return d(); }
// mappingproxy: an instance whose only attribute, with a name that no program can write by mistake, is the mapping.
static int proxied() { static int id = intern("the mapping"); return id; }
static bool is_proxy(const V& v) { return v.is(K_INST) && v.as<InstObj>()->c() == C_proxy; }
static V class_vars(ClassObj* c);
static V proxy_map(const V& v) { const V& m = *v.as<InstObj>()->attrs.get(proxied()); return m.is(K_CLASS) ? class_vars(m.as<ClassObj>()) : m; }
static V proxy(const V& m) { auto i = new InstObj; V r(i); i->cls = V(C_proxy); i->attrs.put(proxied(), m); return r; }
static V attrs_dict(const AttrMap& m) { if (m.has_dict()) return m.d(); V d = dict(); for (auto& e : m) d.as<DictObj>()->put(name_val(e.id()), e.v); return d; }
static NF object_method(int id);
static std::unordered_map<std::string, std::vector<int>>& builtin_names(); static void add_builtin_names(ClassObj* c, V& d);
// __new__ of the built-in types whose instances are not plain objects: each makes only what derives from its own type.
static ClassObj* new_owner(ClassObj* c) { for (auto k : c->mro) if (k == C_object || (k->builtin && (k->ctor || k->is_exc))) return k; return C_object; }
template <ClassObj** OWN> static V new_checked(const Args& a) {
    const std::string& own = (*OWN)->name; if (!a.n) raise(E_TypeError, own + ".__new__(): not enough arguments"); if (!a[0].is(K_CLASS)) raise(E_TypeError, own + ".__new__(X): X is not a type object (" + tname(a[0]) + ")");
    auto c = a[0].as<ClassObj>(); if (!c->subof(*OWN)) raise(E_TypeError, own + ".__new__(" + c->name + "): " + c->name + " is not a subtype of " + own);
    auto k = new_owner(c); if (k != *OWN && !(k->is_exc && *OWN != C_object)) raise(E_TypeError, own + ".__new__(" + c->name + ") is not safe, use " + k->name + ".__new__()");
    if (c == *OWN && c != C_object && c != C_type) return c == C_list || c == C_dict || c == C_set || c == C_bytearray ? c->ctor(Args{nullptr, 0, nullptr}) : c->ctor(Args{a.a + 1, a.n - 1, a.kw});
    static int id = intern("__new__"); return object_method(id)(a);
}
static NF new_of(ClassObj* c) {
#define N(C) if (c == C) return new_checked<&C>;
    N(C_object) N(C_int) N(C_bool) N(C_float) N(C_str) N(C_bytes) N(C_bytearray) N(C_list) N(C_tuple) N(C_dict) N(C_set) N(C_frozenset)
#undef N
    return nullptr;
}
static bool weakable(ClassObj* c);
static bool weakable(ClassObj* c);
static bool is_getset(const V& m) { static int di = intern("__dict__"), wk = intern("__weakref__"); int id = m.as<MemberObj>()->id; return id == di || id == wk; }
static V class_vars(ClassObj* c) {
    V d = attrs_dict(c->attrs); if (c->builtin) { add_builtin_names(c, d); return d; }
    static int sl = intern("__slots__"), di = intern("__dict__"), wk = intern("__weakref__"); static const std::unordered_set<std::string> N = {"type", "module", "function"}; if (c->native == K_CLASS) return d;      // what its instances have more than those of the classes above
    const V* s = c->attrs.get(sl); auto named = [&](int id) { return !s || std::find(c->slots.begin(), c->slots.end(), id) != c->slots.end(); }; bool dict_ = !s || !c->slotted, weak = named(wk);
    for (auto k : c->mro) if (k != c) { const V* t = k->builtin ? nullptr : k->attrs.get(sl); if (k->builtin ? k->is_exc || N.count(k->name) : !t || std::find(k->slots.begin(), k->slots.end(), di) != k->slots.end()) dict_ = false; if (!k->builtin && !k->in_c && weakable(k)) weak = false; }
    if (weak && (c->subof(C_tuple) || c->subof(C_int) || (c->subof(C_bytes) && !c->subof(C_bytearray)) || c->subof(C_set) || c->subof(C_frozenset) || c->subof(C_deque))) weak = false;
    if (dict_) setitem(d, name_val(di), V(new MemberObj(V(c), di))); if (weak) setitem(d, name_val(wk), V(new MemberObj(V(c), wk))); return d;
}
static bool module_spec(const V& m, V& out);
// __basicsize__ and __itemsize__ of a class, as in CPython 3.13 (64 bits): what sys.getsizeof() starts from
static std::pair<int, int> layout_of(ClassObj* c) {
    static const std::unordered_map<std::string, std::pair<int, int>> N = {{"int", {24, 4}}, {"bool", {24, 4}}, {"float", {24, 0}}, {"complex", {32, 0}}, {"str", {64, 0}}, {"bytes", {33, 1}}, {"bytearray", {56, 0}}, {"tuple", {24, 8}}, {"list", {40, 0}}, {"dict", {48, 0}},
        {"set", {200, 0}}, {"frozenset", {200, 0}}, {"object", {16, 0}}, {"range", {48, 0}}, {"slice", {40, 0}}, {"type", {928, 40}}, {"memoryview", {144, 8}}, {"property", {64, 0}}, {"staticmethod", {32, 0}}, {"classmethod", {32, 0}}, {"super", {40, 0}},
        {"OSError", {
#ifdef _WIN32
            120
#else
            112
#endif
            , 0}}, {"StopIteration", {80, 0}}, {"SystemExit", {80, 0}}, {"KeyError", {72, 0}}, {"ImportError", {120, 0}}, {"NameError", {80, 0}}, {"AttributeError", {88, 0}}, {"SyntaxError", {136, 0}}, {"UnicodeEncodeError", {112, 0}}, {"UnicodeDecodeError", {112, 0}}, {"UnicodeTranslateError", {112, 0}}, {"BaseExceptionGroup", {88, 0}}};
    std::pair<int, int> r{16, 0}; for (auto k : c->mro) if (k->builtin) { if (auto i = N.find(k->name); i != N.end() && k != C_object) { r = i->second; break; } else if (k->is_exc && k->name == "BaseException") { r = {72, 0}; break; } }
    static int di = intern("__dict__"), wr = intern("__weakref__"); for (int s : c->slots) if (s != di && s != wr) r.first += 8; return r;
}
static bool class_attr(ClassObj* c, const V& self, int id, V& out) {
    static int nm = intern("__name__"), qn = intern("__qualname__"), dc = intern("__dict__"), bs = intern("__bases__"), mr = intern("__mro__"), md = intern("__module__"), cl = intern("__class__"), doc = intern("__doc__");
    static int ab = intern("__abstractmethods__"); if (id == ab) { V* p = c->attrs.get(ab); if (p) out = *p; return p; }      // not inherited
    static int tps = intern("__type_params__"); if (id == tps) { V* p = c->attrs.get(tps); out = p ? *p : tuple({}); return true; }      // nor is this
    if ((id == nm || id == qn) && !(c->meta.set() && c->meta.as<ClassObj>()->lookup(id))) { out = str(id == qn && !c->qual.empty() ? c->qual : c->name); return true; }      // whatever the class has under that name is for its instances
    if (id == dc) { const V* p = c->meta.set() ? c->meta.as<ClassObj>()->lookup(id) : nullptr; out = p ? bind_attr(V(*p), self) : proxy(V(c)); return true; }      // a descriptor of type, before what the class has under that name
    static int bo = intern("__base__"), fl = intern("__flags__"), se = intern("__set__"); const bool of_type = id == bs || id == mr || id == bo || id == fl;      // so are these
    if (const V* p = c->meta.set() ? c->meta.as<ClassObj>()->lookup(id) : nullptr; p && (p->is(K_PROP) || (p->is(K_INST) && class_lookup(*p, se)))) { out = bind_attr(V(*p), self); return true; }
    if (const V* p = of_type ? nullptr : c->lookup(id)) { V f = *p; switch (f.kind()) { case K_NATIVE: out = f.as<NativeObj>()->of_class ? bind_attr(f, self) : f; return true; case K_STATICM: case K_CLASSM: out = bind_attr(f, self); return true; case K_INST: { static int gid = intern("__get__"); if (const V* g = class_lookup(f, gid)) { out = call_unbound(*g, f, V::Nil(), self); return true; } } default: out = f; return true; } }
    if (c->meta.set() && (id == cl || !defines("object", id))) if (const V* p = c->meta.as<ClassObj>()->lookup(id)) { out = bind_attr(V(*p), self); return true; }
    static int hs = intern("__hash__"); if (id == hs) for (auto k : c->mro) { if (k == C_object) break; if (k == C_list || k == C_dict || k == C_set || k == C_bytearray || k == C_view[0] || k == C_view[2]) { out = V::Nil(); return true; } }
    if (id == bs) { out = tuple(c->bases); return true; }
    static int bz = intern("__basicsize__"), iz = intern("__itemsize__"); if (id == bz || id == iz) { auto l = layout_of(c); out = V::Int(id == bz ? l.first : l.second); return true; }
    static int ba = intern("__base__"), fg = intern("__flags__"); if (id == ba) { out = c->bases.empty() ? V::Nil() : c->bases[0]; for (auto& b : c->bases) if (auto k = b.is(K_CLASS) ? b.as<ClassObj>() : nullptr; k && (k->native != K_NONOBJ || k->subof(C_int) || k->subof(C_float))) { out = b; break; } return true; }
    if (id == fg) {                                // as CPython, for what a program can ask
        int64_t f = c->builtin ? 0x1102 : 0x561C; if (c->builtin && c != C_bool && c != C_range && c != C_mem && c != C_slice && c != C_none) f |= 1 << 10; if (c->core().abs) f |= 1 << 20;
        static const std::pair<ClassObj*, int> B[] = {{C_int, 24}, {C_list, 25}, {C_tuple, 26}, {C_bytes, 27}, {C_str, 28}, {C_dict, 29}, {C_type, 31}}; for (auto& p : B) if (c->subof(p.first)) f |= 1ll << p.second; if (c->is_exc) f |= 1 << 30;
        if (c->subof(C_list) || c->subof(C_tuple) || c->subof(C_range) || c->subof(C_mem) || c->subof(C_deque)) f |= 1 << 5; if (c->subof(C_dict)) f |= 1 << 6; out = V::Int(f); return true;
    } static int tp = intern("__type_params__"); if (id == tp && !c->builtin) { out = tuple({}); return true; }
    if (id == mr) { std::vector<V> v; for (auto k : c->mro) v.push_back(V(k)); out = tuple(v); return true; }
    if (id == md) { out = c->module.set() ? c->module : str(c->builtin ? "builtins" : main_name); return true; }
    if (id == cl) { out = type_of(self); return true; }
    static int wk = intern("__weakref__"); if (id == wk && !c->builtin && weakable(c)) { out = V(new NativeObj("__weakref__", nullptr)); return true; }
    if (id == doc) { out = V::Nil(); return true; } static int an = intern("__annotations__"); if (id == an && !c->builtin) { V d = dict(); c->attrs.put(an, d); out = d; return true; }
    Kind k = c->native; static int st = intern("__str__"); if (id == st && c->builtin && !c->is_exc && c != C_str && c != C_object) { out = class_native(C_object, id, object_method(id)); return true; }
    if (k == K_ITER || c == C_gen || c == C_coro) { static int lh = intern("__length_hint__"), ss = intern("__setstate__"); if (id == lh || id == ss) { bool has = false; for (auto x : c->mro) if (x->builtin && x != C_object) { std::string m = x->module.is(K_STR) ? to_str(x->module) : ""; has |= iter_has((m.empty() || m == "builtins" ? x->name : m + "." + x->name).c_str(), id == lh); } if (!has) return false; } }
    bool nm_ = !k && (c->subof(C_int) || c->subof(C_float)); if (c == C_gen || c == C_coro) k = K_ITER; auto& t = mtab[k]; if ((k || nm_) && id < (int)t.size() && t[id] && (!nm_ || num_has(c->subof(C_float), id))) { out = class_fn(id) ? V(new BoundObj(V(c), V(new NativeObj(name_str(id).c_str(), t[id])))) : class_native(c, id, t[id]); return true; }
    static int mroi = intern("mro"), sub = intern("__subclasses__"), cli = intern("__call__"), ich = intern("__instancecheck__"), sch = intern("__subclasscheck__"), hk = intern("__subclasshook__"), isc_ = intern("__init_subclass__");
    static int in = intern("__init__"); if (id == in) for (auto x : c->mro) if (x->builtin) { if (x == C_list || x == C_dict || x == C_set || x == C_bytearray || x->is_exc) { out = class_native(x, id, builtin_init); return true; } break; }
    if (NF f = object_method(id)) { ClassObj* owner = C_object; static int nw = intern("__new__"); if (id == nw) { for (auto k : c->mro) if (k->builtin) { owner = k; break; } if (NF g = new_of(owner)) f = g; }      // int.__new__ is not object.__new__
        V n = class_native(owner, id, f); out = (id == mroi || id == sub || id == cli || id == ich || id == sch || id == hk) && !c->subof(C_type) || id == isc_ ? V(new BoundObj(self, n)) : n; return true; }
    if (k == K_ITER && c != C_gen && c != C_coro) { static int gm[] = {intern("send"), intern("throw"), intern("close"), intern("gi_frame"), intern("gi_running")}; for (int g : gm) if (id == g) return false; }
    static int cg = intern("__class_getitem__"); if (id == cg) { if (!subscriptable(c)) return false; auto n = new NativeObj("__class_getitem__", [](const Args& a) -> V { a.need(2, 2, "__class_getitem__"); return generic_alias(a[0], a[1]); }); n->meth = true; out = V(new BoundObj(self, V(n))); return true; }
    if (id == an || id == ab) return false; if (id == tp) { out = tuple({}); return true; }
    static int gt = intern("__get__"); if (id == gt && has_builtin_name(c, id)) { auto n = new NativeObj("__get__", [](const Args& a) -> V { if (!a.n) raise(E_TypeError, "unbound method __get__() needs an argument"); V f = getattr(a[0], gt); return call(f, Args{a.a + 1, a.n - 1, a.kw}); }); n->meth = true; n->owner = c; out = V(n); return true; }
    if (has_builtin_name(c, id)) { out = not_done(id); return true; }
    return false;
}
static V of_vars(ClassObj* c, int id, const V& x) {     // a class method is bound when it is asked of the class, but not in vars(c)
    static int mt = intern("maketrans"); if (!x.is(K_BOUND) || !x.as<BoundObj>()->fn.is(K_NATIVE)) return x; auto f = x.as<BoundObj>()->fn.as<NativeObj>(); if (id == mt) return V(new WrapObj(K_STATICM, x));
    static std::map<std::pair<ClassObj*, int>, V> m; V& v = m[{c, id}]; if (!v.set()) { auto n = new NativeObj(f->name, f->fn); n->meth = n->of_class = true; n->owner = c; v = V(n); } return v;
}
static void add_builtin_names(ClassObj* c, V& d) {
    static int dc = intern("__dict__"), nx = intern("__next__"), itr = intern("__iter__"); auto& names = builtin_names(); auto it = names.find(c->name);
    if (it == names.end()) { V x; if (class_attr(c, V(c), nx, x)) for (int id : {itr, nx}) if (class_attr(c, V(c), id, x)) d.as<DictObj>()->put(name_val(id), x); return; }      // an iterator
    if (c == C_type) d.as<DictObj>()->put(name_val(dc), V(new MemberObj(V(c), dc)));
    for (int id : it->second) { V x; if (id != dc && !d.as<DictObj>()->get(name_val(id)) && class_attr(c, V(c), id, x)) d.as<DictObj>()->put(name_val(id), of_vars(c, id, x)); } }
static std::string class_qual(ClassObj* c) { return c->qual.empty() ? c->name : c->qual; }
static const V* asks(ClassObj* c, const V& o, int id) { static int ga = intern("__getattr__"); const V* g = c->lookup(ga); return g && bare.o == o.o && bare.id == id ? nullptr : g; }
namespace ext { V lazy_get, lazy_ask, lazy_empty; }                       // see _accel.lazy_get
SMALL bool simple_value(const V& v) { return v.t != OBJ || v.is(K_STR) || v.is(K_LIST) || v.is(K_TUPLE) || v.is(K_DICT); }
static int ID_wrapped() { static const int wr = intern("_wrapped"); return wr; }
static const V* lazy_value(const V& o, int id) {     // what the object holds itself, if its value is of the simplest types
    const V* p = plain_value(o, id, false); return p && (id == ID_wrapped() || simple_value(*p)) ? p : nullptr;
}
static V own_getattr(const V& o, int id); static bool found_attr(const V& o, int id, V& r);
// What a LazyObject wraps, when it has to be asked for a name that the object itself does not have; else null.
static const V* lazy_inner(const V& o, int id) {
    static const int gt = intern("__getattribute__"), ga = intern("__getattr__"); if (!ext::lazy_ask.set() || !ext::lazy_get.set() || !o.is(K_INST)) return nullptr; auto i = o.as<InstObj>(); auto c = i->c(); if (!c->own_get || i->payload.set()) return nullptr;
    const V *g = c->lookup(gt), *h = c->lookup(ga); if (!g || !h || g->o != ext::lazy_get.o || h->o != ext::lazy_ask.o || c->lookup(id) || i->attrs.get(id) || name_str(id).compare(0, 2, "__") == 0) return nullptr;
    const V* w = plain_value(o, ID_wrapped(), false); return w && w->is(K_INST) && w->o != ext::lazy_empty.o && !w->as<InstObj>()->c()->own_get ? w : nullptr;
}
// Its method, when nothing has to run to find it.
static const V* lazy_method(const V& w, int id) { auto i = w.as<InstObj>(); const V* m = i->c()->lookup(id); return m && binds(*m) && !i->attrs.get(id) ? m : nullptr; }
// C.name, when it is a function, a static method or a class method of the class C of the program.
static const V* class_way(const V& o, int id) {
    auto c = o.as<ClassObj>(); if (c->builtin || name_str(id).compare(0, 2, "__") == 0 || (c->meta.set() && (c->meta.as<ClassObj>()->own_get || c->meta.as<ClassObj>()->lookup(id)))) return nullptr;
    const V* p = c->lookup(id); return p && (p->is(K_FUNC) || p->is(K_STATICM) || p->is(K_CLASSM)) ? p : nullptr;
}
// The value of a property or descriptor; when it raises AttributeError the class's __getattr__ is asked.
static V described(const V& f, const V& o, int id) {
    V g; try {
        if (f.is(K_PROP)) if (const V& get = f.as<PropObj>()->get; get.is(K_FUNC)) if (auto fn = get.as<FuncObj>(); fn->plain == 1) { V self(o); return go(fn, &self); } else if (!fn->code && fn->fi->npos == 1 && !fn->fi->nkw && !fn->fi->vararg && !fn->fi->kwarg) { V keep(fn), self(o); return fn->run(&self); }
        return bind_attr(f, o);
    } catch (PyExc& e) { auto c = o.as<InstObj>()->c(); const V* p = c->own_get ? nullptr : asks(c, o, id); if (!p || !exc_match(e.v, E_AttributeError)) throw; g = *p; }
    return call_unbound(g, o, name_val(id));
}
static const V* module_getattr(const V& o, int id) {     // the module's own __getattr__ (PEP 562)
    static int ga = intern("__getattr__"); if (name_str(id).rfind("__", 0) == 0) return nullptr;
    auto m = o.as<ModuleObj>(); auto it = m->ext.find(ga); return it != m->ext.end() && it->second->set() ? it->second : m->attrs.get(ga);
}
static bool gen_attr(const V& o, int id, V& out); static bool is_coro(const V& v); static bool known_attr(const V& o, int id, V& out); static void learn(InstObj* i, int id, const V* p);
static bool deque_attr(const V& o, int id, V& out); static bool cplx_attr(const V& o, int id, V& out); static V code_of(const FuncInfo* fi); static void code_seen(FuncObj* f, const V& code); static V code_named(const std::string& n); static V& modules();
struct CommonIds { int cl, dc, nm, qn, doc, ga, ar, sf, fu, wr, mod, tb, val; };
static const CommonIds& common_ids() { static const CommonIds c{intern("__class__"), intern("__dict__"), intern("__name__"), intern("__qualname__"), intern("__doc__"), intern("__getattr__"), intern("args"), intern("__self__"), intern("__func__"), intern("__wrapped__"), intern("__module__"), intern("__traceback__"), intern("value")}; return c; }      // one question whether they are there, not one for every name
static V wrap_dict(const V& o) {                         // __dict__ of a staticmethod or classmethod
    auto w = o.as<WrapObj>(); if (!w->dict.set()) { V d = dict(), x; for (const char* n : {"__module__", "__name__", "__qualname__", "__doc__", "__annotations__"}) if (try_getattr(w->fn, intern(n), x)) d.as<DictObj>()->put(name_val(intern(n)), x); w->dict = d; }
    return w->dict;
}
// An exception without a C++ throw, for the questions that expect one: getattr with a default, hasattr, getattr and o[k] near a handler, and the __getattr__ that follows a __getattribute__.
// The __getattr__, __getitem__ or __getattribute__ that they call returns V() and leaves the exception in the question, with its traceback under way.
struct Soft {
    Bare ask{}; Frame *at = Frame::top, *from = nullptr; V ex; int line = 0, fn = -1; bool item = false, drop = false, dropped = false, lost = false; ClassObj* any = nullptr; Soft* old; static inline Soft* now = nullptr;      // from: the frame that called the method; drop, lost: nobody will look at the exception; any, fn: see soft_call
    Soft() : old(now) { now = this; } ~Soft() { now = old; } Soft(const Soft&) = delete;
    static Soft* here() { return now && now->from && Frame::top->prev == now->from && (now->fn < 0 || Frame::top->fn == now->fn) ? now : nullptr; }
    bool takes(const V& e) const { return e.as<InstObj>()->c()->subof(any ? any : (item ? E_LookupError : E_AttributeError).as<ClassObj>()); }
};
bool unseen() { Soft* s = Soft::here(); return s && s->lost; }
V raise_soft(V&& x) { if (soft_raise(x)) return V(); raise_stmt(x); }
// Calls f. False: s.ex is what f raised, a `kind`, at a place where it had nothing left to do; what others raise is thrown as always.
static bool soft_call(Soft& s, const V& f, const Args& a, V& out, const V& kind) {
    const V& g = f.is(K_BOUND) ? f.as<BoundObj>()->fn : f; if (g.is(K_FUNC)) if (auto x = g.as<FuncObj>(); x->code && !x->fi->gen) { s.any = kind.as<ClassObj>(); s.fn = x->fn; s.from = s.at; }
    out = call(f, a); s.from = nullptr; return !s.ex.set();
}
[[noreturn]] static void throw_soft(Soft& s) { Soft::now = s.old; caught(s.ex, 0); PyExc p(s.ex, s.line); tb_skip = false; throw p; }
// f(...) in a short try: straight to the handlers with what it raises.
bool call_near(const V& f, const V* a, int n, V& out, V& ex, int& line, int fn) {
    Soft s; if (soft_call(s, f, Args{a, n, nullptr}, out, E_BaseException)) return true; ex = caught(s.ex, fn); line = s.line; return false;
}
bool callm_near(const V* a, int n, int id, V& out, V& ex, int& line, int fn) {
    if (a[0].is(K_MODULE)) { if (const V* x = module_attr(a[0], id)) { V f = *x; return call_near(f, a + 1, n - 1, out, ex, line, fn); } }
    else if (a[0].is(K_INST)) { auto i = a[0].as<InstObj>(); if (!i->c()->own_get) if (const V* c = i->c()->lookup(id); c && c->is(K_FUNC) && !i->attrs.get(id)) { V f = *c; return call_near(f, a, n, out, ex, line, fn); } }
    out = call_method(a, n, id, nullptr); return true;
}
static bool is_attr_error(const V& e) { return e.as<InstObj>()->c()->subof(E_AttributeError.as<ClassObj>()); }
bool soft_raise(V& x) { if (!Soft::here()) return false; x = to_raise(x); Soft* s = Soft::here(); if (!s || !s->takes(x)) return false; PyExc p(link_exc(x)); s->ex = x; s->line = p.line; return true; }
bool soft_again(const V& e, int line) { Soft* s = Soft::here(); if (!s || !s->takes(e)) return false; PyExc p(e, line); s->ex = e; s->line = line; return true; }
static bool pass_on(Soft& s) { Soft::now = s.old; Soft* q = Soft::here(); if (!q || !q->takes(s.ex)) { caught(s.ex, 0); PyExc p(s.ex, s.line); tb_skip = false; throw p; } q->ex = s.ex; q->line = s.line; return false; }
static bool soft_getattr(const V& o, int id, V& out, Soft& s) { if (o.is(K_INST)) s.ask = {o.o, id}; const bool r = try_getattr(o, id, out); s.ask = {}; return r; }      // false: s.ex, or nothing found
bool find_attr(const V& o, int id, V& out) {            // false also when AttributeError is raised
    try { Soft s; s.lost = true; if (soft_getattr(o, id, out, s)) return true; if (s.ex.set()) caught(s.ex, 0); return false; } catch (PyExc& e) { if (!is_attr_error(e.v)) throw; caught(e, 0); return false; }      // the program may have kept the exception
}
static void attr_context(const V& e, const V& o, int id);
V getattr_tail(const V& o, int id) {
    if (!Soft::here()) return getattr(o, id); V r; Soft s; if (soft_getattr(o, id, r, s)) return r; if (!s.ex.set()) { Soft::now = s.old; return getattr(o, id); }
    attr_context(s.ex, o, id); pass_on(s); return V();
}
bool getattr_near(const V& o, int id, V& out, V& ex, int& line, int fn) {
    Soft s; if (soft_getattr(o, id, out, s)) return true; if (!s.ex.set()) { out = getattr(o, id); return true; }
    attr_context(s.ex, o, id); ex = caught(s.ex, fn); line = s.line; return false;
}
// out = c[k]; false: the exception is in s, with its traceback under way.
static bool soft_item(const V& c, const V& k, V& out, Soft& s) {
    static int gid = intern("__getitem__"), mid = intern("__missing__"); const V* p = &c;
    if (c.is(K_INST)) {
        if (const V* f = class_lookup(c, gid)) {
            if (!f->is(K_FUNC)) { out = call_unbound(*f, c, k); return true; }
            V g = *f; s.item = true; s.from = s.at; out = callv(g, c, k); s.from = nullptr; return out.set();
        }
        p = &uw(c); if (p != &c && p->is(K_DICT) && class_lookup(c, mid)) { out = getitem(c, k); return true; }
    }
    if (k.t == INT && (c.is(K_LIST) || c.is(K_TUPLE))) if (const int64_t n = (int64_t)(c.is(K_LIST) ? L(c) : T(c)).size(); k.i >= n || k.i < -n) { PyExc e(link_exc(mkexc(E_IndexError, {str(c.is(K_LIST) ? "list index out of range" : "tuple index out of range")}))); s.ex = e.v; s.line = e.line; return false; }
    if (!p->is(K_DICT)) { out = getitem(c, k); return true; } if (V* x = p->as<DictObj>()->get(k)) { out = *x; return true; }
    PyExc e(link_exc(mkexc(E_KeyError, {k}))); s.ex = e.v; s.line = e.line; return false;
}
bool item_near(const V& c, const V& k, V& out, V& ex, int& line, int fn) { Soft s; if (soft_item(c, k, out, s)) return true; ex = caught(s.ex, fn); line = s.line; return false; }
bool item_tail(const V& c, const V& k, V& out) { if (!Soft::here()) { out = getitem(c, k); return true; } Soft s; return soft_item(c, k, out, s) || pass_on(s); }
// super().__getitem__(k) where the class of the language that follows is a dict: the dict itself.
static const V* super_dict(const V& o) {
    static int gid = intern("__getitem__"), mid = intern("__missing__"); if (!o.is(K_SUPER)) return nullptr; auto s = o.as<SuperObj>(); if (!s->self.is(K_INST) || !s->cls.is(K_CLASS)) return nullptr;
    const V& d = s->self.as<InstObj>()->payload; if (!d.is(K_DICT)) return nullptr; auto start = s->cls.as<ClassObj>(); auto& mro = s->self.as<InstObj>()->c()->mro; size_t i = 0; while (i < mro.size() && mro[i] != start) ++i;
    for (++i; i < mro.size(); ++i) { if (mro[i] == C_dict) return class_lookup(s->self, mid) ? nullptr : &d; if (mro[i]->builtin || mro[i]->attrs.get(gid)) return nullptr; } return nullptr;
}
bool super_item(const V& o, const V& k, V& out, V& ex, int& line, int fn) {
    static int gid = intern("__getitem__"); if (const V* d = super_dict(o)) return item_near(*d, k, out, ex, line, fn); out = callm(o, gid, k); return true;
}
// super().__getattribute__(name) in a __getattribute__; V(): there is nothing, and the class's __getattr__ is asked next.
V super_get(const V& o, const V& name) {
    static int gt = intern("__getattribute__"); Soft* s = Soft::here(); if (!s || !s->drop || !o.is(K_SUPER) || !name.is(K_STR) || !plain_super(o.as<SuperObj>(), gt)) return callm(o, gt, name);
    V self = o.as<SuperObj>()->self, r; const int id = id_of(name); plain_get = self.as<InstObj>()->c()->own_get; BareOn b(self.o, id); if (found_attr(self, id, r)) return r;
    if (Soft::here() != s) return getattr(self, id); s->dropped = true; return V();
}
static V own_getattr(const V& o, int id) { static int gt = intern("__getattribute__"); ClassObj* c = o.is(K_CLASS) ? o.as<ClassObj>()->meta.as<ClassObj>() : o.as<InstObj>()->c(); V f = *c->lookup(gt);
    if (f.o == ext::lazy_get.o) { if (const V* p = lazy_value(o, id)) return *p; if (const V* w = lazy_inner(o, id)) if (const V* x = plain_value(*w, id, false)) return *x; }
    static int ga = intern("__getattr__"); const V* g = c->lookup(ga); if (!g) return call_unbound(f, o, name_val(id));
    if (f.o == ext::lazy_get.o && o.is(K_INST)) {      // what it says in Python: object's answer, unless that has a _mask_wrapped which is false
        static const int ma = intern("_mask_wrapped"); V r, m; try { bool there; { plain_get = c->own_get; BareOn b(o.o, id); there = found_attr(o, id, r); plain_get = false; } if (there && (id == ID_wrapped() || !find_attr(r, ma, m) || truth(m))) return r; }
        catch (PyExc& e) { plain_get = false; if (!exc_match(e.v, E_AttributeError)) throw; }
    } else try { Soft s; if (f.is(K_FUNC)) { s.from = s.at; s.drop = true; } V r = call_unbound(f, o, name_val(id)); s.from = nullptr; if (r.set()) return r; if (s.ex.set()) caught(s.ex, 0); }
    catch (PyExc& e) { if (!exc_match(e.v, E_AttributeError)) throw; }
    g = c->lookup(ga); if (!g) raise(E_AttributeError, "'" + tname(o) + "' object has no attribute '" + name_str(id) + "'"); f = *g; return call_unbound(f, o, name_val(id));
}
// The last names that numbers, None, strings, lists, dicts and tuples were found not to have: hasattr(x, "__html__") is asked of every value of a page.
static int* never_had(const V& o, int id) {
    static int ids[9][16]; int k = o.t == UNDEF ? -1 : o.t != OBJ ? (int)o.t & 3 : o.o->kind == K_STR ? 4 : o.o->kind == K_LIST ? 5 : o.o->kind == K_DICT ? 6 : o.o->kind == K_TUPLE ? 7 : o.o->kind == K_FUNC ? 8 : -1; return k < 0 ? nullptr : &ids[k][id & 15];
}
bool try_getattr(const V& o, int id, V& out) {
    const auto& [cl, dc, nm, qn, doc, ga, ar, sf, fu, wr, mod, tb, val] = common_ids();
    switch (o.kind()) {
        case K_INST: {
            auto i = o.as<InstObj>(); auto c = i->c(); if (c->own_get && !std::exchange(plain_get, false)) { try { out = own_getattr(o, id); return true; } catch (PyExc& e) { if (!exc_match(e.v, E_AttributeError)) throw; return false; } }
            if (!c->own_get && known_attr(o, id, out)) return true;
            auto& none = c->miss[id & 31]; if (none.id == id && none.ver == class_ver) { if (V* x = i->attrs.get(id)) { out = *x; return true; } return false; }
            const V* p = c->lookup(id);
            static int dset = intern("__set__");
            static int dget = intern("__get__"); if (p && (p->is(K_PROP) || (p->is(K_INST) && class_lookup(*p, dset) && (class_lookup(*p, dget) || !i->attrs.get(id))))) { V f = *p; out = described(f, o, id); return true; }
            if (__builtin_expect(p && p->is(K_MEMBER) && i->attrs.has_dict(), 0)) { for (auto& e : i->attrs) if (e.id() == id) { out = e.v; return true; } }      // an empty slot, whatever __dict__ says
            else if (V* x = i->attrs.get(id)) { out = *x; if (!c->own_get && (!p || !p->is(K_INST))) learn(i, id, nullptr); return true; }
            if (p && !p->is(K_MEMBER)) { if (!c->own_get && !p->is(K_INST)) learn(i, id, p); V f = *p; out = f.is(K_INST) ? described(f, o, id) : bind_attr(f, o); return true; }
            if (id == cl) { out = i->cls; return true; }
            if (id == dc && !c->slotted) { out = i->attrs.live(c->slots.empty() ? nullptr : &c->slots); return true; }
            if (c->is_exc && exc_get(o, id, out)) return true;
            if (i->payload.is(K_STATICM) || i->payload.is(K_CLASSM)) { static int part[] = {intern("__func__"), intern("__wrapped__"), intern("__name__"), intern("__qualname__"), intern("__doc__"), intern("__module__")}; for (int k : part) if (id == k) return try_getattr(i->payload, id, out); }
            if (i->payload.is(K_PROP)) { static int part[] = {intern("fget"), intern("fset"), intern("fdel"), intern("__name__"), intern("__isabstractmethod__")}; for (int k : part) if (id == k) return try_getattr(i->payload, id, out); }
            if (!c->is_exc && i->payload.set() && kind_method(i->payload, id)) { out = V(new BoundObj(keeps_self(id, i->payload) ? o : i->payload, V(new NativeObj(name_str(id).c_str(), native_method(i->payload, id))))); return true; }
            if (i->payload.set() && (is_num(i->payload) || i->payload.is(K_CPLX))) { static int part[] = {intern("real"), intern("imag"), intern("numerator"), intern("denominator")}; for (int k : part) if (id == k && try_getattr(i->payload, id, out)) return true; }
            if (i->payload.is(K_DEQUE) && deque_attr(i->payload, id, out)) return true;
            if (c->builtin) if (const V* g = c->lookup(ga)) { out = call_unbound(*g, o, name_val(id)); return true; }      // list[int] passes everything on
            static int wk = intern("__weakref__"); if (id == wk && weakable(c) && !i->payload.set()) { out = o.o->state & 4 ? first_weak(o.o) : V::Nil(); return true; }
            if (id == doc) { out = V::Nil(); return true; } if (id == mod) { out = c->module.set() ? c->module : str(main_name); return true; }
            static int hide[] = {intern("__call__"), intern("mro"), intern("__subclasses__"), intern("__instancecheck__"), intern("__subclasscheck__"), intern("with_traceback"), intern("add_note")};
            bool hidden = false; for (int k = 0; k < 7; ++k) if (id == hide[k] && (k < 5 || !c->is_exc)) hidden = true;
            if (NF f = hidden ? nullptr : object_method(id)) { static int nw = intern("__new__"); V n(new NativeObj(name_str(id).c_str(), f)); out = id == nw ? n : V(new BoundObj(o, n)); return true; }
            if (const V* g = asks(c, o, id)) {
                if (Soft* q = Soft::now; q && q->ask.o == o.o && q->ask.id == id && q->at == Frame::top && g->is(K_FUNC)) { q->ask = {}; q->from = q->at; V r = call_unbound(*g, o, name_val(id)); q->from = nullptr; if (!r.set()) return false; out = r; return true; }
                out = call_unbound(*g, o, name_val(id)); return true;
            }
            if (!c->is_exc && !c->builtin && c->native == K_NONOBJ && !c->native_scalar && !i->payload.set() && !p && !c->lookup(ga)) none = {id, class_ver};
            return false;
        }
        case K_CLASS: { auto& m = o.as<ClassObj>()->meta; const bool plain = bare.o == o.o && bare.id == id;
            if (m.set() && m.as<ClassObj>()->own_get && !plain) { try { out = own_getattr(o, id); return true; } catch (PyExc& e) { if (!exc_match(e.v, E_AttributeError)) throw; return false; } }
            const V* g = m.set() && !plain ? m.as<ClassObj>()->lookup(ga) : nullptr; if (!g) { auto c = o.as<ClassObj>(); auto& none = c->lacks[id & 7]; if (none.id == id && none.ver == class_ver) return false; if (class_attr(c, o, id, out)) return true; static int ab = intern("__abstractmethods__"); if (id != ab) none = {id, class_ver}; return false; } try { if (class_attr(o.as<ClassObj>(), o, id, out)) return true; } catch (PyExc& e) { if (!exc_match(e.v, E_AttributeError)) throw; } { V f = *g; out = call_unbound(f, o, name_val(id)); return true; } return false; }
        case K_MODULE: { auto m = o.as<ModuleObj>(); if (V* x = m->place(id); x && x->set()) { out = *x; return true; } if (V* p = m->attrs.get(id)) { out = *p; return true; } if (id == nm) { out = str(m->name); return true; } if (id == dc) { out = module_dict(o); return true; } if (static int sp = intern("__spec__"); id == sp && module_spec(o, out)) return true; break; }
        case K_SUPER: {
            auto s = o.as<SuperObj>(); auto start = s->cls.as<ClassObj>(); bool past = false; ClassObj* c = s->self.none() ? nullptr : super_kind(start, s->self);
            if (!c) {                                  // super(C), which waits for an instance
                static int tc = intern("__thisclass__"), sc = intern("__self_class__"); if (id == tc) { out = s->cls; return true; } if (id == sf || id == sc) { out = V::Nil(); return true; } break;
            }
            for (auto k : c->mro) { if (k == start) { past = true; continue; } if (past && k->builtin && k != C_object && !k->attrs.get(id) && defines(k, id)) break; if (past) if (V* p = k->attrs.get(id)) { V f = *p; static int nid = intern("__new__"); if (id == nid) { out = f.is(K_STATICM) ? f.as<WrapObj>()->fn : f; return true; } if (s->self.is(K_CLASS) && c == s->self.as<ClassObj>()) { if (static int gid = intern("__get__"); f.is(K_INST)) { const V* g = class_lookup(f, gid); out = g ? call_unbound(*g, f, V::Nil(), V(c)) : f; return true; } if (!f.is(K_CLASSM) && !f.is(K_STATICM)) { out = f; return true; } } out = bind_attr(f, s->self); return true; } }
            static int ts = intern("__thisclass__"), so = intern("__self__"), sc = intern("__self_class__"); if (id == ts) { out = s->cls; return true; } if (id == so) { out = s->self; return true; } if (id == sc) { out = V(c); return true; }
            if (id == cl) { out = V(C_super); return true; } if (id == doc) { out = V::Nil(); return true; }
            const V& p = uw(s->self); static int in = intern("__init__"), nw = intern("__new__");
            if (id == nw) { ClassObj* owner = C_object; bool past_ = false; for (auto k : c->mro) { if (k == s->cls.as<ClassObj>()) past_ = true; else if (past_ && k->builtin) { owner = k; break; } } NF g = new_of(owner); auto n = new NativeObj("__new__", g ? g : object_method(id)); n->meth = true; n->owner = owner; out = V(n); return true; }
            if (static const int kept[] = {intern("__init_subclass__"), intern("__subclasshook__"), intern("__class_getitem__")}; s->self.is(K_CLASS) && c == s->self.as<ClassObj>() && std::find(std::begin(kept), std::end(kept), id) == std::end(kept)) {      // the method itself, with no instance
                ClassObj* owner = nullptr; bool past_ = false; for (auto k : c->mro) { if (k == start) past_ = true; else if (past_ && k->builtin) { owner = k; break; } } if (V x; owner && class_attr(owner, V(owner), id, x)) { if (x.is(K_NATIVE)) { out = x; return true; } if (class_fn(id) && x.is(K_BOUND)) { out = V(new BoundObj(s->self, x.as<BoundObj>()->fn)); return true; } }
            }
            if (id != in && &p != &s->self && kind_method(p, id)) { out = V(new BoundObj(keeps_self(id, p) ? s->self : p, V(new NativeObj(name_str(id).c_str(), native_method(p, id))))); return true; }
            if (NF f = object_method(id)) { out = V(new BoundObj(s->self, V(new NativeObj(name_str(id).c_str(), f)))); return true; }
            static int gt = intern("__get__"); if (id == gt) break; return false;
        }
        case K_FUNC: { auto f = o.as<FuncObj>(); if (V* p = f->of(id).get(id)) { out = *p; return true; } if (*never_had(o, id) == id && id) return false; static int gt = intern("__get__"); if (id == gt && f->nobind) return false; static int clo = intern("__closure__"); if (id == clo) { out = V::Nil(); return true; } if (id == nm || id == qn) { out = str(id == nm ? f->fi->name : f->fi->qual); return true; } if (id == doc) { out = V::Nil(); return true; } if (id == dc) { out = f->attrs.live(); return true; } if (id == mod) { out = str(f->fi->module); return true; } static int an = intern("__annotations__"), gl = intern("__globals__"), kd = intern("__kwdefaults__"), tp = intern("__type_params__"), co = intern("__code__"); if (id == an) { V d = dict(); f->own.put(id, d); out = d; return true; } if (id == tp) { out = tuple({}); return true; } if (id == gl) { V* m = modules().as<DictObj>()->get(str(f->fi->module)); if (!m) return false; out = module_dict(*m); return true; } if (id == kd) { V d = dict(); for (size_t i = 0; i < f->kwdefs.size(); ++i) if (f->kwdefs[i].set()) d.as<DictObj>()->put(name_val(f->fi->names[f->fi->npos + i]), f->kwdefs[i]); out = len(d) ? d : V::Nil(); if (len(d)) { f->own.put(id, d); f->kwlive = true; } return true; } if (id == co) { static int fv = intern("co_freevars"); V* names = f->own.get(fv); out = code_of(f->fi); code_seen(f, out); out.as<InstObj>()->attrs.put(fv, names ? *names : tuple({})); f->own.put(id, out); return true; } static int bu = intern("__builtins__"); if (id == bu) { out = module_dict(native_module("builtins")); return true; } static int df = intern("__defaults__"); if (id == df) { out = f->defs.empty() ? V::Nil() : tuple(f->defs); return true; } break; }
        case K_BOUND: { auto b = o.as<BoundObj>(); if (id == sf) { out = b->self; return true; } if (id == cl) { out = V(class_of(o)); return true; } if (id == fu) { out = b->fn; return true; } static int gt = intern("__get__"), qn = intern("__qualname__"); if (id == gt && b->fn.is(K_NATIVE)) return false; if (id == gt) { out = V(new BoundObj(o, V(new NativeObj("__get__", [](const Args& a) -> V { return a[0]; })))); return true; } if (id == mod && slot_method(o)) return false; if (static const int ca = intern("__call__"); id == ca) { out = V(new BoundObj(o, V(new NativeObj("__call__", [](const Args& a) -> V { a.need(1, -1, "__call__"); return call(a[0], Args{a.a + 1, a.n - 1, a.kw}); })))); return true; } if (id == qn && b->fn.is(K_NATIVE)) { out = str((b->self.is(K_CLASS) ? b->self.as<ClassObj>()->name : tname(b->self)) + "." + b->fn.as<NativeObj>()->name); return true; } static int r1 = intern("__reduce_ex__"), r2 = intern("__reduce__"); if (id == r1 || id == r2) { out = V(new BoundObj(o, class_native(C_object, id, object_method(id)))); return true; } return try_getattr(b->fn, id, out); }
        case K_MEM: if (mem_attr(o, id, out)) return true; break;
        case K_VIEW: { static int mp = intern("mapping"); if (id == mp) { out = proxy(o.as<ViewObj>()->d); return true; } break; }
        case K_FILE: { auto& at = file_attrs(o); if (id == dc) { out = at.live(); return true; } if (V* p = at.get(id)) { out = *p; return true; } if (file_attr(o, id, out)) return true; break; }
        case K_CPLX: if (cplx_attr(o, id, out)) return true; break;
        case K_DEQUE: if (deque_attr(o, id, out)) return true; break;
        case K_NATIVE: { static int gt = intern("__get__"); if (id == gt && !binds(o)) return false; } if (id == sf) { auto nf = o.as<NativeObj>(); if (nf->meth) { if (std::strcmp(nf->name, "__new__")) return false; out = nf->owner ? V(nf->owner) : V(C_object); return true; } static V bm = native_module("builtins"); out = nf->mod && std::strcmp(nf->mod, "builtins") ? V::Nil() : bm; return true; } { static int oc = intern("__objclass__"); auto nf = o.as<NativeObj>(); if (id == oc) { if (!descriptor(nf)) return false; out = V(static_cast<ClassObj*>(nf->owner)); return true; } if (id == qn && nf->meth && nf->owner) { out = str(static_cast<ClassObj*>(nf->owner)->name + "." + nf->name); return true; } if (id == mod && descriptor(nf)) return false; } if (id == nm || id == qn) { out = str(o.as<NativeObj>()->name); return true; } if (id == mod) { out = o.as<NativeObj>()->mod ? str(std::strcmp(o.as<NativeObj>()->mod, "_time") ? o.as<NativeObj>()->mod : "time") : V::Nil(); return true; } break;
        case K_PROP: { static int nm = intern("__name__"); if (id == nm) return prop_name(o.as<PropObj>(), out); if (id == doc) { auto p = o.as<PropObj>(); out = p->doc.set() ? p->doc : getter_doc(p); return true; } static int st = intern("setter"), gt = intern("getter"), dl = intern("deleter"), fg = intern("fget"), fs = intern("fset"), fd = intern("fdel"); if (id == fg || id == fs || id == fd) { auto p = o.as<PropObj>(); out = id == fg ? p->get : id == fs ? p->set : p->del; if (!out.set()) out = V::Nil(); return true; } (void)st; (void)gt; (void)dl;
            static int ab = intern("__isabstractmethod__"); auto p = o.as<PropObj>(); if (id == ab) { bool r = false; V x; for (const V* f : {&p->get, &p->set, &p->del}) r = r || (f->set() && !f->none() && try_getattr(*f, ab, x) && truth(x)); out = V::Bool(r); return true; }
            if (id == nm) { if (p->name.set()) { out = p->name; return true; } return p->get.set() && !p->get.none() && try_getattr(p->get, nm, out); } break; }
        case K_MEMBER: { auto m = o.as<MemberObj>(); static int oc = intern("__objclass__"); if (id == nm) { out = name_val(m->id); return true; } if (id == qn) { out = str(class_qual(m->cls.as<ClassObj>()) + "." + name_str(m->id)); return true; } if (id == oc) { out = m->cls; return true; } if (id == doc) { out = V::Nil(); return true; } break; }
        case K_STATICM: case K_CLASSM: { if (id == fu || id == wr) { out = o.as<WrapObj>()->fn; return true; } static int ab = intern("__isabstractmethod__"), an = intern("__annotations__"); if (auto w = o.as<WrapObj>(); w->dict.set() && id != dc) if (V* p = w->dict.as<DictObj>()->get(name_val(id))) { out = *p; return true; }
            if ((id == nm || id == qn || id == mod || id == doc || id == ab || id == an) && try_getattr(o.as<WrapObj>()->fn, id, out)) return true; if (id == ab) { out = V::Bool(false); return true; }
            if (id == dc) { out = wrap_dict(o); return true; } break; }
        case K_RANGE: case K_SLICE: { static int a = intern("start"), b = intern("stop"), s = intern("step"); if (id == a || id == b || id == s) { if (o.is(K_RANGE)) { auto r = o.as<RangeObj>(); out = id == a ? r_start(r) : id == b ? r_stop(r) : r_step(r); } else { auto r = o.as<SliceObj>(); out = id == a ? r->a : id == b ? r->b : r->s; } return true; } break; }
        case K_ITER: if (gen_attr(o, id, out) || iter_own(o, id, out)) return true; if (is_coro(o)) { static int it = intern("__iter__"), nx = intern("__next__"); if (id == it || id == nx) return false; } break;
        default: if (int* no = never_had(o, id); no && *no == id && id) return false; if (is_num(o)) { static int re = intern("real"), im = intern("imag"), nu = intern("numerator"), de = intern("denominator"); if (id == re || (id == nu && o.t != FLOAT)) { out = pos(o); return true; } if (id == im) { out = V::Int(0); return true; } if (id == de && o.t != FLOAT) { out = V::Int(1); return true; } } break;
    }
    if (o.is(K_MODULE)) if (const V* f = module_getattr(o, id)) try { out = callv(*f, str(name_str(id))); return true; } catch (PyExc& e) { if (!exc_match(e.v, E_AttributeError)) throw; return false; }
    if (id == cl) { out = type_of(o); return true; }
    if (id == doc) { out = V::Nil(); return true; }
    if (NF m = native_method(o, id)) { static int hs = intern("__hash__"); if (id == hs && !class_attr(class_of(o), type_of(o), id, out)) return false; if (id == hs && out.none()) return true; out = V(new BoundObj(o, V(new NativeObj(name_str(id).c_str(), m)))); return true; }
    if (name_str(id).compare(0, 2, "__") == 0) {
        static std::vector<int> only{intern("__call__"), intern("mro"), intern("__subclasses__"), intern("with_traceback"), intern("add_note"), intern("__instancecheck__"), intern("__subclasscheck__")};
        if (std::find(only.begin(), only.end(), id) == only.end()) if (NF f = object_method(id)) { static int in = intern("__init__"); if (id == in && restarts(o)) f = builtin_init; out = V(new BoundObj(o, V(new NativeObj(name_str(id).c_str(), f)))); return true; }
        if (has_builtin_name(class_of(o), id)) { static int an = intern("__annotations__"), mo = intern("__module__"); if (id == an && o.is(K_MODULE)) { out = dict(); setattr(o, an, out); return true; } if (id == mo) return class_attr(class_of(o), V(class_of(o)), id, out); static int cg = intern("__class_getitem__"); if (id == cg) return class_attr(class_of(o), V(class_of(o)), id, out); out = V(new BoundObj(o, not_done(id))); return true; }
    }
    if (int* no = never_had(o, id)) *no = id; return false;
}
[[noreturn]] static void not_translated(const V& m, const std::string& what) { raise(E_ModuleNotFoundError, "'" + m.as<ModuleObj>()->name + what + "' is needed here, but Viper cannot translate that module"); }
[[noreturn]] static void raise_attr(const V& o, int id, const std::string& msg) {
    static int nm = intern("name"), ob = intern("obj"); V e = mkexc(E_AttributeError, {str(msg)}); exc_put(e, nm, name_val(id)); exc_put(e, ob, o); throw_exc(e);
}
static const char* const CIRCULAR = " (most likely due to a circular import)";
void no_name(const V& m, int id) {                 // from m import id
    static int fi = intern("__file__"), nm = intern("name"), pa = intern("path"), nf = intern("name_from"), dn = intern("__name__"); V f, n; bool part = m.is(K_MODULE) && m.as<ModuleObj>()->loading;
    const bool at = try_getattr(m, fi, f) && f.is(K_STR), named = try_getattr(m, dn, n) && n.is(K_STR);
    V e = mkexc(E_ImportError, {str("cannot import name " + str_repr(name_str(id)) + " from " + (part ? "partially initialized module " : "") + str_repr(named ? S(n) : "<unknown module name>") + (part ? CIRCULAR : "") + " (" + (at ? S(f) : "unknown location") + ")")});
    if (named) exc_put(e, nm, n); if (at) exc_put(e, pa, f); exc_put(e, nf, name_val(id)); throw_exc(e);
}
// An AttributeError raised by the program's own code learns which attribute of what was asked, unless it says so itself.
static void attr_context(const V& e, const V& o, int id) {
    if (exc_kind(ex(e)->c()) != X_ATTR) return; auto& f = ex(e)->f; for (auto& v : f) if (v.set() && !v.none()) return;
    static int nm = intern("name"), ob = intern("obj"); exc_put(e, nm, name_val(id)); exc_put(e, ob, o);
}
static bool found_attr(const V& o, int id, V& r) try {
    if (o.is(K_CLASS) && o.as<ClassObj>()->meta.set() && o.as<ClassObj>()->meta.as<ClassObj>()->own_get && !(bare.o == o.o && bare.id == id)) { r = own_getattr(o, id); return true; }
    if (o.is(K_INST)) { auto i = o.as<InstObj>(); if (i->c()->own_get && !plain_get) { r = own_getattr(o, id); return true; } const V* p = i->c()->lookup(id); if (p && p->is(K_PROP)) { plain_get = false; V f = *p; r = described(f, o, id); return true; } if (!p || !(p->is(K_INST) || (p->is(K_MEMBER) && i->attrs.has_dict()))) if (V* x = i->attrs.get(id)) { plain_get = false; r = *x; return true; } }
    if (try_getattr(o, id, r)) return true;
    if (o.is(K_MODULE) && !(o.as<ModuleObj>()->absent && name_str(id).rfind("__", 0) != 0)) if (const V* f = module_getattr(o, id)) { r = callv(*f, str(name_str(id))); return true; }      // raises its own message
    return false;
} catch (PyExc& e) { attr_context(e.v, o, id); throw; }
V getattr(const V& o, int id) {
    V r; if (found_attr(o, id, r)) return r;            // the error for a name that is not there is made here, where nothing has to pass it on
    if (o.is(K_CLASS)) raise_attr(o, id, "type object '" + o.as<ClassObj>()->name + "' has no attribute '" + name_str(id) + "'");
    if (o.is(K_MODULE) && o.as<ModuleObj>()->absent && name_str(id).rfind("__", 0) != 0) return absent((o.as<ModuleObj>()->name + "." + name_str(id)).c_str());   // stops when called
    if (o.is(K_MODULE)) { bool part = o.as<ModuleObj>()->loading; raise_attr(o, id, std::string(part ? "partially initialized " : "") + "module '" + o.as<ModuleObj>()->name + "' has no attribute '" + name_str(id) + "'" + (part ? CIRCULAR : "")); }
    raise_attr(o, id, "'" + tname(o) + "' object has no attribute '" + name_str(id) + "'");
}
static void find_own_get(ClassObj* c) { static int gt = intern("__getattribute__"); c->own_get = false; for (auto k : c->mro) if ((!k->builtin || k->name == "GenericAlias" || k == C_super) && k->attrs.get(gt)) c->own_get = true; }
static void class_changed(ClassObj* c, int id) {      // attribute `id` of c was set or deleted
    static int gt = intern("__getattribute__"); ++class_ver; for (auto& f : c->fast) f.id = -1; std::unordered_map<int, V> old; old.swap(c->cache); if (id == gt) for (auto k : ClassObj::all()) if (k->subof(c)) find_own_get(k);
}
static void set_bases(ClassObj* c, const V& v);
static bool settable(ClassObj* c, int id); [[noreturn]] static void no_slot(const V& o, int id);
[[noreturn]] static void no_dict(const V& o, int id) { raise_attr(o, id, "'" + tname(o) + "' object has no attribute '" + name_str(id) + "' and no __dict__ for setting new attributes"); }
static bool alike(ClassObj* a, ClassObj* b);
// A property or another data descriptor of the metaclass, for a name of the class. v unset: it is deleted.
static bool meta_store(const V& o, int id, const V& v) {
    auto& m = o.as<ClassObj>()->meta; const V* p = m.is(K_CLASS) ? m.as<ClassObj>()->lookup(id) : nullptr; if (!p) return false; const V d = *p;
    if (d.is(K_PROP)) { V f = v.set() ? d.as<PropObj>()->set : d.as<PropObj>()->del; if (!f.set() || f.none()) prop_error(d.as<PropObj>(), o, v.set() ? "setter" : "deleter"); if (v.set()) callv(f, o, v); else callv(f, o); return true; }
    static int si = intern("__set__"), de = intern("__delete__"); const V* f = d.is(K_INST) ? class_lookup(d, v.set() ? si : de) : nullptr; if (!f) return false; if (v.set()) call_unbound(*f, d, o, v); else call_unbound(*f, d, o); return true;
}
static bool sets(const V& p);
static void raw_setattr(const V& o, int id, const V& v) {
    if (o.is(K_CLASS) && o.as<ClassObj>()->meta.set() && meta_store(o, id, v)) return;
    static int cl = intern("__class__"), ar = intern("args");
    if (o.is(K_INST)) {
        auto i = o.as<InstObj>(); const V* p = i->c()->lookup(id);
        if (p && p->is(K_PROP)) { V f = p->as<PropObj>()->set; if (!f.set() || f.none()) prop_error(p->as<PropObj>(), o, "setter"); callv(f, o, v); return; }
        if (p && p->is(K_INST)) { static int sid = intern("__set__"); V d = *p; if (const V* g = class_lookup(d, sid)) { call_unbound(*g, d, o, v); return; } if (sets(d)) raise(E_AttributeError, "__set__"); }
        if (static const int ml = intern("maxlen"); __builtin_expect(id == ml, 0) && (!p || p->is(K_NATIVE)) && i->payload.is(K_DEQUE)) raise(E_AttributeError, "attribute 'maxlen' of 'collections.deque' objects is not writable");
        if (id == cl) { if (!v.is(K_CLASS)) raise(E_TypeError, "__class__ must be set to a class, not '" + tname(v) + "' object"); { auto from = i->c(), to = v.as<ClassObj>(); if (from != to && ((to->builtin && to->native != K_MODULE) || from == C_object)) raise(E_TypeError, "__class__ assignment only supported for mutable types or ModuleType subclasses"); if (!alike(from, to) || from->slotted != to->slotted) raise(E_TypeError, "__class__ assignment: '" + to->name + "' object layout differs from '" + from->name + "'"); } i->cls = v; return; } static int dc = intern("__dict__"); if (id == dc && !i->c()->slotted) { if (!uw(v).is(K_DICT)) raise(E_TypeError, "__dict__ must be set to a dictionary, not a '" + tname(v) + "'"); i->attrs.set_dict(uw(v), &i->c()->slots); return; } if (!p && i->c()->is_exc && exc_set(o, id, v)) return;
        if (__builtin_expect(i->c()->slotted, 0) && !(p && p->is(K_MEMBER))) no_slot(o, id);
        if (p && p->is(K_MEMBER)) i->attrs.put_slot(id, v); else i->attrs.put(id, v);
        return;
    }
    if (o.is(K_CLASS) && !o.as<ClassObj>()->builtin) { static int nm = intern("__name__"); static int qn = intern("__qualname__"), md = intern("__module__"); auto c = o.as<ClassObj>(); if (id == nm || id == qn) { if (!uw(v).is(K_STR)) raise(E_TypeError, "can only assign string to " + c->name + "." + name_str(id) + ", not '" + tname(v) + "'"); if (id == nm && c->qual.empty()) c->qual = c->name; if (id == nm) name_ok(v); (id == nm ? c->name : c->qual) = to_str(v); return; } static const std::unordered_set<int> FIXED = {intern("__dict__"), intern("__mro__")}, PLAIN = {intern("__base__"), intern("__flags__"), intern("__weakrefoffset__"), intern("__basicsize__"), intern("__itemsize__"), intern("__dictoffset__")}; if (FIXED.count(id)) raise(E_AttributeError, "attribute '" + name_str(id) + "' of 'type' objects is not writable"); if (PLAIN.count(id)) raise(E_AttributeError, "readonly attribute"); if (id == md) c->module = v; static int bs = intern("__bases__"); if (id == bs) return set_bases(o.as<ClassObj>(), v); o.as<ClassObj>()->attrs.put(id, v); class_changed(o.as<ClassObj>(), id); return; }
    if (o.is(K_FUNC)) {                            // v unset: deleted
        static int df = intern("__defaults__"), kd = intern("__kwdefaults__"), nm = intern("__name__"), qn = intern("__qualname__"), gl = intern("__globals__"), cs = intern("__closure__"), bi_ = intern("__builtins__"), co = intern("__code__"), an = intern("__annotations__"), tp = intern("__type_params__"), dc = intern("__dict__"); auto f = o.as<FuncObj>(); const bool off = !v.set() || v.none();
        if ((id == nm || id == qn) && (!v.set() || !uw(v).is(K_STR))) raise(E_TypeError, name_str(id) + " must be set to a string object"); if (id == gl || id == cs || id == bi_) raise(E_AttributeError, "readonly attribute");
        if (id == co) { if (!v.set() || !v.is(K_INST) || v.as<InstObj>()->c()->name != "code") raise(E_TypeError, "__code__ must be set to a code object"); raise(E_NotImplementedError, "Viper cannot change the code of a function"); }
        if (id == tp && (!v.set() || !uw(v).is(K_TUPLE))) raise(E_TypeError, "__type_params__ must be set to a tuple");
        if (id == dc) { if (!v.set()) raise(E_TypeError, "cannot delete __dict__"); if (!uw(v).is(K_DICT)) raise(E_TypeError, "__dict__ must be set to a dictionary, not a '" + tname(v) + "'"); f->attrs.set_dict(uw(v)); return; }
        if (id == an) { if (!off && !uw(v).is(K_DICT)) raise(E_TypeError, "__annotations__ must be set to a dict object"); if (off) { f->own.erase(id); return; } }
        if (id == df) { if (!off && !v.is(K_TUPLE)) raise(E_TypeError, "__defaults__ must be set to a tuple object"); f->defs = off ? std::vector<V>() : T(v); f->own.erase(id); if ((int)f->defs.size() > f->fi->npos) f->own.put(id, v); if ((int)f->defs.size() > f->fi->npos) f->defs.erase(f->defs.begin(), f->defs.end() - f->fi->npos); return; }
        if (id == kd) { if (!off && !uw(v).is(K_DICT)) raise(E_TypeError, "__kwdefaults__ must be set to a dict object"); f->kwdefs.assign(f->fi->nkw, V()); f->own.erase(id); f->kwlive = !off; if (!off) f->own.put(id, v); return; }
        if (!v.set()) { if (!f->of(id).erase(id) && &f->of(id) == &f->attrs) raise_attr(o, id, "'function' object has no attribute '" + name_str(id) + "'"); return; }
        f->of(id).put(id, v); return; }
    if (o.is(K_STATICM) || o.is(K_CLASSM)) { static int fu = intern("__func__"), wr = intern("__wrapped__"), dc = intern("__dict__"); if (id == fu || id == wr) raise(E_AttributeError, "readonly attribute"); if (id == dc) { if (!uw(v).is(K_DICT)) raise(E_TypeError, "__dict__ must be set to a dictionary, not a '" + tname(v) + "'"); o.as<WrapObj>()->dict = uw(v); return; } wrap_dict(o).as<DictObj>()->put(name_val(id), v); return; }
    if (static int fg = intern("fget"), fs = intern("fset"), fd = intern("fdel"); o.is(K_PROP) && (id == fg || id == fs || id == fd)) raise(E_AttributeError, "readonly attribute");
    if (o.is(K_PROP) && id == intern("__name__")) { o.as<PropObj>()->name = v; return; }
    if (o.is(K_PROP) && id == intern("__doc__")) { o.as<PropObj>()->doc = v; return; }
    if (o.is(K_MODULE)) { auto m = o.as<ModuleObj>(); auto it = m->ext.find(id); if (it != m->ext.end()) *it->second = v; else m->attrs.put(id, v); if (m->name == "builtins") builtin_changed(id, v); return; }
    if (o.is(K_CLASS)) raise(E_TypeError, "cannot set '" + name_str(id) + "' attribute of immutable type '" + o.as<ClassObj>()->name + "'");
    if (o.is(K_FILE)) { if (!file_set(o, id, v)) file_attrs(o).put(id, v); return; }
    if (id == cl) raise(E_TypeError, v.is(K_CLASS) ? "__class__ assignment only supported for mutable types or ModuleType subclasses" : "__class__ must be set to a class, not '" + tname(v) + "' object");
    if (is_gen(o)) { static int nm = intern("__name__"), qn = intern("__qualname__"); if (id == nm || id == qn) { if (!v.set() || !uw(v).is(K_STR)) raise(E_TypeError, name_str(id) + " must be set to a string object"); gen_named(o, id == qn, v); return; } }
    if (o.is(K_BOUND)) { const V& f = o.as<BoundObj>()->fn; if (f.is(K_FUNC) && f.as<FuncObj>()->attrs.get(id)) raise(E_AttributeError, "'method' object has no attribute '" + name_str(id) + "' and no __dict__ for setting new attributes"); }
    V t; if (try_getattr(o, id, t) && !t.is(K_BOUND) && !t.is(K_NATIVE) && !t.is(K_FUNC)) raise(E_AttributeError, "attribute '" + name_str(id) + "' of '" + tname(o) + "' objects is not writable");
    if (t.set()) raise(E_AttributeError, "'" + tname(o) + "' object attribute '" + name_str(id) + "' is read-only");
    no_dict(o, id);
}
void setattr(const V& o, int id, const V& v) { if (o.is(K_INST)) { if (const V* f = o.as<InstObj>()->c()->core().seta) { call_unbound(*f, o, name_val(id), v); return; } } else if (o.is(K_CLASS) && o.as<ClassObj>()->meta.set()) { static int sa = intern("__setattr__"); if (const V* f = class_lookup(o, sa)) { call_unbound(*f, o, name_val(id), v); return; } } raw_setattr(o, id, v); }
// The class has no say on plain attribute `id`: neither property nor descriptor.
static bool sets(const V& p) { static const int se = intern("__set__"), de = intern("__delete__"); return p.is(K_PROP) || (p.is(K_INST) && (class_lookup(p, se) || class_lookup(p, de))); }
static bool plain_attr(InstObj* i, int id) { const V* p = i->c()->lookup(id); return !p || !sets(*p); }
const V* plain_value(const V& o, int id, bool items) {      // what o holds with that name, when nothing of the program has a say; items: nullptr too if it has o[k]
    static const int gi = intern("__getitem__"); if (!o.is(K_INST)) return nullptr; auto i = o.as<InstObj>(); if (i->payload.set() || (items && i->c()->lookup(gi)) || !plain_attr(i, id)) return nullptr;
    const V* p = i->c()->lookup(id); return p && p->is(K_MEMBER) ? nullptr : i->attrs.get(id);
}
// An object keeps its attributes in a short list until somebody asks for its __dict__. A program that only writes x.__dict__[k], as
// everything like cached_property does, gets the same without a dict, and the object stays fast.
static bool dictless(ClassObj* c) { static const int dc = intern("__dict__"), ga = intern("__getattribute__"); return !c->slotted && !c->own_slots && c->slots.empty() && (!c->own_get || (ext::lazy_get.set() && c->lookup(ga)->o == ext::lazy_get.o)) && !c->is_exc && !c->builtin && !c->tp_name && !c->lookup(dc); }
static InstObj* dictless(const V& o) { if (!o.is(K_INST)) return nullptr; auto i = o.as<InstObj>(); return i->attrs.has_dict() || i->attrs.size() > 48 || i->payload.set() || !dictless(i->c()) ? nullptr : i; }
static bool own_name(const V& k) { if (!k.is(K_STR)) return false; auto& s = k.as<StrObj>()->s; return s.size() < 2 || s[0] != '_' || s[1] != '_'; }      // __class__ and the like mean something to an object
static V dict_attr(const V& o) { static const int dc = intern("__dict__"); return getattr(o, dc); }
bool own_find(const V& o, const V& k, V& out, V& in) {
    static const V* none = new V(dict()); auto i = dictless(o); if (!i || !own_name(k)) { in = dict_attr(o); return false; }
    if (V* x = i->attrs.get(id_of(k))) { out = *x; return true; } in = *none; return false;
}
static void own_put(InstObj* i, int id, const V& v) { auto& a = i->attrs; auto c = i->c(); if (!a.p && c->nattr) a.reserve(c->nattr); a.put(id, v); if (a.size() > c->nattr) c->nattr = a.size(); }
void own_set(const V& o, const V& k, const V& v) { auto i = dictless(o); if (!i || !own_name(k)) return setitem(dict_attr(o), k, v); own_put(i, id_of(k), v); }
void own_del(const V& o, const V& k) { auto i = dictless(o); if (!i || !own_name(k) || !i->attrs.get(id_of(k))) return delitem(i && own_name(k) ? dict() : dict_attr(o), k); i->attrs.erase(id_of(k)); }
bool own_has(const V& o, const V& k) { auto i = dictless(o); return i && own_name(k) ? i->attrs.get(id_of(k)) != nullptr : contains(dict_attr(o), k); }
V own_get(const V& o, const V& k, const V& other) {
    static const int gt = intern("get"); auto i = dictless(o); if (!i || !own_name(k)) return other.set() ? callm(dict_attr(o), gt, k, other) : callm(dict_attr(o), gt, k);
    V* x = i->attrs.get(id_of(k)); return x ? *x : other.set() ? other : V::Nil();
}
V own_pop(const V& o, const V& k, const V& other) {
    static const int pp = intern("pop"); auto i = dictless(o); V* x = i && own_name(k) ? i->attrs.get(id_of(k)) : nullptr;
    if (!x) { if (i && own_name(k) && other.set()) return other; V d = i && own_name(k) ? dict() : dict_attr(o); return other.set() ? callm(d, pp, k, other) : callm(d, pp, k); }
    V keep = *x; i->attrs.erase(id_of(k)); return keep;
}
static bool own_names(const V& d) { if (!d.is(K_DICT) || len(d) > 32) return false; for (auto& e : d.as<DictObj>()->es) if (e.k.set() && !own_name(e.k)) return false; return true; }
V own_update(const V& o, const V& d) {
    static const int up = intern("update"); auto i = dictless(o); if (!i || !own_names(d)) return callm(dict_attr(o), up, d);
    V self(o), from(d); auto& es = from.as<DictObj>()->es; for (size_t n = 0; n < es.size(); ++n) if (es[n].k.set()) { V v = es[n].v; own_put(i, id_of(es[n].k), v); } return V::Nil();
}
V own_clear(const V& o) { static const int cl = intern("clear"); auto i = dictless(o); if (!i) return callm(dict_attr(o), cl); AttrMap m; std::swap(m.p, i->attrs.p); return V::Nil(); }
V own_copy(const V& o) { static const int cp = intern("copy"); auto i = dictless(o); return i ? attrs_dict(i->attrs) : callm(dict_attr(o), cp); }
void own_same(const V& a, const V& b) {
    static const int dc = intern("__dict__"), cp = intern("copy"); auto from = dictless(b); V d; if (!from) d = callm(dict_attr(b), cp);
    if (!a.is(K_INST) || a.as<InstObj>()->payload.set() || !dictless(a.as<InstObj>()->c()) || a.as<InstObj>()->c()->core().seta || (!from && !own_names(d))) return setattr(a, dc, from ? own_copy(b) : d);
    AttrMap m; if (from) m = from->attrs; else { m.reserve((size_t)len(d) + 1); for (auto& e : d.as<DictObj>()->es) if (e.k.set()) m.add(id_of(e.k), e.v); }
    auto i = a.as<InstObj>(); std::swap(i->attrs.p, m.p); if (i->attrs.size() > i->c()->nattr) i->c()->nattr = i->attrs.size();
}
static const size_t IN_DICT = size_t(1) << 40;      // in a Site: the place is one of the entries of the object's __dict__
// The same for what the class has, where s.key is the address of the value: one that is given as it is, one that is bound to the object, a property. LAZY: of a LazyObject, whose own value is the answer if it is of a simple type.
static const size_t IN_CLASS = size_t(1) << 41, TO_BIND = size_t(1) << 42, PROPERTY = size_t(1) << 43, LAZY = size_t(1) << 44;
SMALL void site_class(ClassObj* c, const V* p, size_t how, Site& s) { s.cls = c; s.ver = class_ver; s.slot = how; s.key = reinterpret_cast<const Obj*>(p); }
__attribute__((always_inline)) static inline V* site_dict(const V& o, const Site& s) {
    if (!(s.slot & IN_DICT) || !o.is(K_INST)) return nullptr; auto i = o.as<InstObj>(); if (i->cls.o != s.cls || s.ver != class_ver || !i->attrs.has_dict() || !i->attrs.d().is(K_DICT)) return nullptr;
    auto& es = i->attrs.d().as<DictObj>()->es; size_t k = s.slot & ~IN_DICT; return k < es.size() && es[k].k.t == OBJ && es[k].k.o == s.key ? &es[k].v : nullptr;
}
static V* site_fill(InstObj* i, int id, Site& s) {
    V* p = i->attrs.get(id); if (p && i->attrs.has_dict()) { if (!i->attrs.d().is(K_DICT)) return p; auto& es = i->attrs.d().as<DictObj>()->es; auto e = reinterpret_cast<DictObj::E*>(reinterpret_cast<char*>(p) - offsetof(DictObj::E, v)); if (!es.empty() && e >= &es[0] && e <= &es.back()) { s.cls = i->cls.o; s.ver = class_ver; s.slot = (size_t)(e - &es[0]) | IN_DICT; s.key = name_val(id).o; } return p; }
    if (p) { s.cls = i->cls.o; s.ver = class_ver; s.slot = (size_t)(reinterpret_cast<Attr*>(p) - i->attrs.begin()); } return p;
}
// A method that only this kind of iterator has: see ext::iter_type
static bool iter_own(const V& o, int id, V& out) {
    if (!o.is(K_ITER) || o.as<IterObj>()->role) return false; const V* p = class_of(o)->attrs.get(id); if (!p || !p->is(K_NATIVE) || !p->as<NativeObj>()->meth || p->as<NativeObj>()->owner) return false; out = V(new BoundObj(o, *p)); return true;
}
// C.x, when it is an ordinary value of the class or of its bases: the place keeps where the value is, until some class changes.
static const Obj* as_class(const Obj* c) { return reinterpret_cast<const Obj*>(reinterpret_cast<uintptr_t>(c) | 1); }      // in a Site: the class itself was asked, not an object of it
static const V* class_value(ClassObj* c, int id, Site& s) {
    static const int ge = intern("__get__"); if (c->builtin || name_str(id).rfind("__", 0) == 0 || (c->meta.set() && (c->meta.as<ClassObj>()->own_get || c->meta.as<ClassObj>()->lookup(id)))) return nullptr;
    const V* p = c->lookup(id); if (!p || !(p->t != OBJ || p->is(K_STR) || p->is(K_LIST) || p->is(K_TUPLE) || p->is(K_DICT) || p->is(K_SET) || p->is(K_FUNC) || p->is(K_CLASS) || (p->is(K_INST) && !p->as<InstObj>()->payload.set() && !class_lookup(*p, ge)))) return nullptr;
    s.cls = as_class(c); s.ver = class_ver; s.slot = reinterpret_cast<size_t>(p); return p;
}
V getattr_at(const V& o, int id, Site& s) { if (V* p = site_hit(o, id, s)) return *p; return getattr_miss(o, id, s); }
void setattr_at(const V& o, int id, const V& v, Site& s) {
    if (o.is(K_INST)) if (auto i = o.as<InstObj>(); i->cls.o == s.cls && s.ver == class_ver) if (auto b = i->attrs.p) {
        if (s.slot < b->n) { auto& e = b->at()[s.slot]; if (e.id() == id) { e.v = v; return; } }
        else if (s.slot == b->n && b->n < b->cap && !(b->seen >> (id & 63) & 1)) { i->attrs.add(id, v); return; }      // one more attribute, as in __init__
    }
    setattr_miss(o, id, v, s);
}
SMALL bool as_it_is(const V& v) { return simple_value(v) || v.is(K_SET) || v.is(K_CLASS); }      // a value that is no method when a class has it
// o.name by what s says, which has to be of the class of o as it is now. False: it is not enough.
static bool from_site(const V& o, int id, const Site& s, V& out) {
    static const int get = intern("__get__"); auto i = o.as<InstObj>();
    if (s.slot < IN_DICT) { auto b = i->attrs.p; if (!b || s.slot >= b->n || b->at()[s.slot].id() != id) return false; out = b->at()[s.slot].v; return true; }
    if (s.slot & IN_DICT) { V* x = site_dict(o, s); if (x) out = *x; return x; }
    auto p = reinterpret_cast<const V*>(s.key); if (s.slot == PROPERTY) { V f = *p; out = described(f, o, id); return true; }
    V* x = i->attrs.get(id); if (s.slot == LAZY) { if (!x || !(simple_value(*x) || id == ID_wrapped())) return false; out = *x; return true; }
    if (x) out = *x; else if (s.slot == TO_BIND) { V f = *p; out = bind_attr(f, o); } else if (!p->is(K_INST) || !class_lookup(*p, get)) out = *p; else return false; return true;
}
// The Sites of no place in particular, by class and name: for places that see many classes, and for getattr() and setattr().
struct Known { Site s; int id = -1; }; static Known known_get[1024], known_set[256];
SMALL Known& known_of(Known* t, size_t n, const Obj* c, int id) { return t[((uintptr_t)c >> 6 ^ (uintptr_t)id * 7) & (n - 1)]; }
SMALL bool is_known(const Known& k, const Obj* c, int id) { return k.id == id && k.s.cls == c && k.s.ver == class_ver; }
static bool known_attr(const V& o, int id, V& out) { auto c = o.as<InstObj>()->cls.o; auto& k = known_of(known_get, 1024, c, id); return is_known(k, c, id) && from_site(o, id, k.s, out); }
// try_getattr() found it: p is what the class has, null for the object's own.
static void learn(InstObj* i, int id, const V* p) { auto& k = known_of(known_get, 1024, i->cls.o, id); k.s = Site(); k.id = id; if (p) site_class(i->c(), p, as_it_is(*p) ? IN_CLASS : TO_BIND, k.s); else site_fill(i, id, k.s); }
static void known_setattr(const V& o, int id, const V& v) {
    if (!o.is(K_INST)) return setattr(o, id, v); auto c = o.as<InstObj>()->cls.o; auto& k = known_of(known_set, 256, c, id); if (!is_known(k, c, id)) { k.s = Site(); k.id = id; }
    Site s = k.s; setattr_at(o, id, v, s); if (k.id == id) k.s = s;      // a copy: the program may run meanwhile
}
V getattr_miss(const V& o, int id, Site& s) {
    static const int get = intern("__get__"); V r;
    if (o.is(K_INST)) {
        auto c = o.as<InstObj>()->cls.o; if (s.slot >= IN_DICT && s.cls == c && s.ver == class_ver && from_site(o, id, s, r)) return r;
        auto& k = known_of(known_get, 1024, c, id); if (is_known(k, c, id)) { s = k.s; if (from_site(o, id, s, r)) return r; }
        if (o.as<InstObj>()->c()->own_get) {
            static const int gt = intern("__getattribute__"); if (ext::lazy_get.set()) if (const V* f = o.as<InstObj>()->c()->lookup(gt); f && f->o == ext::lazy_get.o) if (const V* p = lazy_value(o, id)) { if (!o.as<InstObj>()->attrs.has_dict() || o.as<InstObj>()->attrs.d().is(K_DICT)) { site_class(o.as<InstObj>()->c(), nullptr, LAZY, s); k = {s, id}; } return *p; }
        } else {
            auto i = o.as<InstObj>(); const V* p = i->c()->lookup(id); if (p && p->is(K_PROP)) { site_class(i->c(), p, PROPERTY, s); k = {s, id}; V f = *p; return described(f, o, id); }
            if (!p || !(sets(*p) || (p->is(K_MEMBER) && i->attrs.has_dict()))) {
                s.cls = nullptr; if (V* x = site_fill(i, id, s)) { if (s.cls) k = {s, id}; return *x; }
                static const int cl = intern("__class__"); if (p && !p->is(K_MEMBER) && !p->is(K_INST)) { const bool as_is = as_it_is(*p); site_class(i->c(), p, as_is ? IN_CLASS : TO_BIND, s); k = {s, id}; if (as_is) return *p; V f = *p; return bind_attr(f, o); }      // an empty slot goes on to __getattr__
                if (p && p->is(K_INST) && !p->as<InstObj>()->payload.set() && !class_lookup(*p, get)) { site_class(i->c(), p, IN_CLASS, s); k = {s, id}; return *p; } if (!p && id == cl) return i->cls;
            }
        }
        return getattr(o, id);
    }
    if (o.is(K_CLASS)) { if (s.cls == as_class(o.o) && s.ver == class_ver) return *reinterpret_cast<const V*>(s.slot); if (const V* p = class_value(o.as<ClassObj>(), id, s)) return *p; return getattr(o, id); }
    if (o.is(K_MODULE)) if (const V* x = module_attr(o, id)) return *x;
    return getattr(o, id);
}
void setattr_miss(const V& o, int id, const V& v, Site& s) {
    if (o.is(K_INST) && o.as<InstObj>()->cls.o == s.cls && s.ver == class_ver) {      // the commonest: one more attribute, as in __init__
        auto& a = o.as<InstObj>()->attrs; if (a.p && a.p->n == s.slot && a.p->n < a.p->cap && !a.get(id)) { a.add(id, v); return; }
    }
    if (V* x = site_dict(o, s)) { V old = v; std::swap(*x, old); return; }
    if (o.is(K_INST) && o.as<InstObj>()->cls.o == s.cls && s.ver == class_ver) {      // attribute being created, as in __init__
        auto& a = o.as<InstObj>()->attrs;
        if (a.size() == s.slot && !a.has_dict() && !a.get(id)) { if (!s.slot) a.reserve(o.as<InstObj>()->c()->nattr); a.add(id, v); return; }
    }
    static int cl = intern("__class__"), dc = intern("__dict__"), ar = intern("args"), ml = intern("maxlen");
    if (!o.is(K_INST) || id == cl || id == dc || id == ar || (id == ml && o.as<InstObj>()->payload.is(K_DEQUE)) || o.as<InstObj>()->c()->core().seta || o.as<InstObj>()->c()->is_exc || !plain_attr(o.as<InstObj>(), id)) { setattr(o, id, v); return; }
    auto i = o.as<InstObj>(); auto c = i->c(); auto& a = i->attrs;
    if (__builtin_expect(c->slotted, 0)) if (const V* p = c->lookup(id); !p || !p->is(K_MEMBER)) no_slot(o, id);
    if (!a.p && c->nattr) a.reserve(c->nattr);
    if (__builtin_expect(a.has_dict(), 0) && !c->slots.empty()) if (const V* p = c->lookup(id); p && p->is(K_MEMBER)) return a.put_slot(id, v);
    a.put(id, v); if (a.size() > c->nattr) c->nattr = a.size();
    site_fill(i, id, s);
}
static void raw_delattr(const V& o, int id);
void delattr(const V& o, int id) { if (is_gen(o) && (id == intern("__name__") || id == intern("__qualname__"))) raise(E_TypeError, name_str(id) + " must be set to a string object"); static int did = intern("__delattr__"); if (has_class(o)) if (const V* f = class_lookup(o, did)) { call_unbound(*f, o, name_val(id)); return; } raw_delattr(o, id); }
static void raw_delattr(const V& o, int id) {
    if (static int cl = intern("__class__"); id == cl && o.is(K_INST) && !o.as<InstObj>()->c()->lookup(id)) raise(E_TypeError, "can't delete __class__ attribute");
    if (o.is(K_CLASS) && o.as<ClassObj>()->meta.set() && meta_store(o, id, V())) return;
    if (static int di = intern("__dict__"); id == di && o.is(K_INST) && !o.as<InstObj>()->c()->slotted) { V d(new DictObj); o.as<InstObj>()->attrs.set_dict(d, &o.as<InstObj>()->c()->slots); return; }
    if (o.is(K_INST)) { const V* p = o.as<InstObj>()->c()->lookup(id); if (p && p->is(K_PROP)) { V f = p->as<PropObj>()->del; if (f.set() && !f.none()) { callv(f, o); return; } prop_error(p->as<PropObj>(), o, "deleter"); }
        if (p && p->is(K_INST)) { static int di = intern("__delete__"), si = intern("__set__"); V d = *p; if (const V* g = class_lookup(d, di)) { call_unbound(*g, d, o); return; } if (class_lookup(d, si)) raise(E_AttributeError, "__delete__"); }
        if (!p && o.as<InstObj>()->c()->is_exc && exc_set(o, id, V())) return; if (o.as<InstObj>()->attrs.erase(id)) return;
        if (o.as<InstObj>()->c()->slotted) { if (!settable(o.as<InstObj>()->c(), id)) no_slot(o, id); raise(E_AttributeError, name_str(id)); } raise(E_AttributeError, "'" + tname(o) + "' object has no attribute '" + name_str(id) + "'"); }
    if (o.is(K_CLASS) && !o.as<ClassObj>()->builtin) {
        static const std::unordered_set<int> KEPT = {intern("__name__"), intern("__qualname__"), intern("__module__"), intern("__bases__"), intern("__type_params__")}, FIXED = {intern("__dict__"), intern("__mro__")};
        if (KEPT.count(id)) raise(E_TypeError, "cannot delete '" + name_str(id) + "' attribute of immutable type '" + o.as<ClassObj>()->name + "'"); if (FIXED.count(id)) raise(E_AttributeError, "attribute '" + name_str(id) + "' of 'type' objects is not writable");
    }
    if (o.is(K_CLASS) && o.as<ClassObj>()->attrs.erase(id)) { class_changed(o.as<ClassObj>(), id); return; }
    if (o.is(K_PROP) && id == intern("__name__")) { o.as<PropObj>()->name = V(); return; }
    if (o.is(K_FUNC)) { raw_setattr(o, id, V()); return; } if ((o.is(K_STATICM) || o.is(K_CLASSM)) && wrap_dict(o).as<DictObj>()->erase(name_val(id))) return;
    if (o.is(K_FILE) && (file_attrs(o).erase(id) || file_unname(o, id))) return;
    if (o.is(K_CLASS)) { if (o.as<ClassObj>()->builtin) raise(E_TypeError, "cannot set '" + name_str(id) + "' attribute of immutable type '" + o.as<ClassObj>()->name + "'"); raise_attr(o, id, "type object '" + o.as<ClassObj>()->name + "' has no attribute '" + name_str(id) + "'"); }
    if (o.is(K_MODULE) && mod_erase(o, name_val(id))) return;
    if (o.is(K_MODULE)) raise_attr(o, id, "'module' object has no attribute '" + name_str(id) + "'");
    if (o.is(K_FUNC)) raise_attr(o, id, "'" + tname(o) + "' object has no attribute '" + name_str(id) + "'");
    V t; if (try_getattr(o, id, t)) raise(E_AttributeError, "'" + tname(o) + "' object attribute '" + name_str(id) + "' is read-only"); no_dict(o, id);
}

// ---------- classes ----------
static void compute_mro(ClassObj* c) {
    std::vector<std::vector<ClassObj*>> seqs; for (auto& b : c->bases) seqs.push_back(b.as<ClassObj>()->mro);
    std::vector<ClassObj*> bs; for (auto& b : c->bases) bs.push_back(b.as<ClassObj>()); for (size_t i = 0; i < bs.size(); ++i) for (size_t k = 0; k < i; ++k) if (bs[i] == bs[k]) raise(E_TypeError, "duplicate base class " + bs[i]->name); seqs.push_back(bs); c->mro = {c};
    for (;;) {
        bool any = false; ClassObj* cand = nullptr;
        for (auto& s : seqs) { if (s.empty()) continue; any = true; bool ok = true; for (auto& t : seqs) if (std::find(t.begin() + !t.empty(), t.end(), s[0]) != t.end()) ok = false; if (ok) { cand = s[0]; break; } }
        if (!any) return;
        if (!cand) { std::vector<ClassObj*> heads; std::string t; for (auto& q : seqs) if (!q.empty() && std::find(heads.begin(), heads.end(), q[0]) == heads.end()) { heads.push_back(q[0]); t += (t.empty() ? " " : ", ") + q[0]->name; } raise(E_TypeError, "Cannot create a consistent method resolution order (MRO) for bases" + t); }
        c->mro.push_back(cand); for (auto& s : seqs) if (!s.empty() && s[0] == cand) s.erase(s.begin());
    }
}
static void ask_mro(ClassObj* c) {                       // a metaclass with an mro() of its own
    static int mr = intern("mro"); const V* f = c->meta.is(K_CLASS) ? c->meta.as<ClassObj>()->lookup(mr) : nullptr; if (!f || !f->is(K_FUNC)) return;
    const V g = *f, r = callv(g, V(c)); std::vector<ClassObj*> m; for (auto& x : to_vec(r)) { if (!x.is(K_CLASS)) raise(E_TypeError, "mro() returned a non-class ('" + tname(x) + "')"); m.push_back(x.as<ClassObj>()); }
    c->mro = m; ++class_ver;
}
static void set_bases(ClassObj* c, const V& v) {      // C.__bases__ = v
    if (!v.is(K_TUPLE)) raise(E_TypeError, "can only assign tuple to " + c->name + ".__bases__, not " + tname(v)); if (T(v).empty()) raise(E_TypeError, "can only assign non-empty tuple to " + c->name + ".__bases__, not ()");
    Kind native = K_NONOBJ; bool scalar = false, exc = false; for (auto& b : T(v)) {
        if (!b.is(K_CLASS)) raise(E_TypeError, c->name + ".__bases__ must be tuple of classes, not '" + tname(b) + "'"); auto k = b.as<ClassObj>(); if (k->subof(c)) raise(E_TypeError, "a __bases__ item causes an inheritance cycle");
        if (k->native != K_NONOBJ) native = k->native; scalar |= k->native_scalar; exc |= k->is_exc;
    }
    if (native != c->native || scalar != c->native_scalar || exc != c->is_exc) raise(E_TypeError, "__bases__ assignment: '" + T(v)[0].as<ClassObj>()->name + "' object layout differs from '" + c->bases[0].as<ClassObj>()->name + "'");
    std::vector<ClassObj*> below; for (auto k : ClassObj::all()) if (k != c && k->subof(c)) below.push_back(k); std::sort(below.begin(), below.end(), [](ClassObj* x, ClassObj* y) { return x->mro.size() < y->mro.size(); });
    std::vector<V> old = c->bases; auto mro = c->mro; c->bases = T(v); try { compute_mro(c); ask_mro(c); } catch (PyExc&) { c->bases = old; c->mro = mro; throw; }
    for (auto k : below) { compute_mro(k); ask_mro(k); } ++class_ver; find_own_get(c); for (auto k : below) find_own_get(k);
}
static bool line_in_c(int line);                    // the line is of a module that is written in C in CPython
static bool no_base(ClassObj* c) {
    static const std::unordered_set<std::string> N = {"NoneType", "function", "builtin_function_or_method", "method_descriptor", "wrapper_descriptor", "method-wrapper", "method", "generator", "coroutine", "async_generator", "slice", "range",
        "memoryview", "bool", "NotImplementedType", "ellipsis", "dict_keys", "dict_values", "dict_items", "cell", "code", "frame", "traceback", "mappingproxy", "member_descriptor", "UnionType", "getset_descriptor"};
    return N.count(c->name) != 0 || (c->builtin && c->name.size() > 9 && !c->name.compare(c->name.size() - 9, 9, "_iterator")) || (c->builtin && c->name.size() > 11 && !c->name.compare(c->name.size() - 11, 11, "keyiterator"));
}
// The class whose memory layout `c` has in CPython: a built-in type, or a class with slots of its own.
static ClassObj* solid(ClassObj* c) {
    static const std::unordered_set<std::string> N = {"int", "float", "complex", "str", "bytes", "bytearray", "list", "tuple", "dict", "set", "frozenset", "deque", "property", "staticmethod", "classmethod", "type", "module", "super",
        "BaseException", "OSError", "SyntaxError", "SystemExit", "ImportError", "NameError", "AttributeError", "UnicodeEncodeError", "UnicodeDecodeError", "UnicodeTranslateError", "StopIteration", "BaseExceptionGroup"};
    for (auto k : c->mro) { if (k->builtin ? N.count(k->name) != 0 : k->own_slots) return k; }
    return C_object;
}
static void one_layout(const std::vector<V>& bases) {
    if (bases.size() < 2) return; ClassObj* w = nullptr;
    for (auto& b : bases) { auto s = solid(b.as<ClassObj>()); if (!w || s->subof(w)) w = s; else if (!w->subof(s)) raise(E_TypeError, "multiple bases have instance lay-out conflict"); }
}
static bool alike(ClassObj* a, ClassObj* b) {           // the instances have the same layout
    a = solid(a); b = solid(b); if (a == b) return true; if (!a || !b || a->builtin || b->builtin) return false;
    auto own = [](ClassObj* c) { std::vector<int> v; for (auto& e : c->attrs) if (e.v.is(K_MEMBER)) v.push_back(e.id()); std::sort(v.begin(), v.end()); return v; }; return own(a) == own(b) && alike(a->bases[0].as<ClassObj>(), b->bases[0].as<ClassObj>());
}
static void set_slots(ClassObj* c) {
    static int sl = intern("__slots__"), di = intern("__dict__"); const V* s = c->attrs.get(sl); bool open = !s || c->is_exc, dict_ = false, had = c->is_exc, weak = false; static int wk = intern("__weakref__"); c->in_c = line_in_c(cur_line); std::vector<std::pair<int, V>> made;
    for (auto& b : c->bases) { auto k = b.as<ClassObj>(); if (k->is_exc || (k->builtin ? k == C_type || k->native == K_MODULE : !k->slotted)) { open = true; had |= !k->builtin && !k->in_c; } c->slots.insert(c->slots.end(), k->slots.begin(), k->slots.end()); }
    if (s) for (auto& x : uw(*s).is(K_STR) ? std::vector<V>{*s} : to_vec(*s)) {
        if (!uw(x).is(K_STR)) raise(E_TypeError, "__slots__ items must be strings, not '" + tname(x) + "'"); std::string n = S(uw(x)); static int isid = intern("isidentifier"); if (!truth(callm(uw(x), isid))) raise(E_TypeError, "__slots__ must be identifiers");
        if (n.compare(0, 2, "__") == 0 && n.compare(n.size() - 2, 2, "__") != 0) { size_t p = c->name.find_first_not_of('_'); if (p != std::string::npos) n = "_" + c->name.substr(p) + n; }
        int id = intern(n); if (id == di || id == wk) { bool above = id == di && had; if (id == wk) for (auto k : c->mro) if (k != c && !k->builtin && !k->in_c && weakable(k)) above = true; if (above || (id == di ? dict_ : weak)) raise(E_TypeError, name_str(id) + " slot disallowed: we already got one"); (id == di ? dict_ : weak) = true; if (id == di) open = true; if (id == di) continue; } else { c->own_slots = true; for (auto& b : c->bases) if (auto n = b.as<ClassObj>(); n->native == K_TUPLE || n->native == K_BYTES || n->native == K_CLASS || n == C_type || n->subof(C_int)) if (n != C_bytearray) raise(E_TypeError, "nonempty __slots__ not supported for subtype of '" + n->name + "'"); } static int hs = intern("__hash__"); if (V* q = c->attrs.get(id); q && id != wk && !c->builtin && !(id == hs && q->none())) raise(E_ValueError, "'" + n + "' in __slots__ conflicts with class variable"); c->slots.push_back(id); if (id != wk) made.emplace_back(id, V(new MemberObj(V(c), id)));
    }
    std::sort(made.begin(), made.end(), [](auto& x, auto& y) { return name_str(x.first) < name_str(y.first); }); for (auto& e : made) c->attrs.put(e.first, e.second); c->slotted = !open;
}
static bool weakable(ClassObj* c) {                     // its instances can have weak references
    static int wk = intern("__weakref__"), sl = intern("__slots__"); if (std::find(c->slots.begin(), c->slots.end(), wk) != c->slots.end()) return true;
    static const std::unordered_set<std::string> N = {"set", "frozenset", "type", "module", "function", "GenericAlias", "deque", "generator", "coroutine"};
    for (auto k : c->mro) if (k->builtin ? N.count(k->name) != 0 : !k->attrs.get(sl)) return true; return false;
}
static bool settable(ClassObj* c, int id) { return !c->slotted || std::find(c->slots.begin(), c->slots.end(), id) != c->slots.end(); }
[[noreturn]] static void no_slot(const V& o, int id) { auto c = o.as<InstObj>()->c(); if (c->lookup(id)) raise(E_AttributeError, "'" + c->name + "' object attribute '" + name_str(id) + "' is read-only"); no_dict(o, id); }
static V cell_object(const Cell& c); static const Cell* cell_of(const V& v);      // rt_lib.inc
static V type_new(const std::string& name, std::vector<V> bases, const AttrMap& ns0, const V& meta, const KW* kw, const Cell* cell = nullptr) {
    AttrMap ns; if (ns0.has_dict()) { for (auto& e : uw(ns0.d()).as<DictObj>()->es) if (e.k.set()) ns.add(id_of(e.k), e.v); } else ns = ns0;
    { static int di = intern("__dict__"), wk = intern("__weakref__"); for (int id : {di, wk}) if (V* p = ns.get(id); p && p->is(K_MEMBER) && is_getset(*p)) ns.erase(id); }      // from the __dict__ of another class
    V own_cell; static int cc = intern("__classcell__"); if (V* g = ns.get(cc)) { own_cell = *g; if (!cell_of(own_cell)) raise(E_TypeError, "__classcell__ must be a nonlocal cell, not <class '" + tname(own_cell) + "'>"); ns.erase(cc); }
    static int nw = intern("__new__"); if (V* g = ns.get(nw)) if (g->is(K_FUNC)) { V w(new WrapObj(K_STATICM, *g)); ns.put(nw, w); }
    static int cg = intern("__class_getitem__"), is_ = intern("__init_subclass__"); for (int id : {cg, is_}) if (V* g = ns.get(id)) if (g->is(K_FUNC)) { V w(new WrapObj(K_CLASSM, *g)); ns.put(id, w); }
    auto c = new ClassObj; V r(c); c->name = name; if (bases.empty()) bases.push_back(V(C_object)); c->bases = bases; c->meta = meta; c->attrs = ns;
    static int eqi = intern("__eq__"), hi = intern("__hash__"); if (c->attrs.get(eqi) && !c->attrs.get(hi)) c->attrs.put(hi, V::Nil());
    for (auto& b : bases) { if (!b.is(K_CLASS)) raise(E_TypeError, "bases must be types"); auto k = b.as<ClassObj>(); if (k->builtin && no_base(k)) raise(E_TypeError, std::string("type '") + (k->name == "UnionType" ? "types." : "") + k->name + "' is not an acceptable base type"); c->is_exc |= k->is_exc; c->native_scalar |= k->native_scalar; if (k->native != K_NONOBJ) c->native = k->native; if (!c->meta.set() && k->meta.set()) c->meta = k->meta; }
    static int md = intern("__module__"), qu = intern("__qualname__"); if (V* m = c->attrs.get(md)) c->module = *m; else { V n = caller_name(); if (!eq(n, str(main_name))) c->module = n; c->attrs.put(md, n); } if (V* q = c->attrs.get(qu)) { if (!uw(*q).is(K_STR)) raise(E_TypeError, "type __qualname__ must be a str, not " + tname(*q)); c->qual = S(uw(*q)); c->attrs.erase(qu); }
    if (cell) **cell = r; else if (own_cell.set()) **cell_of(own_cell) = r; compute_mro(c); ask_mro(c); set_slots(c); static int dci = intern("__doc__"); if (!c->in_c && !c->attrs.get(dci)) c->attrs.put(dci, V::Nil()); one_layout(bases); ++class_ver;
    static int sn = intern("__set_name__"), isc = intern("__init_subclass__"); AttrMap items = c->attrs;
    for (auto& e : items) if (e.v.is(K_PROP)) e.v.as<PropObj>()->name = name_val(e.id()); else if (e.v.is(K_INST)) if (const V* f = class_lookup(e.v, sn)) try { call_unbound(*f, e.v, r, name_val(e.id())); } catch (PyExc& x) { static int an = intern("add_note"); V ev = x.v; callm(ev, an, str("Error calling __set_name__ on '" + tname(e.v) + "' instance '" + name_str(e.id()) + "' in '" + c->name + "'")); throw; }
    bool asked = false; for (size_t i = 1; i < c->mro.size(); ++i) if (V* f = c->mro[i]->attrs.get(isc)) { asked = true; V g = f->is(K_CLASSM) ? f->as<WrapObj>()->fn : *f; V a[] = {r}; call(g, Args{a, 1, kw}); break; }
    static int mt = intern("metaclass"); if (!asked && kw) for (auto& p : kw->v) if (p.first != mt) raise(E_TypeError, (c->qual.empty() ? c->name : c->qual) + ".__init_subclass__() takes no keyword arguments");
    if (abc_meta && c->meta.is(K_CLASS) && c->meta.as<ClassObj>()->subof(abc_meta)) find_abstract(c);
    return r;
}
// The namespace a class body writes to, when a metaclass has its own __prepare__.
static V& field_docs() { static auto* d = new V(dict()); return *d; }
static V docs_key(const V& module, const V& qual) { return tuple({module, qual}); }
void keep_field_docs(const AttrMap& ns, const std::vector<V>& docs) {
    static int md = intern("__module__"), qn = intern("__qualname__"); V d = dict(); for (size_t i = 0; i < docs.size(); i += 2) d.as<DictObj>()->put(docs[i], docs[i + 1]);
    setitem(field_docs(), docs_key(*const_cast<AttrMap&>(ns).get(md), *const_cast<AttrMap&>(ns).get(qn)), d);
}
void prepare_class(const char* name, const std::vector<V>& bases, AttrMap& ns, const KW& kw0) {
    static int mk = intern("metaclass"), pr = intern("__prepare__"); V meta; for (auto& p : kw0.v) if (p.first == mk) meta = p.second;
    for (auto& b : bases) if (b.is(K_CLASS)) { auto& m = b.as<ClassObj>()->meta; if (m.set() && (!meta.set() || (meta.is(K_CLASS) && m.as<ClassObj>()->subof(meta.as<ClassObj>())))) meta = m; }
    if (meta.set() && !meta.is(K_CLASS)) {             // something else that is called to make the class
        V f; if (!find_attr(meta, pr, f)) return; KW kw; for (auto& p : kw0.v) if (p.first != mk) kw.v.push_back(p); std::vector<V> a{str(name), tuple(bases)}; V d = call(f, Args{a.data(), 2, &kw});
        if (!uw(d).is(K_DICT)) raise(E_TypeError, "<metaclass>.__prepare__() must return a mapping, not " + tname(d)); ns.set_dict(d); return;
    }
    if (!meta.is(K_CLASS)) return; bool own = false; for (auto k : meta.as<ClassObj>()->mro) if (!k->builtin && k->attrs.get(pr)) own = true; if (!own) return;
    KW kw; for (auto& p : kw0.v) if (p.first != mk) kw.v.push_back(p); std::vector<V> a{str(name), tuple(bases)}; V f = getattr(meta, pr), d = call(f, Args{a.data(), 2, &kw}); if (!uw(d).is(K_DICT)) raise(E_TypeError, meta.as<ClassObj>()->name + ".__prepare__() must return a mapping, not " + tname(d)); ns.set_dict(d);
}
V make_class(const char* name, const std::vector<V>& bases0, AttrMap& ns, const Cell* cell, const KW& kw0) {
    static int me = intern("__mro_entries__"), ob = intern("__orig_bases__"); bool orig = false;
    std::vector<V> bases; for (auto& b : bases0) if (b.is(K_CLASS)) bases.push_back(b); else if (V f; b.t == OBJ && !b.is(K_MODULE) && find_attr(b, me, f)) { orig = true; V given = callv(f, tuple(bases0)); if (!given.is(K_TUPLE)) raise(E_TypeError, "__mro_entries__ must return a tuple"); for (auto& x : T(given)) bases.push_back(x); } else if (b.is(K_MODULE) && b.as<ModuleObj>()->absent) not_translated(b, ""); else bases.push_back(b);
    if (orig) ns.put(ob, tuple(bases0));
    static int mk = intern("metaclass"); V meta; KW kw; for (auto& p : kw0.v) if (p.first == mk) meta = p.second; else kw.v.push_back(p);
    if (!meta.set()) meta = bases.empty() ? V(C_type) : type_of(bases[0]);
    if (meta.is(K_CLASS)) {                            // the most derived type of the bases, which may be anything
        for (auto& b : bases) { const V t = type_of(b); auto w = meta.as<ClassObj>(), k = t.as<ClassObj>(); if (w->subof(k)) continue; if (!k->subof(w)) raise(E_TypeError, "metaclass conflict: the metaclass of a derived class must be a (non-strict) subclass of the metaclasses of all its bases"); meta = t; }
        if (!meta.as<ClassObj>()->subof(C_type)) { V d = attrs_dict(ns); if (cell) setitem(d, str("__classcell__"), cell_object(*cell)); std::vector<V> a{str(name), tuple(bases), d}; return call(meta, Args{a.data(), 3, &kw}); }
    }
    if (meta.is(K_CLASS) && meta.as<ClassObj>() == C_type) meta = V();
    static int nid = intern("__new__"), iid = intern("__init__"); V r, nd; if (meta.set()) nd = attrs_dict(ns); 
    if (cell && nd.set()) { static int cc = intern("__classcell__"); setitem(nd, name_val(cc), cell_object(*cell)); }
    const V* nw = meta.is(K_CLASS) ? meta.as<ClassObj>()->lookup(nid) : nullptr;
    if (meta.set() && (nw || !meta.is(K_CLASS))) { V nm = str(name), bt = tuple(bases); if (nw) { V f = nw->is(K_STATICM) ? nw->as<WrapObj>()->fn : *nw; std::vector<V> a{meta, nm, bt, nd}; r = call(f, Args{a.data(), 4, &kw}); } else r = callv(meta, nm, bt, nd); }
    else r = type_new(name, bases, ns, meta, &kw, cell);
    if (!r.is(K_CLASS)) return r;
    if (cell) { const V& had = **cell; if (!had.set()) raise(E_RuntimeError, "__class__ not set defining '" + std::string(name) + "' as " + repr(r) + ". Was __classcell__ propagated to type.__new__?"); if (!is_same(had, r)) raise(E_TypeError, "__class__ set to " + repr(had) + " defining '" + std::string(name) + "' as " + repr(r)); }
    find_own_get(r.as<ClassObj>());
    if (meta.is(K_CLASS)) if (const V* in = meta.as<ClassObj>()->lookup(iid)) { std::vector<V> a{r, str(name), tuple(bases), nd}; V f = *in; call(f, Args{a.data(), 4, &kw}); }
    return r;
}
void bad_kind(const V& v, const char* want) { raise(E_TypeError, std::string("expected ") + want + ", got " + tname(v)); }
V super_(const V& cls, const V& self) { auto s = new SuperObj; s->cls = cls; s->self = self; return V(s); }
static V super_bind(const V& cls, const V& self);
V super_here(const V& cls, const V& self, bool found) {
    if (!self.set()) raise(E_RuntimeError, "super(): arg[0] deleted"); if (!found) raise(E_RuntimeError, "super(): __class__ cell not found"); if (!cls.set()) raise(E_RuntimeError, "super(): empty __class__ cell");
    if (self.is(K_INST) && cls.is(K_CLASS) && self.as<InstObj>()->c()->subof(cls.as<ClassObj>())) return super_(cls, self); if (!cls.is(K_CLASS)) raise(E_RuntimeError, "super(): __class__ is not a type (" + tname(cls) + ")"); return super_bind(cls, self);
}
static std::vector<std::pair<ClassObj*, ClassObj*>> abc_registry;   // (abstract class, registered class); both kept alive
static bool issub_slow(ClassObj* s, ClassObj* c) { if (s->subof(c)) return true; if (c->meta.is(K_CLASS)) for (auto& p : abc_registry) if (p.first->subof(c) && s->subof(p.second)) return true; return false; }
static bool issub(ClassObj* s, ClassObj* c) {
    if (s == c) return true; static struct { ClassObj *s, *c; int64_t ver; size_t regs; bool r; } known[1024]; auto& k = known[((uintptr_t)s >> 4 ^ (uintptr_t)c >> 6) & 1023];
    if (k.s != s || k.c != c || k.ver != class_ver || k.regs != abc_registry.size()) k = {s, c, class_ver, abc_registry.size(), issub_slow(s, c)}; return k.r;
}
bool issubclass(const V& s, const V& c);
static bool abc_check(ClassObj* c, const V& s) {      // ABCMeta.__subclasscheck__: __subclasshook__, then inheritance and register(), also of the subclasses
    static std::map<std::pair<ClassObj*, ClassObj*>, bool> known; static int64_t ver = -1; static size_t regs = 0; if (ver != class_ver || regs != abc_registry.size()) { known.clear(); ver = class_ver; regs = abc_registry.size(); }
    auto key = std::make_pair(c, s.as<ClassObj>()); auto it = known.find(key); if (it != known.end()) return it->second;
    static int hk = intern("__subclasshook__"), sb = intern("__subclasses__"); if (const V* h = c->lookup(hk)) { V x = callv(bind_attr(V(*h), V(c)), s); if (!x.is(K_NOTIMPL)) { bool r = truth(x); known[key] = r; return r; } }
    if (s.as<ClassObj>()->subof(c)) return known[key] = true;
    for (size_t i = 0; i < abc_registry.size(); ++i) if (abc_registry[i].first == c && issubclass(s, V(abc_registry[i].second))) return known[key] = true;
    std::vector<V> all; if (const V* f = c->lookup(sb); f && !f->is(K_NATIVE)) { V g = getattr(V(c), sb), l = callv(g); if (!l.is(K_LIST)) raise(E_TypeError, "__subclasses__() must return a list"); all = L(l); }
    else for (auto k : ClassObj::all()) for (auto& b : k->bases) if (b.o == c) { all.push_back(V(k)); break; }
    for (auto& k : all) if (issubclass(s, k)) return known[key] = true;
    return known[key] = false;
}
bool isinstance(const V& v, const V& c) {
    if (c.is(K_TUPLE)) { for (auto& x : T(c)) if (isinstance(v, x)) return true; return false; }
    if (!c.is(K_CLASS)) { if (c.is(K_INST)) { static int id = intern("__instancecheck__"); if (const V* f = class_lookup(c, id)) return truth(call_unbound(*f, c, v)); } raise(E_TypeError, "isinstance() arg 2 must be a type, a tuple of types, or a union"); }
    if (has_class(c)) { static int id = intern("__instancecheck__"); if (const V* f = class_lookup(c, id)) return truth(call_unbound(*f, c, v)); }
    if (issub(class_of(v), c.as<ClassObj>())) return true; if (!v.is(K_INST)) return false;
    static int cl = intern("__class__"); const V* p = v.as<InstObj>()->c()->lookup(cl); if (!v.as<InstObj>()->c()->own_get && (!p || !(p->is(K_PROP) || p->is(K_INST) || p->is(K_CLASS)))) return false;      // a proxy says what it stands for
    V k = getattr(v, cl); return k.is(K_CLASS) && issub(k.as<ClassObj>(), c.as<ClassObj>());
}
bool issubclass(const V& s, const V& c) {
    if (c.is(K_TUPLE)) { for (auto& x : T(c)) if (issubclass(s, x)) return true; return false; }
    if (c.is(K_INST)) { static int id = intern("__subclasscheck__"); if (const V* f = class_lookup(c, id)) return truth(call_unbound(*f, c, s)); }
    if (!c.is(K_CLASS)) raise(E_TypeError, !s.is(K_CLASS) ? "issubclass() arg 1 must be a class" : "issubclass() arg 2 must be a class, a tuple of classes, or a union");
    if (has_class(c)) { static int id = intern("__subclasscheck__"); if (const V* f = class_lookup(c, id)) return truth(call_unbound(*f, c, s)); }
    if (!s.is(K_CLASS)) raise(E_TypeError, "issubclass() arg 1 must be a class"); return issub(s.as<ClassObj>(), c.as<ClassObj>());
}
V new_module(const char* name, std::vector<std::pair<const char*, V*>> vars) { auto m = new ModuleObj; m->name = name; for (auto& p : vars) { int id = intern(p.first); m->ext[id] = p.second; m->order.push_back(id); } return V(m); }
V ns_dict(const AttrMap& ns) { return attrs_dict(ns); }
V names_of(const V& d) { static int s = intern("sort"); V l = list(to_vec(d)); callm(l, s); return l; }
struct WeakObj : Obj { Obj* target; V cb; Obj* owner = nullptr;      // owner: the Python object around it, given to the callback
    WeakObj(Obj* t, const V& c) : Obj(K_ELLIPSIS), target(t), cb(c) { gc_track(this); } ~WeakObj(); void gc_visit(const Visitor& g) override { g(cb); } };
static std::unordered_multimap<Obj*, WeakObj*>& weaks() { static auto* m = new std::unordered_multimap<Obj*, WeakObj*>(); return *m; }
static size_t weak_n = 0;                                              // number of live weak references, to keep destroy() cheap
WeakObj::~WeakObj() { if (!target) return; auto r = weaks().equal_range(target); for (auto i = r.first; i != r.second; ++i) if (i->second == this) { weaks().erase(i); --weak_n; break; } }
static V first_weak(Obj* o) { V r = V::Nil(); auto g = weaks().equal_range(o); for (auto i = g.first; i != g.second; ++i) if (Obj* w = i->second->owner; w && w->rc > 0 && w->rc < 1 << 29) { if (r.none()) r = V(w); if (i->second->cb.none() && w->kind == K_INST && static_cast<InstObj*>(w)->c()->name == "ReferenceType") return V(w); } return r; }
static void unraisable(const V& e, const V& what, const char* msg = nullptr);
static void clear_weak(Obj* o) {
    auto r = weaks().equal_range(o); if (r.first == r.second) return; std::vector<std::pair<V, V>> cbs;
    for (auto i = r.first; i != r.second; ++i) { i->second->target = nullptr; --weak_n; if (i->second->cb.set() && !i->second->cb.none()) cbs.push_back({i->second->cb, i->second->owner ? V(i->second->owner) : V::Nil()}); }
    weaks().erase(o); if (cbs.empty()) return; std::optional<TbSaved> ts; if (tb_on) ts.emplace(); for (auto& c : cbs) try { callv(c.first, c.second); } catch (PyExc& e) { unraisable(caught(e, 0), c.first); }
}
void destroy(Obj* o) {
    if (o->kind == K_INST) {
        auto i = static_cast<InstObj*>(o); const V* f = i->cls.set() && !(i->state & 1) ? i->c()->core().del : nullptr;      // once only
        if (f) { o->state |= 1; o->rc = 1; { V self(o); V g = *f; std::optional<TbSaved> ts; if (tb_on) ts.emplace(); try { call_unbound(g, self); } catch (PyExc& e) { unraisable(caught(e, 0), g); } } if (--o->rc > 0) return; }
    }
    o->rc = 1 << 30; if (o->state & 4) clear_weak(o); delete o;
}

// ---------- iteration ----------
static bool is_coro(const V& v) { return v.is(K_ITER) && v.as<IterObj>()->role == 3; }
template <class F> struct FnIter : IterObj { F f; explicit FnIter(F g, const char* n) : f(std::move(g)) { tname = n; } bool next(V& o) override { return f(o); } };
static V iters_reduce(const char* n, std::vector<ForIter>& it, const V& f);
template <class F> struct RefIter : IterObj { std::vector<ForIter> it; V f; F step; V reduce() override { return iters_reduce(tname, it, f); } void seek(const V& s) override { f = V::Bool(truth(s)); } RefIter(std::vector<ForIter> i, const V& g, F s, const char* n) : it(std::move(i)), f(g), step(std::move(s)) { tname = n; gc_track(this); } bool next(V& o) override { return step(it, f, o); } void gc_visit(const Visitor& g) override { g(f); for (auto& i : it) g(i.src); } };
template <class F> static V over(std::vector<ForIter> it, const V& f, F step, const char* n) { return V(new RefIter<F>(std::move(it), f, std::move(step), n)); }      // zip, map and the like
template <class F> static V mkiter(F f, const char* n = "iterator") { return V(new FnIter<F>(std::move(f), n)); }
// The tuple that a loop had before, if nobody else has it: the next one can take its place.
static V* spent(V& o, size_t n) { if (o.t != OBJ || o.o->kind != K_TUPLE || o.o->rc != 1) return nullptr; auto& v = static_cast<TupleObj*>(o.o)->v; return v.size() == n ? v.data() : nullptr; }
static void pair_to(V& o, V a, V b) { if (V* p = spent(o, 2)) { std::swap(p[0], a); std::swap(p[1], b); } else o = tuple({std::move(a), std::move(b)}); }
// The same over an object that the function gets back, so that the collector sees it.
template <class F> struct SrcIter : IterObj { V v; F f; SrcIter(const V& x, F g, const char* n) : v(x), f(std::move(g)) { tname = n; gc_track(this); } bool next(V& o) override { return f(v, o); } void gc_visit(const Visitor& g) override { g(v); } };
template <class F> static V mkiter(const V& v, F f, const char* n = "iterator") { return V(new SrcIter<F>(v, std::move(f), n)); }
static V again(const char* f, std::initializer_list<V> args) { return tuple({bi(f), tuple(std::vector<V>(args))}); }
static V again(const char* f, const V& arg, const V& state) { return tuple({bi(f), tuple({arg}), state}); }
static std::vector<V> rest_of(IterObj* it) { std::vector<V> r; V x; while (it->next(x)) r.push_back(x); return r; }
struct DictIter : IterObj {
    V v; size_t i = 0; int64_t n, left; int what;                      // left: how many it still expects
    DictIter(const V& d, int w) : v(d), n(d.as<DictObj>()->live), left(n), what(w) { static const char* N[] = {"dict_keyiterator", "dict_valueiterator", "dict_itemiterator"}; tname = N[w]; gc_track(this); } void gc_visit(const Visitor& g) override { g(v); }
    bool next(V& o) override { auto m = v.as<DictObj>(); if (n < 0 || m->live != n) { n = -1; raise(E_RuntimeError, "dictionary changed size during iteration"); } if (i < m->head) i = m->head; while (i < m->es.size() && !m->es[i].k.set()) ++i; if (i >= m->es.size()) return false; if (!left--) { left = 0; raise(E_RuntimeError, "dictionary keys changed during iteration"); } auto& e = m->es[i++]; if (what == 0) o = e.k; else if (what == 1) o = e.v; else pair_to(o, e.k, e.v); return true; }
    V hint() override { auto m = v.as<DictObj>(); int64_t k = 0; if (m->live == n) for (size_t j = i; j < m->es.size(); ++j) k += m->es[j].k.set(); return V::Int(k); }
    V reduce() override { DictIter c(v, what); c.rc = 1; c.i = i; c.n = n; c.left = left; return again("iter", {list(rest_of(&c))}); }
};
struct DictBack : IterObj {                         // reversed(); i: just after the next one to give
    V v; size_t i; int64_t n; int what;
    DictBack(const V& d, int w) : v(d), i(d.as<DictObj>()->es.size()), n(d.as<DictObj>()->live), what(w) { static const char* N[] = {"dict_reversekeyiterator", "dict_reversevalueiterator", "dict_reverseitemiterator"}; tname = N[w]; gc_track(this); } void gc_visit(const Visitor& g) override { g(v); }
    bool next(V& o) override { auto m = v.as<DictObj>(); if (n < 0 || m->live != n) { n = -1; raise(E_RuntimeError, "dictionary changed size during iteration"); } i = std::min(i, m->es.size()); while (i > m->head && !m->es[i - 1].k.set()) --i; if (i <= m->head) return false; auto& e = m->es[--i]; if (what == 0) o = e.k; else if (what == 1) o = e.v; else pair_to(o, e.k, e.v); return true; }
    V hint() override { auto m = v.as<DictObj>(); int64_t k = 0; if (m->live == n) for (size_t j = std::min(i, m->es.size()); j-- > m->head;) k += m->es[j].k.set(); return V::Int(k); }
    V reduce() override { DictBack c(v, what); c.rc = 1; c.i = i; c.n = n; return again("iter", {list(rest_of(&c))}); }
};
static V dict_iter(const V& d, int what) { return V(new DictIter(d, what)); }
struct SetIter : IterObj {
    V v; size_t i = 0; int64_t n; explicit SetIter(const V& s) : v(s), n(s.as<SetObj>()->used) { tname = "set_iterator"; gc_track(this); } void gc_visit(const Visitor& g) override { g(v); }
    bool next(V& o) override { auto s = v.as<SetObj>(); if (n < 0 || s->used != n) { n = -1; raise(E_RuntimeError, "Set changed size during iteration"); } while (i < s->tab.size() && !s->tab[i].k.set()) ++i; if (i >= s->tab.size()) return false; o = s->tab[i++].k; return true; }
    V hint() override { auto s = v.as<SetObj>(); int64_t k = 0; if (s->used == n) for (size_t j = i; j < s->tab.size(); ++j) k += s->tab[j].k.set(); return V::Int(k); }
    V reduce() override { SetIter c(v); c.rc = 1; c.i = i; c.n = n; return again("iter", {list(rest_of(&c))}); }
};
bool str_next(const V& v, int64_t& byte, V& out) { auto& s = v.as<StrObj>()->s; size_t p = (size_t)byte; if (p >= s.size()) return false; out = chr_v(get_u8(s, p)); byte = (int64_t)p; return true; }
struct SeqIterBase : IterObj {                      // i: a byte offset for str
    V v; size_t i = 0; SeqIterBase(const V& x, const char* n) : v(x) { tname = n; gc_track(this); } void gc_visit(const Visitor& g) override { g(v); }
    int64_t size() const { return v.is(K_RANGE) ? v.as<RangeObj>()->n : len(v); } int64_t at() const { return i == SIZE_MAX ? size() : v.is(K_STR) ? u8len(S(v).substr(0, i)) : (int64_t)i; }
    V hint() override { return V::Int(i == SIZE_MAX ? 0 : std::max<int64_t>(0, size() - at())); }
    V reduce() override {
        if (!std::strcmp(tname, "memory_iterator")) return V(); if (v.is(K_RANGE)) { auto r = v.as<RangeObj>(); return again("iter", range_v(num_op(ADD, V::Int(r->a), num_op(MUL, V::Int((int64_t)i), V::Int(r->s))), num_op(ADD, V::Int(r->a), num_op(MUL, V::Int(r->n), V::Int(r->s))), V::Int(r->s)), V::Nil()); }
        if (i == SIZE_MAX) return again("iter", {v.is(K_LIST) ? list({}) : v.is(K_STR) ? str("") : tuple({})}); return again("iter", v, V::Int(at()));
    }
    void seek(const V& s) override { int64_t k = index_of(s); if (i == SIZE_MAX) return; int64_t n = size(); if (k < 0 && v.is(K_LIST)) { i = SIZE_MAX; return; } k = std::min(std::max<int64_t>(k, 0), n); if (v.is(K_RANGE)) k = std::min<int64_t>((int64_t)i + k, n); i = v.is(K_STR) ? u8off(S(v), k) : (size_t)k; }
};
struct LongRangeIter : IterObj {
    V at, left, step; LongRangeIter(const V& a, const V& n, const V& s) : at(a), left(n), step(s) { tname = "longrange_iterator"; }
    bool next(V& o) override { if (!truth(left)) return false; left = sub(left, V::Int(1)); o = at; at = add(at, step); return true; }
    V hint() override { return left; } V reduce() override { return again("iter", range_v(at, add(at, mul(left, step)), step), V::Nil()); }
    void seek(const V& s) override { V k = lt(s, V::Int(0)) ? V::Int(0) : gt(s, left) ? left : s; at = add(at, mul(k, step)); left = sub(left, k); }
};
struct ItemIter : IterObj {                         // an object with __getitem__ only
    V v; int64_t i = 0; explicit ItemIter(const V& x) : v(x) { gc_track(this); } void gc_visit(const Visitor& g) override { g(v); }
    bool next(V& o) override { if (i < 0) return false; V keep = v; try { Soft s; V r; if (soft_item(keep, V::Int(i++), r, s)) { o = std::move(r); return true; } if (!exc_match(s.ex, E_IndexError)) throw_soft(s); caught(s.ex, 0); i = -1; return false; } catch (PyExc& e) { if (!exc_match(e.v, E_IndexError) && !exc_match(e.v, E_StopIteration)) throw; i = -1; return false; } }
    V hint() override { if (i < 0) return V::Int(0); static int ln = intern("__len__"); if (!class_lookup(v, ln)) return V(new Obj(K_NOTIMPL)); return V::Int(std::max<int64_t>(0, len(v) - i)); }
    V reduce() override { return i < 0 ? again("iter", {tuple({})}) : again("iter", v, V::Int(i)); } void seek(const V& s) override { if (i >= 0) i = std::max<int64_t>(0, index_of(s)); }
};
struct BackIter : IterObj {                         // reversed(); i: the next one to give
    V v; int64_t i; bool done = false; BackIter(const V& x, const char* n) : v(x), i(len(x) - 1) { tname = n; gc_track(this); } void gc_visit(const Visitor& g) override { g(v); }
    bool next(V& o) override {
        if (i < 0) { done = true; return false; } if (v.is(K_LIST)) { if (i >= (int64_t)L(v).size()) { i = -1; done = true; return false; } o = L(v)[(size_t)i--]; return true; }
        V keep = v; try { o = getitem(keep, V::Int(i)); --i; return true; } catch (PyExc& e) { if (!exc_match(e.v, E_IndexError) && !exc_match(e.v, E_StopIteration)) throw; i = -1; done = true; return false; }
    }
    V hint() override { return V::Int(i < 0 || len(v) < i + 1 ? 0 : i + 1); }
    V reduce() override { if (!std::strncmp(tname, "dict", 4)) { BackIter c(v, tname); c.rc = 1; c.i = i; return again("iter", {list(rest_of(&c))}); } return !done ? again("reversed", v, V::Int(i)) : v.is(K_LIST) ? again("reversed", {list({})}) : again("reversed", {tuple({})}); }
    void seek(const V& s) override { if (i < 0) return; i = std::max<int64_t>(-1, std::min(index_of(s), len(v) - 1)); }
};
struct CallIter : IterObj {                         // iter(function, sentinel)
    V f, end; CallIter(const V& g, const V& e) : f(g), end(e) { tname = "callable_iterator"; gc_track(this); } void gc_visit(const Visitor& g) override { g(f); g(end); }
    bool next(V& o) override { if (!f.set()) return false; V g = f, e = end; V x; try { x = callv(g); } catch (PyExc& e) { if (!exc_match(e.v, E_StopIteration)) throw; f = end = V(); return false; } if (!f.set()) return false; if (eq(e, x)) { f = end = V(); return false; } o = x; return true; }
    V reduce() override { return f.set() ? again("iter", {f, end}) : again("iter", {tuple({})}); }
};
// Which of the methods __length_hint__ and __setstate__ an iterator has.
static bool iter_has(const char* n, bool hint) {
    static const std::unordered_set<std::string> both = {"list_iterator", "tuple_iterator", "str_iterator", "str_ascii_iterator", "bytes_iterator", "bytearray_iterator", "range_iterator", "longrange_iterator", "iterator", "list_reverseiterator", "reversed"},
        hints = {"dict_keyiterator", "dict_valueiterator", "dict_itemiterator", "dict_reversekeyiterator", "dict_reversevalueiterator", "dict_reverseitemiterator", "set_iterator", "_collections._deque_iterator", "_collections._deque_reverse_iterator", "_struct.unpack_iterator", "itertools.repeat"}, states = {"arrayiterator", "zip"};
    return both.count(n) || (hint ? hints : states).count(n);
}
template <Kind K> struct SeqIter : SeqIterBase {
    using SeqIterBase::SeqIterBase;
    bool next(V& o) override {
        if constexpr (K == K_LIST) { if (i >= L(v).size()) { i = SIZE_MAX; return false; } o = L(v)[i++]; } else if constexpr (K == K_TUPLE) { if (i >= T(v).size()) { i = SIZE_MAX; return false; } o = T(v)[i++]; }
        else if constexpr (K == K_STR) { if (i >= S(v).size()) { i = SIZE_MAX; return false; } o = chr_v(get_u8(S(v), i)); } else if constexpr (K == K_BYTES) { auto& s = v.as<BytesObj>()->s; if (i >= s.size()) { i = SIZE_MAX; return false; } o = V::Int((unsigned char)s[i++]); }
        else { auto r = v.as<RangeObj>(); if ((int64_t)i >= r->n) return false; o = V::Int(r->a + (int64_t)i++ * r->s); }
        return true;
    }
};
V iter(const V& v) {
    switch (v.kind()) {
        case K_LIST: return V(new SeqIter<K_LIST>(v, "list_iterator")); case K_TUPLE: return V(new SeqIter<K_TUPLE>(v, "tuple_iterator")); case K_RANGE: if (auto r = v.as<RangeObj>(); r->big()) return V(new LongRangeIter(r->A, r->N, r->C)); return V(new SeqIter<K_RANGE>(v, "range_iterator"));
        case K_STR: return V(new SeqIter<K_STR>(v, v.as<StrObj>()->ascii() ? "str_ascii_iterator" : "str_iterator")); case K_BYTES: return V(new SeqIter<K_BYTES>(v, v.as<BytesObj>()->mut ? "bytearray_iterator" : "bytes_iterator"));
        case K_DICT: return dict_iter(v, 0); case K_VIEW: return dict_iter(v.as<ViewObj>()->d, v.as<ViewObj>()->what);
        case K_DEQUE: return deque_iter(v, false);
        case K_SET: return V(new SetIter(v));
        case K_ITER: if (is_coro(v)) break; return v; case K_FILE: return v; case K_MEM: { V l = mem_values(v); if (!l.is(K_LIST)) raise(E_TypeError, "invalid indexing of 0-dim memory"); if (!v.as<MemObj>()->flat) raise(E_NotImplementedError, "multi-dimensional sub-views are not implemented"); return V(new SeqIter<K_LIST>(l, "memory_iterator")); }
        case K_INST: case K_CLASS: {
            static int nid = intern("__next__"), gid = intern("__getitem__"), iid = intern("__iter__"); if (const V* f = class_lookup(v, iid); f && f->none()) break; V r; if (user_dunder(v, "__iter__", r)) { if (r.is(K_ITER) || r.is(K_FILE) || class_lookup(r, nid)) return r; raise(E_TypeError, "iter() returned non-iterator of type '" + tname(r) + "'"); }
            const V& p = uw(v); if (&p != &v) return p.is(K_ITER) && class_lookup(v, nid) ? v : iter(p);
            if (class_lookup(v, gid)) return V(new ItemIter(v));
            break;
        }
        default: break;
    }
    raise(E_TypeError, "'" + tname(v) + "' object is not iterable");
}
static bool file_next(const V& f, V& out);
bool iter_next(const V& it, V& out) {
    if (it.is(K_ITER)) return it.as<IterObj>()->next(out);
    if (it.is(K_FILE)) return file_next(it, out);
    static int nid = intern("__next__"); const V* f = class_lookup(it, nid); if (!f) raise(E_TypeError, "'" + tname(it) + "' object is not an iterator");
    if (f->is(K_FUNC)) { V g = *f, r; try { Soft s; if (soft_call(s, g, Args{&it, 1, nullptr}, r, E_StopIteration)) { out = std::move(r); return true; } caught(s.ex, 0); return false; } catch (PyExc& e) { if (!exc_match(e.v, E_StopIteration)) throw; return false; } }
    try { V r = call_unbound(*f, it); out = r; return true; } catch (PyExc& e) { if (!exc_match(e.v, E_StopIteration)) throw; return false; }
}
std::vector<V> to_vec(const V& v) {
    if (v.is(K_LIST)) return L(v); if (v.is(K_TUPLE)) return T(v);
    std::vector<V> r; ForIter it(v); V x; while (it.next(x)) r.push_back(x); return r;
}
std::vector<V> star_vec(const V& v) {
    try { iter(v); } catch (PyExc& e) { if (exc_match(e.v, E_TypeError)) raise(E_TypeError, "Value after * must be an iterable, not " + tname(v)); throw; } return to_vec(v);
}
void unpack_to(V x, V* const* to, int n) {
    if (x.is(K_TUPLE) && (int)x.as<TupleObj>()->v.size() == n) { auto p = x.as<TupleObj>()->v.data(); bool mine = x.o->rc == 1; for (int i = 0; i < n; ++i) { V e = mine ? std::move(p[i]) : p[i]; *to[i] = std::move(e); } return; }
    auto r = unpack(x, n); for (int i = 0; i < n; ++i) *to[i] = std::move(r[i]);
}
// The tuple inside a named tuple and the like, when going through them is going through it.
static const V* plain_items(const V& v) { static const int it = intern("__iter__"); if (!v.is(K_INST)) return nullptr; auto i = v.as<InstObj>(); return i->payload.is(K_TUPLE) && !i->c()->lookup(it) ? &i->payload : nullptr; }
static void iter_of(const V& v, ForIter& it) {       // __iter__ is called once
    static const int id = intern("__iter__"), gi = intern("__getitem__"); try { it.start(v); } catch (PyExc& e) { if ((v.is(K_INST) || v.t != OBJ || v.is(K_CLASS)) && !class_lookup(v, id) && !class_lookup(v, gi) && exc_match(e.v, E_TypeError)) raise(E_TypeError, "cannot unpack non-iterable " + tname(v) + " object"); throw; }
}
std::vector<V> unpack(const V& v, int n) {
    if (v.is(K_TUPLE) && (int)T(v).size() == n) return T(v); if (v.is(K_LIST) && (int)L(v).size() == n) return L(v);
    if (const V* p = plain_items(v)) { if ((int)T(*p).size() == n) return T(*p); }
    std::vector<V> r; ForIter it; iter_of(v, it); V x; while ((int)r.size() <= n && it.next(x)) r.push_back(x);
    if ((int)r.size() > n) raise(E_ValueError, "too many values to unpack (expected " + std::to_string(n) + ")");
    if ((int)r.size() < n) raise(E_ValueError, "not enough values to unpack (expected " + std::to_string(n) + ", got " + std::to_string(r.size()) + ")");
    return r;
}
std::vector<V> unpack_star(const V& v, int b, int a) {
    std::vector<V> r; if (v.is(K_TUPLE) || v.is(K_LIST)) r = to_vec(v); else {
        ForIter it; iter_of(v, it); V x; while ((int)r.size() < b) if (it.next(x)) r.push_back(x); else raise(E_ValueError, "not enough values to unpack (expected at least " + std::to_string(a + b) + ", got " + std::to_string(r.size()) + ")");
        if (it.mode == 3) for (auto& y : to_vec(it.src)) r.push_back(y); else while (it.next(x)) r.push_back(x);
    }
    if ((int)r.size() < a + b) raise(E_ValueError, "not enough values to unpack (expected at least " + std::to_string(a + b) + ", got " + std::to_string(r.size()) + ")");
    std::vector<V> o(r.begin(), r.begin() + b); o.push_back(list(std::vector<V>(r.begin() + b, r.end() - a))); o.insert(o.end(), r.end() - a, r.end()); return o;
}

// ---------- generators ----------
void throw_here(const V& e0) { V e = e0.is(K_CLASS) ? new_exc(e0) : e0; if (cur_exc.t == OBJ) throw_exc(e); throw PyExc(e); }      // only what the generator itself is handling
void throw_in(const V& e) { throw PyExc(e.is(K_CLASS) ? new_exc(e) : e); }
static bool warn_(const char* cat, const std::string& text) {      // warnings.warn(); false: the program has not loaded that module
    static int wn = intern("warn"); V* m = modules().as<DictObj>()->get(str("warnings")); V f; if (!m || !try_getattr(*m, wn, f)) return false; callv(f, str(text), builtins()[cat]); return true;
}
static void never_awaited(const std::string& name, const char* what = "coroutine") {
    std::string t = std::string(what) + " '" + name + "' was never awaited"; std::optional<TbSaved> ts; if (tb_on) ts.emplace(); V keep = std::move(cur_exc); cur_exc = V();
    try { if (!warn_("RuntimeWarning", t)) std::fprintf(stderr, "<sys>:0: RuntimeWarning: %s\n", t.c_str()); } catch (PyExc& e) { unraisable(caught(e, 0), str(name)); }
    cur_exc = std::move(keep);
}
static void gen_named(const V& o, bool qual, const V& v);
struct GenObj; static GenObj* cur_gen = nullptr;      // the one that is running
// A chain of generators, each stopped in the `yield from` or `await` of the next, goes on from its last one: the others are left as they are.
// They only seem to be running when somebody looks: unfold() makes the state they would have.
struct Fold { GenObj *root, *now; int between; Fold* up; Frame* made = nullptr; };      // now: the last one; between: how many are left out
static Fold* folds = nullptr; static void unfold_(); static inline void unfold() { if (__builtin_expect(folds != nullptr, 0)) unfold_(); }
void genexpr_out(PyExc& e) {
    if (!e.v.as<InstObj>()->c()->subof(E_StopIteration.as<ClassObj>())) throw;
    caught(e, 0); V x = mkexc(E_RuntimeError, {str("generator raised StopIteration")}); vp::ex(x)->cause = vp::ex(x)->ctx = e.v; vp::ex(x)->hide = true; throw PyExc(x);
}
struct GenObj : IterObj {
    GenCo g; int kind, fn, first = 0, line = 0; bool started = false, done = false, running = false, awaitable; V result = V::Nil(), exc; const char* name; V names[2]; Obj* inner = nullptr; V func, code, origin;      // func: the function that made it; names: __name__ and __qualname__ given by the program; inner: what `yield from` or `await` is stopped in
    GenObj(GenCo c, const char* n, int k, int f) : g(c), kind(k), fn(f), awaitable(k == 2), name(n) { tname = k == 2 ? "coroutine" : "generator"; role = k == 2 ? 3 : 1; pr().sent = V::Nil(); gc_track(this); }
    GenCo::promise_type& pr() const { static GenCo::promise_type none; return g.h ? g.h.promise() : none; }
    void drop_frame() { unlink(); if (!g.h) return; auto h = g.h; g.h = nullptr; V keep = std::move(cur_exc); cur_exc = V(); h.destroy(); cur_exc = std::move(keep); }
    std::string shown() const { return names[1].set() ? to_str(names[1]) : fn ? function_names()[fn] : std::string(name); }
    void gc_visit(const Visitor& v) override { if (running) return; v(result); v(exc); v(names[0]); v(names[1]); v(func); v(code); if (g.h) { auto& p = g.h.promise(); v(p.cur); v(p.sent); v(p.thrown); v(p.ret); for (auto k = p.keep; k; k = k->up) k->visit(v); } }
    void gc_clear() override { if (running) return; done = true; inner = nullptr; drop_frame(); V r, e, f, c; std::swap(r, result); std::swap(e, exc); std::swap(f, func); std::swap(c, code); }
    bool finalize() {                              // for the collector, before it takes things apart; false: nothing ran
        if (done || running) return false; if (!started) { if (kind != 2) return false; never_awaited(shown()); done = true; return true; }
        if (plain) return false; plain = true; V self(static_cast<Obj*>(this)); try { close(); } catch (PyExc& e) { unraisable(caught(e, 0), self); } return true;
    }
    ~GenObj() override {
        if (kind == 2 && !started && !done) never_awaited(shown());
        if (started && !done && !plain) { ++rc; std::optional<TbSaved> ts; if (tb_on) ts.emplace(); try { close(); } catch (PyExc& e) { unraisable(caught(e, 0), V(static_cast<Obj*>(this))); } } drop_frame();
    }
    GenObj *sub = nullptr, *outer = nullptr, *last = nullptr; int steps = 0; bool pending = false; std::exception_ptr pending_ex;      // sub: inner, if a generator; outer: the one stopped in this; last: the end of the chain that starts here, `steps` away; pending: it ended, and outer does not know yet
    void unlink() { if (sub) { if (sub->outer == this) sub->outer = nullptr; sub = nullptr; } inner = nullptr; }
    void detach() { if (!outer) return; GenObj* o = outer; while (o->outer) o = o->outer; o->last = nullptr; outer = nullptr; }      // used by others than the one stopped in it
    static bool passes(GenObj* x) { GenObj* s = x->sub; return s && x->exc.t != OBJ && !x->pending && s->started && !s->done && !s->running && !s->pr().thrown.set(); }      // x would only hand the value on
    void find_last(GenObj* x, int n) { while (passes(x)) { GenObj* s = x->sub; if (s->outer != x) { s->detach(); s->outer = x; } s->last = nullptr; x = s; ++n; } last = n ? x : nullptr; steps = n; }
    GenObj* below = nullptr; Frame* at = nullptr;       // while it runs: the generator that called this one, and its own call
    bool plain = false;                            // no try, with or yield from: nothing in it can notice that it is closed
    const char* what() const { return kind == 2 ? "coroutine" : kind == 3 ? "async generator" : "generator"; }
    bool resume(V& out) {
        if (sub) unfold();
        if (running) raise(E_ValueError, std::string(kind == 2 ? "coroutine" : "generator") + " already executing");
        if (outer) detach();
        if (pending) { pending = false; if (pending_ex) std::rethrow_exception(std::exchange(pending_ex, nullptr)); return false; }
        auto& p = pr();
        if (done) { result = V::Nil(); if (kind == 2) { p.thrown = V(); raise(E_RuntimeError, "cannot reuse already awaited coroutine"); } if (p.thrown.set()) { V e = std::move(p.thrown); p.thrown = V(); throw_in(e); } return false; }
        if (!started && p.thrown.set()) { done = true; V e = std::move(p.thrown); p.thrown = V(); throw_in(e); }
        if (__builtin_expect(rec_depth >= rec_limit, 0)) { ++rec_depth; Frame::deep(); --rec_depth; }      // before anything changes
        if (sub && !p.thrown.set()) { if (!last) find_last(this, 0); if (last && rec_depth + steps < rec_limit) { bool r; if (run_last(r, out)) return r; } }
        last = nullptr; return run(out);
    }
    // Goes on from the end of the chain. false: it is this one's turn, with what became of the next in it
    bool run_last(bool& r, V& out) {
        GenObj* up = cur_gen; below = up; cur_gen = this; running = true; GenObj* x = last; int n = steps; V s = std::move(pr().sent); pr().sent = V::Nil(); bool over = false, traced = false;
        { ExcBase b{std::move(cur_exc), exc_base}; exc_base = &b; cur_exc = V(); { Frame fr(fn); at = &fr; int64_t depth = rec_depth; Fold f{this, x, n - 1, folds}; folds = &f;
            while (n) {
                rec_depth = depth + n - 1; if (__builtin_expect(rec_depth >= rec_limit, 0)) { x->pr().sent = std::move(s); break; }
                f.now = x; f.between = n - 1; cur_line = x->outer->line; x->pr().sent = std::move(s); s = V::Nil(); GenObj* o = x->outer; bool more = false; std::exception_ptr ex;
                try { more = x->run(out); } catch (...) { ex = std::current_exception(); }
                if (f.made) fold_again(f);
                if (more) { over = true; find_last(x, n); break; }
                x->pending = true; x->pending_ex = std::move(ex); x->outer = nullptr; x = o; --n;
            }
            folds = f.up; rec_depth = depth; at = nullptr; traced = tb_on; tb_on = over && traced; } tb_on = traced; cur_exc = std::move(b.exc); exc_base = b.up; }
        running = false; cur_gen = up; r = true; return over;
    }
    static void fold_again(Fold& f) { for (GenObj* y = f.now->outer; y && y != f.root; y = y->outer) { y->running = false; y->at = nullptr; } Frame::top = f.root->at; delete[] reinterpret_cast<char*>(f.made); f.made = nullptr; }
    bool run(V& out) {
        auto& p = pr(); started = running = true;
        GenObj* up = cur_gen; below = up; cur_gen = this; { ExcBase b{std::move(cur_exc), exc_base}; exc_base = &b; cur_exc = std::move(exc); exc = V(); { Frame fr(fn); at = &fr; cur_line = line; g.h.resume(); at = nullptr; line = cur_line; } exc = std::move(cur_exc); cur_exc = std::move(b.exc); exc_base = b.up; }
        running = false; cur_gen = up;
        if (g.h.done()) {
            done = true; inner = nullptr; exc = V();
            if (p.ex) {
                auto ex = p.ex; p.ex = nullptr;
                try { std::rethrow_exception(ex); }
                catch (PyExc& e) { for (const V* t : {&E_StopIteration, kind == 3 ? &E_StopAsyncIteration : &E_StopIteration}) if (e.v.as<InstObj>()->c()->subof(t->as<ClassObj>())) { caught(e, 0); V x = mkexc(E_RuntimeError, {str(std::string(what()) + " raised " + t->as<ClassObj>()->name)}); vp::ex(x)->cause = vp::ex(x)->ctx = e.v; vp::ex(x)->hide = true; throw PyExc(x); } throw; }
            }
            result = p.ret; return false;
        }
        out = p.cur; p.cur = V(); return true;
    }
    bool next(V& out) override { pr().sent = V::Nil(); return resume(out); }
    V send(const V& v) { if (!started && !done && !v.none()) raise(E_TypeError, std::string("can't send non-None value to a just-started ") + what()); pr().sent = v; V o; if (!resume(o)) stop(); return o; }
    V throw_(const V& t, const V& v = V()) {
        V e = t; if (t.is(K_CLASS) && t.as<ClassObj>()->is_exc) e = !v.set() || v.none() ? t : is_exc_inst(v) && v.as<InstObj>()->c()->subof(t.as<ClassObj>()) ? v : v.is(K_TUPLE) ? call(t, Args{T(v).data(), (int)T(v).size(), nullptr}) : callv(t, v); else if (is_exc_inst(t) && v.set() && !v.none()) raise(E_TypeError, "instance exception may not have a separate value");
        if (!is_exc_inst(e) && !(e.is(K_CLASS) && e.as<ClassObj>()->is_exc)) raise(E_TypeError, "exceptions must be classes or instances deriving from BaseException, not " + vp::tname(t));
        pr().thrown = e; V o; if (!resume(o)) stop(); return o; }
    [[noreturn]] void stop() { throw PyExc(mkexc(E_StopIteration, result.none() || !result.set() ? std::vector<V>{} : std::vector<V>{result})); }
    V close() { if (done) return V::Nil(); if (!started) { done = true; drop_frame(); return V::Nil(); } pr().thrown = callv(E_GeneratorExit); V o; bool y = false; try { y = resume(o); } catch (PyExc& e) { if (exc_match(e.v, E_GeneratorExit) || exc_match(e.v, E_StopIteration)) return V::Nil(); throw; } if (y) raise(E_RuntimeError, std::string(what()) + " ignored GeneratorExit"); return kind == 1 && result.set() ? result : V::Nil(); }
};
static int64_t origin_depth = 0; static V coro_origin();      // sys.set_coroutine_origin_tracking_depth()
static V agen_class;                               // async_generator of pylib/_asyncgen.py
V mkgen(GenCo g, const char* n, int kind, int fn, int line) { bool plain = kind & 8; kind &= 7; V r(new GenObj(g, n, kind, fn)); r.as<GenObj>()->plain = plain; r.as<GenObj>()->first = r.as<GenObj>()->line = line; if (kind == 2 && origin_depth) r.as<GenObj>()->origin = coro_origin(); return kind == 3 ? callv(agen_class, r, str(n)) : r; }
struct CoroIter : IterObj { V co; explicit CoroIter(const V& c) : co(c) { tname = "coroutine_wrapper"; role = 2; gc_track(this); } void gc_visit(const Visitor& g) override { g(co); } bool next(V& o) override { return co.as<IterObj>()->next(o); } };      // what coroutine.__await__() gives
static GenObj* as_gen(const V& v) { if (!v.is(K_ITER)) return nullptr; auto i = v.as<IterObj>(); return i->role & 1 ? static_cast<GenObj*>(i) : i->role == 2 ? as_gen(static_cast<CoroIter*>(i)->co) : nullptr; }
bool next_near(const V& next, const V& it, V& out, V& ex, int& line, int fn) {
    if (it.is(K_ITER) && !is_coro(it)) { if (iter_next(it, out)) return true; if (auto g = as_gen(it)) g->stop(); V r = it.as<IterObj>()->value(); return raise_near(mkexc(E_StopIteration, r.none() ? std::vector<V>{} : std::vector<V>{r}), ex, line, fn); }
    static const int nx = intern("__next__"); if (it.is(K_INST)) if (const V* p = class_lookup(it, nx); p && p->is(K_FUNC)) { V f = *p; return call_near(f, &it, 1, out, ex, line, fn); }
    out = call(next, Args{&it, 1, nullptr}); return true;
}
template <class F> static bool step_result(F f, V& out, V& res) {
    static int v = intern("value"); try { out = f(); return true; } catch (PyExc& e) { if (!exc_match(e.v, E_StopIteration)) throw; res = getattr(e.v, v); return false; }
}
static bool gen_step_(const V& it, const V& sent, V& exc, V& out, V& res);
bool gen_step(const V& it, const V& sent, V& exc, V& out, V& res) {
    GenObj* me = cur_gen; if (me) me->unlink(); if (!gen_step_(it, sent, exc, out, res)) return false; if (!me) return true;
    me->inner = it.o; if (GenObj* g = as_gen(it); g && g != me) { me->sub = g; if (!g->outer) { g->outer = me; g->last = nullptr; } } return true;
}
static void unfold_() {
    for (Fold* f = folds; f; f = f->up) if (!f->made && f->between > 0 && f->now->at) {
        Frame* a = f->made = reinterpret_cast<Frame*>(new char[sizeof(Frame) * f->between]); Frame* in = f->now->at; GenObj* x = f->now;
        for (int i = 0; i < f->between; ++i) { GenObj* y = x->outer; a[i].fn = y->fn; a[i].saved = y->outer->line; in->prev = &a[i]; in = &a[i]; x->below = y; y->running = true; y->at = &a[i]; x = y; }
        in->prev = f->root->at; x->below = f->root;
    }
}
template <class F> static bool chained(F f) {       // what an exception thrown into an inner generator becomes follows what this one is handling
    try { return f(); } catch (PyExc& x) { if (cur_exc.t != OBJ || cur_exc.o == x.v.o) throw; throw_exc(x.v); }
}
static bool gen_step_(const V& it, const V& sent, V& exc, V& out, V& res) {
    auto g = as_gen(it);
    if (exc.set()) {
        V e = std::move(exc), m; exc = V(); static int cid = intern("close"), tid = intern("throw");
        if (e.is(K_CLASS) ? e.as<ClassObj>()->subof(E_GeneratorExit.as<ClassObj>()) : exc_match(e, E_GeneratorExit)) { if (g) chained([&] { g->close(); return true; }); else if (!it.is(K_ITER)) { try { if (!try_getattr(it, cid, m)) m = V(); } catch (PyExc& x) { unraisable(caught(x, 0), it); m = V(); } if (m.set()) callv(m); } throw_in(e); }
        if (g) { g->pr().thrown = e; if (chained([&] { return g->resume(out); })) return true; res = g->result; return false; }
        if (it.is(K_ITER) || !find_attr(it, tid, m)) throw_in(e);
        return chained([&] { return step_result([&] { return callv(m, e); }, out, res); });
    }
    if (g) { g->pr().sent = sent; if (g->resume(out)) return true; res = g->result; return false; }
    res = V::Nil(); static int sid = intern("send"), nid = intern("__next__");
    if (!sent.none()) return step_result([&] { return callm(it, sid, sent); }, out, res);
    if (it.is(K_ITER)) { V hold = it; if (iter_next(it, out)) return true; res = it.as<IterObj>()->value(); return false; } if (it.is(K_FILE)) return iter_next(it, out);
    return step_result([&] { return callm(it, nid); }, out, res);
}
bool coro_step(const V& it, V& exc, V& out, V& res) {
    if (auto g = as_gen(it)) { if (exc.set()) { g->pr().thrown = exc; exc = V(); } else g->pr().sent = V::Nil(); if (g->resume(out)) return true; res = g->result; return false; }
    static int sid = intern("send"), tid = intern("throw"); V e = std::move(exc); exc = V(); return step_result([&] { return e.set() ? callm(it, tid, e) : callm(it, sid, V::Nil()); }, out, res);
}
V await_iter(const V& v) {
    if (auto g = as_gen(v)) if (g->awaitable) { if (g->kind == 2) { if (g->inner && !g->done) raise(E_RuntimeError, "coroutine is being awaited already"); } return v; }
    static int aw = intern("__await__"), nx = intern("__next__"); const V* f = v.is(K_INST) ? class_lookup(v, aw) : nullptr;
    if (!f) raise(E_TypeError, "object " + tname(v) + " can't be used in 'await' expression");
    V r = call_unbound(*f, v); if (is_coro(r)) raise(E_TypeError, "__await__() returned a coroutine");
    if (!r.is(K_ITER) && !class_lookup(r, nx)) raise(E_TypeError, "__await__() returned non-iterator of type '" + tname(r) + "'"); return r;
}
V yield_iter(const V& v, bool coro) { if (is_coro(v)) { if (coro) return await_iter(v); raise(E_TypeError, "cannot 'yield from' a coroutine object in a non-coroutine generator"); } return iter(v); }
struct AgenValue : Obj { V v; explicit AgenValue(const V& x) : Obj(K_ELLIPSIS), v(x) {} };
V agen_value(const V& v) { return V(new AgenValue(v)); }
static AgenValue* as_agen_value(const V& v) { return v.is(K_ELLIPSIS) ? dynamic_cast<AgenValue*>(v.o) : nullptr; }
V async_iter(const V& v) {
    static int ai = intern("__aiter__"), an = intern("__anext__"); const V* f = v.is(K_INST) ? class_lookup(v, ai) : nullptr;
    if (!f) raise(E_TypeError, "'async for' requires an object with __aiter__ method, got " + tname(v)); V r = call_unbound(*f, v);
    if (!r.is(K_INST) || !class_lookup(r, an)) raise(E_TypeError, "'async for' received an object from __aiter__ that does not implement __anext__: " + tname(r)); return r;
}
V async_next(const V& it) {
    static int an = intern("__anext__"); V r = callm(it, an); try { return await_iter(r); } catch (PyExc& e) { V c = caught(e, 0); V x = mkexc(E_TypeError, {str("'async for' received an invalid object from __anext__: " + tname(r))}); ex(x)->cause = c; ex(x)->ctx = c; ex(x)->hide = true; throw_exc(x); }
}
static const V& async_cm(const V& cm, int id) {
    const V* f = cm.is(K_INST) ? class_lookup(cm, id) : nullptr; static int en = intern("__aenter__");
    if (!f) raise(E_TypeError, "'" + tname(cm) + "' object does not support the asynchronous context manager protocol" + (id == en ? "" : " (missed __aexit__ method)")); return *f;
}
static V cm_awaitable(const V& r, const char* from) { static int aw = intern("__await__"); if (auto g = as_gen(r); !(g && g->awaitable) && !(r.is(K_INST) && class_lookup(r, aw))) raise(E_TypeError, std::string("'async with' received an object from ") + from + " that does not implement __await__: " + tname(r)); return await_iter(r); }
V async_enter(const V& cm) { static int en = intern("__aenter__"), ex = intern("__aexit__"); V f = async_cm(cm, en); async_cm(cm, ex); return cm_awaitable(call_unbound(f, cm), "__aenter__"); }
V async_exit(const V& cm, const V& t, const V& v, const V& tb) { static int ex = intern("__aexit__"); V f = async_cm(cm, ex); return cm_awaitable(call_unbound(f, cm, t, v, tb), "__aexit__"); }
static V gen_frame(GenObj* g); static V gen_code(GenObj* g);
static void gen_made(const V& r, FuncObj* f) {       // a call of f gave r: its names and its code are those of f
    static int own = intern("_g"), nm = intern("__name__"), qn = intern("__qualname__"); const V* v = r.is(K_INST) ? r.as<InstObj>()->attrs.get(own) : &r; auto g = v ? as_gen(*v) : nullptr; if (!g) return;
    g->func = V(f); for (int i = 0; i < 2; ++i) if (const V* p = f->of(i ? qn : nm).get(i ? qn : nm)) g->names[i] = *p;
}
static bool is_gen(const V& v) { return as_gen(v); }
static void gen_named(const V& o, bool qual, const V& v) { as_gen(o)->names[qual] = v; }
static bool gen_attr(const V& o, int id, V& out) {
    static int nm = intern("__name__"), qn = intern("__qualname__"), aw = intern("__await__"); static const int run[] = {intern("gi_running"), intern("cr_running")}, frame[] = {intern("gi_frame"), intern("cr_frame")}, inner[] = {intern("gi_yieldfrom"), intern("cr_await")};
    auto g = as_gen(o); if (!g) return false; int k = g->kind == 2; unfold();
    if (id == nm || id == qn) { if (g->names[id == qn].set()) { out = g->names[id == qn]; return true; } out = str(id == nm || !g->fn ? g->name : function_names()[g->fn]); return true; }
    static const int susp[] = {intern("gi_suspended"), intern("cr_suspended")}, code[] = {intern("gi_code"), intern("cr_code")}; if (id == susp[k]) { out = V::Bool(g->started && !g->done && !g->running); return true; } if (id == code[k]) { static int co = intern("__code__"); if (!g->code.set()) g->code = g->func.set() ? getattr(g->func, co) : gen_code(g); out = g->code; return true; } static int og = intern("cr_origin"); if (k && id == og) { out = g->origin.set() ? g->origin : V::Nil(); return true; }
    if (id == run[k]) { out = V::Bool(g->running); return true; } if (id == frame[k]) { out = g->done ? V::Nil() : gen_frame(g); return true; } if (id == inner[k]) { out = g->inner && !g->running && !g->done ? V(g->inner) : V::Nil(); return true; }
    if (id == aw && g->awaitable) { V self = o; out = V(new BoundObj(o, V(new NativeObj("__await__", [](const Args& a) -> V { return is_coro(a[0]) ? V(new CoroIter(a[0])) : a[0]; })))); return true; }
    return false;
}
// ---------- pattern matching helpers ----------
static ClassObj *abc_seq = nullptr, *abc_map = nullptr;      // collections.abc, once loaded
// What `match` takes the instances of a class for: 1 a sequence, 2 a mapping, 0 neither. The first class of the MRO that says so decides.
static int coll_of(ClassObj* c) {
    if (c->native == K_LIST && c->builtin) return 1; static std::unordered_map<ClassObj*, int> known; static int64_t ver = -1; static size_t regs = 0;
    if (ver != class_ver || regs != abc_registry.size()) { known.clear(); ver = class_ver; regs = abc_registry.size(); }
    if (auto it = known.find(c); it != known.end()) return it->second; int r = 0;
    for (auto k : c->mro) {
        if (k == C_list || k == C_tuple || k == C_range || k == C_deque || k == C_mem || k == abc_seq) r = 1; else if (k == C_dict || k == C_proxy || k == abc_map) r = 2;
        else if (!k->builtin) { for (auto& p : abc_registry) if (p.second == k) r = abc_seq && p.first->subof(abc_seq) ? 1 : abc_map && p.first->subof(abc_map) ? 2 : r; }
        if (r) break;
    }
    return known[c] = r;
}
bool is_seq(const V& v) { return v.is(K_LIST) || v.is(K_TUPLE) || (v.t == OBJ && coll_of(class_of(v)) == 1); }
bool is_map(const V& v) { return v.is(K_DICT) || (v.t == OBJ && coll_of(class_of(v)) == 2); }
bool map_get(const V& m, const V& k, V& out) { if (!uw(m).is(K_DICT)) { static int g = intern("get"); static V none = V(new Obj(K_ELLIPSIS)); V r = callm(m, g, k, none); if (is_same(r, none)) return false; out = r; return true; } V* p = uw(m).as<DictObj>()->get(k); if (p) out = *p; return p; }
V map_rest(const V& m, std::initializer_list<V> ks) { V d = dict(); merge_dict(d, m); for (auto& k : ks) d.as<DictObj>()->erase(k); return d; }
bool match_class(const V& s, const V& c) { if (!c.is(K_CLASS)) raise(E_TypeError, "called match pattern must be a class"); return isinstance(s, c); }
// The attribute names of the positional sub-patterns of `case c(...)`; None: the only one is the object itself.
V match_args(const V& c, int n) {
    static int id = intern("__match_args__"); V r; int64_t have = 0;
    if (try_getattr(c, id, r)) { if (!uw(r).is(K_TUPLE)) raise(E_TypeError, c.as<ClassObj>()->name + ".__match_args__ must be a tuple (got " + tname(r) + ")"); have = len(r); }
    else { static ClassObj* own[] = {C_bool, C_bytearray, C_bytes, C_dict, C_float, C_frozenset, C_int, C_list, C_set, C_str, C_tuple}; r = V::Nil(); for (auto k : c.as<ClassObj>()->mro) for (auto o : own) have |= k == o; }
    if (n > have) raise(E_TypeError, c.as<ClassObj>()->name + "() accepts " + std::to_string(have) + " positional sub-pattern" + (have == 1 ? "" : "s") + " (" + std::to_string(n) + " given)");
    return r;
}
[[noreturn]] static void match_twice(const V& c, const V& n) { raise(E_TypeError, c.as<ClassObj>()->name + "() got multiple sub-patterns for attribute " + repr(n)); }
bool match_arg(const V& s, const V& c, const V& names, int i, V& out) {
    if (names.none()) { out = s; return true; } V k = getitem(names, V::Int(i)); if (!uw(k).is(K_STR)) raise(E_TypeError, "__match_args__ elements must be strings (got " + tname(k) + ")");
    for (int j = 0; j < i; ++j) if (eq(getitem(names, V::Int(j)), k)) match_twice(c, k); return find_attr(s, id_of(k), out);
}
bool match_attr(const V& s, const V& c, const V& names, int npos, int id, V& out) { if (npos && !names.none()) for (int j = 0; j < npos; ++j) if (V k = getitem(names, V::Int(j)); eq(k, name_val(id))) match_twice(c, k); return find_attr(s, id, out); }
void match_same_key(const V& key, std::initializer_list<V> before) { for (auto& k : before) if (hash(k) == hash(key) && eq(k, key)) raise(E_ValueError, "mapping pattern checks duplicate key (" + repr(key) + ")"); }
static void same_size(DictObj* s, int64_t n) { if (s->live != n) raise(E_RuntimeError, "dict mutated during update"); }
void merge_dict(const V& d, const V& s0) {
    auto D = d.as<DictObj>(); static int kid = intern("keys"), iid = intern("__iter__"); const V& s = uw(s0); const V* own = s0.is(K_INST) ? s0.as<InstObj>()->c()->lookup(iid) : nullptr;
    if (s.is(K_DICT) && !(own && own->is(K_FUNC) && !line_in_c(own->as<FuncObj>()->fi->line))) {
        if (s.o == d.o) return; V keep = s; auto from = keep.as<DictObj>(); const int64_t n = from->live;
        for (size_t i = from->head; i < from->es.size(); ++i) if (from->es[i].k.set()) { DictObj::E e = from->es[i]; D->put(e.k, e.v, e.h()); same_size(from, n); }
        return;
    }
    V ks; if (find_attr(s0, kid, ks)) { ForIter it(callv(ks)); V k; while (it.next(k)) D->put(k, getitem(s0, k)); return; }
    ForIter it(s); V p; int64_t i = 0; while (it.next(p)) { std::vector<V> v; try { v = to_vec(p); } catch (PyExc& e) { if (not_iterable(e, p)) raise(E_TypeError, "cannot convert dictionary update sequence element #" + std::to_string(i) + " to a sequence"); throw; } if (v.size() != 2) raise(E_ValueError, "dictionary update sequence element #" + std::to_string(i) + " has length " + std::to_string(v.size()) + "; 2 is required"); D->put(v[0], v[1]); ++i; }
}
