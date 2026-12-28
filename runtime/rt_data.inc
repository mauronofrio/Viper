// The methods that dataclasses generates, without generating code. pylib/_dataclass.py calls dc_fn to build them.
struct DcField { int id; int mode; size_t arg; V val; Site get, set; };      // mode: 0 argument, 1 argument or factory, 2 factory, 3 constant
static V dc_name(const V& cls, const char* n) { return str(to_str(getattr(cls, intern("__qualname__"))) + "." + n); }
static V dc_fn(const V& cls, const char* n, std::vector<int> params, int npos, std::vector<V> defs, std::vector<V> kwdefs, Body b) {
    auto names = new std::vector<int>(std::move(params)); static int md = intern("__module__"); V m; if (!try_getattr(cls, md, m) || !m.is(K_STR)) m = str("");
    auto fi = new FuncInfo{name_str(intern(n)).c_str(), names->data(), npos, 0, (int)names->size() - npos, false, false, 0, name_str(intern(S(dc_name(cls, n)))).c_str(), name_str(intern(S(m))).c_str(), 0};     // lives as long as the class
    return mkfunc(fi, std::move(b), std::move(defs), std::move(kwdefs));
}
typedef std::shared_ptr<std::vector<DcField>> DcFields;
static DcFields dc_fields(const V& names) { auto f = std::make_shared<std::vector<DcField>>(); for (auto& x : to_vec(names)) f->push_back(DcField{id_of(x), 0, 0, V(), {}, {}}); return f; }
static bool same_class(const V& a, const V& b) { return class_of(a) == class_of(b); }
// (class, name of self, positional names, keyword names, defaults, keyword defaults (MISSING where none), MISSING, plan, frozen, names given to __post_init__ or None, marker)
static V dc_init(const Args& a) {
    std::vector<int> ps{id_of(a[1])}; for (auto& x : to_vec(a[2])) ps.push_back(id_of(x)); int npos = (int)ps.size(); for (auto& x : to_vec(a[3])) ps.push_back(id_of(x));
    auto index = [&](const V& n) { return (size_t)(std::find(ps.begin() + 1, ps.end(), id_of(n)) - ps.begin()); };
    std::vector<V> kd = to_vec(a[5]); for (auto& x : kd) if (is_same(x, a[6])) x = V();
    auto f = std::make_shared<std::vector<DcField>>(); for (auto& p : to_vec(a[7])) { auto& t = T(p); int mode = (int)index_of(t[1]); f->push_back(DcField{id_of(t[0]), mode, mode < 2 ? index(t[0]) : 0, t[2], {}, {}}); }
    bool frozen = truth(a[8]), post = !a[9].none(); std::vector<size_t> pa; if (post) for (auto& x : to_vec(a[9])) pa.push_back(index(x)); V mark = a[10];
    return dc_fn(a[0], "__init__", ps, npos, to_vec(a[4]), kd, [f, frozen, post, pa, mark](const V* v) {
        const V& self = v[0];
        for (auto& e : *f) {
            V x = e.mode == 0 ? v[e.arg] : e.mode == 1 ? (is_same(v[e.arg], mark) ? callv(e.val) : v[e.arg]) : e.mode == 2 ? callv(e.val) : e.val;
            if (frozen) raw_setattr(self, e.id, x); else setattr(self, e.id, x, e.set);
        }
        if (post) { static int pi = intern("__post_init__"); std::vector<V> b; for (size_t i : pa) b.push_back(v[i]); V m = getattr(self, pi); call(m, Args{b.data(), (int)b.size(), nullptr}); }
        return V::Nil(); });
}
static V dc_repr(const Args& a) { auto f = dc_fields(a[1]); return dc_fn(a[0], "__repr__", {intern("self")}, 1, {}, {}, [f](const V* v) {
    struct Busy { std::vector<Obj*>& s; bool again; Busy(Obj* o) : s(st()), again(std::find(s.begin(), s.end(), o) != s.end()) { s.push_back(o); } ~Busy() { s.pop_back(); } static std::vector<Obj*>& st() { static std::vector<Obj*> x; return x; } } g(v[0].o);
    if (g.again) return str("..."); std::string s = to_str(getattr(type_of(v[0]), intern("__qualname__"))) + "("; bool first = true; for (auto& e : *f) { if (!first) s += ", "; first = false; s += name_str(e.id) + "=" + repr(getattr(v[0], e.id, e.get)); } return str(s + ")"); }); }
static V dc_eq(const Args& a) { auto f = dc_fields(a[1]); return dc_fn(a[0], "__eq__", {intern("self"), intern("other")}, 2, {}, {}, [f](const V* v) {
    if (is_same(v[0], v[1])) return V::Bool(true); if (!same_class(v[0], v[1])) return NotImplemented; V r = V::Bool(true);
    for (auto& e : *f) { r = compare(EQ, getattr(v[0], e.id, e.get), getattr(v[1], e.id, e.set)); if (!truth(r)) return r; } return r; }); }
static V dc_order(const Args& a) {
    auto f = dc_fields(a[1]); static const char* N[] = {"__lt__", "__le__", "__gt__", "__ge__"}; static const Cmp C[] = {LT, LE, GT, GE}; int k = (int)index_of(a[2]);
    return dc_fn(a[0], N[k], {intern("self"), intern("other")}, 2, {}, {}, [f, k](const V* v) { if (!same_class(v[0], v[1])) return NotImplemented; std::vector<V> x, y; for (auto& e : *f) { x.push_back(getattr(v[0], e.id, e.get)); y.push_back(getattr(v[1], e.id, e.set)); } return compare(C[k], tuple(std::move(x)), tuple(std::move(y))); });
}
static V dc_hash(const Args& a) { auto f = dc_fields(a[1]); return dc_fn(a[0], "__hash__", {intern("self")}, 1, {}, {}, [f](const V* v) { std::vector<V> x; for (auto& e : *f) x.push_back(getattr(v[0], e.id, e.get)); return V::Int(hash(tuple(std::move(x)))); }); }
static V dc_frozen(const Args& a) {
    auto f = dc_fields(a[1]); bool del = truth(a[2]); V cls = a[0], err = a[3]; auto ps = std::vector<int>{intern("self"), intern("name")}; if (!del) ps.push_back(intern("value")); int n = (int)ps.size(); Obj* c = cls.o;      // the class owns this function
    return dc_fn(cls, del ? "__delattr__" : "__setattr__", ps, n, {}, {}, [f, del, c, err](const V* v) {
        int id = id_of(v[1]); bool own = type_of(v[0]).o == c; for (auto& e : *f) own = own || e.id == id; if (own) throw_exc(mkexc(err, {str(std::string("cannot ") + (del ? "delete" : "assign to") + " field " + repr(v[1]))}));
        V s = getattr(super_(V(c), v[0]), intern(del ? "__delattr__" : "__setattr__")); return del ? callv(s, v[1]) : callv(s, v[1], v[2]); });
}
