// The C API of Python (capi/Python.h) on Viper's runtime: for the modules that packages have in C.
#include "viper_ext.hpp"
#include "viper_capi.hpp"
#include <array>
#include <condition_variable>
#include <map>
#include <memory>
#include <mutex>
#include <thread>
namespace vp {
using namespace ext;
namespace {
enum { C_OBJECT, VALUE, IS_NONE, IS_TRUE, IS_FALSE, IS_NOTIMPL, IS_ELLIPSIS };
// A value of the program as C sees it. Few need more than that. kept: what C borrowed from it, by place for lists and tuples.
struct More { std::vector<PyObject*> kept; std::unordered_map<Obj*, PyObject*> found; std::map<std::pair<int, int64_t>, PyObject*> numbers; std::shared_ptr<std::string> wide; std::shared_ptr<Py_buffer> view; };
struct Box { PyObject h; V v; std::unique_ptr<More> x; std::unique_ptr<struct Draft> draft; More& more() { if (!x) x.reset(new More); return *x; } };
struct Draft { int kind; Py_ssize_t n; std::string data; };      // a string that C makes empty and then fills in: it becomes a value when something else looks at it
struct Lock { std::mutex m; std::condition_variable freed; bool held = false; };          // whoever frees it need not be who took it
struct Left { AttrMap attrs; V payload; };
std::unordered_map<PyObject*, Left>& left() { static auto* m = new std::unordered_map<PyObject*, Left>; return *m; }     // attributes of objects of classes written in Python, and the str, dict... that an object also is, while only C has the object
struct CInst final : InstObj {                             // the other way round
    PyObject* p; ~CInst() override { p->viper = nullptr; if (p->ob_refcnt > 1 && (attrs.size() && !p->ob_type->tp_dictoffset || payload.set())) left()[p] = {p->ob_type->tp_dictoffset ? AttrMap() : attrs, payload}; Py_DECREF(p); }
    // The collector sees what the object in C holds through its tp_traverse. While C has more references to it, all it leads to stays.
    static void look(PyObject* o, const Visitor& g) { auto t = o->ob_type; if (t->tp_traverse && t->tp_flags & Py_TPFLAGS_HAVE_GC) t->tp_traverse(o, [](PyObject* q, void* g) { seen(q, *static_cast<const Visitor*>(g)); return 0; }, const_cast<Visitor*>(&g)); }
    static void seen(PyObject* q, const Visitor& g) {
        if (q->ob_refcnt != 1 || q->ob_type == &PyType_Type) return;
        if (q->kind == VALUE) { auto b = reinterpret_cast<Box*>(q); if (!b->draft) g(b->v); } else if (!q->kind && !q->viper) look(q, g);
    }
    static CInst* of(Obj* o) { static const void* const mine = [] { auto x = new CInst; const void* t = *(const void**)x; x->p = Py_NewRef(Py_None); V r(x); return t; }(); return *(const void**)o == mine ? static_cast<CInst*>(o) : nullptr; }      // no class comes from this one
    void gc_visit(const Visitor& g) override { if (p->ob_refcnt == 1) { InstObj::gc_visit(g); look(p, g); } }
    void gc_clear() override;
};
struct Guarded {};
thread_local V* pending = nullptr;                 // the exception that C has set
V& error() { if (!pending) pending = new V; return *pending; }
template <class R, class F> R safe(R bad, F f) {     // no C++ exception may cross C code
    try { return f(); } catch (const PyExc& e) { error() = e.v; } catch (const std::bad_alloc&) { error() = callv(E_MemoryError); } return bad;
}
[[noreturn]] void throw_pending(const char* who) {
    V e; std::swap(e, error()); if (!e.set()) raise(E_SystemError, std::string(who) + " returned NULL without setting an exception"); if (e.is(K_INST)) throw PyExc(e); raise_stmt(e);      // it has had its context since C set it
}
void CInst::gc_clear() {
    if (p->ob_refcnt != 1) return;
    InstObj::gc_clear(); auto t = p->ob_type; if (t->tp_clear && t->tp_flags & Py_TPFLAGS_HAVE_GC) { V before; std::swap(before, error()); t->tp_clear(p); std::swap(before, error()); }
}
void done(const char* who) { if (error().set()) throw_pending(who); }

std::unordered_map<ClassObj*, PyTypeObject*>& types() { static auto* m = new std::unordered_map<ClassObj*, PyTypeObject*>; return *m; }
PyObject* new_value(PyTypeObject* t, PyObject* a, PyObject* k);
PyTypeObject* c_type(const V& cls) {               // of a class of the program
    auto& t = types()[cls.as<ClassObj>()]; if (t) return t; t = new PyTypeObject(); t->ob_base.ob_base = {1, &PyType_Type, new V(cls), 0}; t->tp_new = new_value; t->tp_dict = &t->ob_base.ob_base; t->tp_name = strdup(cls.as<ClassObj>()->name.c_str()); t->tp_basicsize = sizeof(PyObject);
    V f; if (try_getattr(cls, intern("__next__"), f)) t->tp_iternext = PyIter_Next; if (try_getattr(cls, intern("__iter__"), f)) t->tp_iter = PyObject_GetIter; return t;
}
PyTypeObject* c_class(ClassObj* c) {                // the type of a class written in C, or of one of the program that comes from it; else nullptr
    if (auto i = types().find(c); i != types().end()) return i->second->tp_flags & Py_TPFLAGS_READY ? i->second : nullptr;
    for (auto k : c->mro) if (auto i = types().find(k); k != c && i != types().end() && i->second->tp_flags & Py_TPFLAGS_READY) {
        auto t = new PyTypeObject(*i->second); t->tp_bases = nullptr; t->tp_dict = &t->ob_base.ob_base; t->ob_base.ob_base = {1, &PyType_Type, new V(c), 0}; t->tp_name = strdup(c->name.c_str()); t->tp_base = i->second; t->tp_flags |= Py_TPFLAGS_HEAPTYPE; t->tp_free = [](void* p) { left().erase((PyObject*)p); PyObject_Free(p); };
        return types()[c] = t; }
    return nullptr;
}
PyTypeObject* type_for(const V& v) {
    if (v.t == INT) return &PyLong_Type; if (v.t == FLOAT) return &PyFloat_Type;
    switch (v.kind()) { case K_STR: return &PyUnicode_Type; case K_BIG: return &PyLong_Type; case K_TUPLE: return &PyTuple_Type; case K_LIST: return &PyList_Type; case K_DICT: return &PyDict_Type; case K_SLICE: return &PySlice_Type; case K_BYTES: return v.as<BytesObj>()->mut ? &PyByteArray_Type : &PyBytes_Type; case K_CLASS: return &PyType_Type; default: return c_type(type_of(v)); }
}
std::unordered_map<Obj*, PyObject*>& shown() { static auto* m = new std::unordered_map<Obj*, PyObject*>; return *m; }      // the one Box of an object
}
namespace capi {
PyObject* box(const V& v) {
    if (v.t == NONE) return Py_NewRef(Py_None); if (v.t == BOOL) return Py_NewRef(v.b ? Py_True : Py_False);
    if (v.is(K_NOTIMPL)) return Py_NewRef(Py_NotImplemented); if (v.t == OBJ && v.o == EllipsisV.o) return Py_NewRef(Py_Ellipsis);
    if (v.is(K_INST)) if (auto c = CInst::of(v.o)) return Py_NewRef(c->p);
    if (v.is(K_CLASS)) { auto t = c_class(v.as<ClassObj>()); return Py_NewRef(t ? t : c_type(v)); }
    if (v.t == OBJ) if (auto k = v.kind(); k == K_INST ? !v.as<InstObj>()->payload.set() : k != K_STR && k != K_BIG && k != K_BYTES && k != K_LIST && k != K_TUPLE && k != K_DICT) {      // C compares objects by their address. Not containers: their Boxes hold others, and two could hold each other for ever
        auto& at = shown()[v.o]; if (at) return Py_NewRef(at); auto b = new Box; at = &b->h; b->h = {1, type_for(v), nullptr, VALUE}; b->v = v; return &b->h; }
    auto b = new Box; b->h = {1, type_for(v), nullptr, VALUE}; b->v = v; return &b->h;
}
static const V& class_of_type(PyTypeObject* t) { if (!t->ob_base.ob_base.viper && PyType_Ready(t) < 0) throw_pending(t->tp_name); return *static_cast<V*>(t->ob_base.ob_base.viper); }
static const V& settled(Box* b) {
    if (__builtin_expect(!!b->draft, 0)) { auto d = std::move(b->draft); PyObject* s = PyUnicode_FromKindAndData(d->kind, d->data.data(), d->n); if (!s) throw_pending("PyUnicode_New"); b->v = reinterpret_cast<Box*>(s)->v; Py_DECREF(s); } return b->v;
}
V value(PyObject* p) {
    switch (p->kind) { case VALUE: return settled(reinterpret_cast<Box*>(p)); case IS_NONE: return V::Nil(); case IS_TRUE: return V::Bool(true); case IS_FALSE: return V::Bool(false); case IS_NOTIMPL: return NotImplemented; case IS_ELLIPSIS: return EllipsisV; }
    if (p->ob_type == &PyType_Type) return class_of_type(reinterpret_cast<PyTypeObject*>(p));
    if (p->viper) return V(static_cast<CInst*>(p->viper));
    auto i = new CInst; V r(i); i->cls = class_of_type(p->ob_type); i->p = Py_NewRef(p); p->viper = i;
    if (!left().empty()) if (auto l = left().find(p); l != left().end()) { i->attrs = l->second.attrs; i->payload = l->second.payload; left().erase(l); }
    if (auto at = p->ob_type->tp_dictoffset; __builtin_expect(at > 0, 0)) {      // the C keeps the __dict__ of the object: the same one
        auto& d = *reinterpret_cast<PyObject**>((char*)p + at); if (d && d->kind == VALUE && value(d).is(K_DICT)) i->attrs.set_dict(value(d)); else if (!d) d = box(i->attrs.live()); }
    return r;
}
V take(PyObject* p, const char* who) { if (!p) throw_pending(who); V v = value(p); Py_DECREF(p); if (error().set()) { V e; std::swap(e, error()); raise(E_SystemError, std::string(who) + " returned a result with an exception set"); } return v; }
}
using namespace capi;
namespace {
struct Held { PyObject* p; explicit Held(const V& v) : p(box(v)) {} ~Held() { Py_DECREF(p); } Held(const Held&) = delete; operator PyObject*() const { return p; } };
thread_local V* last_boxed = nullptr;              // what a thread keeps goes in thread_over(): afterwards it has no lock and may not touch objects
const V& boxed(PyObject* p) { if (p->kind == VALUE) return settled(reinterpret_cast<Box*>(p)); if (!last_boxed) last_boxed = new V; *last_boxed = value(p); return *last_boxed; }
PyObject* borrowed(PyObject* from, size_t i, const V& v) {      // place i of a list or tuple
    auto b = reinterpret_cast<Box*>(from); if (b->more().kept.size() <= i) b->more().kept.resize(i + 1); PyObject*& q = b->more().kept[i];
    if (q) { V old = value(q); if (old.t == v.t && old.i == v.i) return q; Py_DECREF(q); } return q = box(v);
}
PyObject* borrowed(PyObject* from, const V& v) {
    auto b = reinterpret_cast<Box*>(from); auto& q = v.t == OBJ ? b->more().found[v.o] : b->more().numbers[{(int)v.t, v.i}]; if (!q) q = box(v); return q;
}
std::vector<V>* list_items(PyObject* o) { const V& v = unwrapped(boxed(o)); return v.is(K_LIST) ? &v.as<ListObj>()->v : nullptr; }
Items* tuple_items(PyObject* o) { const V& v = unwrapped(boxed(o)); return v.is(K_TUPLE) ? &v.as<TupleObj>()->v : nullptr; }
void keeps(PyObject* o, size_t i, PyObject* v) {       // o takes this reference: C may go on using what it has just put there
    auto b = reinterpret_cast<Box*>(o); if (b->more().kept.size() <= i) b->more().kept.resize(i + 1); std::swap(b->more().kept[i], v); Py_XDECREF(v);
}
int bad_call() { error() = callv(E_SystemError, str("bad argument to internal function")); return -1; }

// ---- functions of C as functions of the program: the runtime knows only plain function pointers, so each takes one of these ----
constexpr int THUNKS = 4096;
typedef std::function<V(const Args&)> Target;
std::vector<Target>& targets() { static auto* v = new std::vector<Target>; return *v; }
template <int N> V thunk(const Args& a) { return targets()[N](a); }
template <int... N> constexpr std::array<NF, sizeof...(N)> all_thunks(std::integer_sequence<int, N...>) { return {thunk<N>...}; }
NF new_thunk(Target t) { static const auto all = all_thunks(std::make_integer_sequence<int, THUNKS>()); auto& v = targets(); if (v.size() == THUNKS) raise(E_ImportError, "the C modules of this program have more functions than Viper has room for"); v.push_back(std::move(t)); return all[v.size() - 1]; }
V rest(const Args& a, int from) { auto t = TupleObj::make((size_t)std::max(a.n - from, 0)); V r(t); for (int i = from; i < a.n; ++i) t->v[i - from] = a.a[i]; return r; }
V kwargs(const Args& a) { if (!a.named()) return V(); V d = dict(); for (auto& p : a.kw->v) setitem(d, name_val(p.first), p.second); return d; }

// self: a module or class; without it the first argument is the object
V function(const PyMethodDef* m, const V& self, const char* mod, bool method, const char* owner = nullptr) {
    int flags = m->ml_flags & (METH_VARARGS | METH_KEYWORDS | METH_NOARGS | METH_O | METH_FASTCALL); PyCFunction f = m->ml_meth; const char* name = m->ml_name; int first = method ? 1 : 0;
    NF nf = new_thunk([=](const Args& a) -> V {
        if (method) {                              // the runtime counts for functions only
            if (!(flags & METH_KEYWORDS) && a.named()) raise(E_TypeError, std::string(owner) + "." + name + "() takes no keyword arguments");
            if (flags == METH_NOARGS && a.n > 1 || flags == METH_O && a.n != 2) raise(E_TypeError, std::string(owner) + "." + name + (flags == METH_O ? "() takes exactly one argument (" : "() takes no arguments (") + std::to_string(a.n - 1) + " given)");
        }
        Held me(method ? a[0] : self.set() ? self : V::Nil()); PyObject* r;
        if (flags == METH_NOARGS) r = f(me, nullptr);
        else if (flags == METH_O) { Held x(a[first]); r = f(me, x); }
        else {
            V k = flags & METH_KEYWORDS ? kwargs(a) : V(); Held t(rest(a, first));
            if (flags & METH_FASTCALL) {              // the values of the keyword arguments after the others, their names in a tuple
                std::vector<PyObject*> v; for (int i = first; i < a.n; ++i) v.push_back(box(a.a[i])); auto n = (Py_ssize_t)v.size(); std::vector<V> names; if (a.named()) for (auto& p : a.kw->v) { names.push_back(name_val(p.first)); v.push_back(box(p.second)); }
                PyObject* kn = names.empty() ? nullptr : box(vp::tuple(names)); r = flags & METH_KEYWORDS ? reinterpret_cast<PyCFunctionFastWithKeywords>(reinterpret_cast<void*>(f))(me, v.data(), n, kn) : reinterpret_cast<PyCFunctionFast>(reinterpret_cast<void*>(f))(me, v.data(), n); Py_XDECREF(kn); for (auto x : v) Py_DECREF(x); }
            else if (!(flags & METH_KEYWORDS)) r = f(me, t);
            else if (k.set()) { Held kk(k); r = reinterpret_cast<PyCFunctionWithKeywords>(reinterpret_cast<void*>(f))(me, t, kk); }
            else r = reinterpret_cast<PyCFunctionWithKeywords>(reinterpret_cast<void*>(f))(me, t, nullptr);
        }
        return take(r, name); });
    auto o = new NativeObj(name, nf); o->mod = mod; o->meth = method; if (!method && !(flags & METH_KEYWORDS)) { o->most = flags == METH_NOARGS || flags == METH_O; o->lo = flags == METH_O; o->hi = flags == METH_O ? 1 : flags == METH_NOARGS ? 0 : 127; } return V(o);
}
V method(const char* name, Target t) { auto o = new NativeObj(name, new_thunk(std::move(t))); o->meth = true; return V(o); }
int64_t place(const Args& a, PyTypeObject* t, int i) { int64_t k = integer(a[i]); if (k < 0 && t->tp_as_sequence->sq_length) { Held me(a[0]); Py_ssize_t n = t->tp_as_sequence->sq_length(me); if (n < 0) done("__len__"); k += n; } return k; }

V member(PyObject* o, const PyMemberDef* m) {
    const char* p = (const char*)o + m->offset; auto as = [&](auto x) { std::memcpy(&x, p, sizeof x); return x; };
    switch (m->type) {
        case _Py_T_OBJECT: case Py_T_OBJECT_EX: { PyObject* x = as((PyObject*)nullptr); if (x) return value(x); if (m->type == _Py_T_OBJECT) return V::Nil(); raise(E_AttributeError, m->name); }
        case Py_T_BOOL: return V::Bool(as((char)0)); case Py_T_BYTE: return V::Int(as((signed char)0)); case Py_T_UBYTE: return V::Int(as((unsigned char)0)); case Py_T_SHORT: return V::Int(as((short)0)); case Py_T_USHORT: return V::Int(as((unsigned short)0));
        case Py_T_INT: return V::Int(as(0)); case Py_T_UINT: return V::Int((int64_t)as(0u)); case Py_T_LONG: return V::Int(as(0L)); case Py_T_LONGLONG: return V::Int(as(0LL)); case Py_T_PYSSIZET: return V::Int((int64_t)as((Py_ssize_t)0));
        case Py_T_ULONG: { Held x(V::Nil()); return take(PyLong_FromUnsignedLong(as(0UL)), m->name); } case Py_T_ULONGLONG: return take(PyLong_FromUnsignedLongLong(as(0ULL)), m->name);
        case Py_T_FLOAT: return V::Flt((double)as(0.0f)); case Py_T_DOUBLE: return V::Flt(as(0.0)); case Py_T_STRING: { auto s = as((const char*)nullptr); return s ? str(s) : V::Nil(); } case Py_T_STRING_INPLACE: return str(p); case Py_T_CHAR: return str(std::string(p, 1));
    }
    raise(E_SystemError, std::string("bad memberdescr type for ") + m->name);
}

void set_member(PyObject* o, const PyMemberDef* m, PyObject* v) {
    char* p = (char*)o + m->offset; auto as = [&](auto x) { std::memcpy(p, &x, sizeof x); }; auto whole = [&] { long long k = PyLong_AsLongLong(v); if (k == -1) done(m->name); return k; };
    switch (m->type) {
        case _Py_T_OBJECT: case Py_T_OBJECT_EX: { PyObject* old; std::memcpy(&old, p, sizeof old); if (!v && !old && m->type == Py_T_OBJECT_EX) raise(E_AttributeError, m->name); Py_XINCREF(v); as(v); Py_XDECREF(old); return; }
        case Py_T_BOOL: if (v != Py_True && v != Py_False) raise(E_TypeError, "attribute value type must be bool"); as((char)(v == Py_True)); return;
        case Py_T_BYTE: case Py_T_UBYTE: as((char)whole()); return; case Py_T_SHORT: case Py_T_USHORT: as((short)whole()); return; case Py_T_INT: case Py_T_UINT: as((int)whole()); return; case Py_T_LONG: case Py_T_ULONG: as((long)whole()); return;
        case Py_T_LONGLONG: case Py_T_PYSSIZET: as(whole()); return; case Py_T_ULONGLONG: { auto k = PyLong_AsUnsignedLongLong(v); if (k == (unsigned long long)-1) done(m->name); as(k); return; }
        case Py_T_FLOAT: case Py_T_DOUBLE: { double d = PyFloat_AsDouble(v); if (d == -1) done(m->name); if (m->type == Py_T_FLOAT) as((float)d); else as(d); return; }
    }
    raise(E_TypeError, "readonly attribute");
}

struct HeldView : Obj { Py_buffer b{}; HeldView() : Obj(K_ELLIPSIS) {} ~HeldView() override { if (b.obj) PyBuffer_Release(&b); } };     // the memory of an object of C, while a memoryview shows it
V make_type(PyTypeObject* t) {
    bool from_c = t->tp_base && t->tp_base != &PyBaseObject_Type && t->tp_base->tp_flags & Py_TPFLAGS_READY;       // of another type written in C
    std::string full = t->tp_name; size_t dot = full.rfind('.'); std::string name = dot == std::string::npos ? full : full.substr(dot + 1); AttrMap ns; auto put = [&](const char* n, const V& v) { ns.put(intern(n), v); };
    put("__module__", str(dot == std::string::npos ? "builtins" : full.substr(0, dot))); put("__doc__", t->tp_doc ? str(t->tp_doc) : V::Nil());
    bool has_base = t->tp_base && t->tp_base != &PyBaseObject_Type, error_type = has_base && class_of_type(t->tp_base).as<ClassObj>()->is_exc;
    bool plain = has_base && t->tp_basicsize <= (Py_ssize_t)sizeof(PyObject) && (!t->tp_new || error_type);     // a built-in type with other methods: its objects are values of the program
    if (t->tp_init) put("__init__", method("__init__", [t](const Args& a) { Held me(a[0]), x(rest(a, 1)); V k = kwargs(a); PyObject* kk = k.set() ? box(k) : nullptr; int r = t->tp_init(me, x, kk); Py_XDECREF(kk); if (r < 0) done("__init__"); return V::Nil(); }));
    if (!plain) put("__new__", V(new WrapObj(K_STATICM, method("__new__", [t](const Args& a) -> V {
        if (!t->tp_new) raise(E_TypeError, std::string("cannot create '") + t->tp_name + "' instances");
        Held x(rest(a, 1)); V k = kwargs(a); PyObject* kk = k.set() ? box(k) : nullptr; PyTypeObject* c = c_class(a[0].as<ClassObj>()); PyObject* o = t->tp_new(c ? c : t, x, kk); Py_XDECREF(kk); return take(o, t->tp_name); }))));
    else if (t->tp_new && !error_type) put("__init__", method("__init__", [](const Args&) { return V::Nil(); }));
    if (auto s = t->tp_as_sequence) {
        if (s->sq_length) put("__len__", method("__len__", [s](const Args& a) { Held me(a[0]); Py_ssize_t n = s->sq_length(me); if (n < 0) done("__len__"); return V::Int(n); }));
        if (s->sq_item) put("__getitem__", method("__getitem__", [s, t](const Args& a) { int64_t i = place(a, t, 1); Held me(a[0]); return take(s->sq_item(me, i), "__getitem__"); }));
        if (s->sq_ass_item) put("__setitem__", method("__setitem__", [s, t](const Args& a) { int64_t i = place(a, t, 1); Held me(a[0]), v(a[2]); if (s->sq_ass_item(me, i, v) < 0) done("__setitem__"); return V::Nil(); }));
        if (s->sq_contains) put("__contains__", method("__contains__", [s](const Args& a) { Held me(a[0]), v(a[1]); int r = s->sq_contains(me, v); if (r < 0) done("__contains__"); return V::Bool(r > 0); }));
        if (s->sq_ass_item) put("__delitem__", method("__delitem__", [s, t](const Args& a) { int64_t i = place(a, t, 1); Held me(a[0]); if (s->sq_ass_item(me, i, nullptr) < 0) done("__delitem__"); return V::Nil(); }));
        auto concat = [&](const char* n, binaryfunc f) { if (f) put(n, method(n, [f, n](const Args& a) { Held me(a[0]), v(a[1]); return take(f(me, v), n); })); }; concat("__add__", s->sq_concat); concat("__iadd__", s->sq_inplace_concat);
        auto repeat = [&](const char* n, ssizeargfunc f) { if (f) put(n, method(n, [f, n](const Args& a) { Held me(a[0]), k(a[1]); if (!PyIndex_Check(k)) raise(E_TypeError, std::string("can't multiply sequence by non-int of type '") + Py_TYPE(k)->tp_name + "'"); return take(f(me, integer(a[1])), n); })); };
        repeat("__mul__", s->sq_repeat); repeat("__rmul__", s->sq_repeat); repeat("__imul__", s->sq_inplace_repeat);
    }
    if (auto s = t->tp_as_number) {
        auto two = [&](const char* n, const char* r, binaryfunc f) { if (!f) return; put(n, method(n, [f, n](const Args& a) { Held x(a[0]), y(a[1]); return take(f(x, y), n); })); if (r) put(r, method(r, [f, r](const Args& a) { Held x(a[0]), y(a[1]); return take(f(y, x), r); })); };
        auto one = [&](const char* n, unaryfunc f) { if (f) put(n, method(n, [f, n](const Args& a) { Held x(a[0]); return take(f(x), n); })); };
#define TWO(name, slot) two("__" name "__", "__r" name "__", s->nb_##slot); two("__i" name "__", nullptr, s->nb_inplace_##slot);
        TWO("add", add) TWO("sub", subtract) TWO("mul", multiply) TWO("mod", remainder) TWO("lshift", lshift) TWO("rshift", rshift) TWO("and", and) TWO("xor", xor) TWO("or", or) TWO("floordiv", floor_divide) TWO("truediv", true_divide) TWO("matmul", matrix_multiply)
        two("__divmod__", "__rdivmod__", s->nb_divmod); one("__neg__", s->nb_negative); one("__pos__", s->nb_positive); one("__abs__", s->nb_absolute); one("__invert__", s->nb_invert); one("__int__", s->nb_int); one("__float__", s->nb_float); one("__index__", s->nb_index);
        auto power = [&](const char* n, ternaryfunc f, bool back) { if (f) put(n, method(n, [f, n, back](const Args& a) { Held x(a[0]), y(a[1]), z(a.n > 2 ? a[2] : V::Nil()); return take(back ? f(y, x, z) : f(x, y, z), n); })); };
        power("__pow__", s->nb_power, false); power("__rpow__", s->nb_power, true); power("__ipow__", s->nb_inplace_power, false);
        if (s->nb_bool) put("__bool__", method("__bool__", [s](const Args& a) { Held x(a[0]); int r = s->nb_bool(x); if (r < 0) done("__bool__"); return V::Bool(r > 0); }));
    }
    if (auto s = t->tp_as_mapping) {
        if (s->mp_length) put("__len__", method("__len__", [s](const Args& a) { Held me(a[0]); Py_ssize_t n = s->mp_length(me); if (n < 0) done("__len__"); return V::Int(n); }));
        if (s->mp_subscript) put("__getitem__", method("__getitem__", [s](const Args& a) { Held me(a[0]), k(a[1]); return take(s->mp_subscript(me, k), "__getitem__"); }));
        if (s->mp_ass_subscript) {
            put("__setitem__", method("__setitem__", [s](const Args& a) { Held me(a[0]), k(a[1]), v(a[2]); if (s->mp_ass_subscript(me, k, v) < 0) done("__setitem__"); return V::Nil(); }));
            put("__delitem__", method("__delitem__", [s](const Args& a) { Held me(a[0]), k(a[1]); if (s->mp_ass_subscript(me, k, nullptr) < 0) done("__delitem__"); return V::Nil(); }));
        }
    }
    if (t->tp_as_buffer && t->tp_as_buffer->bf_getbuffer) put("__buffer__", method("__buffer__", [t](const Args& a) {
        auto h = new HeldView; V hv(h); Held me(a[0]); if (t->tp_as_buffer->bf_getbuffer(me, &h->b, PyBUF_FULL_RO)) { h->b.obj = nullptr; done("__buffer__"); } auto& b = h->b; if (!b.obj) b.obj = Py_NewRef(me); int64_t k = b.itemsize ? b.itemsize : 1; const char* f = b.format ? b.format : "B"; bool native = *f == '@' || *f == '='; f += native; if (!*f || f[1] || b.ndim > 1 || b.strides && b.ndim == 1 && *b.strides != k) raise(E_BufferError, std::string("Viper does not support the buffers of ") + t->tp_name);
        auto m = new MemObj(hv, 0, b.len / k, k, b.readonly); V r(m); m->raw = (char*)b.buf; m->size = b.len; m->owner = a[0]; m->fmt = *f; m->size1 = k; return r; }));
    if (t->tp_repr) put("__repr__", method("__repr__", [t](const Args& a) { Held me(a[0]); return take(t->tp_repr(me), "__repr__"); }));
    if (t->tp_str) put("__str__", method("__str__", [t](const Args& a) { Held me(a[0]); return take(t->tp_str(me), "__str__"); }));
    if (t->tp_hash == PyObject_HashNotImplemented) put("__hash__", V::Nil()); else if (t->tp_hash) put("__hash__", method("__hash__", [t](const Args& a) { Held me(a[0]); Py_hash_t h = t->tp_hash(me); if (h == -1) done("__hash__"); return V::Int(h); }));
    if (t->tp_iter) put("__iter__", method("__iter__", [t](const Args& a) { Held me(a[0]); return take(t->tp_iter(me), "__iter__"); }));
    if (t->tp_iternext) put("__next__", method("__next__", [t](const Args& a) { Held me(a[0]); PyObject* r = t->tp_iternext(me); if (!r && !error().set()) raise(E_StopIteration); return take(r, "__next__"); }));
    if (t->tp_call) put("__call__", method("__call__", [t](const Args& a) { Held me(a[0]), x(rest(a, 1)); V k = kwargs(a); PyObject* kk = k.set() ? box(k) : nullptr; PyObject* r = t->tp_call(me, x, kk); Py_XDECREF(kk); return take(r, "__call__"); }));
    if (t->tp_richcompare) { static const char* const N[] = {"__lt__", "__le__", "__eq__", "__ne__", "__gt__", "__ge__"}; for (int i = 0; i < 6; ++i) put(N[i], method(N[i], [t, i](const Args& a) { Held me(a[0]), x(a[1]); return take(t->tp_richcompare(me, x, i), N[i]); })); if (!t->tp_hash) put("__hash__", V::Nil()); }
    for (auto m = t->tp_methods; m && m->ml_name; ++m)
        if (m->ml_flags & METH_STATIC) put(m->ml_name, V(new WrapObj(K_STATICM, function(m, V(), nullptr, false))));
        else if (!(m->ml_flags & METH_COEXIST) && ns.get(intern(m->ml_name)) && m->ml_name[0] == '_') continue;            // a slot has it already
        else { V f = function(m, V(), nullptr, true, t->tp_name); put(m->ml_name, m->ml_flags & METH_CLASS ? V(new WrapObj(K_CLASSM, f)) : f); }
    if (t->tp_getattro && t->tp_getattro != PyObject_GenericGetAttr) put("__getattribute__", method("__getattribute__", [t](const Args& a) { Held me(a[0]), n(a[1]); return take(t->tp_getattro(me, n), "__getattribute__"); }));
    if (t->tp_setattro && t->tp_setattro != PyObject_GenericSetAttr) {
        put("__setattr__", method("__setattr__", [t](const Args& a) { Held me(a[0]), n(a[1]), v(a[2]); if (t->tp_setattro(me, n, v) < 0) done("__setattr__"); return V::Nil(); }));
        put("__delattr__", method("__delattr__", [t](const Args& a) { Held me(a[0]), n(a[1]); if (t->tp_setattro(me, n, nullptr) < 0) done("__delattr__"); return V::Nil(); }));
    }
    if (t->tp_descr_get) put("__get__", method("__get__", [t](const Args& a) { Held me(a[0]), o(a[1]), c(a.n > 2 ? a[2] : V::Nil()); return take(t->tp_descr_get(me, a[1].none() ? nullptr : o.p, a.n > 2 ? c.p : nullptr), "__get__"); }));
    if (auto s = static_cast<PyAsyncMethods*>(t->tp_as_async)) for (auto& e : std::initializer_list<std::pair<const char*, unaryfunc>>{{"__await__", s->am_await}, {"__aiter__", s->am_aiter}, {"__anext__", s->am_anext}})
        if (e.second) put(e.first, method(e.first, [e](const Args& a) { Held me(a[0]); return take(e.second(me), e.first); }));
    if (t->tp_getattr || t->tp_setattr || t->tp_descr_set || has_base && !plain && !from_c && (error_type || t->tp_base->tp_new != new_value)) raise(E_ImportError, std::string("the type ") + t->tp_name + " is written in C in a way that Viper does not support");
    for (auto m = t->tp_members; m && m->name; ++m) {
        if (!std::strcmp(m->name, "__vectorcalloffset__")) { t->tp_vectorcall_offset = m->offset; continue; } if (!std::strcmp(m->name, "__dictoffset__")) { t->tp_dictoffset = m->offset; continue; } if (!std::strcmp(m->name, "__weaklistoffset__")) { t->tp_weaklistoffset = m->offset; continue; }
        auto p = new PropObj; V pv(p); p->name = str(m->name); if (m->doc) p->doc = str(m->doc);
        p->get = method(m->name, [m](const Args& a) { Held me(a[0]); return member(me, m); }); p->set = method(m->name, [m](const Args& a) { if (m->flags & Py_READONLY) raise(E_AttributeError, "readonly attribute"); Held me(a[0]), v(a[1]); set_member(me, m, v); return V::Nil(); }); if (m->type == _Py_T_OBJECT || m->type == Py_T_OBJECT_EX) p->del = method(m->name, [m](const Args& a) { if (m->flags & Py_READONLY) raise(E_AttributeError, "readonly attribute"); Held me(a[0]); set_member(me, m, nullptr); return V::Nil(); }); put(m->name, pv);
    }
    for (auto g = t->tp_getset; g && g->name; ++g) {
        auto p = new PropObj; V pv(p); p->name = str(g->name); if (g->doc) p->doc = str(g->doc);
        if (g->get) p->get = method(g->name, [g](const Args& a) { Held me(a[0]); return take(g->get(me, g->closure), g->name); });
        if (g->set) p->set = method(g->name, [g](const Args& a) { Held me(a[0]), v(a[1]); if (g->set(me, v, g->closure) < 0) done(g->name); return V::Nil(); });
        if (g->set) p->del = method(g->name, [g](const Args& a) { Held me(a[0]); if (g->set(me, nullptr, g->closure) < 0) done(g->name); return V::Nil(); });
        else p->set = p->del = method(g->name, [g, t](const Args&) -> V { raise(E_AttributeError, std::string("attribute '") + g->name + "' of '" + t->tp_name + "' objects is not writable"); });
        put(g->name, pv);
    }
    static const int qn = intern("__qualname__"); V shown_name; if (const V* q = ns.get(qn)) { shown_name = *q; ns.erase(qn); }      // a property of the objects: the class has its own
    if (has_base && !plain && (!from_c || t->tp_base->tp_flags & Viper_TPFLAGS_VALUE)) t->tp_flags |= Viper_TPFLAGS_VALUE;
    V c = make_class(name.c_str(), has_base ? std::vector<V>{class_of_type(t->tp_base)} : std::vector<V>{}, ns, nullptr, KW()); auto o = c.as<ClassObj>(); if (shown_name.set()) o->attrs.put(qn, shown_name); o->in_c = true; o->tp_name = t->tp_name; o->slotted = o->own_slots = !t->tp_dictoffset && !error_type; return c;
}

// ---- numbers ----
V index_value(PyObject* p) {                       // an int, of any size
    const V v = value(p), &u = unwrapped(v); if (u.t == INT || u.is(K_BIG)) return u; if (u.t == BOOL) return V::Int(u.b);
    static int id = intern("__index__"); V f; if (v.is(K_INST) && try_getattr(v, id, f)) { V r = callv(f), &w = r; if (const V& x = unwrapped(w); x.t == INT || x.is(K_BIG)) return x; raise(E_TypeError, "__index__ returned non-int (type " + type_name(r) + ")"); }
    raise(E_TypeError, "'" + type_name(v) + "' object cannot be interpreted as an integer");
}
uint64_t low_bits(const V& v) { if (v.t == INT) return (uint64_t)v.i; auto b = v.as<BigObj>(); uint64_t r = 0; for (size_t i = 0; i < 2 && i < b->d.size(); ++i) r |= (uint64_t)b->d[i] << 32 * i; return b->neg ? 0 - r : r; }
bool fits_unsigned(const V& v) { return v.t == INT ? v.i >= 0 : !v.as<BigObj>()->neg && v.as<BigObj>()->d.size() <= 2; }
template <class T> T as_signed(PyObject* p, const char* what) { return safe((T)-1, [&] { V v = index_value(p); if (v.t != INT || (T)v.i != v.i) raise(E_OverflowError, what); return (T)v.i; }); }
template <class T> T as_unsigned(PyObject* p, const char* what) { return safe((T)-1, [&] {
    V v = index_value(p); if (v.t == INT ? v.i < 0 : v.as<BigObj>()->neg) raise(E_OverflowError, "can't convert negative value to unsigned int"); if (!fits_unsigned(v) || (T)low_bits(v) != low_bits(v)) raise(E_OverflowError, what); return (T)low_bits(v); }); }
V from_unsigned(uint64_t x) { return x <= INT64_MAX ? V::Int((int64_t)x) : bigint(std::to_string(x).c_str()); }

// ---- text of messages ----
std::string formatted(const char* f, va_list& a) {
    std::string r;
    while (*f) {
        if (*f != '%') { r += *f++; continue; } const char* start = f++; std::string flags; while (*f && std::strchr("-0+ #", *f)) flags += *f++;
        if (*f == '*') { flags += std::to_string(va_arg(a, int)); ++f; } else while (std::isdigit((unsigned char)*f)) flags += *f++; int prec = -1; if (*f == '.') { ++f; prec = 0; if (*f == '*') { prec = va_arg(a, int); ++f; } else while (std::isdigit((unsigned char)*f)) prec = prec * 10 + *f++ - '0'; }
        std::string size; while (*f && std::strchr("lzhtj", *f)) size += *f++; char c = *f ? *f++ : 0; char b[400]; std::string p = "%" + flags + (prec >= 0 ? "." + std::to_string(prec) : ""); auto cut = [&](std::string s) { if (prec >= 0 && s.size() > (size_t)prec) s.resize((size_t)prec); return s; };
        switch (c) {
            case '%': r += '%'; break; case 'c': r += (char)va_arg(a, int); break;
            case 'd': case 'i': { long long x = size == "ll" || size == "z" || size == "t" || size == "j" ? va_arg(a, long long) : size == "l" ? va_arg(a, long) : va_arg(a, int); std::snprintf(b, sizeof b, (p + "lld").c_str(), x); r += b; break; }
            case 'u': case 'x': case 'X': case 'o': { unsigned long long x = size == "ll" || size == "z" || size == "t" || size == "j" ? va_arg(a, unsigned long long) : size == "l" ? va_arg(a, unsigned long) : va_arg(a, unsigned); std::snprintf(b, sizeof b, (p + "ll" + c).c_str(), x); r += b; break; }
            case 'p': std::snprintf(b, sizeof b, "0x%llx", (unsigned long long)(uintptr_t)va_arg(a, void*)); r += b; break;
            case 's': { const char* s = va_arg(a, const char*); r += prec >= 0 ? std::string(s, strnlen(s, (size_t)prec)) : s; break; }
            case 'U': case 'S': r += cut(to_str(value(va_arg(a, PyObject*)))); break; case 'R': case 'A': r += cut(repr(value(va_arg(a, PyObject*)))); break; case 'T': case 'N': {        // the whole name of a type, or of that of an object
                V k = value(va_arg(a, PyObject*)); if (c == 'T') k = type_of(k); std::string m = to_str(getattr(k, intern("__module__"))), n = to_str(getattr(k, intern("__qualname__"))); r += cut(m == "builtins" || m == "__main__" ? n : m + (flags.find('#') != std::string::npos ? ":" : ".") + n); break; }
            default: r += start; return r;             // as CPython: what follows is copied as it is
        }
    }
    return r;
}

// ---- arguments ----
struct Wrong { std::string text; std::vector<int> at; };      // of one argument
struct Lists { va_list v; };
std::string shown(PyObject* p) { return p == Py_None ? "None" : type_name(value(p)); }
struct Parser {
    Lists& out; PyObject* tuple; std::vector<Py_buffer*> buffers;
    static void skip(const char*& f, Lists& out) {             // an argument that was not given
        char c = *f++; if (c == '(') { while (*f != ')') skip(f, out); ++f; return; }
        if (c == 'e') { va_arg(out.v, void*); ++f; } va_arg(out.v, void*); if (*f == '#' || *f == '!' || *f == '&') { if (*f != '#' || true) va_arg(out.v, void*); ++f; } else if (*f == '*') ++f;
    }
    void must(const char* what, PyObject* p) { throw Wrong{std::string("must be ") + what + ", not " + shown(p), {}}; }
    template <class T> void small(PyObject* p, int64_t lo, int64_t hi, const char* name) { V v = index_value(p); bool neg = v.t == INT ? v.i < 0 : v.as<BigObj>()->neg; if (v.t != INT || v.i < lo || v.i > hi) raise(E_OverflowError, std::string(name) + (neg ? " is less than minimum" : " is greater than maximum")); *va_arg(out.v, T*) = (T)v.i; }
    void one(PyObject* p, const char*& f) {
        char c = *f++;
        switch (c) {
            case '(': {
                int n = 0, depth = 0; for (const char* g = f; *g != ')' || depth; ++g) { if (*g == '(' && !depth++) ++n; else if (*g == ')') --depth; else if (!depth && std::isalpha((unsigned char)*g)) ++n; }
                if (!PySequence_Check(p) || PyBytes_Check(p)) throw Wrong{"must be " + std::to_string(n) + "-item sequence, not " + shown(p), {}}; Py_ssize_t k = PySequence_Size(p); if (k < 0) throw Wrong{"is not a sequence", {}};
                if (k != n) throw Wrong{"must be sequence of length " + std::to_string(n) + ", not " + std::to_string(k), {}};
                V all = value(p); if (!unwrapped(all).is(K_TUPLE) && !unwrapped(all).is(K_LIST)) { all = vp::tuple(to_vec(all)); } PyObject* from = unwrapped(all).o == unwrapped(value(p)).o && p->kind == VALUE ? p : box(all);
                for (int i = 0; i < n; ++i) { V x = getitem(unwrapped(all), V::Int(i)); PyObject* q = borrowed(from, (size_t)i, x); try { one(q, f); } catch (Wrong& w) { w.at.insert(w.at.begin(), i + 1); throw; } }
                if (from != p) borrowed(tuple, 100000, V()), reinterpret_cast<Box*>(tuple)->more().found[reinterpret_cast<Obj*>(from)] = from;      // lives as long as the arguments
                ++f; return; }
            case 'b': small<unsigned char>(p, 0, UCHAR_MAX, "unsigned byte integer"); return; case 'h': small<short>(p, SHRT_MIN, SHRT_MAX, "signed short integer"); return; case 'i': small<int>(p, INT_MIN, INT_MAX, "signed integer"); return;
            case 'B': *va_arg(out.v, unsigned char*) = (unsigned char)low_bits(index_value(p)); return; case 'H': *va_arg(out.v, unsigned short*) = (unsigned short)low_bits(index_value(p)); return; case 'I': *va_arg(out.v, unsigned*) = (unsigned)low_bits(index_value(p)); return; case 'k': *va_arg(out.v, unsigned long*) = (unsigned long)low_bits(index_value(p)); return; case 'K': *va_arg(out.v, unsigned long long*) = low_bits(index_value(p)); return;
            case 'l': { long x = PyLong_AsLong(p); check(); *va_arg(out.v, long*) = x; return; } case 'L': { long long x = PyLong_AsLongLong(p); check(); *va_arg(out.v, long long*) = x; return; } case 'n': { Py_ssize_t x = PyLong_AsSsize_t(p); check(); *va_arg(out.v, Py_ssize_t*) = x; return; }
            case 'f': { double x = PyFloat_AsDouble(p); check(); *va_arg(out.v, float*) = (float)x; return; } case 'd': { double x = PyFloat_AsDouble(p); check(); *va_arg(out.v, double*) = x; return; }
            case 'p': *va_arg(out.v, int*) = truth(value(p)); return; case 'c': { V v = value(p); if (!v.is(K_BYTES) || v.as<BytesObj>()->s.size() != 1) must("a byte string of length 1", p); *va_arg(out.v, char*) = v.as<BytesObj>()->s[0]; return; }
            case 'O':
                if (*f == '!') { ++f; auto t = va_arg(out.v, PyTypeObject*); auto to = va_arg(out.v, PyObject**); if (!PyObject_TypeCheck(p, t)) must(t->tp_name, p); *to = p; }
                else if (*f == '&') { ++f; typedef int (*Converter)(PyObject*, void*); auto conv = va_arg(out.v, Converter); void* to = va_arg(out.v, void*); if (!conv(p, to)) { check(); throw Wrong{"(unspecified)", {}}; } }
                else *va_arg(out.v, PyObject**) = p; return;
            case 'S': if (!PyBytes_Check(p)) must("bytes", p); *va_arg(out.v, PyObject**) = p; return; case 'U': if (!PyUnicode_Check(p)) must("str", p); *va_arg(out.v, PyObject**) = p; return; case 'Y': if (!PyByteArray_Check(p)) must("bytearray", p); *va_arg(out.v, PyObject**) = p; return;
            case 'e': {                                       // encoded in a buffer of its own, that the caller frees; "et" takes bytes as they are
                char kind = *f++; if ((kind != 's' && kind != 't') || *f == '#') raise(E_SystemError, "Viper does not know the argument format 'e#'"); const char* enc = va_arg(out.v, const char*); char** to = va_arg(out.v, char**); V v = unwrapped(value(p)); std::string s;
                if (kind == 't' && v.is(K_BYTES)) s = v.as<BytesObj>()->s; else if (v.is(K_STR)) s = data(callm(v, intern("encode"), str(enc ? enc : "utf-8"))); else must(kind == 't' ? "str, bytes or bytearray" : "str", p);
                if (s.find('\0') != std::string::npos) raise(E_ValueError, "embedded null byte"); char* b = (char*)PyMem_Malloc(s.size() + 1); if (!b) raise(E_MemoryError, ""); std::memcpy(b, s.c_str(), s.size() + 1); *to = b; return; }
            case 's': case 'z': case 'y': {
                bool none = c == 'z' && p == Py_None;
                if (*f == '*') { ++f; auto b = va_arg(out.v, Py_buffer*); if (none) PyBuffer_FillInfo(b, nullptr, nullptr, 0, 1, 0); else if (c != 'y' && PyUnicode_Check(p)) { Py_ssize_t n; const char* s = PyUnicode_AsUTF8AndSize(p, &n); if (!s) check(); PyBuffer_FillInfo(b, p, (void*)s, n, 1, 0); } else if (PyObject_GetBuffer(p, b, PyBUF_SIMPLE)) check(); buffers.push_back(b); return; }
                const char* s = nullptr; Py_ssize_t n = 0; bool sized = *f == '#';
                if (none) ; else if (c != 'y' && PyUnicode_Check(p)) { s = PyUnicode_AsUTF8AndSize(p, &n); if (!s) check(); }
                else if (sized || c == 'y') { V v = value(p); if (v.is(K_BYTES) && !v.as<BytesObj>()->mut || unwrapped(v).is(K_BYTES) && !unwrapped(v).as<BytesObj>()->mut) { PyBytes_AsStringAndSize(p, (char**)&s, &n); } else { Py_buffer b; if (PyObject_GetBuffer(p, &b, PyBUF_SIMPLE)) check(); PyBuffer_Release(&b); must("read-only bytes-like object", p); } }
                else must(c == 'z' ? "str or None" : "str", p);
                *va_arg(out.v, const char**) = s; if (sized) { ++f; *va_arg(out.v, Py_ssize_t*) = n; } else if (s && std::strlen(s) != (size_t)n) raise(E_ValueError, c == 'y' ? "embedded null byte" : "embedded null character"); return; }
        }
        raise(E_SystemError, std::string("Viper does not know the argument format '") + c + "'");
    }
    static void check() { if (error().set()) { V e; std::swap(e, error()); throw PyExc(e); } }
};
bool parse(PyObject* a, PyObject* k, const char* format, char* const* names, Lists& out, bool single = false) {
    if (!k && !single && *format == 'O') {              // only objects, by position: nothing can go wrong but their number
        int most = 0, least = -1; const char* f = format; for (; *f == 'O' || *f == '|' && least < 0; ++f) if (*f == 'O') ++most; else least = most;
        if (!*f || *f == ':' || *f == ';') if (Py_ssize_t n = PyTuple_Size(a); n >= (least < 0 ? most : least) && n <= most) { for (Py_ssize_t i = 0; i < n; ++i) *va_arg(out.v, PyObject**) = PyTuple_GetItem(a, i); return true; }
    }
    return safe(false, [&] {
        const char* end = format + std::strcspn(format, ":;"); std::string fname = *end == ':' ? end + 1 : "", message = *end == ';' ? end + 1 : ""; std::string who = fname.empty() ? "function" : fname + "()";
        int least = -1, most = 0, only_kw = -1, posonly = 0, depth = 0; for (const char* f = format; f < end; ++f) { if (*f == '|') least = most; else if (*f == '$') only_kw = most; else if (*f == '(') { if (!depth++) ++most; } else if (*f == ')') --depth; else if (!depth && std::isalpha((unsigned char)*f)) ++most; } if (least < 0) least = most; if (only_kw < 0) only_kw = most;
        if (names) while (posonly < most && !*names[posonly]) ++posonly;
        std::vector<PyObject*> v; Py_ssize_t n = single ? 1 : PyTuple_Size(a); auto keep = [&](const V& x) { return borrowed(a, x); }; size_t used = 0;
        auto plural = [](int64_t x) { return x == 1 ? "" : "s"; };
        if (!names) { if (n < least || n > most) raise(E_TypeError, !message.empty() ? message : who + " takes " + (least == most ? "exactly" : n < least ? "at least" : "at most") + " " + std::to_string(n < least ? least : most) + " argument" + plural(n < least ? least : most) + " (" + std::to_string(n) + " given)"); }
        else {
            int64_t nk = k ? PyDict_Size(k) : 0;
            if (n + nk > most) raise(E_TypeError, who + " takes " + (least == most ? "exactly" : "at most") + " " + std::to_string(most) + (n ? "" : " keyword") + " argument" + plural(most) + " (" + std::to_string(n + nk) + " given)");
            if (n > only_kw) raise(E_TypeError, who + " takes " + (least < only_kw ? "at most" : "exactly") + " " + std::to_string(only_kw) + " positional argument" + plural(only_kw) + " (" + std::to_string(n) + " given)");
        }
        for (int i = 0; i < most; ++i) {
            PyObject* p = single ? a : i < n ? PyTuple_GetItem(a, i) : nullptr;
            if (names && k && i >= posonly) if (V* x = unwrapped(value(k)).as<DictObj>()->get(str(names[i]))) { if (p) raise(E_TypeError, "argument for " + who + " given by name ('" + names[i] + "') and position (" + std::to_string(i + 1) + ")"); p = keep(*x); ++used; }
            if (!p && names && i < least) raise(E_TypeError, who + " missing required argument '" + names[i] + "' (pos " + std::to_string(i + 1) + ")");
            v.push_back(p);
        }
        if (names && k && (int64_t)used < PyDict_Size(k)) for (auto& key : to_vec(value(k))) { bool ok = false; for (int i = posonly; i < most; ++i) ok |= to_str(key) == names[i]; if (!ok) raise(E_TypeError, who + " got an unexpected keyword argument '" + to_str(key) + "'"); }
        Parser p{out, a}; size_t i = 0;
        try { for (const char* f = format; f < end;) { if (*f == '|' || *f == '$') { ++f; continue; } PyObject* x = v[i++]; if (x) p.one(x, f); else Parser::skip(f, out); } }
        catch (Wrong& w) {
            for (auto b : p.buffers) PyBuffer_Release(b); std::string s = fname.empty() ? "" : fname + "() "; s += single ? "argument" : "argument " + std::to_string(i); for (int x : w.at) s += ", item " + std::to_string(x - 1); raise(E_TypeError, !message.empty() ? message : s + " " + w.text); }
        catch (const PyExc&) { for (auto b : p.buffers) PyBuffer_Release(b); throw; }
        return true; });
}
struct Builder {
    Lists& in; const char* f;
    V one() {
        char c = *f++; auto end = [&](char x) { while (*f == ',' || *f == ' ' || *f == ':') ++f; if (*f != x) return false; ++f; return true; };
        switch (c) {
            case '(': { std::vector<V> v; while (!end(')')) v.push_back(one()); return tuple(std::move(v)); } case '[': { std::vector<V> v; while (!end(']')) v.push_back(one()); return list(std::move(v)); }
            case '{': { V d = dict(); while (!end('}')) { V k = one(); end(0); setitem(d, k, one()); } return d; }
            case 'b': case 'h': case 'i': case 'B': case 'H': return V::Int(va_arg(in.v, int)); case 'I': return V::Int(va_arg(in.v, unsigned)); case 'l': return V::Int(va_arg(in.v, long)); case 'k': return from_unsigned(va_arg(in.v, unsigned long)); case 'n': return V::Int(va_arg(in.v, Py_ssize_t)); case 'L': return V::Int(va_arg(in.v, long long)); case 'K': return from_unsigned(va_arg(in.v, unsigned long long));
            case 'p': return V::Bool(va_arg(in.v, int)); case 'd': case 'f': return V::Flt(va_arg(in.v, double)); case 'c': return bytes(std::string(1, (char)va_arg(in.v, int)));
            case 'N': return take(va_arg(in.v, PyObject*), "Py_BuildValue");
            case 'O': if (*f == '&') { ++f; typedef PyObject* (*Make)(void*); auto m = va_arg(in.v, Make); return take(m(va_arg(in.v, void*)), "Py_BuildValue"); } [[fallthrough]];
            case 'S': case 'U': if (!(c == 'U')) { PyObject* p = va_arg(in.v, PyObject*); if (!p) { done("Py_BuildValue"); raise(E_SystemError, "NULL object passed to Py_BuildValue"); } return value(p); } [[fallthrough]];
            case 's': case 'z': case 'y': { const char* s = va_arg(in.v, const char*); Py_ssize_t n = -1; if (*f == '#') { ++f; n = va_arg(in.v, Py_ssize_t); } if (!s) return V::Nil(); if (n < 0) n = (Py_ssize_t)std::strlen(s); return c == 'y' ? bytes(std::string(s, (size_t)n)) : take(PyUnicode_FromStringAndSize(s, n), "Py_BuildValue"); }
        }
        raise(E_SystemError, "bad format char passed to Py_BuildValue");
    }
    std::vector<V> all() { std::vector<V> r; for (;;) { while (*f == ',' || *f == ' ') ++f; if (!*f) return r; r.push_back(one()); } }
};
V built(const char* f, Lists& in) { auto v = Builder{in, f}.all(); return v.empty() ? V::Nil() : v.size() == 1 ? v[0] : tuple(std::move(v)); }
std::vector<V> arguments(const char* f, Lists& in) { if (!f) return {}; auto v = Builder{in, f}.all(); if (v.size() == 1 && v[0].is(K_TUPLE)) return v[0].as<TupleObj>()->v; return v; }

V module_named(const char* name) { V all = getattr(native_module("sys"), intern("modules")), m; if (!map_get(all, str(name), m)) raise(E_ImportError, std::string("the program does not contain the module ") + name); return m; }
void fill_module(const V& m, PyMethodDef* f, const char* name) { for (; f && f->ml_name; ++f) def(m, f->ml_name, function(f, m, name, false)); }
struct State { PyModuleDef* def; void* memory; PyObject* shown; };      // of modules, which live as long as the program
std::unordered_map<ModuleObj*, State>& states() { static auto* m = new std::unordered_map<ModuleObj*, State>; return *m; }
void new_state(const V& m, PyModuleDef* d) { states()[m.as<ModuleObj>()] = {d, d->m_size > 0 ? calloc(1, (size_t)d->m_size) : nullptr, box(m)}; }
std::unordered_map<PyTypeObject*, PyObject*>& modules_of_types() { static auto* m = new std::unordered_map<PyTypeObject*, PyObject*>; return *m; }
struct Capsule { PyObject_HEAD void* p; const char* name; PyCapsule_Destructor del; void* context; };
void drop_capsule(PyObject* o) { auto c = (Capsule*)o; if (c->del) c->del(o); PyObject_Free(o); }
PyObject* show_capsule(PyObject* o) { auto c = (Capsule*)o; return c->name ? PyUnicode_FromFormat("<capsule object \"%s\" at %p>", c->name, (void*)o) : PyUnicode_FromFormat("<capsule object NULL at %p>", (void*)o); }
void drop_box(PyObject* p) { auto b = reinterpret_cast<Box*>(p); if (b->v.t == OBJ) if (auto i = shown().find(b->v.o); i != shown().end() && i->second == p) shown().erase(i); if (auto x = b->x.get()) { for (auto q : x->kept) Py_XDECREF(q); for (auto& e : x->found) Py_XDECREF(e.second); for (auto& e : x->numbers) Py_XDECREF(e.second); } delete b; }
PyObject* exception(PyObject* t, const V& v, bool with) {      // sets it
    safe(0, [&] { V c = value(t); if (with && v.is(K_INST) && c.is(K_CLASS) && isinstance(v, c)) error() = v; else if (!with || v.none()) error() = callv(c); else if (v.is(K_TUPLE)) { auto& x = v.as<TupleObj>()->v; error() = call(c, Args{x.data(), (int)x.size(), nullptr}); } else error() = callv(c, v); add_context(error()); return 0; }); return nullptr;
}
// tp_new of the types of the program. For a type of C that comes from one, with fields of its own: the object of C, and beside it the value that it also is.
PyObject* new_value(PyTypeObject* t, PyObject* a, PyObject* k) {
    return safe((PyObject*)nullptr, [&] {
        auto from = t; while (from->tp_flags & Viper_TPFLAGS_VALUE) from = from->tp_base; V c = class_of_type(from); std::vector<V> x = a ? to_vec(value(a)) : std::vector<V>(); KW kw; if (k) for (auto& n : to_vec(value(k))) kw.v.push_back({name_id(n), getitem(value(k), n)});
        if (from == t) { x.insert(x.begin(), c); return box(call(getattr(c, intern("__new__")), Args{x.data(), (int)x.size(), k ? &kw : nullptr})); }
        V v = call(c, Args{x.data(), (int)x.size(), k ? &kw : nullptr}); PyObject* o = t->tp_alloc(t, 0); if (o) left()[o].payload = v; return o; });
}
template <PyTypeObject* T> int init_as(PyObject* o, PyObject* a, PyObject* k) {      // __init__ of a built-in type
    return safe(-1, [&] { V f = getattr(class_of_type(T), intern("__init__")), all = a ? value(a) : vp::tuple({}); std::vector<V> x{value(o)}; for (auto& v : to_vec(all)) x.push_back(v); KW kw; if (k) for (auto& n : to_vec(value(k))) kw.v.push_back({name_id(n), getitem(value(k), n)}); call(f, Args{x.data(), (int)x.size(), k ? &kw : nullptr}); return 0; });
}
void start() {
    static bool ready = false; if (ready) return; ready = true;
    const std::pair<PyTypeObject*, const char*> T[] = {{&PyType_Type, "type"}, {&PyBaseObject_Type, "object"}, {&PyLong_Type, "int"}, {&PyBool_Type, "bool"}, {&PyFloat_Type, "float"}, {&PyUnicode_Type, "str"}, {&PyBytes_Type, "bytes"}, {&PyByteArray_Type, "bytearray"}, {&PyTuple_Type, "tuple"}, {&PyList_Type, "list"}, {&PyDict_Type, "dict"}, {&PySlice_Type, "slice"}, {&PyComplex_Type, "complex"}, {&PySet_Type, "set"}, {&PyFrozenSet_Type, "frozenset"}, {&PyMemoryView_Type, "memoryview"}, {&PyProperty_Type, "property"}, {&PySuper_Type, "super"}, {&PyEnum_Type, "enumerate"}, {&PyRange_Type, "range"}};
    for (auto& t : T) { V c = bi(t.second); t.first->ob_base.ob_base = {1, &PyType_Type, new V(c), C_OBJECT}; t.first->tp_name = t.second; types()[c.as<ClassObj>()] = t.first; if (t.first == &PyBaseObject_Type) t.first->tp_new = [](PyTypeObject* k, PyObject*, PyObject*) { return PyType_GenericAlloc(k, 0); }; else { V f; if (try_getattr(c, intern("__iter__"), f)) t.first->tp_iter = PyObject_GetIter; t.first->tp_new = new_value; t.first->tp_dealloc = [](PyObject* o) { Py_TYPE(o)->tp_free(o); }; } }
    const std::pair<PyTypeObject*, V> K[] = {{&PyModule_Type, type_of(native_module("sys"))}, {&PyCFunction_Type, type_of(bi("len"))}, {&PyMethodDescr_Type, type_of(getattr(bi("str"), intern("upper")))}};
    for (auto& t : K) { auto c = t.second.as<ClassObj>(); t.first->ob_base.ob_base = {1, &PyType_Type, new V(c), C_OBJECT}; t.first->tp_name = strdup(c->name.c_str()); types()[c] = t.first; }
    PyType_Type.tp_dictoffset = offsetof(PyTypeObject, tp_dict);
    PyList_Type.tp_init = init_as<&PyList_Type>; PyDict_Type.tp_init = init_as<&PyDict_Type>; for (auto t : {&PyList_Type, &PyDict_Type}) t->tp_basicsize = sizeof(PyObject);
    PyCapsule_Type.tp_name = "PyCapsule"; PyCapsule_Type.tp_basicsize = sizeof(Capsule); PyCapsule_Type.tp_dealloc = drop_capsule; PyCapsule_Type.tp_repr = show_capsule;
    const Py_ssize_t forever = (Py_ssize_t)1 << 60; auto constant = [&](PyObject& o, const V& v, int kind) { o = {forever, c_type(type_of(v)), nullptr, kind}; }; constant(_Py_NoneStruct, V::Nil(), IS_NONE); constant(_Py_NotImplementedStruct, NotImplemented, IS_NOTIMPL); constant(_Py_EllipsisObject, EllipsisV, IS_ELLIPSIS); _Py_TrueStruct = {forever, &PyBool_Type, nullptr, IS_TRUE}; _Py_FalseStruct = {forever, &PyBool_Type, nullptr, IS_FALSE};
#define X(n) PyExc_##n = box(E_##n);
    VIPER_EXCEPTIONS
#undef X
}
}
namespace capi {
static thread_local const char* loading = nullptr;      // the whole name of the module whose PyInit_ function runs: it only knows the last part
V load(const char* name, PyObject* (*init)()) {
    struct Now { const char* before = loading; Now(const char* n) { loading = n; } ~Now() { loading = before; } } now(name);
    start(); PyObject* p = init(); if (!p) throw_pending(name); done(name); if (p->kind == VALUE) { V m = value(p); m.as<ModuleObj>()->name = name; return m; }
    auto d = reinterpret_cast<PyModuleDef*>(p); V m;
    for (auto s = d->m_slots; s && s->slot; ++s) if (s->slot == Py_mod_create) {      // it makes its module itself
        AttrMap ns; std::string all = name; auto dot = all.rfind('.'); V c = make_class("ModuleSpec", {}, ns, nullptr, KW()), spec = callv(c); for (auto& e : std::initializer_list<std::pair<const char*, V>>{{"name", str(name)}, {"parent", str(dot == std::string::npos ? "" : all.substr(0, dot))}, {"origin", V::Nil()}, {"loader", V::Nil()}, {"submodule_search_locations", V::Nil()}}) setattr(spec, intern(e.first), e.second);
        Held h(spec); m = take(reinterpret_cast<PyObject* (*)(PyObject*, PyModuleDef*)>(s->value)(h, d), name); if (!m.is(K_MODULE)) raise(E_ImportError, std::string(name) + " makes a module that is not one, which Viper does not support"); m.as<ModuleObj>()->name = name;
    }
    if (!m.set()) m = new_module(name, {}); fill_module(m, d->m_methods, name); if (d->m_doc) setattr(m, intern("__doc__"), str(d->m_doc)); new_state(m, d);
    for (auto s = d->m_slots; s && s->slot; ++s) if (s->slot == Py_mod_exec) { Held h(m); if (reinterpret_cast<int (*)(PyObject*)>(s->value)(h)) throw_pending(name); done(name); };
    return m;
}
}
V mod_capi() { return new_module("_capi", {}); }      // nothing to import: linked in for the C modules
}
using namespace vp;
extern "C" {
PyObject _Py_NoneStruct, _Py_TrueStruct, _Py_FalseStruct, _Py_NotImplementedStruct, _Py_EllipsisObject;
PyTypeObject PyType_Type, PyBaseObject_Type, PyLong_Type, PyBool_Type, PyFloat_Type, PyUnicode_Type, PyBytes_Type, PyByteArray_Type, PyTuple_Type, PyList_Type, PyDict_Type, PySlice_Type, PyCapsule_Type;
#define X(n) PyObject* PyExc_##n;
VIPER_EXCEPTIONS
#undef X
#define OBJECT(...) return safe((PyObject*)nullptr, [&]() -> PyObject* { __VA_ARGS__ })
#define STATUS(...) return safe(-1, [&]() -> int { __VA_ARGS__ })
void _Py_Dealloc(PyObject* o) {
    if (o->kind == VALUE) drop_box(o); else if (o->kind) o->ob_refcnt = (Py_ssize_t)1 << 60; else if (o->ob_type == &PyType_Type) o->ob_refcnt = 1; else { V before; std::swap(before, error()); bool also = o->ob_type->tp_flags & Viper_TPFLAGS_VALUE; if (o->ob_type->tp_dealloc) o->ob_type->tp_dealloc(o); else free(o); if (also) left().erase(o); std::swap(before, error()); }
}
// types
static void inherit(PyTypeObject* t, const PyTypeObject* b) {        // the slots that t leaves empty
#define FROM(n) if (!t->n) t->n = b->n;
    FROM(tp_as_async) FROM(tp_vectorcall_offset) FROM(tp_dictoffset) FROM(tp_weaklistoffset) FROM(tp_descr_get) FROM(tp_dealloc) FROM(tp_repr) FROM(tp_hash) FROM(tp_call) FROM(tp_str) FROM(tp_getattro) FROM(tp_setattro) FROM(tp_traverse) FROM(tp_clear) FROM(tp_richcompare) FROM(tp_iter) FROM(tp_iternext) FROM(tp_init) FROM(tp_alloc) FROM(tp_new) FROM(tp_free) FROM(tp_basicsize) FROM(tp_itemsize) FROM(tp_as_buffer)
}
int PyType_Ready(PyTypeObject* t) { STATUS(auto& h = t->ob_base.ob_base; if (h.viper) return 0; h.ob_type = &PyType_Type; if (!t->tp_base) t->tp_base = &PyBaseObject_Type; t->tp_dict = &h; h.kind = 0; if (t->tp_base && t->tp_base->tp_flags & Py_TPFLAGS_READY) inherit(t, t->tp_base); if (!t->tp_free) t->tp_free = free; if (!t->tp_alloc) t->tp_alloc = PyType_GenericAlloc; V c = make_type(t); h.viper = new V(c); types()[c.as<ClassObj>()] = t; t->tp_flags |= Py_TPFLAGS_READY; return 0;); }
int PyType_IsSubtype(PyTypeObject* a, PyTypeObject* b) { return a == b || safe(0, [&] { return (int)class_of_type(a).as<ClassObj>()->subof(class_of_type(b).as<ClassObj>()); }); }
int PyObject_TypeCheck(PyObject* o, PyTypeObject* t) { return PyType_IsSubtype(o->ob_type, t); }
PyObject* PyType_GenericAlloc(PyTypeObject* t, Py_ssize_t n) { auto o = (PyObject*)calloc(1, (size_t)(t->tp_basicsize + n * t->tp_itemsize)); return o ? PyObject_Init(o, t) : PyErr_NoMemory(); }
PyObject* PyType_GenericNew(PyTypeObject* t, PyObject*, PyObject*) { if (t->tp_base && t->tp_base != &PyBaseObject_Type && !t->tp_new) OBJECT(return box(callv(class_of_type(t)));); return PyType_GenericAlloc(t, 0); }
PyObject* PyObject_Init(PyObject* o, PyTypeObject* t) { *o = {1, t, nullptr, C_OBJECT}; return o; }
PyObject* _PyObject_New(PyTypeObject* t) { auto o = (PyObject*)malloc((size_t)t->tp_basicsize); return o ? PyObject_Init(o, t) : PyErr_NoMemory(); }
// modules
PyObject* PyModuleDef_Init(PyModuleDef* d) { d->m_base.ob_base = {(Py_ssize_t)1 << 60, &PyBaseObject_Type, nullptr, C_OBJECT}; return &d->m_base.ob_base; }
PyObject* PyModule_Create2(PyModuleDef* d, int) { OBJECT(const char* name = d->m_name; if (const char *whole = vp::capi::loading, *last = whole ? std::strrchr(whole, '.') : nullptr; last && !std::strcmp(last + 1, name)) name = whole; V m = new_module(name, {}); fill_module(m, d->m_methods, name); if (d->m_doc) setattr(m, intern("__doc__"), str(d->m_doc)); new_state(m, d); return box(m);); }
void* PyModule_GetState(PyObject* m) { V v = value(m); auto i = states().find(v.is(K_MODULE) ? v.as<ModuleObj>() : nullptr); return i == states().end() ? nullptr : i->second.memory; }
PyModuleDef* PyModule_GetDef(PyObject* m) { V v = value(m); auto i = states().find(v.is(K_MODULE) ? v.as<ModuleObj>() : nullptr); return i == states().end() ? nullptr : i->second.def; }
PyObject* PyState_FindModule(PyModuleDef* d) { for (auto& e : states()) if (e.second.def == d) return e.second.shown; return nullptr; }
PyObject* PyModule_GetDict(PyObject* m) { return m; }
int PyModule_AddObjectRef(PyObject* m, const char* n, PyObject* v) { if (v) Py_INCREF(v); /* for as long as the module, that is always */ return v ? PyObject_SetAttrString(m, n, v) : (error().set() ? -1 : bad_call()); }
int PyModule_AddObject(PyObject* m, const char* n, PyObject* v) { int r = PyModule_AddObjectRef(m, n, v); if (!r) Py_DECREF(v); return r; }
int PyModule_AddIntConstant(PyObject* m, const char* n, long v) { STATUS(setattr(value(m), intern(n), V::Int(v)); return 0;); }
int PyModule_AddStringConstant(PyObject* m, const char* n, const char* v) { STATUS(setattr(value(m), intern(n), str(v)); return 0;); }
PyObject* PyImport_ImportModule(const char* name) { OBJECT(callv(bi("__import__"), str(name)); return box(module_named(name));); }
// errors
void PyErr_SetString(PyObject* t, const char* s) { exception(t, str(s), true); }
void PyErr_SetObject(PyObject* t, PyObject* v) { exception(t, value(v), true); }
void PyErr_SetNone(PyObject* t) { exception(t, V(), false); }
PyObject* PyErr_FormatV(PyObject* t, const char* f, va_list a) { Lists l; va_copy(l.v, a); safe(0, [&] { V s = str(formatted(f, l.v)); exception(t, s, true); return 0; }); va_end(l.v); return nullptr; }
PyObject* PyErr_Format(PyObject* t, const char* f, ...) { va_list a; va_start(a, f); PyErr_FormatV(t, f, a); va_end(a); return nullptr; }
PyObject* PyErr_Occurred(void) { return error().set() ? (PyObject*)type_for(error()) : nullptr; }
void PyErr_Clear(void) { V e; std::swap(e, error()); }
int PyErr_GivenExceptionMatches(PyObject* e, PyObject* t) { return e && t && safe(0, [&] { V v = value(e); return (int)(v.is(K_CLASS) ? issubclass(v, value(t)) : exc_match(v, value(t))); }); }
int PyErr_ExceptionMatches(PyObject* t) { return error().set() && safe(0, [&] { return (int)exc_match(error(), value(t)); }); }
PyObject* PyErr_NoMemory(void) { return exception(PyExc_MemoryError, V(), false); }
PyObject* PyErr_SetFromErrno(PyObject* t) { int code = errno; safe(0, [&] { V c = value(t); if (c.o == E_OSError.o) os_error(code); error() = callv(c, V::Int(code), str(std::strerror(code))); return 0; }); return nullptr; }
void PyErr_Print(void) { safe(0, [&] { V e; std::swap(e, error()); if (e.set()) callm(native_module("sys"), intern("excepthook"), type_of(e), e, traceback_of(e)); return 0; }); PyErr_Clear(); }
void PyErr_WriteUnraisable(PyObject*) { PyErr_Print(); }
PyObject* PyErr_GetRaisedException(void) { V e; std::swap(e, error()); return e.set() ? box(e) : nullptr; }
void PyErr_SetRaisedException(PyObject* e) { PyErr_Clear(); if (e) { error() = value(e); Py_DECREF(e); } }
void PyErr_Fetch(PyObject** t, PyObject** v, PyObject** tb) { *tb = nullptr; *v = PyErr_GetRaisedException(); *t = *v ? Py_NewRef(Py_TYPE(*v)) : nullptr; }
void PyErr_Restore(PyObject* t, PyObject* v, PyObject* tb) { PyErr_Clear(); if (t) exception(t, v ? value(v) : V(), v != nullptr); Py_XDECREF(t); Py_XDECREF(v); Py_XDECREF(tb); }
int PyErr_WarnEx(PyObject* t, const char* s, Py_ssize_t level) { STATUS(callm(module_named("warnings"), intern("warn"), str(s), value(t), V::Int(level)); return 0;); }
int PyErr_BadArgument(void) { PyErr_SetString(PyExc_TypeError, "bad argument type for built-in operation"); return 0; }
void PyErr_BadInternalCall(void) { bad_call(); }
int PyErr_CheckSignals(void) { STATUS(if (signals_pending()) run_signals(); return 0;); }
PyObject* PyErr_NewException(const char* name, PyObject* base, PyObject* d) { OBJECT(std::string full = name; size_t dot = full.rfind('.'); AttrMap ns; ns.put(intern("__module__"), str(full.substr(0, dot))); if (d) for (auto& k : to_vec(value(d))) ns.put(name_id(k), getitem(value(d), k)); V b = base ? value(base) : E_Exception; return box(make_class(full.substr(dot + 1).c_str(), b.is(K_TUPLE) ? to_vec(b) : std::vector<V>{b}, ns, nullptr, KW()));); }
static PyObject* os_failure(PyObject* t, int code, const char* text, PyObject* file, int win) {
    safe(0, [&] { V f = file ? value(file) : V::Nil(); error() = win ? callv(value(t), V::Int(0), str(text), f, V::Int(win)) : file ? callv(value(t), V::Int(code), str(text), f) : callv(value(t), V::Int(code), str(text)); return 0; }); return nullptr;
}
PyObject* PyErr_SetFromErrnoWithFilenameObject(PyObject* t, PyObject* file) { int code = errno; return os_failure(t, code, std::strerror(code), file, 0); }
PyObject* PyErr_SetFromErrnoWithFilename(PyObject* t, const char* file) { int code = errno; PyObject* f = file ? PyUnicode_DecodeFSDefault(file) : nullptr; errno = code; PyErr_SetFromErrnoWithFilenameObject(t, f); Py_XDECREF(f); return nullptr; }
#ifdef _WIN32
extern "C" { __declspec(dllimport) unsigned long __stdcall GetLastError(); __declspec(dllimport) unsigned long __stdcall FormatMessageW(unsigned long, const void*, unsigned long, unsigned long, wchar_t*, unsigned long, void*); }
PyObject* PyErr_SetExcFromWindowsErrWithFilenameObject(PyObject* t, int code, PyObject* file) {
    if (!code) code = (int)GetLastError(); wchar_t w[1024]; unsigned long n = FormatMessageW(0x1200, nullptr, (unsigned long)code, 0, w, 1024, nullptr); while (n && (w[n - 1] <= L' ' || w[n - 1] == L'.')) --n;
    PyObject* m = PyUnicode_FromWideChar(w, (Py_ssize_t)n); if (!m) return nullptr; std::string text = n ? PyUnicode_AsUTF8(m) : "Windows Error 0x" + [&] { char b[20]; std::snprintf(b, sizeof b, "%x", (unsigned)code); return std::string(b); }(); Py_DECREF(m); return os_failure(t, 0, text.c_str(), file, code);
}
PyObject* PyErr_SetExcFromWindowsErr(PyObject* t, int code) { return PyErr_SetExcFromWindowsErrWithFilenameObject(t, code, nullptr); }
PyObject* PyErr_SetFromWindowsErr(int code) { return PyErr_SetExcFromWindowsErrWithFilenameObject(PyExc_OSError, code, nullptr); }
PyObject* PyErr_SetExcFromWindowsErrWithFilename(PyObject* t, int code, const char* file) { if (!code) code = (int)GetLastError(); PyObject* f = file ? PyUnicode_DecodeFSDefault(file) : nullptr; PyErr_SetExcFromWindowsErrWithFilenameObject(t, code, f); Py_XDECREF(f); return nullptr; }
PyObject* PyErr_SetFromWindowsErrWithFilename(int code, const char* file) { return PyErr_SetExcFromWindowsErrWithFilename(PyExc_OSError, code, file); }
#endif
PyObject* PyErr_NewExceptionWithDoc(const char* name, const char* doc, PyObject* base, PyObject* d) { PyObject* e = PyErr_NewException(name, base, d); if (e && doc) safe(0, [&] { setattr(value(e), intern("__doc__"), str(doc)); return 0; }); return e; }
// types made while the program runs
PyObject* PyType_FromModuleAndSpec(PyObject* m, PyType_Spec* spec, PyObject* bases) {
    auto t = new PyTypeObject(); struct Tables { PyAsyncMethods a; PyNumberMethods n; PySequenceMethods s; PyMappingMethods m; PyBufferProcs b; }; auto x = new Tables();      // types live for ever
    t->tp_name = strdup(spec->name); t->tp_basicsize = spec->basicsize; t->tp_itemsize = spec->itemsize; t->tp_flags = spec->flags | Py_TPFLAGS_HEAPTYPE; const char* odd = nullptr; if (bases) t->tp_base = (PyTypeObject*)(PyTuple_Check(bases) ? PyTuple_GetItem(bases, 0) : bases);
    for (auto s = spec->slots; s && s->slot; ++s) switch (s->slot) {
#define SLOT(n, where) case Py_##n: { auto& to = where; to = (std::remove_reference_t<decltype(to)>)s->pfunc; break; }
#define TP(n) SLOT(n, t->n)
        TP(tp_alloc) TP(tp_base) TP(tp_call) TP(tp_clear) TP(tp_dealloc) TP(tp_del) TP(tp_descr_get) TP(tp_descr_set) TP(tp_doc) TP(tp_getattr) TP(tp_getattro) TP(tp_hash) TP(tp_init) TP(tp_is_gc) TP(tp_iter) TP(tp_iternext) TP(tp_methods) TP(tp_new) TP(tp_repr) TP(tp_richcompare)
        TP(tp_setattr) TP(tp_setattro) TP(tp_str) TP(tp_traverse) TP(tp_getset) TP(tp_free) TP(tp_finalize)
#define NB(m) case Py_nb_##m: t->tp_as_number = &x->n; x->n.nb_##m = (decltype(x->n.nb_##m))s->pfunc; break;
        NB(absolute) NB(add) NB(and) NB(bool) NB(divmod) NB(float) NB(floor_divide) NB(index) NB(inplace_add) NB(inplace_and) NB(inplace_floor_divide) NB(inplace_lshift) NB(inplace_multiply) NB(inplace_or) NB(inplace_power) NB(inplace_remainder) NB(inplace_rshift) NB(inplace_subtract) NB(inplace_true_divide) NB(inplace_xor) NB(int) NB(invert) NB(lshift) NB(multiply) NB(negative) NB(or) NB(positive) NB(power) NB(remainder) NB(rshift) NB(subtract) NB(true_divide) NB(xor) NB(matrix_multiply) NB(inplace_matrix_multiply) 
#define AM(n) case Py_##n: t->tp_as_async = &x->a; x->a.n = (decltype(x->a.n))s->pfunc; break;
        AM(am_await) AM(am_aiter) AM(am_anext) AM(am_send) TP(tp_vectorcall)
#define SQ(n) case Py_##n: t->tp_as_sequence = &x->s; x->s.n = (decltype(x->s.n))s->pfunc; break;
        SQ(sq_ass_item) SQ(sq_concat) SQ(sq_contains) SQ(sq_inplace_concat) SQ(sq_inplace_repeat) SQ(sq_item) SQ(sq_length) SQ(sq_repeat)
        case Py_mp_length: t->tp_as_mapping = &x->m; x->m.mp_length = (lenfunc)s->pfunc; break; case Py_mp_subscript: t->tp_as_mapping = &x->m; x->m.mp_subscript = (binaryfunc)s->pfunc; break; case Py_mp_ass_subscript: t->tp_as_mapping = &x->m; x->m.mp_ass_subscript = (objobjargproc)s->pfunc; break;
        case Py_bf_getbuffer: t->tp_as_buffer = &x->b; x->b.bf_getbuffer = (getbufferproc)s->pfunc; break; case Py_bf_releasebuffer: t->tp_as_buffer = &x->b; x->b.bf_releasebuffer = (releasebufferproc)s->pfunc; break;
        case Py_tp_members: { auto& m = *new std::vector<PyMemberDef>; for (auto l : {(const PyMemberDef*)t->tp_members, (const PyMemberDef*)s->pfunc}) for (; l && l->name; ++l) m.push_back(*l); m.push_back({}); t->tp_members = m.data(); break; }      // Cython gives two lists
        default: odd = "a slot of its description";
    }
    if (odd) { PyErr_Format(PyExc_ImportError, "the type %s has %s that Viper does not support", spec->name, odd); return nullptr; }
    if (!t->tp_new) t->tp_new = PyType_GenericNew; if (spec->flags & Py_TPFLAGS_DISALLOW_INSTANTIATION) t->tp_new = nullptr; if (!t->tp_dealloc) t->tp_dealloc = [](PyObject* o) { auto k = Py_TYPE(o); k->tp_free(o); };
    t->ob_base.ob_base.ob_refcnt = 1; if (m) { Py_INCREF(m); modules_of_types()[t] = m; } return PyType_Ready(t) < 0 ? nullptr : (PyObject*)Py_NewRef(t);
}
PyObject* PyType_FromSpecWithBases(PyType_Spec* s, PyObject* bases) { return PyType_FromModuleAndSpec(nullptr, s, bases); }
PyObject* PyType_FromSpec(PyType_Spec* s) { return PyType_FromModuleAndSpec(nullptr, s, nullptr); }
PyObject* PyType_GetModule(PyTypeObject* t) { auto i = modules_of_types().find(t); if (i != modules_of_types().end()) return i->second; PyErr_Format(PyExc_TypeError, "PyType_GetModule: Type '%s' has no associated module", t->tp_name); return nullptr; }
PyObject* PyType_GetModuleByDef(PyTypeObject* t, PyModuleDef*) { return PyType_GetModule(t); }
void* PyType_GetModuleState(PyTypeObject* t) { PyObject* m = PyType_GetModule(t); return m ? PyModule_GetState(m) : nullptr; }
int PyModule_AddType(PyObject* m, PyTypeObject* t) { if (PyType_Ready(t) < 0) return -1; const char* dot = std::strrchr(t->tp_name, '.'); return PyModule_AddObjectRef(m, dot ? dot + 1 : t->tp_name, (PyObject*)t); }
void _PyArg_BadArgument(const char* name, const char* what, const char* expected, PyObject* given) { PyErr_Format(PyExc_TypeError, "%.200s() %.200s must be %.50s, not %.50s", name, what, expected, given == Py_None ? "None" : Py_TYPE(given)->tp_name); }
int _PyArg_CheckPositional(const char* name, Py_ssize_t n, Py_ssize_t least, Py_ssize_t most) {
    if (n >= least && n <= most) return 1; Py_ssize_t k = n < least ? least : most; const char* how = least == most ? "" : n < least ? "at least " : "at most ";
    if (name) PyErr_Format(PyExc_TypeError, "%.200s expected %s%zd argument%s, got %zd", name, how, k, k == 1 ? "" : "s", n); else PyErr_Format(PyExc_TypeError, "unpacked tuple should have %s%zd element%s, but has %zd", how, k, k == 1 ? "" : "s", n); return 0;
}
PyObject* _PyNumber_Index(PyObject* o) { return PyNumber_Index(o); }
PyObject** Viper_TupleItems(PyObject* t) {
    struct Ring { PyObject** p[32] = {}; unsigned at = 0; ~Ring() { for (auto q : p) std::free(q); } }; static thread_local Ring ring;      // from malloc: at the end of the thread it goes without the global lock
    auto& r = ring.p[ring.at++ % 32]; Py_ssize_t n = PyTuple_Size(t); std::free(r); r = (PyObject**)std::calloc((size_t)n + 1, sizeof(PyObject*)); if (!r) throw std::bad_alloc(); for (Py_ssize_t i = 0; i < n; ++i) r[i] = PyTuple_GetItem(t, i); return r;
}
PyObject* const* _PyArg_UnpackKeywords(PyObject* const* args, Py_ssize_t n, PyObject* kw, PyObject* names, _PyArg_Parser* p, int least, int most, int least_kw, PyObject** to) {
    const char* f = p->fname ? p->fname : "function"; const char* c = p->fname ? "()" : ""; int all = 0, only = 0; while (p->keywords[all]) { if (!*p->keywords[all]) only = all + 1; ++all; }
    Py_ssize_t nk = kw ? PyDict_Size(kw) : names ? PyTuple_Size(names) : 0, used = 0; if (nk && kw) names = nullptr;
    if (!nk && !least_kw && n >= least && n <= most && args) return args;
    if (n + nk > all) { PyErr_Format(PyExc_TypeError, "%.200s%s takes %s %d %sargument%s (%zd given)", f, c, "at most", all, n ? "" : "keyword ", all == 1 ? "" : "s", n + nk); return nullptr; }
    if (n > most) { if (!most) PyErr_Format(PyExc_TypeError, "%.200s%s takes no positional arguments", f, c); else PyErr_Format(PyExc_TypeError, "%.200s%s takes %s %d positional argument%s (%zd given)", f, c, least < most ? "at most" : "exactly", most, most == 1 ? "" : "s", n); return nullptr; }
    if (n < std::min(only, least)) { int k = std::min(only, least); PyErr_Format(PyExc_TypeError, "%.200s%s takes %s %d positional argument%s (%zd given)", f, c, k < most ? "at least" : "exactly", k, k == 1 ? "" : "s", n); return nullptr; }
    auto given = [&](const char* k) -> PyObject* {
        if (kw) return nk ? PyDict_GetItemString(kw, k) : nullptr;
        for (Py_ssize_t i = 0; i < nk; ++i) { const char* s = PyUnicode_AsUTF8(PyTuple_GetItem(names, i)); if (s && !std::strcmp(s, k)) return args[n + i]; } return nullptr; };
    int need = least_kw ? most + least_kw : least;
    for (int i = 0; i < all; ++i) {
        PyObject* v = i < n ? args[i] : i < only ? nullptr : given(p->keywords[i]); if (i >= n && v) ++used;
        if (i >= n && i >= only && !v && i < need) { PyErr_Format(PyExc_TypeError, "%.200s%s missing required argument '%s' (pos %i)", f, c, p->keywords[i], i + 1); return nullptr; }
        to[i] = v;
    }
    if (used == nk) return to;
    for (int i = only; i < n; ++i) if (given(p->keywords[i])) { PyErr_Format(PyExc_TypeError, "argument for %.200s%s given by name ('%s') and position (%d)", f, c, p->keywords[i], i + 1); return nullptr; }
    std::vector<V> ks; PyObject *key, *val; Py_ssize_t at = 0; if (kw) while (PyDict_Next(kw, &at, &key, &val)) ks.push_back(value(key)); else for (Py_ssize_t i = 0; i < nk; ++i) ks.push_back(value(PyTuple_GetItem(names, i)));
    for (auto& k : ks) { if (!k.is(K_STR)) { PyErr_SetString(PyExc_TypeError, "keywords must be strings"); return nullptr; } bool known = false; for (int i = only; i < all; ++i) known |= k.as<StrObj>()->s == p->keywords[i];
        if (!known) { PyErr_Format(PyExc_TypeError, "%.200s%s got an unexpected keyword argument '%s'", f, c, k.as<StrObj>()->s.c_str()); return nullptr; } }
    return to;
}
int PyType_Check_(PyObject* o) { return o->ob_type == &PyType_Type; }
int PyModule_Check_(PyObject* o) { return o->kind == VALUE && boxed(o).is(K_MODULE); }
PyObject* PyCFunction_NewEx(PyMethodDef* m, PyObject* self, PyObject* mod) { OBJECT(std::string name = mod ? to_str(value(mod)) : ""; return box(function(m, self ? value(self) : V(), mod ? strdup(name.c_str()) : nullptr, false));); }
// numbers
int PyLong_Check_(PyObject* o) { if (o->kind == IS_TRUE || o->kind == IS_FALSE) return 1; if (o->kind != VALUE) return 0; const V& v = unwrapped(boxed(o)); return v.t == INT || v.t == BOOL || v.is(K_BIG); }
int PyFloat_Check_(PyObject* o) { return o->kind == VALUE && unwrapped(boxed(o)).t == FLOAT; }
#define CHECK(name, test) int name(PyObject* o) { if (o->kind != VALUE && !(o->kind == C_OBJECT && o->ob_type->tp_flags & Viper_TPFLAGS_VALUE)) return 0; const V& v = unwrapped(boxed(o)); return test; }
CHECK(PyUnicode_Check_, v.is(K_STR)) CHECK(PyBytes_Check_, v.is(K_BYTES) && !v.as<BytesObj>()->mut) CHECK(PyByteArray_Check_, v.is(K_BYTES) && v.as<BytesObj>()->mut) CHECK(PyTuple_Check_, v.is(K_TUPLE)) CHECK(PyList_Check_, v.is(K_LIST)) CHECK(PyDict_Check_, v.is(K_DICT))
PyObject* PyBool_FromLong(long x) { return Py_NewRef(x ? Py_True : Py_False); }
PyObject* PyLong_FromLongLong(long long x) { return box(V::Int(x)); }
PyObject* PyLong_FromLong(long x) { return box(V::Int(x)); }
PyObject* PyLong_FromSsize_t(Py_ssize_t x) { return box(V::Int(x)); }
PyObject* PyLong_FromUnsignedLongLong(unsigned long long x) { OBJECT(return box(from_unsigned(x));); }
PyObject* PyLong_FromUnsignedLong(unsigned long x) { return PyLong_FromUnsignedLongLong(x); }
PyObject* PyLong_FromSize_t(size_t x) { return PyLong_FromUnsignedLongLong(x); }
PyObject* PyLong_FromVoidPtr(void* p) { return PyLong_FromUnsignedLongLong((uintptr_t)p); }
PyObject* PyLong_FromDouble(double x) { OBJECT(return box(callv(bi("int"), V::Flt(x)));); }
long PyLong_AsLong(PyObject* o) { return as_signed<long>(o, "Python int too large to convert to C long"); }
int PyLong_AsInt(PyObject* o) { return as_signed<int>(o, "Python int too large to convert to C int"); }
long long PyLong_AsLongLong(PyObject* o) { return as_signed<long long>(o, "int too big to convert"); }
Py_ssize_t PyLong_AsSsize_t(PyObject* o) { return as_signed<Py_ssize_t>(o, "Python int too large to convert to C ssize_t"); }
unsigned long PyLong_AsUnsignedLong(PyObject* o) { return as_unsigned<unsigned long>(o, "Python int too large to convert to C unsigned long"); }
unsigned long long PyLong_AsUnsignedLongLong(PyObject* o) { return as_unsigned<unsigned long long>(o, "int too big to convert"); }
size_t PyLong_AsSize_t(PyObject* o) { return as_unsigned<size_t>(o, "Python int too large to convert to C size_t"); }
unsigned long PyLong_AsUnsignedLongMask(PyObject* o) { return safe((unsigned long)-1, [&] { return (unsigned long)low_bits(index_value(o)); }); }
unsigned long long PyLong_AsUnsignedLongLongMask(PyObject* o) { return safe((unsigned long long)-1, [&] { return (unsigned long long)low_bits(index_value(o)); }); }
double PyLong_AsDouble(PyObject* o) { return safe(-1.0, [&] { return number(index_value(o)); }); }
void* PyLong_AsVoidPtr(PyObject* o) { return safe((void*)nullptr, [&] { return (void*)(uintptr_t)low_bits(index_value(o)); }); }
PyObject* PyFloat_FromDouble(double x) { return box(V::Flt(x)); }
double PyFloat_AsDouble(PyObject* o) {
    return safe(-1.0, [&] {
        V v = value(o); const V& u = unwrapped(v); if (u.t == FLOAT) return u.f; if (u.t == INT) return (double)u.i; if (u.t == BOOL) return (double)u.b; if (u.is(K_BIG)) return number(u);
        static int fl = intern("__float__"), ix = intern("__index__"); V f; if (v.is(K_INST) && try_getattr(v, fl, f)) { V r = callv(f); if (unwrapped(r).t != FLOAT) raise(E_TypeError, type_name(v) + ".__float__ returned non-float (type " + type_name(r) + ")"); return unwrapped(r).f; } if (v.is(K_INST) && try_getattr(v, ix, f)) return number(index_value(o));
        raise(E_TypeError, "must be real number, not " + type_name(v)); });
}
int PyIndex_Check(PyObject* o) { return PyLong_Check(o) || safe(0, [&] { V v = value(o), f; return (int)(v.is(K_INST) && try_getattr(type_of(v), intern("__index__"), f)); }); }
int PyNumber_Check(PyObject* o) { return o && (PyIndex_Check(o) || PyFloat_Check(o) || safe(0, [&] { V v = value(o), f; return (int)(v.is(K_CPLX) || v.is(K_INST) && (try_getattr(type_of(v), intern("__int__"), f) || try_getattr(type_of(v), intern("__float__"), f))); })); }
Py_ssize_t PyNumber_AsSsize_t(PyObject* o, PyObject* exc) { return safe((Py_ssize_t)-1, [&] { V v = index_value(o); if (v.t == INT) return (Py_ssize_t)v.i; if (exc) raise(value(exc), "cannot fit '" + type_name(value(o)) + "' into an index-sized integer"); return v.as<BigObj>()->neg ? PY_SSIZE_T_MIN : PY_SSIZE_T_MAX; }); }
PyObject* PyNumber_Index(PyObject* o) { OBJECT(return box(index_value(o));); }
PyObject* PyNumber_Long(PyObject* o) { OBJECT(return box(callv(bi("int"), value(o)));); }
PyObject* PyNumber_Float(PyObject* o) { OBJECT(return box(callv(bi("float"), value(o)));); }
// text and bytes
static PyObject* decoded(const char* s, Py_ssize_t n, const char* how, const char* errors) { OBJECT(if (n < 0) n = (Py_ssize_t)strlen(s); std::string x(s, (size_t)n); bool ascii = true; for (char c : x) ascii &= !(c & 128); return box(ascii ? str(std::move(x)) : callm(bytes(std::move(x)), intern("decode"), str(how), str(errors ? errors : "strict")));); }
static PyObject* encoded(PyObject* o, const char* how) { OBJECT(if (!PyUnicode_Check(o)) raise(E_TypeError, "bad argument type for built-in operation"); return box(callm(value(o), intern("encode"), str(how)));); }
PyObject* PyUnicode_FromStringAndSize(const char* s, Py_ssize_t n) { return decoded(s ? s : "", s ? n : 0, "utf-8", nullptr); }
PyObject* PyUnicode_FromString(const char* s) { return decoded(s, -1, "utf-8", nullptr); }
PyObject* PyUnicode_InternFromString(const char* s) { return PyUnicode_FromString(s); }
PyObject* PyUnicode_DecodeUTF8(const char* s, Py_ssize_t n, const char* errors) { return decoded(s, n, "utf-8", errors); }
PyObject* PyUnicode_DecodeASCII(const char* s, Py_ssize_t n, const char* errors) { return decoded(s, n, "ascii", errors); }
PyObject* PyUnicode_DecodeLatin1(const char* s, Py_ssize_t n, const char* errors) { return decoded(s, n, "latin-1", errors); }
PyObject* PyUnicode_DecodeFSDefault(const char* s) { return decoded(s, -1, "utf-8", "surrogateescape"); }
PyObject* PyUnicode_DecodeFSDefaultAndSize(const char* s, Py_ssize_t n) { return decoded(s, n, "utf-8", "surrogateescape"); }
PyObject* PyUnicode_Decode(const char* s, Py_ssize_t n, const char* how, const char* errors) {
    OBJECT(V all = bytes(std::string(s, (size_t)n)); return box(callm(all, intern("decode"), str(how ? how : "utf-8"), str(errors ? errors : "strict"))););
}
PyObject* PyUnicode_AsEncodedString(PyObject* o, const char* how, const char* errors) { OBJECT(if (!PyUnicode_Check(o)) raise(E_TypeError, "bad argument type for built-in operation"); return box(callm(value(o), intern("encode"), str(how ? how : "utf-8"), str(errors ? errors : "strict")));); }
wchar_t* PyUnicode_AsWideCharString(PyObject* o, Py_ssize_t* n) {
    PyObject* b = PyUnicode_AsEncodedString(o, sizeof(wchar_t) == 2 ? "utf-16-le" : "utf-32-le", "surrogatepass"); if (!b) return nullptr; size_t k = (size_t)PyBytes_Size(b); auto w = (wchar_t*)PyMem_Malloc(k + sizeof(wchar_t));
    if (!w) PyErr_NoMemory(); else { std::memcpy(w, PyBytes_AsString(b), k); k /= sizeof(wchar_t); w[k] = 0; if (n) *n = (Py_ssize_t)k; else if (std::wcslen(w) != k) { PyMem_Free(w); w = nullptr; PyErr_SetString(PyExc_ValueError, "embedded null character"); } } Py_DECREF(b); return w;
}
int PyUnicode_IS_ASCII_(PyObject* o) { if (PyUnicode_KIND(o) != 1) return 0; auto p = (const unsigned char*)PyUnicode_DATA(o); for (Py_ssize_t n = PyUnicode_GetLength(o); n--;) if (p[n] & 128) return 0; return 1; }
int PyUnicode_Compare(PyObject* a, PyObject* b) { return safe(-1, [&] { int c = to_str(value(a)).compare(to_str(value(b))); return c < 0 ? -1 : c > 0 ? 1 : 0; }); }
PyObject* PyUnicode_AsLatin1String(PyObject* o) { return encoded(o, "latin-1"); }
PyObject* PyUnicode_AsUTF8String(PyObject* o) { return encoded(o, "utf-8"); }
PyObject* PyUnicode_AsASCIIString(PyObject* o) { return encoded(o, "ascii"); }
PyObject* PyUnicode_FromFormatV(const char* f, va_list a) { Lists l; va_copy(l.v, a); auto r = safe((PyObject*)nullptr, [&] { return box(str(formatted(f, l.v))); }); va_end(l.v); return r; }
PyObject* PyUnicode_FromFormat(const char* f, ...) { va_list a; va_start(a, f); auto r = PyUnicode_FromFormatV(f, a); va_end(a); return r; }
PyObject* PyUnicode_FromWideChar(const wchar_t* w, Py_ssize_t n) {
    OBJECT(if (n < 0) n = (Py_ssize_t)wcslen(w);
#ifdef _WIN32
        return box(str(from_wide(w, (size_t)n)));
#else
        V r = list({}); std::string s; for (Py_ssize_t i = 0; i < n; ++i) s += to_str(callv(bi("chr"), V::Int((int64_t)(uint32_t)w[i]))); return box(str(s));
#endif
    );
}
const char* PyUnicode_AsUTF8AndSize(PyObject* o, Py_ssize_t* n) {
    return safe((const char*)nullptr, [&]() -> const char* { if (!PyUnicode_Check(o)) raise(E_TypeError, "bad argument type for built-in operation"); const V& v = unwrapped(boxed(o)); auto s = v.as<StrObj>(); if (!s->ascii()) for (size_t i = 0; i + 1 < s->s.size(); ++i) if (s->s[i] == '\xed' && (s->s[i + 1] & 0x20)) { callm(v, intern("encode"), str("utf-8")); break; } if (n) *n = (Py_ssize_t)s->s.size(); return s->s.c_str(); });
}
const char* PyUnicode_AsUTF8(PyObject* o) { return PyUnicode_AsUTF8AndSize(o, nullptr); }
static Draft* draft(PyObject* o) { return o->kind == VALUE ? reinterpret_cast<Box*>(o)->draft.get() : nullptr; }
Py_ssize_t PyUnicode_GetLength(PyObject* o) { if (auto d = draft(o)) return d->n; if (!PyUnicode_Check(o)) return bad_call(); return unwrapped(boxed(o)).as<StrObj>()->len; }
Py_UCS4* PyUnicode_AsUCS4Copy(PyObject* o) {
    if (!PyUnicode_Check(o)) { bad_call(); return nullptr; } const V v = unwrapped(boxed(o)); auto s = v.as<StrObj>(); auto r = (Py_UCS4*)malloc((size_t)(s->len + 1) * sizeof(Py_UCS4)); if (!r) { PyErr_NoMemory(); return nullptr; } size_t k = 0;
    for (size_t i = 0; i < s->s.size();) { unsigned char c = (unsigned char)s->s[i++]; Py_UCS4 x = c; int more = c < 0xc0 ? 0 : c < 0xe0 ? 1 : c < 0xf0 ? 2 : 3; if (more) x = c & (0x3f >> more); while (more--) x = x << 6 | (s->s[i++] & 0x3f); r[k++] = x; } r[k] = 0; return r;
}
Py_UCS4 PyUnicode_ReadChar(PyObject* o, Py_ssize_t i) { if (auto d = draft(o)) return PyUnicode_READ(d->kind, d->data.data(), i); return safe((Py_UCS4)-1, [&] { return (Py_UCS4)integer(callv(bi("ord"), getitem(value(o), V::Int(i)))); }); }
namespace { struct Wide { V of; int kind = 0; std::string data; }; }
static thread_local std::array<Wide, 4>* last_wide = nullptr;
static const Wide& wide(const V& v) {                          // of a string that is not ASCII; the last ones are kept, since every call from the program makes a new object for it
    static thread_local int next = 0; if (!last_wide) last_wide = new std::array<Wide, 4>; auto& last = *last_wide; for (auto& w : last) if (w.of.t == OBJ && w.of.o == v.o) return w;
    auto s = v.as<StrObj>(); std::vector<Py_UCS4> r; r.reserve((size_t)s->len + 1); Py_UCS4 top = 0;
    for (size_t i = 0; i < s->s.size();) { unsigned char c = (unsigned char)s->s[i++]; Py_UCS4 x = c; int more = c < 0xc0 ? 0 : c < 0xe0 ? 1 : c < 0xf0 ? 2 : 3; if (more) x = c & (0x3f >> more); while (more--) x = x << 6 | (s->s[i++] & 0x3f); r.push_back(x); top = std::max(top, x); }
    r.push_back(0); Wide& w = last[next++ % 4]; w.of = v; w.kind = top < 0x100 ? 1 : top < 0x10000 ? 2 : 4; w.data.resize(r.size() * w.kind);
    for (size_t i = 0; i < r.size(); ++i) if (w.kind == 1) w.data[i] = (char)r[i]; else if (w.kind == 2) ((Py_UCS2*)w.data.data())[i] = (Py_UCS2)r[i]; else ((Py_UCS4*)w.data.data())[i] = r[i];
    return w;
}
int PyUnicode_KIND_(PyObject* o) { if (auto d = draft(o)) return d->kind; const V& v = unwrapped(boxed(o)); return v.as<StrObj>()->ascii() ? 1 : wide(v).kind; }
const void* PyUnicode_DATA_(PyObject* o) {
    if (auto d = draft(o)) return d->data.data();
    const V& v = unwrapped(boxed(o)); auto s = v.as<StrObj>(); if (s->ascii()) return s->s.c_str(); const Wide& w = wide(v);
    if (o->kind != VALUE) return w.data.data(); auto b = reinterpret_cast<Box*>(o); if (!b->more().wide) b->more().wide = std::make_shared<std::string>(w.data); return b->more().wide->data();
}
PyObject* PyUnicode_New(Py_ssize_t n, Py_UCS4 widest) {
    PyObject* o = PyUnicode_FromString(""); if (!o || n <= 0) return o; int kind = widest < 256 ? 1 : widest < 65536 ? 2 : 4; reinterpret_cast<Box*>(o)->draft.reset(new Draft{kind, n, std::string((size_t)(n + 1) * (size_t)kind, '\0')}); return o;
}
int Py_UNICODE_ISSPACE(Py_UCS4 c) { return c == ' ' || c >= 9 && c <= 13 || c >= 0x1c && c <= 0x1f || c == 0x85 || c == 0xa0 || c == 0x1680 || c >= 0x2000 && c <= 0x200a || c == 0x2028 || c == 0x2029 || c == 0x202f || c == 0x205f || c == 0x3000; }
Py_hash_t PyObject_HashNotImplemented(PyObject* o) { PyErr_Format(PyExc_TypeError, "unhashable type: '%.200s'", Py_TYPE(o)->tp_name); return -1; }
int PyUnicode_WriteChar(PyObject* o, Py_ssize_t i, Py_UCS4 c) { auto d = draft(o); if (!d || i < 0 || i >= d->n) return bad_call(); PyUnicode_WRITE(d->kind, &d->data[0], i, c); return 0; }
Py_ssize_t PyUnicode_CopyCharacters(PyObject* to, Py_ssize_t at, PyObject* from, Py_ssize_t start, Py_ssize_t n) { auto d = draft(to); n = std::min(n, PyUnicode_GetLength(from) - start); if (!d || at < 0 || start < 0 || n < 0 || at + n > d->n) return bad_call(); int k = PyUnicode_KIND(from); auto p = PyUnicode_DATA(from); for (Py_ssize_t i = 0; i < n; ++i) PyUnicode_WRITE(d->kind, &d->data[0], at + i, PyUnicode_READ(k, p, start + i)); return n; }
int PyUnicode_Resize(PyObject** o, Py_ssize_t n) { if (auto d = draft(*o)) { d->data.resize((size_t)(n + 1) * (size_t)d->kind); d->n = n; return 0; } PyObject* s = PyUnicode_Substring(*o, 0, n); if (!s) return -1; Py_DECREF(*o); *o = s; return 0; }
PyObject* PyUnicode_FromKindAndData(int kind, const void* p, Py_ssize_t n) {
    OBJECT(std::string s; s.reserve((size_t)n); for (Py_ssize_t i = 0; i < n; ++i) { Py_UCS4 c = PyUnicode_READ(kind, p, i); if (c < 0x80) s += (char)c; else if (c < 0x800) { s += (char)(0xc0 | c >> 6); s += (char)(0x80 | (c & 63)); } else if (c < 0x10000) { s += (char)(0xe0 | c >> 12); s += (char)(0x80 | (c >> 6 & 63)); s += (char)(0x80 | (c & 63)); }
        else if (c < 0x110000) { s += (char)(0xf0 | c >> 18); s += (char)(0x80 | (c >> 12 & 63)); s += (char)(0x80 | (c >> 6 & 63)); s += (char)(0x80 | (c & 63)); } else raise(E_ValueError, "character is not in range [U+0000; U+10ffff]"); } return box(str(s)););
}
static V part(PyObject* o, Py_ssize_t a, Py_ssize_t b) { return getitem(value(o), callv(bi("slice"), V::Int(a), V::Int(b))); }
PyObject* PyUnicode_Substring(PyObject* o, Py_ssize_t a, Py_ssize_t b) { OBJECT(if (a < 0 || b < 0) raise(E_IndexError, "string index out of range"); Held plain(unwrapped(value(o))); return box(part(plain, a, std::max(a, b)));); }      // a plain str, also from a class of its own
PyObject* PySequence_GetSlice(PyObject* o, Py_ssize_t a, Py_ssize_t b) { OBJECT(return box(part(o, a, b));); }
PyObject* PyUnicode_Join(PyObject* sep, PyObject* items) { OBJECT(return box(callm(sep ? value(sep) : str(" "), intern("join"), value(items)));); }
PyObject* PyUnicode_Concat(PyObject* a, PyObject* b) { OBJECT(return box(add(value(a), value(b)));); }
PyObject* PyUnicode_FromObject(PyObject* o) { OBJECT(V v = value(o); if (!unwrapped(v).is(K_STR)) raise(E_TypeError, "Can't convert '" + type_name(v) + "' object to str implicitly"); return box(unwrapped(v));); }
PyObject* PyLong_FromUnicodeObject(PyObject* o, int base) { OBJECT(return box(callv(bi("int"), value(o), V::Int(base)));); }
PyObject* PyLong_FromString(const char* s, char** end, int base) { OBJECT(if (end) raise(E_SystemError, "Viper does not support PyLong_FromString() with a place for the end"); return box(callv(bi("int"), str(s), V::Int(base)));); }
PyObject* PyBytes_FromObject(PyObject* o) { OBJECT(return box(callv(bi("bytes"), value(o)));); }
PyObject* Py_GenericAlias(PyObject* o, PyObject* a) { OBJECT(static const V alias(type_of(getitem(bi("list"), bi("int")))); return box(callv(alias, value(o), value(a)));); }
PyThread_type_lock PyThread_allocate_lock() { return new (std::malloc(sizeof(Lock))) Lock; }      // may be called without the global lock
void PyThread_free_lock(PyThread_type_lock l) { static_cast<Lock*>(l)->~Lock(); std::free(l); }
int PyThread_acquire_lock(PyThread_type_lock l, int wait) { auto x = (Lock*)l; std::unique_lock<std::mutex> g(x->m); if (x->held && !wait) return 0; x->freed.wait(g, [&] { return !x->held; }); x->held = true; return 1; }
void PyThread_release_lock(PyThread_type_lock l) { auto x = (Lock*)l; { std::lock_guard<std::mutex> g(x->m); x->held = false; } x->freed.notify_one(); }
unsigned long PyThread_get_thread_ident() { return (unsigned long)std::hash<std::thread::id>()(std::this_thread::get_id()); }
int PyUnicode_CompareWithASCIIString(PyObject* o, const char* s) { const char* x = PyUnicode_AsUTF8(o); if (!x) { PyErr_Clear(); return -1; } return strcmp(x, s); }
PyObject* PyUnicode_FSConverter_(PyObject* o) { OBJECT(V v = value(o), f; if (v.is(K_INST) && !unwrapped(v).is(K_STR) && !unwrapped(v).is(K_BYTES) && try_getattr(v, intern("__fspath__"), f)) v = callv(f); if (unwrapped(v).is(K_STR)) v = callm(v, intern("encode"), str("utf-8"), str("surrogateescape")); else if (!unwrapped(v).is(K_BYTES)) raise(E_TypeError, "expected str, bytes or os.PathLike object, not " + type_name(v)); if (data(v).find('\0') != std::string::npos) raise(E_ValueError, "embedded null byte"); return box(v);); }
int PyUnicode_FSConverter(PyObject* o, void* to) { if (!o) { Py_XDECREF(*(PyObject**)to); return 1; } PyObject* r = PyUnicode_FSConverter_(o); if (!r) return 0; *(PyObject**)to = r; return 0x20000; }
PyObject* PyBytes_FromStringAndSize(const char* s, Py_ssize_t n) { OBJECT(if (n < 0) raise(E_SystemError, "Negative size passed to PyBytes_FromStringAndSize"); return box(bytes(s ? std::string(s, (size_t)n) : std::string((size_t)n, '\0')));); }
PyObject* PyBytes_FromString(const char* s) { return PyBytes_FromStringAndSize(s, (Py_ssize_t)strlen(s)); }
int PyBytes_AsStringAndSize(PyObject* o, char** s, Py_ssize_t* n) { STATUS(if (!PyBytes_Check(o)) raise(E_TypeError, "expected bytes, " + type_name(value(o)) + " found"); auto& x = unwrapped(boxed(o)).as<BytesObj>()->s; if (!n && strlen(x.c_str()) != x.size()) raise(E_ValueError, "embedded null byte"); *s = x.data(); if (n) *n = (Py_ssize_t)x.size(); return 0;); }
char* PyBytes_AsString(PyObject* o) { char* s; Py_ssize_t n; return PyBytes_AsStringAndSize(o, &s, &n) ? nullptr : s; }
Py_ssize_t PyBytes_Size(PyObject* o) { char* s; Py_ssize_t n; return PyBytes_AsStringAndSize(o, &s, &n) ? -1 : n; }
int _PyBytes_Resize(PyObject** o, Py_ssize_t n) { STATUS(unwrapped(boxed(*o)).as<BytesObj>()->s.resize((size_t)n); return 0;); }
char* PyByteArray_AsString(PyObject* o) { return unwrapped(boxed(o)).as<BytesObj>()->s.data(); }
PyObject* PyByteArray_FromStringAndSize(const char* s, Py_ssize_t n) { OBJECT(if (n < 0) raise(E_SystemError, "Negative size passed to PyByteArray_FromStringAndSize"); V v = callv(bi("bytearray"), V::Int(n)); if (s) std::memcpy(v.as<BytesObj>()->s.data(), s, (size_t)n); return box(v);); }
PyObject* PyByteArray_FromObject(PyObject* o) { OBJECT(return box(callv(bi("bytearray"), value(o)));); }
int PyByteArray_Resize(PyObject* o, Py_ssize_t n) { STATUS(unwrapped(value(o)).as<BytesObj>()->s.resize((size_t)n); return 0;); }
Py_ssize_t Py_SIZE_(PyObject* o) { if (o->kind != VALUE) return reinterpret_cast<PyVarObject*>(o)->ob_size; const V& v = unwrapped(boxed(o)); return v.t == INT ? (v.i > 0) - (v.i < 0) : v.is(K_BIG) ? (v.as<BigObj>()->neg ? -1 : 1) * (Py_ssize_t)v.as<BigObj>()->d.size() : PyObject_Size(o); }
void Py_SET_SIZE_(PyObject* o, Py_ssize_t n) { if (o->kind != VALUE) reinterpret_cast<PyVarObject*>(o)->ob_size = n; else if (const V& v = unwrapped(boxed(o)); v.is(K_BYTES)) v.as<BytesObj>()->s.resize((size_t)n); }
Py_ssize_t PyByteArray_Size(PyObject* o) { return (Py_ssize_t)unwrapped(boxed(o)).as<BytesObj>()->s.size(); }
// containers
PyObject* PyTuple_New(Py_ssize_t n) { OBJECT(return box(V(TupleObj::make((size_t)n)));); }
Py_ssize_t PyTuple_Size(PyObject* o) { auto t = tuple_items(o); return t ? (Py_ssize_t)t->size() : bad_call(); }
PyObject* PyTuple_GetItem(PyObject* o, Py_ssize_t i) { auto t = tuple_items(o); if (!t) { bad_call(); return nullptr; } if (i < 0 || (size_t)i >= t->size()) { PyErr_SetString(PyExc_IndexError, "tuple index out of range"); return nullptr; } V v = (*t)[(size_t)i]; return borrowed(o, (size_t)i, v); }
int PyTuple_SetItem(PyObject* o, Py_ssize_t i, PyObject* v) { V x = v ? value(v) : V::Nil(); auto t = tuple_items(o); if (!t || i < 0 || (size_t)i >= t->size()) { Py_XDECREF(v); if (!t) return bad_call(); PyErr_SetString(PyExc_IndexError, "tuple assignment index out of range"); return -1; } (*t)[(size_t)i] = x; keeps(o, (size_t)i, v); return 0; }
PyObject* PyTuple_Pack(Py_ssize_t n, ...) { va_list a; va_start(a, n); std::vector<V> v; for (Py_ssize_t i = 0; i < n; ++i) v.push_back(value(va_arg(a, PyObject*))); va_end(a); return box(tuple(std::move(v))); }
PyObject* PyList_New(Py_ssize_t n) { OBJECT(return box(list(std::vector<V>((size_t)n, V::Nil())));); }
Py_ssize_t PyList_Size(PyObject* o) { auto t = list_items(o); return t ? (Py_ssize_t)t->size() : bad_call(); }
PyObject* PyList_GetItem(PyObject* o, Py_ssize_t i) { auto t = list_items(o); if (!t) { bad_call(); return nullptr; } if (i < 0 || (size_t)i >= t->size()) { PyErr_SetString(PyExc_IndexError, "list index out of range"); return nullptr; } V v = (*t)[(size_t)i]; return borrowed(o, (size_t)i, v); }
PyObject* PyList_GetItemRef(PyObject* o, Py_ssize_t i) { auto t = list_items(o); if (!t) { bad_call(); return nullptr; } if (i < 0 || (size_t)i >= t->size()) { PyErr_SetString(PyExc_IndexError, "list index out of range"); return nullptr; } return box((*t)[(size_t)i]); }
int PyList_SetItem(PyObject* o, Py_ssize_t i, PyObject* v) { V x = v ? value(v) : V::Nil(); auto t = list_items(o); if (!t || i < 0 || (size_t)i >= t->size()) { Py_XDECREF(v); if (!t) return bad_call(); PyErr_SetString(PyExc_IndexError, "list assignment index out of range"); return -1; } std::swap((*t)[(size_t)i], x); keeps(o, (size_t)i, v); return 0; }
int PyList_Append(PyObject* o, PyObject* v) { auto t = list_items(o); if (!t || !v) return bad_call(); t->push_back(value(v)); keeps(o, t->size() - 1, Py_NewRef(v)); return 0; }
PyObject* PyList_AsTuple(PyObject* o) { return PySequence_Tuple(o); }
PyObject* PyDict_New(void) { return box(dict()); }
static void keep_global(const V& m, int id, PyObject* v) {      // C may go on using what it has put into a module, until it puts something else there
    static auto* all = new std::map<std::pair<Obj*, int>, PyObject*>; PyObject*& at = (*all)[{m.o, id}]; Py_INCREF(v); std::swap(at, v); Py_XDECREF(v);
}
int PyDict_SetItem(PyObject* d, PyObject* k, PyObject* v) { STATUS(V m = value(d); if (m.is(K_CLASS)) { setattr(m, name_id(value(k)), value(v)); } else if (m.is(K_MODULE)) { int id = name_id(value(k)); setattr(m, id, value(v)); keep_global(m, id, v); } else if (!unwrapped(m).is(K_DICT)) return bad_call(); else { setitem(unwrapped(m), value(k), value(v)); if (v->kind == VALUE && boxed(v).t == OBJ) { auto& q = reinterpret_cast<Box*>(d)->more().found[boxed(v).o]; if (!q) q = Py_NewRef(v); } } return 0;); }
int PyDict_SetItemString(PyObject* d, const char* k, PyObject* v) { Held n(str(k)); return PyDict_SetItem(d, n, v); }
static int dict_find(PyObject* d, const V& k, V& out) { STATUS(V m = value(d); if (m.is(K_MODULE)) return try_getattr(m, name_id(k), out); if (m.is(K_CLASS)) { const V* p = m.as<ClassObj>()->attrs.get(name_id(k)); if (p) out = *p; return p != nullptr; } if (!unwrapped(m).is(K_DICT)) return bad_call(); auto x = unwrapped(m).as<DictObj>(); int64_t i = x->live ? x->find(k, hash(k)) : -1; if (i < 0) return 0; out = x->es[(size_t)i].v; return 1;); }
int PyDict_GetItemRef(PyObject* d, PyObject* k, PyObject** v) { V x; int r = dict_find(d, value(k), x); *v = r > 0 ? box(x) : nullptr; return r; }
int PyDict_GetItemStringRef(PyObject* d, const char* k, PyObject** v) { Held n(str(k)); return PyDict_GetItemRef(d, n, v); }
PyObject* PyDict_GetItemWithError(PyObject* d, PyObject* k) { V x; return dict_find(d, value(k), x) > 0 ? borrowed(d, x) : nullptr; }
PyObject* PyDict_GetItem(PyObject* d, PyObject* k) { auto r = PyDict_GetItemWithError(d, k); if (!r) PyErr_Clear(); return r; }
PyObject* PyDict_GetItemString(PyObject* d, const char* k) { Held n(str(k)); return PyDict_GetItem(d, n); }
Py_ssize_t PyDict_Size(PyObject* d) { if (!PyDict_Check(d)) return bad_call(); return unwrapped(boxed(d)).as<DictObj>()->live; }
int PyDict_Contains(PyObject* d, PyObject* k) { V x; return dict_find(d, value(k), x); }
int PyDict_Next(PyObject* d, Py_ssize_t* place, PyObject** k, PyObject** v) {
    const V& m = unwrapped(boxed(d)); if (!m.is(K_DICT)) return 0; auto x = m.as<DictObj>(); for (size_t i = (size_t)*place; i < x->es.size(); ++i) if (i >= x->head && x->es[i].k.set()) { if (k) *k = borrowed(d, x->es[i].k); if (v) *v = borrowed(d, x->es[i].v); *place = (Py_ssize_t)i + 1; return 1; } return 0;
}
PyObject* PyDict_Copy(PyObject* d) { OBJECT(return box(callm(value(d), intern("copy")));); }
static PyObject* listed(PyObject* d, const char* what) { OBJECT(return box(list(to_vec(callm(value(d), intern(what)))));); }
PyObject* PyMapping_Keys(PyObject* d) { return listed(d, "keys"); }
PyObject* PyMapping_Values(PyObject* d) { return listed(d, "values"); }
PyObject* PyMapping_Items(PyObject* d) { return listed(d, "items"); }
PyObject* PyDict_Keys(PyObject* d) { return listed(d, "keys"); }
PyObject* PyDict_Values(PyObject* d) { return listed(d, "values"); }
PyObject* PyDict_Items(PyObject* d) { return listed(d, "items"); }
int PyList_Reverse(PyObject* o) { STATUS(callm(value(o), intern("reverse")); return 0;); }
int PyList_Sort(PyObject* o) { STATUS(callm(value(o), intern("sort")); return 0;); }
PyObject* PySet_New(PyObject* items) { OBJECT(return box(items ? callv(bi("set"), value(items)) : callv(bi("set")));); }
PyObject* PyFrozenSet_New(PyObject* items) { OBJECT(return box(items ? callv(bi("frozenset"), value(items)) : callv(bi("frozenset")));); }
int PySet_Add(PyObject* s, PyObject* x) { STATUS(callm(value(s), intern("add"), value(x)); return 0;); }
int PySet_Contains(PyObject* s, PyObject* x) { return PySequence_Contains(s, x); }
Py_ssize_t PySet_Size(PyObject* s) { return PyObject_Size(s); }
int PySequence_Contains(PyObject* o, PyObject* x) { STATUS(return contains(value(o), value(x));); }
int PyDict_DelItemString(PyObject* d, const char* k) { return PyObject_DelItemString(d, k); }
int PyList_SetSlice(PyObject* o, Py_ssize_t a, Py_ssize_t b, PyObject* v) { STATUS(callm(value(o), intern("__setitem__"), callv(bi("slice"), V::Int(a), V::Int(b)), v ? value(v) : list({})); return 0;); }
PyObject* PyObject_Type(PyObject* o) { return (PyObject*)Py_NewRef(Py_TYPE(o)); }
PyObject* PyObject_SelfIter(PyObject* o) { return Py_NewRef(o); }
int PyIter_Check(PyObject* o) { return safe(0, [&] { V v = value(o), f; return (int)(v.t == OBJ && try_getattr(v, intern("__next__"), f)); }); }
int PyMemoryView_Check_(PyObject* o) { return o->kind == VALUE && boxed(o).is(K_MEM); }
PyObject* PyMemoryView_FromObject(PyObject* o) { OBJECT(return box(callv(bi("memoryview"), value(o)));); }
int PySlice_Unpack(PyObject* s, Py_ssize_t* a, Py_ssize_t* b, Py_ssize_t* step) {
    STATUS(V v = value(s), x = getattr(v, intern("start")), y = getattr(v, intern("stop")), z = getattr(v, intern("step")); auto cut = [](const V& q) { Held h(q); V i = index_value(h); return i.t == INT ? (Py_ssize_t)i.i : i.as<BigObj>()->neg ? PY_SSIZE_T_MIN : PY_SSIZE_T_MAX; };
        *step = z.none() ? 1 : cut(z); if (!*step) raise(E_ValueError, "slice step cannot be zero"); if (*step < -PY_SSIZE_T_MAX) *step = -PY_SSIZE_T_MAX; *a = x.none() ? *step < 0 ? PY_SSIZE_T_MAX : 0 : cut(x); *b = y.none() ? *step < 0 ? PY_SSIZE_T_MIN : PY_SSIZE_T_MAX : cut(y); return 0;);
}
Py_ssize_t PySlice_AdjustIndices(Py_ssize_t n, Py_ssize_t* a, Py_ssize_t* b, Py_ssize_t step) {
    for (auto p : {a, b}) if (*p < 0) { *p += n; if (*p < 0) *p = step < 0 ? -1 : 0; } else if (*p >= n) *p = step < 0 ? n - 1 : n;
    return step < 0 ? *b < *a ? (*a - *b - 1) / -step + 1 : 0 : *a < *b ? (*b - *a - 1) / step + 1 : 0;
}
PyObject* _PyLong_FromByteArray(const unsigned char* p, size_t n, int little, int is_signed) { OBJECT(KW k; k.v.push_back({intern("signed"), V::Bool(is_signed)}); V x[] = {bytes(std::string((const char*)p, n)), str(little ? "little" : "big")}; return box(call(getattr(bi("int"), intern("from_bytes")), Args{x, 2, &k}));); }
long PyLong_AsLongAndOverflow(PyObject* o, int* over) { long long x = PyLong_AsLongLongAndOverflow(o, over); if ((long)x != x) { *over = x < 0 ? -1 : 1; return -1; } return (long)x; }
long long PyLong_AsLongLongAndOverflow(PyObject* o, int* over) { *over = 0; return safe(-1LL, [&] { V v = index_value(o); if (v.t == INT) return (long long)v.i; *over = v.as<BigObj>()->neg ? -1 : 1; return -1LL; }); }
PyObject* PyNumber_ToBase(PyObject* o, int base) { OBJECT(return box(base == 10 ? callv(bi("str"), value(PyNumber_Index(o))) : callv(bi(base == 2 ? "bin" : base == 8 ? "oct" : "hex"), value(o)));); }
#define NUMBER(n, op) PyObject* PyNumber_##n(PyObject* a, PyObject* b) { OBJECT(return box(binop(Op::op, value(a), value(b)));); }
NUMBER(Add, ADD) NUMBER(Subtract, SUB) NUMBER(Multiply, MUL) NUMBER(FloorDivide, FDIV) NUMBER(TrueDivide, DIV) NUMBER(Remainder, MOD) NUMBER(Lshift, LSH) NUMBER(Rshift, RSH) NUMBER(And, AND) NUMBER(Or, OR) NUMBER(Xor, XOR)
PyObject* PyNumber_Negative(PyObject* a) { OBJECT(return box(neg(value(a)));); }
PyObject* PyNumber_Positive(PyObject* a) { OBJECT(return box(pos(value(a)));); }
PyObject* PyNumber_Invert(PyObject* a) { OBJECT(return box(invert(value(a)));); }
PyObject* PyNumber_Absolute(PyObject* a) { OBJECT(return box(callv(bi("abs"), value(a)));); }
static void drop_item(const V& o, const V& k);
int PyDict_DelItem(PyObject* d, PyObject* k) { STATUS(drop_item(value(d), value(k)); return 0;); }
int PySequence_Check(PyObject* o) {
    if (o->kind == VALUE) { const V& v = unwrapped(boxed(o)); switch (v.kind()) { case K_STR: case K_BYTES: case K_LIST: case K_TUPLE: case K_RANGE: case K_DEQUE: case K_MEM: return 1; case K_INST: break; default: return 0; } }
    return safe(0, [&] { V v = value(o), f; return (int)(v.is(K_INST) && try_getattr(type_of(v), intern("__getitem__"), f)); });
}
Py_ssize_t PyObject_Size(PyObject* o) { return safe((Py_ssize_t)-1, [&] { return (Py_ssize_t)len(value(o)); }); }
Py_ssize_t PySequence_Size(PyObject* o) { return PyObject_Size(o); }
PyObject* PySequence_GetItem(PyObject* o, Py_ssize_t i) { OBJECT(return box(getitem(value(o), V::Int(i)));); }
PyObject* PySequence_Tuple(PyObject* o) { OBJECT(V v = value(o); return box(v.is(K_TUPLE) ? v : tuple(to_vec(v)));); }
PyObject* PySequence_List(PyObject* o) { OBJECT(return box(list(to_vec(value(o))));); }
PyObject* PySequence_Fast(PyObject* o, const char* text) { if (PyList_CheckExact(o) || PyTuple_CheckExact(o)) return Py_NewRef(o); auto r = PySequence_List(o); if (!r && PyErr_ExceptionMatches(PyExc_TypeError)) PyErr_SetString(PyExc_TypeError, text); return r; }
PyObject* PySequence_Fast_GET_ITEM(PyObject* o, Py_ssize_t i) { return PyList_Check(o) ? PyList_GetItem(o, i) : PyTuple_GetItem(o, i); }
int PySlice_GetIndicesEx(PyObject* s, Py_ssize_t n, Py_ssize_t* a, Py_ssize_t* b, Py_ssize_t* step, Py_ssize_t* count) { if (PySlice_Unpack(s, a, b, step)) return -1; *count = PySlice_AdjustIndices(n, a, b, *step); return 0; }
// any object
static V owner_of(V o, int name) {      // of a method: C asks a module, which stands for its dict, for those of dict too
    static const std::vector<int> D = [] { std::vector<int> r; for (auto n : {"get", "setdefault", "update", "pop", "keys", "values", "items", "copy"}) r.push_back(intern(n)); return r; }(); V x;
    return o.is(K_MODULE) && std::find(D.begin(), D.end(), name) != D.end() && !try_getattr(o, name, x) ? getattr(o, intern("__dict__")) : o;
}
PyObject* PyObject_GetAttrString(PyObject* o, const char* n) {
    if (o->kind == C_OBJECT && o->ob_type == &PyType_Type && *n == '_') { auto t = reinterpret_cast<PyTypeObject*>(o); for (auto& e : std::initializer_list<std::pair<const char*, Py_ssize_t>>{{"__basicsize__", t->tp_basicsize}, {"__itemsize__", t->tp_itemsize}, {"__dictoffset__", t->tp_dictoffset}, {"__weakrefoffset__", t->tp_weaklistoffset}}) if (!std::strcmp(n, e.first)) return PyLong_FromSsize_t(e.second); }
    OBJECT(return box(getattr(value(o), intern(n)));); }
PyObject* PyObject_GetAttr(PyObject* o, PyObject* n) { OBJECT(int id = name_id(value(n)); return box(getattr(owner_of(value(o), id), id));); }
PyObject* PyObject_GenericGetAttr(PyObject* o, PyObject* n) { if (o->kind != C_OBJECT || !Py_TYPE(o)->tp_getattro || Py_TYPE(o)->tp_getattro == PyObject_GenericGetAttr) return PyObject_GetAttr(o, n); OBJECT(return box(callv(getattr(bi("object"), intern("__getattribute__")), value(o), value(n)));); }
int PyObject_GetOptionalAttrString(PyObject* o, const char* n, PyObject** v) { *v = nullptr; STATUS(V x; if (!find_attr(value(o), intern(n), x)) return 0; *v = box(x); return 1;); }
int PyObject_HasAttrString(PyObject* o, const char* n) { PyObject* v; int r = PyObject_GetOptionalAttrString(o, n, &v); Py_XDECREF(v); if (r < 0) PyErr_Clear(); return r > 0; }
int PyObject_SetAttrString(PyObject* o, const char* n, PyObject* v) { STATUS(if (v) setattr(value(o), intern(n), value(v)); else delattr(value(o), intern(n)); return 0;); }
int PyObject_SetAttr(PyObject* o, PyObject* n, PyObject* v) { STATUS(if (v) setattr(value(o), name_id(value(n)), value(v)); else delattr(value(o), name_id(value(n))); return 0;); }
static PyObject* called(PyObject* f, const std::vector<V>& a, const KW* k = nullptr) { OBJECT(return box(call(value(f), Args{a.data(), (int)a.size(), k}));); }
PyObject* PyObject_Call(PyObject* f, PyObject* a, PyObject* k) { KW kw; if (k) for (auto& e : unwrapped(value(k)).as<DictObj>()->es) if (e.k.set()) kw.v.push_back({name_id(e.k), e.v}); return called(f, to_vec(value(a)), k ? &kw : nullptr); }
PyObject* PyObject_CallObject(PyObject* f, PyObject* a) { return called(f, a ? to_vec(value(a)) : std::vector<V>()); }
PyObject* PyObject_CallNoArgs(PyObject* f) { return called(f, {}); }
PyObject* PyObject_CallOneArg(PyObject* f, PyObject* a) { return called(f, {value(a)}); }
PyObject* PyObject_CallFunction(PyObject* f, const char* format, ...) { Lists l; va_start(l.v, format); auto r = safe((PyObject*)nullptr, [&] { return called(f, arguments(format, l)); }); va_end(l.v); return r; }
PyObject* PyObject_CallMethod(PyObject* o, const char* name, const char* format, ...) { Lists l; va_start(l.v, format); auto r = safe((PyObject*)nullptr, [&] { auto a = arguments(format, l); a.insert(a.begin(), value(o)); return box(call_method(a.data(), (int)a.size(), intern(name), nullptr)); }); va_end(l.v); return r; }
PyObject* PyObject_CallFunctionObjArgs(PyObject* f, ...) { va_list l; va_start(l, f); std::vector<V> a; while (auto p = va_arg(l, PyObject*)) a.push_back(value(p)); va_end(l); return called(f, a); }
int PyCallable_Check(PyObject* o) { return o && safe(0, [&] { return (int)truth(callv(bi("callable"), value(o))); }); }
int PyObject_IsTrue(PyObject* o) { STATUS(return truth(value(o));); }
int PyObject_IsInstance(PyObject* o, PyObject* t) { STATUS(return isinstance(value(o), value(t));); }
PyObject* PyObject_Str(PyObject* o) { OBJECT(return box(str_v(value(o)));); }
PyObject* PyObject_Repr(PyObject* o) { OBJECT(return box(repr_v(value(o)));); }
Py_hash_t PyObject_Hash(PyObject* o) { return safe((Py_hash_t)-1, [&] { return (Py_hash_t)hash(value(o)); }); }
static constexpr Cmp COMPARE[] = {LT, LE, EQ, NE, GT, GE};
PyObject* PyObject_RichCompare(PyObject* a, PyObject* b, int op) { OBJECT(return box(compare(COMPARE[op], value(a), value(b)));); }
int PyObject_RichCompareBool(PyObject* a, PyObject* b, int op) { STATUS(return truth(compare(COMPARE[op], value(a), value(b)));); }
static bool names_of(const V& o, const V& k) { return (o.is(K_MODULE) || o.is(K_CLASS)) && unwrapped(k).is(K_STR); }      // a module or a type stands for its dict
static void drop_item(const V& o, const V& k) { V x; if (!names_of(o, k)) delitem(o, k); else if (try_getattr(o, name_id(k), x)) delattr(o, name_id(k)); else raise_stmt(callv(E_KeyError, k)); }
PyObject* PyObject_GetItem(PyObject* o, PyObject* k) { OBJECT(V a = value(o), b = value(k), x; if (a.is(K_MODULE) && names_of(a, b)) { if (!try_getattr(a, name_id(b), x)) raise_stmt(callv(E_KeyError, b)); return box(x); } return box(getitem(a, b));); }
int PyObject_SetItem(PyObject* o, PyObject* k, PyObject* v) { STATUS(V a = value(o), b = value(k); if (a.is(K_MODULE) && names_of(a, b)) { setattr(a, name_id(b), value(v)); keep_global(a, name_id(b), v); } else setitem(a, b, value(v)); return 0;); }
PyObject* PyObject_GetIter(PyObject* o) { OBJECT(return box(iter(value(o)));); }
PyObject* PyIter_Next(PyObject* it) { OBJECT(V x; return iter_next(value(it), x) ? box(x) : nullptr;); }
int PyObject_Print(PyObject* o, FILE* f, int flags) { STATUS(std::string s = flags & Py_PRINT_RAW ? to_str(value(o)) : repr(value(o)); fwrite(s.data(), 1, s.size(), f); return 0;); }
int PyObject_CheckBuffer(PyObject* o) { Py_buffer b; if (PyObject_GetBuffer(o, &b, PyBUF_SIMPLE)) { PyErr_Clear(); return 0; } PyBuffer_Release(&b); return 1; }
int PyBuffer_FillInfo(Py_buffer* b, PyObject* o, void* buf, Py_ssize_t n, int readonly, int flags) {
    if (flags & PyBUF_WRITABLE && readonly) { b->obj = nullptr; PyErr_SetString(PyExc_BufferError, "Object is not writable."); return -1; }
    *b = {buf, o ? Py_NewRef(o) : nullptr, n, 1, readonly, 1, flags & PyBUF_FORMAT ? (char*)"B" : nullptr, nullptr, nullptr, nullptr, nullptr}; if (flags & PyBUF_ND) b->shape = &b->len; if ((flags & PyBUF_STRIDES) == PyBUF_STRIDES) b->strides = &b->itemsize; return 0;
}
struct Window { V m; std::vector<Py_ssize_t> shape, stride; char format[2]; };      // what a Py_buffer of a value holds
int PyObject_GetBuffer(PyObject* o, Py_buffer* b, int flags) {
    b->obj = nullptr; if (o->kind == C_OBJECT && o->ob_type->tp_as_buffer && o->ob_type->tp_as_buffer->bf_getbuffer) return o->ob_type->tp_as_buffer->bf_getbuffer(o, b, flags);
    if (o->kind == VALUE && !(flags & PyBUF_WRITABLE)) if (const V& v = settled(reinterpret_cast<Box*>(o)); v.is(K_BYTES) && !v.as<BytesObj>()->mut) { auto& s = v.as<BytesObj>()->s; return PyBuffer_FillInfo(b, o, (void*)s.data(), (Py_ssize_t)s.size(), 1, flags); }
    STATUS(V v = value(o); if (v.none() || v.t != OBJ || unwrapped(v).is(K_STR)) raise(E_TypeError, "a bytes-like object is required, not '" + type_name(v) + "'");
        V m = v; if (!v.is(K_MEM)) try { m = callv(bi("memoryview"), v); } catch (const PyExc&) { raise(E_TypeError, "a bytes-like object is required, not '" + type_name(v) + "'"); }
        auto x = m.as<MemObj>(); if (!x->open) raise(E_ValueError, "operation forbidden on released memoryview object"); if (flags & PyBUF_WRITABLE && x->ro) raise(E_BufferError, "Object is not writable."); if (x->flat && x->n > 1 && x->step != x->size1) raise(E_BufferError, "memoryview: underlying buffer is not C-contiguous");
        auto w = new Window{m, x->flat ? std::vector<Py_ssize_t>{x->n} : std::vector<Py_ssize_t>(x->dims.begin(), x->dims.end()), {}, {x->fmt, 0}}; w->stride.resize(w->shape.size()); for (size_t i = w->shape.size(), k = x->size1; i--;) { w->stride[i] = k; k *= w->shape[i]; } char* at = x->n ? x->item(0) : x->raw ? x->raw + x->off : x->base.is(K_BYTES) && x->off <= (int64_t)x->base.as<BytesObj>()->s.size() ? &x->base.as<BytesObj>()->s[0] + x->off : (char*)""; *b = {at, Py_NewRef(o), x->n * x->size1, x->size1, x->ro, flags & PyBUF_ND ? (int)w->shape.size() : 1, flags & PyBUF_FORMAT ? w->format : nullptr, flags & PyBUF_ND ? w->shape.data() : nullptr, (flags & PyBUF_STRIDES) == PyBUF_STRIDES ? w->stride.data() : nullptr, nullptr, w}; return 0;);
}
Py_buffer* PyMemoryView_GET_BUFFER(PyObject* o) {        // as long as the object lives
    auto& v = reinterpret_cast<Box*>(o)->more().view; if (v) return v.get(); v = std::shared_ptr<Py_buffer>(new Py_buffer(), [](Py_buffer* b) { delete static_cast<Window*>(b->internal); delete b; });
    if (PyObject_GetBuffer(o, v.get(), PyBUF_STRIDES | PyBUF_FORMAT)) PyErr_Clear(); else Py_DECREF(o); return v.get();
}
void PyBuffer_Release(Py_buffer* b) { if (!b->obj) return; PyObject* o = b->obj; if (o->kind == C_OBJECT) { auto p = o->ob_type->tp_as_buffer; if (p && p->bf_releasebuffer) p->bf_releasebuffer(o, b); } else delete static_cast<Window*>(b->internal); b->obj = nullptr; Py_DECREF(o); }
int PyFile_WriteString(const char* s, PyObject* f) { STATUS(callm(value(f), intern("write"), str(s)); return 0;); }
PyObject* PySys_GetObject(const char* name) { V v; if (!safe(0, [&] { return (int)try_getattr(native_module("sys"), intern(name), v); })) return nullptr; static auto* kept = new std::unordered_map<std::string, PyObject*>; auto& p = (*kept)[name]; Py_XDECREF(p); return p = box(v); }
PyObject* PyCapsule_New(void* p, const char* name, PyCapsule_Destructor d) { if (!p) { PyErr_SetString(PyExc_ValueError, "PyCapsule_New called with null pointer"); return nullptr; } auto c = PyObject_New(Capsule, &PyCapsule_Type); if (c) { c->p = p; c->name = name; c->del = d; c->context = nullptr; } return (PyObject*)c; }
int PyCapsule_IsValid(PyObject* o, const char* name) { auto c = (Capsule*)o; return o && PyCapsule_CheckExact(o) && (c->name == name || c->name && name && !strcmp(c->name, name)); }
void* PyCapsule_GetPointer(PyObject* o, const char* name) { if (o && PyCapsule_CheckExact(o) && PyCapsule_IsValid(o, name)) return ((Capsule*)o)->p; PyErr_SetString(PyExc_ValueError, o && PyCapsule_CheckExact(o) ? "PyCapsule_GetPointer called with incorrect name" : "PyCapsule_GetPointer called with invalid PyCapsule object"); return nullptr; }
void* PyCapsule_Import(const char* name, int) {       // "package.module.attribute"
    const char* dot = std::strrchr(name, '.'); if (!dot) { PyErr_SetString(PyExc_ImportError, name); return nullptr; } PyObject* m = PyImport_ImportModule(std::string(name, dot).c_str()); if (!m) return nullptr;
    PyObject* c = PyObject_GetAttrString(m, dot + 1); Py_DECREF(m);
    if (!c) return nullptr; void* p = PyCapsule_GetPointer(c, name); Py_DECREF(c); return p;
}
int PyCapsule_SetPointer(PyObject* o, void* p) { if (!p) { PyErr_SetString(PyExc_ValueError, "PyCapsule_SetPointer called with null pointer"); return -1; } ((Capsule*)o)->p = p; return 0; }
int PyCapsule_SetName(PyObject* o, const char* name) { ((Capsule*)o)->name = name; return 0; }
int PyCapsule_SetDestructor(PyObject* o, PyCapsule_Destructor d) { ((Capsule*)o)->del = d; return 0; }
int PyCapsule_SetContext(PyObject* o, void* c) { ((Capsule*)o)->context = c; return 0; }
void* PyCapsule_GetContext(PyObject* o) { return ((Capsule*)o)->context; }
const char* PyCapsule_GetName(PyObject* o) { return ((Capsule*)o)->name; }
// arguments
int PyArg_VaParse(PyObject* a, const char* format, va_list v) { Lists l; va_copy(l.v, v); int r = parse(a, nullptr, format, nullptr, l); va_end(l.v); return r; }
int PyArg_ParseTuple(PyObject* a, const char* format, ...) { Lists l; va_start(l.v, format); int r = parse(a, nullptr, format, nullptr, l); va_end(l.v); return r; }
int PyArg_Parse(PyObject* a, const char* format, ...) { Lists l; va_start(l.v, format); int r = parse(a, nullptr, format, nullptr, l, true); va_end(l.v); return r; }
int PyArg_ParseTupleAndKeywords(PyObject* a, PyObject* k, const char* format, char* const* names, ...) { Lists l; va_start(l.v, names); int r = parse(a, k, format, names, l); va_end(l.v); return r; }
int PyArg_UnpackTuple(PyObject* a, const char* name, Py_ssize_t least, Py_ssize_t most, ...) {
    Py_ssize_t n = PyTuple_Size(a); if (n < least || n > most) { PyErr_Format(PyExc_TypeError, "%s expected %s%zd argument%s, got %zd", name, least == most ? "" : n < least ? "at least " : "at most ", n < least ? least : most, (n < least ? least : most) == 1 ? "" : "s", n); return 0; }
    va_list l; va_start(l, most); for (Py_ssize_t i = 0; i < n; ++i) *va_arg(l, PyObject**) = PyTuple_GetItem(a, i); va_end(l); return 1;
}
PyObject* Py_VaBuildValue(const char* format, va_list v) { Lists l; va_copy(l.v, v); auto r = safe((PyObject*)nullptr, [&] { return box(built(format, l)); }); va_end(l.v); return r; }
PyObject* Py_BuildValue(const char* format, ...) { Lists l; va_start(l.v, format); auto r = safe((PyObject*)nullptr, [&] { return box(built(format, l)); }); va_end(l.v); return r; }
// threads
PyThreadState* PyEval_SaveThread(void) { return reinterpret_cast<PyThreadState*>(new Away); }
void PyEval_RestoreThread(PyThreadState* t) { delete reinterpret_cast<Away*>(t); }
PyThreadState* PyThreadState_Get(void) { static int here; return reinterpret_cast<PyThreadState*>(&here); }
PyThreadState* PyThreadState_Swap(PyThreadState*) { return PyThreadState_Get(); }
struct BackNode { std::optional<Back> back; BackNode* up; };      // from malloc(): the allocator of the program needs the lock that is being taken
static thread_local BackNode* backs = nullptr;
PyGILState_STATE PyGILState_Ensure(void) { auto n = new (std::malloc(sizeof(BackNode))) BackNode{{}, backs}; backs = n; n->back.emplace(); return 0; }
void PyGILState_Release(PyGILState_STATE) { auto n = backs; backs = n->up; n->back.reset(); std::free(n); }
#include "capi_more.inc"
}
#ifdef _WIN32
// Windows would look for these libraries of HarfBuzz in the folder of the program first: here they come from the system's folder.
extern "C" { __declspec(dllimport) void* __stdcall LoadLibraryExA(const char*, void*, unsigned long); __declspec(dllimport) void* __stdcall GetProcAddress(void*, const char*); }       // without windows.h, whose INT and BOOL are not ours
#define USP10(F) F(ScriptFreeCache) F(ScriptItemize) F(ScriptPlace) F(ScriptShape)
#define DWRITE(F) F(DWriteCreateFactory)
#define F(n) extern "C" { void* __imp_##n = nullptr; __attribute__((naked)) void n() { __asm__("jmp *__imp_" #n "(%rip)"); } }       // as the import libraries do
USP10(F) DWRITE(F)
#undef F
#define F(n) __imp_##n = h ? GetProcAddress(h, #n) : nullptr;
static const bool of_harfbuzz = [] { { void* h = LoadLibraryExA("usp10.dll", nullptr, 0x800); USP10(F) } { void* h = LoadLibraryExA("dwrite.dll", nullptr, 0x800); DWRITE(F) } return true; }();
#undef F
#endif
#ifdef _WIN32
// MSYS2's libtiff asks for JBIG-KIT, which is under the GPL and must not enter a program without its author knowing: here nothing is ever decoded.
// Pillow does not know that compression, so no image gets this far.
extern "C" {
void jbg_dec_init(void*) {}
void jbg_dec_free(void*) {}
int jbg_dec_in(void*, unsigned char*, size_t, size_t*) { return 7 << 4; }              // JBG_EIMPL
unsigned char* jbg_dec_getimage(const void*, int) { return nullptr; }
unsigned long jbg_dec_getsize(const void*) { return 0; }
const char* jbg_strerror(int) { return "JBIG is not supported"; }
int jbg_newlen(unsigned char*, size_t) { return 7 << 4; }
void jbg_enc_init(void*, unsigned long, unsigned long, int, unsigned char**, void*, void*) {}
void jbg_enc_out(void*) {}
void jbg_enc_free(void*) {}
}
#endif
