// The special methods of built-in values, called by name: (5).__add__(3), dict.__getitem__(d, k), super().__setitem__(k, v).
#include "rt_names.inc"
static void slot_args(const Args& a, int n) { if (a.n - 1 != n) raise(E_TypeError, "expected " + std::to_string(n) + " argument" + (n == 1 ? "" : "s") + ", got " + std::to_string(a.n - 1)); }
static void slot_args_(const Args& a, int n) { if (a.n - 1 != n) raise(E_TypeError, " expected " + std::to_string(n) + " argument" + (n == 1 ? "" : "s") + ", got " + std::to_string(a.n - 1)); }        // the wrappers that parse their arguments themselves have this space
static bool int_like(const V& v) { return v.t == INT || v.t == BOOL || v.is(K_BIG); }
static bool operand_ok(const V& x, const V& y) {         // otherwise the method returns NotImplemented
    if (x.is(K_CPLX)) return y.is(K_CPLX) || is_num(y);
    if (int_like(x)) return int_like(y); if (x.t == FLOAT) return y.t == FLOAT || int_like(y);
    if (x.is(K_VIEW)) return x.as<ViewObj>()->what != 1 && (y.is(K_VIEW) ? y.as<ViewObj>()->what != 1 : y.is(K_SET)); return x.kind() == y.kind();
}
template <Op op, bool rev> static V slot_op(const Args& a) {
    if (op == MUL && (is_seqk(uw(a[0])) || uw(a[0]).is(K_DEQUE))) slot_args_(a, 1); slot_args(a, 1); const V &x = uw(a[0]), &y = uw(a[1]); bool seq = x.is(K_STR) || x.is(K_BYTES) || x.is(K_LIST) || x.is(K_TUPLE) || x.is(K_DEQUE);
    if (x.is(K_VIEW) && x.as<ViewObj>()->what != 1 && (op == AND || op == OR || op == SUB || op == XOR) && !y.is(K_SET) && !y.is(K_VIEW)) { V z = mkset(iter(y), false); return rev ? binop(op, z, x) : binop(op, x, z); }      // the other side is anything iterable
    if (seq && op == MUL) return binop(MUL, x, V::Int(index_of(a[1])));
    if (x.is(K_BYTES) && op == ADD && !rev && !is_buffer(a[1])) raise(E_TypeError, "can't concat " + tname(a[1]) + " to " + tname(x));
    if (x.is(K_DEQUE) && op == ADD && !rev && !y.is(K_DEQUE)) raise(E_TypeError, "can only concatenate deque (not \"" + tname(a[1]) + "\") to deque");
    if (seq && rev) return x.kind() == y.kind() ? binop(op, y, x) : NotImplemented; if (!seq && !operand_ok(x, y)) return NotImplemented; return rev ? binop(op, y, x) : binop(op, x, y);
}
template <bool rev> static V slot_pow(const Args& a) {
    if (a.n < 2 || a.n > 3) raise(E_TypeError, std::string(" expected at ") + (a.n < 2 ? "least 1 argument, got 0" : "most 2 arguments, got " + std::to_string(a.n - 1))); const V &x = uw(a[0]), &y = uw(a[1]); if (x.t == FLOAT && a.n == 3 && !a[2].none()) raise(E_TypeError, "pow() 3rd argument not allowed unless all arguments are integers"); if (!operand_ok(x, y)) return NotImplemented; if (a.n == 2 || a[2].none()) return rev ? binop(POW, y, x) : binop(POW, x, y);
    const V& z = uw(a[2]); if (int_like(x) && !int_like(z)) return NotImplemented; static V p = bi("pow"); return rev ? callv(p, y, x, z) : callv(p, x, y, z);
}
template <int c> static V slot_cmp(const Args& a) {
    slot_args(a, 1); if (a[0].none()) return c < 2 && a[1].none() ? V::Bool(c == 0) : NotImplemented; const V &x = uw(a[0]), &y = uw(a[1]); if (!operand_ok(x, y) || (x.is(K_BYTES) && !x.as<BytesObj>()->mut && (a[1].is(K_MEM) || y.as<BytesObj>()->mut)) || (c > 1 && (x.is(K_DICT) || x.is(K_RANGE) || x.is(K_CPLX)))) return NotImplemented;
    return V::Bool(c == 0 ? eq(x, y) : c == 1 ? !eq(x, y) : c == 2 ? lt(x, y) : c == 3 ? le(x, y) : c == 4 ? lt(y, x) : le(y, x));
}
static std::unordered_map<std::string, std::vector<int>>& builtin_names() {
    static std::unordered_map<std::string, std::vector<int>> m; if (m.empty()) for (auto& p : BUILTIN_NAMES) { auto& v = m[p.first]; std::string s = p.second; size_t i = 0; while (i < s.size()) { size_t j = std::min(s.find(' ', i), s.size()); v.push_back(intern(s.substr(i, j - i))); i = j + 1; } } return m;
}
static bool defines(const char* type, int id) { auto& v = builtin_names()[type]; return std::find(v.begin(), v.end(), id) != v.end(); }
// The same of a class of the language, which always stays: asked again and again for the same few names.
static bool defines(ClassObj* c, int id) {
    static struct { ClassObj* c; int id; bool yes; } known[256]; auto& k = known[((uintptr_t)c >> 5 ^ (uintptr_t)id * 7) & 255];
    if (k.c != c || k.id != id) k = {c, id, defines(c->name.c_str(), id)}; return k.yes;
}
static bool has_builtin_name(ClassObj* c, int id) { for (auto k : c->mro) if (k->builtin && k != C_object && defines(k, id)) return true; return false; }
static void init_dunders() {
    auto all = [](std::initializer_list<Kind> ks, const char* n, NF f) { for (Kind k : ks) reg(k, n, f); };
    const std::initializer_list<Kind> NUM = {K_NONOBJ, K_BIG, K_CPLX}, VAL = {K_NONOBJ, K_BIG, K_STR, K_BYTES, K_LIST, K_TUPLE, K_DICT, K_SET, K_RANGE, K_VIEW, K_SLICE, K_CPLX, K_DEQUE}, BOX = {K_STR, K_BYTES, K_LIST, K_TUPLE, K_DICT, K_SET, K_RANGE, K_VIEW, K_DEQUE};
    all(BOX, "__len__", FN { slot_args(a, 0); return V::Int(len(uw(a[0]))); }); all(BOX, "__iter__", FN { slot_args(a, 0); return iter(uw(a[0])); }); all({K_ITER, K_FILE}, "__iter__", FN { return iter(uw(a[0])); });
    all(BOX, "__contains__", FN { const V& b = uw(a[0]); if (b.is(K_DICT) || b.is(K_SET)) args_one(a, "__contains__"); slot_args(a, 1); return V::Bool(contains(uw(a[0]), a[1])); }); all({K_STR, K_BYTES, K_LIST, K_TUPLE, K_RANGE, K_DEQUE}, "__getitem__", FN { if (uw(a[0]).is(K_LIST)) args_one(a, "__getitem__"); slot_args(a, 1); return getitem(uw(a[0]), a[1]); });
    reg(K_DICT, "__getitem__", FN { args_one(a, "__getitem__"); const V& d = uw(a[0]); if (a[0].is(K_INST) && !contains(d, a[1])) { static int id = intern("__missing__"); if (const V* f = class_lookup(a[0], id)) return call_unbound(*f, a[0], a[1]); } return getitem(d, a[1]); });
    all({K_LIST, K_DICT, K_BYTES, K_DEQUE}, "__setitem__", FN { slot_args_(a, 2); setitem(uw(a[0]), a[1], a[2]); return V::Nil(); }); all({K_LIST, K_DICT, K_BYTES, K_DEQUE}, "__delitem__", FN { slot_args(a, 1); delitem(uw(a[0]), a[1]); return V::Nil(); });
    reg(K_MEM, "__len__", FN { slot_args(a, 0); return V::Int(mem_len(a[0])); }); reg(K_MEM, "__iter__", FN { slot_args(a, 0); return iter(a[0]); }); reg(K_MEM, "__getitem__", FN { slot_args(a, 1); return mem_get(a[0], a[1]); }); reg(K_MEM, "__setitem__", FN { slot_args_(a, 2); mem_set(a[0], a[1], a[2]); return V::Nil(); });
    reg(K_MEM, "__delitem__", FN { slot_args(a, 1); delitem(a[0], a[1]); return V::Nil(); }); reg(K_MEM, "__hash__", FN { slot_args(a, 0); return V::Int(hash(a[0])); }); reg(K_MEM, "__repr__", FN { slot_args(a, 0); return str(repr(a[0])); });
    reg(K_MEM, "__eq__", FN { slot_args(a, 1); V y = mem_of(a[1]); return y.set() ? V::Bool(mem_equal(a[0], y)) : NotImplemented; }); reg(K_MEM, "__ne__", FN { slot_args(a, 1); V y = mem_of(a[1]); return y.set() ? V::Bool(!mem_equal(a[0], y)) : NotImplemented; }); for (auto n : {"__lt__", "__le__", "__gt__", "__ge__"}) reg(K_MEM, n, FN { slot_args(a, 1); return NotImplemented; });
    reg(K_MEM, "__str__", FN { slot_args(a, 0); return str(repr(a[0])); }); reg(K_MEM, "__format__", FN { args_one(a, "__format__"); if (!uw(a[1]).is(K_STR)) raise(E_TypeError, "__format__() argument must be str, not " + tname_none(a[1])); if (!S(uw(a[1])).empty()) raise(E_TypeError, "unsupported format string passed to memoryview.__format__"); return str(repr(a[0])); });
    all({K_MEM, K_BYTES}, "__buffer__", FN { slot_args(a, 1); if (!is_int(a[1])) raise(E_TypeError, "'" + tname(a[1]) + "' object cannot be interpreted as an integer"); return mem_new(Args{a.a, 1, nullptr}); }); all({K_MEM, K_BYTES}, "__release_buffer__", FN { slot_args(a, 1); if (!a[1].is(K_MEM)) raise(E_TypeError, "expected a memoryview object"); a[1].as<MemObj>()->release(); return V::Nil(); });
    all({K_LIST, K_TUPLE, K_DICT, K_RANGE, K_VIEW}, "__reversed__", FN { args_none(a, "__reversed__"); static V r = bi("reversed"); return callv(r, uw(a[0])); });
    all(VAL, "__repr__", FN { slot_args(a, 0); return str(repr(uw(a[0]))); }); all(VAL, "__str__", FN { slot_args(a, 0); return uw(a[0]).is(K_STR) ? uw(a[0]) : str(repr(a[0])); }); all(VAL, "__hash__", FN { slot_args(a, 0); return V::Int(hash(uw(a[0]))); });
    all(VAL, "__format__", FN { if (a.n != 2) raise(E_TypeError, (uw(a[0]).is(K_DEQUE) ? "deque" : tname(uw(a[0]))) + ".__format__() takes exactly one argument (" + std::to_string(a.n - 1) + " given)"); if (!uw(a[1]).is(K_STR)) raise(E_TypeError, "__format__() argument must be str, not " + tname_none(a[1])); if (uw(a[0]).is(K_DEQUE) && !S(uw(a[1])).empty()) raise(E_TypeError, "unsupported format string passed to collections.deque.__format__"); return S(uw(a[1])).empty() ? str_v(a[0]) : str(format(uw(a[0]), S(uw(a[1])))); });
    all(VAL, "__eq__", slot_cmp<0>); all(VAL, "__ne__", slot_cmp<1>); all(VAL, "__lt__", slot_cmp<2>); all(VAL, "__le__", slot_cmp<3>); all(VAL, "__gt__", slot_cmp<4>); all(VAL, "__ge__", slot_cmp<5>);
#define DOP(n, op) all(VAL, "__" n "__", slot_op<op, false>); all(VAL, "__r" n "__", slot_op<op, true>)
    reg(K_DEQUE, "__getitem__", FN { slot_args(a, 1); return DQ(a[0])->at(deque_index(uw(a[0]), a[1], "deque index out of range", true)); }); reg(K_DEQUE, "__setitem__", FN { slot_args_(a, 2); DQ(a[0])->at(deque_index(uw(a[0]), a[1], "deque index out of range", true)) = a[2]; return V::Nil(); });
    reg(K_DEQUE, "__delitem__", FN { slot_args(a, 1); deque_del(uw(a[0]), V::Int(deque_index(uw(a[0]), a[1], "deque index out of range", true))); return V::Nil(); });
    DOP("add", ADD); DOP("sub", SUB); DOP("mul", MUL); DOP("truediv", DIV); DOP("floordiv", FDIV); DOP("mod", MOD); DOP("and", AND); DOP("or", OR); DOP("xor", XOR); DOP("lshift", LSH); DOP("rshift", RSH); DOP("pow", POW); all(NUM, "__pow__", slot_pow<false>); all(NUM, "__rpow__", slot_pow<true>);
    reg(K_BYTES, "__bytes__", FN { args_none(a, "__bytes__"); const V& v = uw(a[0]); return v.as<BytesObj>()->mut ? bytes(v.as<BytesObj>()->s) : v; }); reg(K_RANGE, "__bool__", FN { slot_args(a, 0); return V::Bool(truth(uw(a[0]))); }); reg(K_STATICM, "__call__", FN { return call(a[0].as<WrapObj>()->fn, Args{a.a + 1, a.n - 1, a.kw}); }); reg(K_NOTIMPL, "__bool__", FN { return V::Bool(truth(a[0])); });
    reg(K_STR, "__mod__", FN { slot_args(a, 1); return binop(MOD, uw(a[0]), a[1]); }); reg(K_BYTES, "__mod__", FN { slot_args(a, 1); return binop(MOD, uw(a[0]), a[1]); }); reg(K_BYTES, "__rmod__", FN { slot_args(a, 1); const V &x = uw(a[0]), &y = uw(a[1]); return y.is(K_BYTES) && !a[1].is(K_MEM) && y.as<BytesObj>()->mut == x.as<BytesObj>()->mut ? binop(MOD, y, x) : NotImplemented; });
#define DIN(n, op) all({K_LIST, K_SET, K_DICT, K_BYTES, K_DEQUE}, "__i" n "__", FN { if (op == MUL) { slot_args_(a, 1); V x = uw(a[0]); iop(MUL, x, V::Int(index_of(a[1]))); return a[0]; } slot_args(a, 1); V r = uw(a[0]); if (r.is(K_BYTES) && op == ADD && !is_buffer(a[1])) raise(E_TypeError, "can't concat " + tname(a[1]) + " to " + tname(r)); if ((r.is(K_SET) || (r.is(K_BYTES) && op != MUL && op != ADD)) && r.kind() != uw(a[1]).kind()) return NotImplemented; V x = r; if (op == ADD) iadd(x, a[1]); else iop(op, x, a[1]); return a[0]; })
    DIN("add", ADD); DIN("mul", MUL); DIN("or", OR); DIN("and", AND); DIN("sub", SUB); DIN("xor", XOR);
#define DUN(n, ex) all(NUM, n, FN { slot_args(a, 0); const V& x = uw(a[0]); return ex; })
    DUN("__neg__", neg(x)); DUN("__pos__", pos(x)); DUN("__invert__", invert(x)); DUN("__abs__", callv(bi("abs"), x)); DUN("__int__", callv(bi("int"), x)); all(NUM, "__trunc__", FN { args_none(a, "__trunc__"); return callv(bi("int"), uw(a[0])); }); DUN("__float__", callv(bi("float"), x)); DUN("__bool__", V::Bool(truth(x))); DUN("__index__", pos(x));
    all(NUM, "__floor__", FN { args_none(a, "__floor__"); const V& x = uw(a[0]); return (x.t == FLOAT ? int_from_double(std::floor(x.f)) : pos(x)); }); all(NUM, "__ceil__", FN { args_none(a, "__ceil__"); const V& x = uw(a[0]); return (x.t == FLOAT ? int_from_double(std::ceil(x.f)) : pos(x)); });
    all(NUM, "__round__", FN { args_pos(a, 0, 1, "__round__"); if (a.n > 1 && uw(a[0]).t != FLOAT) index_of(a[1]); static V r = bi("round"); return a.n > 1 ? callv(r, uw(a[0]), a[1]) : callv(r, uw(a[0])); });
    all(NUM, "__divmod__", FN { slot_args(a, 1); static V r = bi("divmod"); return operand_ok(uw(a[0]), uw(a[1])) ? callv(r, uw(a[0]), uw(a[1])) : NotImplemented; }); all(NUM, "__rdivmod__", FN { slot_args(a, 1); static V r = bi("divmod"); return operand_ok(uw(a[0]), uw(a[1])) ? callv(r, uw(a[1]), uw(a[0])) : NotImplemented; });
    all({K_FUNC, K_NATIVE, K_BOUND}, "__call__", FN { return call(a[0], Args{a.a + 1, a.n - 1, a.kw}); });
    all({K_NONOBJ, K_BIG, K_STR, K_BYTES, K_TUPLE, K_CPLX}, "__getnewargs__", FN { slot_args(a, 0); const V& v = uw(a[0]); if (v.is(K_CPLX)) return tuple({V::Flt(v.as<ComplexObj>()->re), V::Flt(v.as<ComplexObj>()->im)}); return tuple({v}); });
    reg(K_CPLX, "conjugate", FN { args_none(a, "conjugate"); slot_args(a, 0); auto c = uw(a[0]).as<ComplexObj>(); return complex_(c->re, -c->im); }); reg(K_CPLX, "__complex__", FN { args_none(a, "__complex__"); return uw(a[0]); });
    static const std::pair<Kind, const char*> T[] = {{K_STR, "str"}, {K_BYTES, "bytearray"}, {K_MEM, "memoryview"}, {K_LIST, "list"}, {K_TUPLE, "tuple"}, {K_DICT, "dict"}, {K_SET, "set"}, {K_RANGE, "range"}, {K_VIEW, "dict_items"}, {K_SLICE, "slice"}, {K_CPLX, "complex"}, {K_DEQUE, "deque"}};
    static const std::pair<Kind, const char*> HASHED[] = {{K_BYTES, "bytes"}, {K_SET, "frozenset"}};
    for (auto& p : T) for (int id = 0; id < (int)mtab[p.first].size(); ++id) {      // no more than the type really has
        if (!mtab[p.first][id]) continue; const std::string& n = name_str(id); if (n.compare(0, 2, "__") != 0) continue; bool ok = defines(p.second, id) || defines("object", id); for (auto& h : HASHED) if (h.first == p.first) ok = ok || defines(h.second, id); if (!ok) mtab[p.first][id] = nullptr;
    }
}
