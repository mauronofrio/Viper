// Type expressions: list[int] (types.GenericAlias) and int | str (types.UnionType).
static ClassObj *C_alias, *C_union;
static int ID_origin = intern("__origin__"), ID_targs = intern("__args__"), ID_tparams = intern("__parameters__"), ID_unpacked = intern("__unpacked__");
static ClassObj* generic_class(const V& v) { return v.is(K_INST) ? v.as<InstObj>()->c() : nullptr; }
static bool is_alias(const V& v) { auto c = generic_class(v); return c && c->subof(C_alias); }
static bool is_union(const V& v) { return generic_class(v) == C_union; }
static V attr_or(const V& o, int id) {             // the attribute, or an unset V
    static int sub = intern("__typing_subst__"), prep = intern("__typing_prepare_subst__"), un = intern("__typing_is_unpacked_typevartuple__"); V r;
    if ((id == sub || id == prep || id == un) && (is_alias(o) || is_union(o))) return r;
    try { return try_getattr(o, id, r) ? r : V(); } catch (PyExc& e) { if (!exc_match(e.v, E_AttributeError)) throw; return V(); }
}
static void add_new(std::vector<V>& v, const V& x) { for (auto& y : v) if (is_same(x, y) || eq(x, y)) return; v.push_back(x); }
static void type_params(const V& args, std::vector<V>& out) {      // the TypeVars in a tuple of arguments
    static int sub = intern("__typing_subst__");
    for (auto& t : to_vec(args)) {
        if (t.is(K_CLASS) || t.t != OBJ) continue; if (t.is(K_TUPLE) || t.is(K_LIST)) { type_params(t, out); continue; } if (!t.is(K_INST)) continue;
        if (attr_or(t, sub).set()) add_new(out, t); else { V p = attr_or(t, ID_tparams); if (p.is(K_TUPLE)) for (auto& x : T(p)) add_new(out, x); }
    }
}
static V params_of(const V& args) { std::vector<V> v; type_params(args, v); return tuple(v); }
static V make_alias(ClassObj* cls, const V& origin, const V& args0, bool star = false) {
    V args = args0.is(K_TUPLE) ? args0 : tuple({args0}); auto o = new InstObj; V r(o); o->cls = V(cls);
    o->attrs.put(ID_origin, origin); o->attrs.put(ID_targs, args); o->attrs.put(ID_tparams, params_of(args)); o->attrs.put(ID_unpacked, V::Bool(star)); return r;
}
V generic_alias(const V& origin, const V& args) { return make_alias(C_alias, origin, args); }
static std::string type_text(const V& p) {
    if (p.is(K_ELLIPSIS) && is_same(p, bi("Ellipsis"))) return "..."; if (p.is(K_CLASS) && p.as<ClassObj>() == C_none) return "None"; if (is_alias(p) || is_union(p)) return repr(p);
    if (p.is(K_LIST) || (p.is(K_TUPLE) && !T(p).empty())) { std::string s; for (auto& x : to_vec(p)) s += (s.empty() ? "" : ", ") + type_text(x); return p.is(K_LIST) ? "[" + s + "]" : "(" + s + ")"; }
    static int qn = intern("__qualname__"), md = intern("__module__"); if (attr_or(p, ID_origin).set() && attr_or(p, ID_targs).set()) return repr(p);
    V q = attr_or(p, qn), m = attr_or(p, md); if (!q.is(K_STR) || !m.is(K_STR)) return repr(p); return S(m) == "builtins" ? S(q) : S(m) + "." + S(q);
}
static bool unionable(const V& v) { return v.none() || v.is(K_CLASS) || is_alias(v) || is_union(v); }
V union_of(const V& a, const V& b) {
    std::vector<V> v; for (auto* x : {&a, &b}) if (is_union(*x)) for (auto& e : to_vec(getattr(*x, ID_targs))) add_new(v, e); else add_new(v, x->none() ? V(C_none) : *x);
    if (v.size() == 1) return v[0]; auto o = new InstObj; V r(o); o->cls = V(C_union); V t = tuple(v); o->attrs.put(ID_targs, t); o->attrs.put(ID_tparams, params_of(t)); return r;
}
static bool try_union(const V& a, const V& b, V& out) {
    if (!unionable(a) || !unionable(b) || (a.none() && b.none())) return false; static int oid = intern("__or__"), rid = intern("__ror__");
    if (a.is(K_CLASS) && a.as<ClassObj>()->meta.set() && class_lookup(a, oid)) return false; if (b.is(K_CLASS) && b.as<ClassObj>()->meta.set() && class_lookup(b, rid)) return false;
    out = union_of(a, b); return true;
}
static V substitute(const V& self, const V& item0) {       // list[T][int]
    static int sub = intern("__typing_subst__"), prep = intern("__typing_prepare_subst__"), isun = intern("__typing_is_unpacked_typevartuple__"), utup = intern("__typing_unpacked_tuple_args__"), it = intern("__iter__");
    std::vector<V> ps = to_vec(getattr(self, ID_tparams)); if (ps.empty()) raise(E_TypeError, repr(self) + " is not a generic class");
    std::vector<V> given; for (auto& x : item0.is(K_TUPLE) ? T(item0) : std::vector<V>{item0}) { V u = x.is(K_CLASS) || x.t != OBJ ? V() : attr_or(x, utup); if (u.is(K_TUPLE) && !(T(u).size() && T(u).back().is(K_ELLIPSIS))) for (auto& y : T(u)) given.push_back(y); else given.push_back(x); }
    V item = tuple(given); for (auto& p : ps) { V f = attr_or(p, prep); if (f.set() && !f.none()) { item = callv(f, self, item); if (!item.is(K_TUPLE)) item = tuple({item}); } }
    auto items = to_vec(item); if (items.size() != ps.size()) raise(E_TypeError, std::string("Too ") + (items.size() > ps.size() ? "many" : "few") + " arguments for " + repr(self) + "; actual " + std::to_string(items.size()) + ", expected " + std::to_string(ps.size()));
    auto index = [&](const V& x) { for (size_t i = 0; i < ps.size(); ++i) if (is_same(ps[i], x) || eq(ps[i], x)) return (int)i; return -1; };
    std::function<std::vector<V>(const V&)> walk_args = [&](const V& args) {
        std::vector<V> out;
        for (auto& a : to_vec(args)) {
            if (a.is(K_CLASS) || a.t != OBJ) { out.push_back(a); continue; } if (a.is(K_TUPLE)) { out.push_back(tuple(walk_args(a))); continue; } if (a.is(K_LIST)) { out.push_back(list(walk_args(a))); continue; }
            V un = attr_or(a, isun), f = attr_or(a, sub), r = a; bool star = un.set() && truth(un);
            if (f.set() && !f.none()) { int i = index(a); r = callv(f, items[i]); }
            else { V sp = attr_or(a, ID_tparams); if (sp.is(K_TUPLE) && !T(sp).empty()) { std::vector<V> v; for (auto& p : T(sp)) { int i = index(p); if (i < 0) { v.push_back(p); continue; } if (items[i].is(K_TUPLE) && class_lookup(p, it)) for (auto& y : T(items[i])) v.push_back(y); else v.push_back(items[i]); } r = getitem(a, tuple(v)); } }
            if (star && r.is(K_TUPLE)) for (auto& y : T(r)) out.push_back(y); else out.push_back(r);
        }
        return out;
    };
    return tuple(walk_args(getattr(self, ID_targs)));
}
static bool subscriptable(ClassObj* c) {            // of the classes without __class_getitem__
    if (c->builtin) return c == C_list || c == C_dict || c == C_tuple || c == C_set || c == C_frozenset || c == C_type || c == C_deque || c == C_proxy || c == C_gen || c == C_coro || c->name == "enumerate" || c->name == "chain" || c->name == "ContextVar" || c->name == "Pattern" || c->name == "Match";
    for (auto k : c->mro) if (k != C_object && k != C_type && !k->tp_name && (k->builtin ? subscriptable(k) : k->module.is(K_STR) && S(k->module) != main_name && S(k->module) != "collections.abc")) return true; return false;   // the library's own classes accept them
}
struct AliasIter : IterObj {                        // iter(tuple[int]): only *tuple[int]
    V a; explicit AliasIter(const V& x) : a(x) { tname = "generic_alias_iterator"; gc_track(this); } void gc_visit(const Visitor& g) override { g(a); }
    bool next(V& o) override { if (!a.set()) return false; auto i = a.as<InstObj>(); o = make_alias(i->c(), *i->attrs.get(ID_origin), *i->attrs.get(ID_targs), true); a = V(); return true; }
    V reduce() override { return again("iter", {a.set() ? a : tuple({})}); }
};
static V alias_new(ClassObj* c, const Args& a) { if (a.named()) raise(E_TypeError, "GenericAlias() takes no keyword arguments"); if (a.n != 2) raise(E_TypeError, "GenericAlias expected 2 arguments, got " + std::to_string(a.n)); return make_alias(c, a[0], a[1]); }
static void init_generic() {
    static V O(C_object); C_alias = mkcls("GenericAlias", {O}, K_NONOBJ, FN { return alias_new(C_alias, a); }); C_union = mkcls("UnionType", {O}, K_NONOBJ, FN { raise(E_TypeError, "cannot create 'types.UnionType' instances"); return V(); });
    C_alias->module = C_union->module = str("types"); ++class_ver;
    auto d = [](ClassObj* c, const char* n, NF f) { auto x = new NativeObj(n, f); x->meth = true; c->attrs.put(intern(n), V(x)); };
    { auto x = new NativeObj("__new__", FN { a.need(1, -1, "GenericAlias.__new__"); return alias_new(a[0].as<ClassObj>(), Args{a.a + 1, a.n - 1, a.kw}); }); C_alias->attrs.put(intern("__new__"), V(new WrapObj(K_STATICM, V(x)))); }
    d(C_alias, "__init__", FN { return V::Nil(); });
    NF rd = FN { if (truth(getattr(a[0], ID_unpacked))) return tuple({bi("next"), tuple({iter(make_alias(a[0].as<InstObj>()->c(), getattr(a[0], ID_origin), getattr(a[0], ID_targs)))})}); return tuple({class_of(a[0]) == C_alias ? V(C_alias) : type_of(a[0]), tuple({getattr(a[0], ID_origin), getattr(a[0], ID_targs)})}); }; d(C_alias, "__reduce__", rd); d(C_alias, "__reduce_ex__", FN { static int id = intern("__reduce__"); return call_unbound(*class_lookup(a[0], id), a[0]); });
    d(C_alias, "__repr__", FN { V g = getattr(a[0], ID_targs); std::string s; for (auto& x : to_vec(g)) s += (s.empty() ? "" : ", ") + type_text(x); if (s.empty()) s = "()"; return str((truth(getattr(a[0], ID_unpacked)) ? "*" : "") + type_text(getattr(a[0], ID_origin)) + "[" + s + "]"); });
    d(C_alias, "__call__", FN { static int oc = intern("__orig_class__"); V r = call(getattr(a[0], ID_origin), Args{a.a + 1, a.n - 1, a.kw}); if (r.is(K_INST)) try { setattr(r, oc, a[0]); } catch (PyExc& e) { if (!exc_match(e.v, E_AttributeError) && !exc_match(e.v, E_TypeError)) throw; } return r; });
    d(C_alias, "__eq__", FN { if (!is_alias(a[1])) return NotImplemented; return V::Bool(eq(getattr(a[0], ID_origin), getattr(a[1], ID_origin)) && eq(getattr(a[0], ID_targs), getattr(a[1], ID_targs)) && eq(getattr(a[0], ID_unpacked), getattr(a[1], ID_unpacked))); });
    d(C_alias, "__hash__", FN { return V::Int(hash(getattr(a[0], ID_origin)) ^ hash(getattr(a[0], ID_targs))); });
    d(C_alias, "__getitem__", FN { return make_alias(a[0].as<InstObj>()->c(), getattr(a[0], ID_origin), substitute(a[0], a[1]), truth(getattr(a[0], ID_unpacked))); });
    d(C_alias, "__dir__", FN {
        V l = callv(bi("dir"), getattr(a[0], ID_origin)); for (const char* n : {"__origin__", "__args__", "__parameters__", "__mro_entries__", "__reduce_ex__", "__reduce__", "__copy__", "__deepcopy__", "__unpacked__", "__typing_unpacked_tuple_args__", "__class__"}) if (!contains(l, str(n))) L(l).push_back(str(n)); return l; });
    d(C_alias, "__mro_entries__", FN { return tuple({getattr(a[0], ID_origin)}); });
    d(C_alias, "__instancecheck__", FN { raise(E_TypeError, "isinstance() argument 2 cannot be a parameterized generic"); return V(); });
    d(C_alias, "__subclasscheck__", FN { raise(E_TypeError, "issubclass() argument 2 cannot be a parameterized generic"); return V(); });
    d(C_alias, "__iter__", FN { return V(new AliasIter(a[0])); });
    d(C_alias, "__getattribute__", FN {                 // nearly all the names are those of the class it stands for
        static const std::unordered_set<int> own{intern("__class__"), ID_origin, ID_targs, ID_unpacked, ID_tparams, intern("__mro_entries__"), intern("__reduce_ex__"), intern("__reduce__")}, blocked{intern("__bases__"), intern("__copy__"), intern("__deepcopy__")}; static int ua = intern("__typing_unpacked_tuple_args__");
        int id = name_id(a[1]); auto i = a[0].as<InstObj>(); const V o = *i->attrs.get(ID_origin); if (id == ua) return truth(*i->attrs.get(ID_unpacked)) && o.is(K_CLASS) && o.as<ClassObj>() == C_tuple ? *i->attrs.get(ID_targs) : V::Nil();
        if (own.count(id)) { plain_get = true; return getattr(a[0], id); } if (blocked.count(id)) raise(E_AttributeError, "'" + type_text(a[0].is(K_INST) ? V(i->c()) : a[0]) + "' object has no attribute '" + name_str(id) + "'"); return getattr(o, id); });
    find_own_get(C_alias);
    d(C_union, "__repr__", FN { std::string s; for (auto& x : to_vec(getattr(a[0], ID_targs))) s += (s.empty() ? "" : " | ") + type_text(x); return str(s); });
    d(C_union, "__eq__", FN { if (!is_union(a[1])) return NotImplemented; auto x = to_vec(getattr(a[0], ID_targs)), y = to_vec(getattr(a[1], ID_targs)); if (x.size() != y.size()) return V::Bool(false); for (auto& p : x) { bool ok = false; for (auto& q : y) ok = ok || eq(p, q); if (!ok) return V::Bool(false); } return V::Bool(true); });
    d(C_union, "__hash__", FN { return V::Int(hash(callv(V(C_frozenset), getattr(a[0], ID_targs)))); });
    d(C_type, "__or__", FN { a.need(2, 2, "__or__"); return unionable(a[0]) && unionable(a[1]) ? union_of(a[0], a[1]) : bi("NotImplemented"); }); d(C_type, "__ror__", FN { a.need(2, 2, "__ror__"); return unionable(a[0]) && unionable(a[1]) ? union_of(a[1], a[0]) : bi("NotImplemented"); });
    d(C_union, "__getitem__", FN { V r; for (auto& x : to_vec(substitute(a[0], a[1]))) r = r.set() ? binop(OR, r, x) : x; return r; });
    d(C_union, "__instancecheck__", FN { for (auto& x : to_vec(getattr(a[0], ID_targs))) { if (is_alias(x)) raise(E_TypeError, "isinstance() argument 2 cannot be a parameterized generic"); if (isinstance(a[1], x)) return V::Bool(true); } return V::Bool(false); });
    d(C_union, "__subclasscheck__", FN { a.need(2, 2, "__subclasscheck__"); if (!a[1].is(K_CLASS)) raise(E_TypeError, "issubclass() arg 1 must be a class"); for (auto& x : to_vec(getattr(a[0], ID_targs))) { if (is_alias(x)) raise(E_TypeError, "issubclass() argument 2 cannot be a parameterized generic"); if (issubclass(a[1], x)) return V::Bool(true); } return V::Bool(false); });
}

// globals() and module.__dict__: a mapping over the module's variables, which stay C++ statics. Writes go to the module.
static int ID_mod = intern("_module");
static V mod_vars(const V& m) {                    // as a dict, in order of first appearance in the source
    V d = dict(); auto mo = m.as<ModuleObj>(); auto o = d.as<DictObj>(); static int nm = intern("__name__");
    if (!mo->ext.count(nm)) o->put(name_val(nm), str(mo->name)); for (int id : mo->order) if (mo->ext[id]->set()) o->put(name_val(id), *mo->ext[id]); for (auto& e : mo->attrs) o->put(name_val(e.id()), e.v);
    if (mo->attrs.has_dict()) for (auto& e : mo->attrs.d().as<DictObj>()->es) if (e.k.set()) o->put(e.k, e.v); return d;
}
static V mod_of(const V& d) { return *d.as<InstObj>()->attrs.get(ID_mod); }
V module_dict(const V& m) {
    static int home = intern("__dict__"); auto mo = m.as<ModuleObj>(); if (V* p = mo->attrs.get(home)) return *p; if (mo->vars.set()) return mo->vars;
    auto o = new InstObj; V r(o); o->cls = V(C_modict); o->attrs.put(ID_mod, m); return mo->vars = r;     // always the same one
}
V module_name(const V& m, int id) {                // a global the compiler has never seen assigned
    if (V* p = m.as<ModuleObj>()->attrs.get(id)) return *p; if (V b; builtin_now(id, b)) return b; unbound(name_str(id).c_str(), false);
}
V module_name(const V& m, int id, const V& builtin) {      // a submodule with the name of a built-in; never the package's __getattr__, which could import it
    auto mo = m.as<ModuleObj>(); if (V* p = mo->place(id); p && p->set()) return *p; if (V* p = mo->attrs.get(id)) return *p; return builtin;
}
static bool mod_find(const V& d, const V& k, V& out) {
    if (!uw(k).is(K_STR)) return false; auto mo = mod_of(d).as<ModuleObj>(); int id = id_of(k); auto it = mo->ext.find(id); static int nm = intern("__name__");
    if (it != mo->ext.end() && it->second->set()) { out = *it->second; return true; } if (V* p = mo->attrs.get(id)) { out = *p; return true; } if (id == nm) { out = str(mo->name); return true; } return false;
}
static bool mod_erase(const V& m, const V& k) { auto mo = m.as<ModuleObj>(); int id = id_of(k); if (mo->name == "builtins") builtin_changed(id, V()); auto it = mo->ext.find(id); if (it != mo->ext.end() && it->second->set()) { *it->second = V(); return true; } return mo->attrs.erase(id); }
static void init_modict() {
    static V O(C_object); C_modict = mkcls("dict", {O}, K_NONOBJ, FN { raise(E_TypeError, "cannot create a module's dictionary"); return V(); }); ++class_ver;
    auto d = [](const char* n, NF f) { auto x = new NativeObj(n, f); x->meth = true; C_modict->attrs.put(intern(n), V(x)); };
    d("__getitem__", FN { V r; if (!mod_find(a[0], a[1], r)) raise_key(a[1]); return r; });
    d("__setitem__", FN { if (!uw(a[1]).is(K_STR)) raise(E_NotImplementedError, "Viper: the names in globals() must be strings"); setattr(mod_of(a[0]), id_of(a[1]), a[2]); return V::Nil(); });
    d("__delitem__", FN { if (!uw(a[1]).is(K_STR) || !mod_erase(mod_of(a[0]), a[1])) raise_key(a[1]); return V::Nil(); });
    d("__contains__", FN { V r; return V::Bool(mod_find(a[0], a[1], r)); });
    d("__iter__", FN { return iter(mod_vars(mod_of(a[0]))); });
    d("__len__", FN { return V::Int(len(mod_vars(mod_of(a[0])))); });
    d("__repr__", FN { return str(repr(mod_vars(mod_of(a[0])))); });
    d("__eq__", FN { V m = mod_of(a[0]); if (a[1].is(K_INST) && a[1].as<InstObj>()->c() == C_modict) return V::Bool(is_same(m, mod_of(a[1]))); return V::Bool(eq(mod_vars(m), a[1])); });
    d("__or__", FN { return binop(OR, mod_vars(mod_of(a[0])), a[1]); }); d("__ror__", FN { return binop(OR, a[1], mod_vars(mod_of(a[0]))); });
#define SNAP(n) d(n, FN { static int id = intern(n); return callm(mod_vars(mod_of(a[0])), id); });
    SNAP("keys") SNAP("values") SNAP("items") SNAP("copy")
#undef SNAP
    d("get", FN { a.need(2, 3, "get"); V r; return mod_find(a[0], a[1], r) ? r : a.n > 2 ? a[2] : V::Nil(); });
    d("pop", FN { a.need(2, 3, "pop"); V r; if (mod_find(a[0], a[1], r)) { mod_erase(mod_of(a[0]), a[1]); return r; } if (a.n > 2) return a[2]; raise_key(a[1]); return V(); });
    d("setdefault", FN { a.need(2, 3, "setdefault"); V r; if (mod_find(a[0], a[1], r)) return r; r = a.n > 2 ? a[2] : V::Nil(); setattr(mod_of(a[0]), id_of(a[1]), r); return r; });
    d("update", FN { static int up = intern("update"); V n = dict(); V f = getattr(n, up); call(f, Args{a.a + 1, a.n - 1, a.kw}); V m = mod_of(a[0]); for (auto& e : n.as<DictObj>()->es) if (e.k.set()) setattr(m, id_of(e.k), e.v); return V::Nil(); });
}

// ---------- mappingproxy: the read-only view of a mapping ----------
static V proxy_other(const V& v) { return is_proxy(v) ? proxy_map(v) : v; }
// A name of a class of the program, without making a dictionary of all its names: 1 found, 0 not there, -1 not such a case.
static int proxy_name(const V& p, const V& k, V& out) {
    const V& c = *p.as<InstObj>()->attrs.get(proxied()); if (!c.is(K_CLASS) || c.as<ClassObj>()->builtin || !k.is(K_STR) || c.as<ClassObj>()->attrs.has_dict()) return -1;
    static int di = intern("__dict__"), wk = intern("__weakref__"); int id = name_id(k); const V* f = c.as<ClassObj>()->attrs.get(id); if (!f) return id == di || id == wk ? -1 : 0; out = *f; return 1;
}
static void init_proxy() {
    static V O(C_object); C_proxy = mkcls("mappingproxy", {O}, K_NONOBJ, FN {
        V m; clinic(a, "mappingproxy", {"mapping"}, 1, &m); static int gi = intern("__getitem__"); V g; const V& u = uw(m);
        if (u.is(K_LIST) || u.is(K_TUPLE) || !try_getattr(type_of(m), gi, g)) raise(E_TypeError, "mappingproxy() argument must be a mapping, not " + tname_none(m)); return proxy(m); });
    ++class_ver; C_proxy->slotted = true;
    auto d = [](const char* n, NF f) { auto x = new NativeObj(n, f); x->meth = true; C_proxy->attrs.put(intern(n), V(x)); };
    d("__getitem__", FN { V r; int f = proxy_name(a[0], a[1], r); if (!f) raise_key(a[1]); return f > 0 ? r : getitem(proxy_map(a[0]), a[1]); }); d("__contains__", FN { V r; int f = proxy_name(a[0], a[1], r); return V::Bool(f < 0 ? contains(proxy_map(a[0]), a[1]) : f > 0); });
    d("__iter__", FN { return iter(proxy_map(a[0])); }); d("__len__", FN { return V::Int(len(proxy_map(a[0]))); });
    d("__reversed__", FN { static int id = intern("__reversed__"); return callm(proxy_map(a[0]), id); }); d("__hash__", FN { return V::Int(hash(proxy_map(a[0]))); });
    d("__repr__", FN { return str("mappingproxy(" + repr(proxy_map(a[0])) + ")"); }); d("__str__", FN { return str(to_str(proxy_map(a[0]))); });
#define CMP(n, op) d(n, FN { return compare(op, proxy_map(a[0]), a[1]); });
    CMP("__eq__", EQ) CMP("__ne__", NE) CMP("__lt__", LT) CMP("__le__", LE) CMP("__gt__", GT) CMP("__ge__", GE)
#undef CMP
    d("__or__", FN { return binop(OR, proxy_other(a[0]), proxy_other(a[1])); }); d("__ror__", FN { return binop(OR, proxy_other(a[1]), proxy_other(a[0])); });
    d("__ior__", FN { raise(E_TypeError, "'|=' is not supported by mappingproxy; use '|' instead"); return V(); });
    d("get", FN { Args{a.a + 1, a.n - 1, a.kw}.take(1, 2, "get"); V r; if (int f = proxy_name(a[0], a[1], r); f >= 0) return f ? r : a.n > 2 ? a[2] : V::Nil(); static int id = intern("get"); return callm(proxy_map(a[0]), id, a[1], a.n > 2 ? a[2] : V::Nil()); });
#define PASS(n) d(n, FN { args_none(a, n); static int id = intern(n); return callm(proxy_map(a[0]), id); });
    PASS("keys") PASS("values") PASS("items") PASS("copy")
#undef PASS
}
