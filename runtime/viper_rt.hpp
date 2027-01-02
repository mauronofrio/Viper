// Viper runtime: Python object model for generated C++20 code.
#pragma once
#include <algorithm>
#include <atomic>
#include <chrono>
#include <condition_variable>
#include <coroutine>
#include <cstdint>
#include <cmath>
#include <ctime>
#include <exception>
#include <functional>
#include <limits>
#include <mutex>
#include <span>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

namespace vp {

enum Tag : uint8_t { UNDEF, NONE, BOOL, INT, FLOAT, OBJ };
enum Kind : uint8_t {
    K_NONOBJ, K_STR, K_BIG, K_BYTES, K_LIST, K_TUPLE, K_DICT, K_SET, K_RANGE, K_SLICE,
    K_FUNC, K_NATIVE, K_BOUND, K_CLASS, K_INST, K_ITER, K_MODULE, K_PROP, K_STATICM,
    K_CLASSM, K_SUPER, K_NOTIMPL, K_ELLIPSIS, K_FILE, K_VIEW, K_MEM, K_CPLX, K_DEQUE, K_MEMBER, K_COUNT
};

extern int64_t class_ver;                          // grows whenever a class is created or changed

struct V; struct AttrMap; struct CellBox; struct Cell; struct Obj;
struct Visitor {                                   // the cycle collector looks at the references inside an object
    void (*obj)(Obj*); void (*cell)(CellBox*);
    inline void operator()(const V& v) const; inline void operator()(const AttrMap& m) const; inline void operator()(const std::vector<V>& v) const; inline void operator()(const Cell& c) const;
};
// Objects that can be part of a cycle call gc_track in their constructor; gc_visit shows every V they own, gc_clear drops those that can change.
struct Obj {
    int64_t rc = 0; uint32_t gc = 0;               // gc: place in gc_tab, 0 if not tracked
    Kind kind; uint8_t state = 0;
    explicit Obj(Kind k) : kind(k) {}
    Obj(const Obj&) = delete; Obj& operator=(const Obj&) = delete;      // a copy would share the place in gc_tab
    virtual ~Obj() { if (gc) gc_untrack(this); }
    virtual void gc_visit(const Visitor&) {}
    virtual void gc_clear() {}
    static inline void gc_untrack(Obj* o);
};
void destroy(Obj* o);
extern Obj** gc_tab; extern uint32_t gc_n, gc_lim, gc_old, gc_mid; void gc_full();      // from gc_old on: objects made since the last collection; from gc_mid on: not looked at twice yet
inline void gc_track(Obj* o) { if (__builtin_expect(gc_n >= gc_lim, 0)) gc_full(); gc_tab[gc_n] = o; o->gc = gc_n++; }
inline void gc_untrack(Obj* o) {                  // the last object of its part takes its place
    uint32_t i = o->gc; if (i < gc_mid) { Obj* x = gc_tab[--gc_mid]; gc_tab[i] = x; x->gc = i; i = gc_mid; } if (i < gc_old) { if (i != --gc_old) { Obj* x = gc_tab[gc_old]; gc_tab[i] = x; x->gc = i; } i = gc_old; }
    if (i != --gc_n) { Obj* x = gc_tab[gc_n]; gc_tab[i] = x; x->gc = i; } o->gc = 0;
}
void Obj::gc_untrack(Obj* o) { vp::gc_untrack(o); }

struct V {
    Tag t; uint32_t aux;                           // aux: free for whoever owns the place (Attr, DictObj::E): copying and moving values never touch it
    union { bool b; int64_t i; double f; Obj* o; };
    // Inlined also where the code is compiled for size, as that of the libraries is.
    __attribute__((always_inline)) V() : t(UNDEF), i(0) {}
    V(Obj* p) : t(OBJ), o(p) { ++p->rc; }
    V(const V& x) : t(x.t), i(x.i) { if (t == OBJ) ++o->rc; }
    __attribute__((always_inline)) V(V&& x) noexcept : t(x.t), i(x.i) { x.t = UNDEF; }
    ~V() { if (t == OBJ && --o->rc == 0) destroy(o); }
    V& operator=(const V& x) {
        if (x.t == OBJ) ++x.o->rc;
        Tag ot = t; Obj* oo = o;
        t = x.t; i = x.i;
        if (ot == OBJ && --oo->rc == 0) destroy(oo);
        return *this;
    }
    __attribute__((always_inline)) V& operator=(V&& x) noexcept { std::swap(t, x.t); std::swap(i, x.i); return *this; }
    static V Int(int64_t n) { V v; v.t = INT; v.i = n; return v; }
    static V Flt(double d) { V v; v.t = FLOAT; v.f = d; return v; }
    static V Bool(bool x) { V v; v.t = BOOL; v.i = 0; v.b = x; return v; }
    static V Nil() { V v; v.t = NONE; return v; }
    bool set() const { return t != UNDEF; }
    bool none() const { return t == NONE; }
    Kind kind() const { return t == OBJ ? o->kind : K_NONOBJ; }
    __attribute__((always_inline)) bool is(Kind k) const { return t == OBJ && o->kind == k; }
    template <class T> T* as() const { return static_cast<T*>(o); }
};

// ---------- interned attribute names ----------
int intern(const std::string& s);
const std::string& name_str(int id);
const V& name_val(int id);                      // the str; it stays where it is

// ---------- calls ----------
struct KW { std::vector<std::pair<int, V>> v; };
struct Args {
    const V* a; int n; const KW* kw;
    const V& operator[](int i) const { if (__builtin_expect(i >= n, 0)) missing(i); return a[i]; }
    [[noreturn]] void missing(int i) const;
    V kwget(const char* name) const { return __builtin_expect(kw != nullptr, 0) ? kwfind(name) : V(); }      // UNDEF if absent
    V kwfind(const char* name) const;
    V opt(int i, const char* name) const;          // positional or keyword
    [[noreturn]] void bad_method(int lo, int hi, const char* fname) const;      // the same for a method: a.a[0] is the object, which does not count
    __attribute__((always_inline)) void method(int lo, int hi, const char* fname) const { if (__builtin_expect(n - 1 < lo || n - 1 > hi || named(), 0)) bad_method(lo, hi, fname); }
    __attribute__((always_inline)) void need(int lo, int hi, const char* fname) const { if (__builtin_expect(n < lo || (hi >= 0 && n > hi), 0)) bad_count(lo, hi, fname); }
    [[noreturn]] void bad_count(int lo, int hi, const char* fname) const;
    void take(int lo, int hi, const char* f) const;       // the counts, in the words of PyArg_UnpackTuple()
    void nokw(const char* fname) const;
    bool named() const { return kw && !kw->v.empty(); }      // f(*a, **{}) has an empty kw
};
typedef V (*NF)(const Args&);

// ---------- objects ----------
struct StrObj : Obj {
    bool hashed = false; std::string s; int64_t len; int64_t h = 0;
    explicit StrObj(std::string x);
    struct Ascii {}; StrObj(Ascii, const char* p, size_t n) : Obj(K_STR), s(p, n), len((int64_t)n) {}      // known to be
    ~StrObj() override { if (!ascii()) delete marks; }
    int id() const;                                // intern(s)
    void know_id(int i) { if (ascii()) known = i + 1; }
    bool ascii() const { return len == (int64_t)s.size(); }
    size_t off(int64_t i) const;                   // character index -> byte offset
    int64_t chr_at(size_t p) const;                // byte offset -> character index
    void append(const StrObj& o);                  // only while nobody else holds this string
private:
    union { mutable int64_t known = 0; mutable std::vector<size_t>* marks; };      // ASCII: id() + 1 once asked; otherwise the byte offset of every 64th character, built on first use
    const std::vector<size_t>& index() const;
};
struct BigObj : Obj {
    bool neg = false; std::vector<uint32_t> d;     // little endian magnitude
    BigObj() : Obj(K_BIG) {}
};
struct BytesObj : Obj {
    std::string s; bool mut; int views = 0;         // views: memoryviews that look at it
    BytesObj(std::string x, bool m = false) : Obj(K_BYTES), s(std::move(x)), mut(m) {}
    void resizing() const { if (__builtin_expect(views != 0, 0)) in_use(); }
    [[noreturn]] static void in_use();
};
struct ListObj : Obj { std::vector<V> v; ListObj() : Obj(K_LIST) { gc_track(this); } void gc_visit(const Visitor& g) override { g(v); } void gc_clear() override { std::vector<V> old; old.swap(v); } };
struct Items {                                     // the values of a tuple, that come right after this
    size_t n; explicit Items(size_t n) : n(n) {} Items(const Items&) = delete; Items& operator=(const Items&) = delete;
    V* data() const { return reinterpret_cast<V*>(const_cast<Items*>(this) + 1); }
    size_t size() const { return n; } bool empty() const { return !n; }
    V* begin() const { return data(); } V* end() const { return data() + n; }
    V& operator[](size_t i) const { return data()[i]; } V& front() const { return *data(); } V& back() const { return data()[n - 1]; }
    operator std::vector<V>() const { return {begin(), end()}; }
};
struct TupleObj : Obj {
    Items v;
    static TupleObj* make(size_t n) { return new (operator new(sizeof(TupleObj) + n * sizeof(V))) TupleObj(n); }       // n values, all UNDEF
    void gc_visit(const Visitor& g) override { for (auto& x : v) g(x); }
    ~TupleObj() override { for (auto& x : v) x.~V(); }
private:
    explicit TupleObj(size_t n) : Obj(K_TUPLE), v(n) { for (auto& x : v) new (&x) V; gc_track(this); }
};
struct DictObj : Obj {
    struct E {                                     // the hash is in the free space of the two values
        V k, v;
        E() { hash(0); } E(const V& k, const V& v, int64_t h) : k(k), v(v) { hash(h); }
        E(const E& e) : k(e.k), v(e.v) { hash(e); } E(E&& e) noexcept : k(std::move(e.k)), v(std::move(e.v)) { hash(e); }
        E& operator=(const E& e) { k = e.k; v = e.v; hash(e); return *this; } E& operator=(E&& e) noexcept { k = std::move(e.k); v = std::move(e.v); uint32_t a = e.k.aux, b = e.v.aux; e.k.aux = k.aux; e.v.aux = v.aux; k.aux = a; v.aux = b; return *this; }
        int64_t h() const { return (int64_t)((uint64_t)k.aux << 32 | v.aux); }
        bool has(int64_t h) const { return v.aux == (uint32_t)h && k.aux == (uint32_t)((uint64_t)h >> 32); }
    private:
        void hash(int64_t h) { k.aux = (uint32_t)((uint64_t)h >> 32); v.aux = (uint32_t)h; } void hash(const E& e) { k.aux = e.k.aux; v.aux = e.v.aux; }
    };
    struct Index {                                 // hash table of places in `es`: -1 free, -2 dead
        int32_t* p = nullptr; uint32_t n = 0;
        Index() {} Index(const Index& x) { *this = x; } ~Index() { if (p) ::operator delete(p); }
        Index& operator=(const Index& x) { if (&x != this) { clear(); if (x.n) { make(x.n); std::copy(x.p, x.p + n, p); } } return *this; }
        void make(size_t size); void clear() { if (p) ::operator delete(p); p = nullptr; n = 0; }
        bool empty() const { return !n; } size_t size() const { return n; } int32_t& operator[](size_t i) const { return p[i]; }
    };
    static constexpr size_t FEW = 8;               // up to here there is no index: looking at every entry is as fast
    std::vector<E> es; Index idx; int32_t live = 0, fill = 0; uint32_t head = 0;   // fill: slots of idx in use, dead ones included (without idx: entries added since rebuild()); head: entries at the beginning that are gone, and that no slot of idx names
    DictObj() : Obj(K_DICT) { gc_track(this); }
    void gc_visit(const Visitor& g) override { for (auto& e : es) { g(e.k); g(e.v); } }
    void gc_clear() override { clear(); }
    int64_t find(const V& k, int64_t h) const;     // entry index or -1
    V* get(const V& k) const;
    void put(const V& k, const V& v); void put(const V& k, const V& v, int64_t h); void add(const V& k, const V& v, int64_t h);      // add: a key that is not there
    bool erase(const V& k, V* old = nullptr);
    bool full() const;                             // no room for one more entry
    void rebuild(size_t gap = 0);                  // gap: free entries to leave at the beginning
    void to_front(int64_t j);                      // moves an entry to one end
    void to_back(int64_t j);
    void name(size_t j);                           // gives entry j a slot of idx
    void unname(size_t j);                         // frees that slot
    void clear() { std::vector<E> old; old.swap(es); idx.clear(); live = 0; head = 0; fill = 0; }
};
struct SetObj : Obj {                              // same probing as CPython: same order for ints
    struct E { V k; int64_t h = 0; };
    bool frozen = false; std::vector<E> tab; int64_t used = 0, fill = 0, finger = 0;
    SetObj() : Obj(K_SET), tab(8) { gc_track(this); }
    void gc_visit(const Visitor& g) override { for (auto& e : tab) g(e.k); }
    void gc_clear() override { clear(); }
    int64_t find(const V& k, int64_t h) const;
    bool has(const V& k) const;
    void add(const V& k); void add(const V& k, int64_t h);
    bool erase(const V& k); bool erase(const V& k, int64_t h);
    void resize(int64_t minused);
    void merge(const SetObj& o);
    void clear() { std::vector<E> old(8); old.swap(tab); used = fill = finger = 0; }
};
struct RangeObj : Obj {                            // numbers beyond 64 bits are in A, B, C (step) and N (length); n is then -1 if N does not fit
    int64_t a = 0, b = 0, s = 1, n = 0; V A, B, C, N;
    RangeObj(int64_t a, int64_t b, int64_t s); RangeObj(const V& a, const V& b, const V& s);
    bool big() const { return N.set(); }
};
int64_t range_len(int64_t a, int64_t b, int64_t s);     // -1: too long
struct SliceObj : Obj { V a, b, s; SliceObj() : Obj(K_SLICE) {} void gc_visit(const Visitor& g) override { g(a); g(b); g(s); } };      // tracked only when it holds objects
struct CellBox { int64_t rc = 0; V v; uint32_t gc = 0; int32_t held = 0; };     // gc, held: used by the collector while it runs
struct Cell {
    CellBox* p;
    Cell() : p(new CellBox) { p->rc = 1; }
    explicit Cell(const V& v) : p(new CellBox) { p->rc = 1; p->v = v; }
    Cell(const Cell& c) : p(c.p) { ++p->rc; }
    Cell& operator=(const Cell& c) { ++c.p->rc; drop(); p = c.p; return *this; }
    ~Cell() { drop(); }
    V* operator->() const = delete;
    V& operator*() const { return p->v; }
    void drop() { if (--p->rc == 0) delete p; }
};
struct Attr { V v; int id() const { return (int)v.aux; } };      // the id of the name is in the free space of the value
// Attributes, in the order they were made. Most objects have few: a single block with only the room they need.
struct AttrMap {
    struct Block { uint32_t n, cap; uint64_t seen; Attr* at() { return reinterpret_cast<Attr*>(this + 1); } };      // seen: one bit for every id that was ever here: most questions are about names that are not there
    Block* p = nullptr;                            // cap 0: __dict__ was taken; after the n values, which are those of __slots__, there is that dict with the other attributes
    AttrMap() {}
    AttrMap(const AttrMap& m) { copy(m); }
    AttrMap& operator=(const AttrMap& m) { if (&m != this) { drop(); copy(m); } return *this; }
    ~AttrMap() { if (p) drop(); }
    size_t size() const { return p ? p->n : 0; }
    Attr* begin() const { return p ? p->at() : nullptr; }
    Attr* end() const { return p ? p->at() + p->n : nullptr; }
    bool has_dict() const { return p && !p->cap; }
    const V& d() const { return p->at()[p->n].v; }      // only if has_dict()
    V* get(int id) const { if (!p || !(p->seen >> (id & 63) & 1)) return nullptr; for (Attr *e = p->at(), *z = e + p->n; e != z; ++e) if (e->id() == id) return &e->v; return __builtin_expect(!p->cap, 0) ? live_get(id) : nullptr; }
    void add(int id, V x) {                        // id is not there
        if (!p || p->n == p->cap) reserve(p ? p->n * 2 : 1);
        Attr* e = new (p->at() + p->n) Attr{std::move(x)}; e->v.aux = (uint32_t)id; ++p->n; p->seen |= uint64_t(1) << (id & 63);
    }
    void put(int id, const V& x) { if (__builtin_expect(has_dict(), 0)) live_put(id, x); else if (V* q = get(id)) *q = x; else add(id, x); }
    template <size_t N> void start(const int (&ids)[N], V (&&x)[N]) {      // the first attributes, all at once
        reserve(N); uint64_t s = 0; Attr* e = p->at(); for (size_t i = 0; i < N; ++i) { new (e + i) Attr{std::move(x[i])}; e[i].v.aux = (uint32_t)ids[i]; s |= uint64_t(1) << (ids[i] & 63); } p->n = N; p->seen = s;
    }
    template <size_t N> void start_dict(const int (&ids)[N], V (&&x)[N], const V& dict) {      // values of __slots__ and the __dict__ of a new object
        p = (Block*)operator new(sizeof(Block) + (N + 1) * sizeof(Attr)); p->n = N; p->cap = 0; p->seen = ~uint64_t(0); Attr* e = p->at(); for (size_t i = 0; i < N; ++i) { new (e + i) Attr{std::move(x[i])}; e[i].v.aux = (uint32_t)ids[i]; } new (e + N) Attr{dict};
    }
    V* get(int id, size_t place) const { if (p && place < p->n && p->at()[place].id() == id) return &p->at()[place].v; return get(id); }      // place: where it nearly always is
    template <size_t N> const Attr* fixed(const int (&ids)[N]) const {      // the first attributes, if they are these in this order
        if (!p || p->n < N) return nullptr; const Attr* e = p->at(); for (size_t i = 0; i < N; ++i) if (e[i].id() != ids[i]) return nullptr; return e;
    }
    void reserve(size_t cap);                      // not after has_dict()
    void set_dict(const V& x, const std::vector<int>* slots = nullptr);      // from now on x holds the attributes, but for the slots
    const V& live(const std::vector<int>* slots = nullptr);      // the object's __dict__
    void put_slot(int id, const V& x);             // for a name of __slots__
    void drop();
    bool erase(int id);
private:
    V* live_get(int id) const; void live_put(int id, const V& x); void copy(const AttrMap& m);
};
void Visitor::operator()(const V& v) const { if (v.t == OBJ) obj(v.o); }
void Visitor::operator()(const std::vector<V>& v) const { for (auto& x : v) if (x.t == OBJ) obj(x.o); }
void Visitor::operator()(const AttrMap& m) const { if (m.p) for (Attr *x = m.p->at(), *z = x + m.p->n + !m.p->cap; x != z; ++x) if (x->v.t == OBJ) obj(x->v.o); }
void Visitor::operator()(const Cell& c) const { cell(c.p); }
struct FuncInfo {
    const char* name; const int* names;            // positional params, then keyword-only
    int npos; int nposonly; int nkw; bool vararg; bool kwarg; int gen;    // gen: 1 generator, 2 coroutine, 3 async generator
    const char* qual; const char* module; int line;
};
typedef std::function<V(const V*)> Body;
typedef V (*FnCode)(const Cell* cells, const V* args);
struct FuncObj : Obj {
    const FuncInfo* fi; FnCode code = nullptr; int fn = 0, plain = -1; std::vector<Cell> cells; Body body;      // code with its cells and its number (add_functions): from Python; body: native
    inline V run(const V* a);                      // a: every parameter, in an array that stays as it is until the end
    void gc_visit(const Visitor& g) override { for (auto& c : cells) g(c); g(defs); g(kwdefs); g(attrs); g(own); }
    void gc_clear() override { own.drop(); std::vector<Cell> c; c.swap(cells); std::vector<V> d, k; d.swap(defs); k.swap(kwdefs); attrs.drop(); }
    std::vector<V> defs, kwdefs; AttrMap attrs, own; bool nobind = false, kwlive = false;   // kwlive: the keyword defaults are in the dictionary own["__kwdefaults__"]
      // nobind: stands in for a C function
    void of_python() { if (!fi->gen && !fi->nkw && !fi->vararg && !fi->kwarg) plain = fi->npos; }      // plain: with exactly that many arguments the call goes straight to code
    const int* free = nullptr; void closure();        // free: how many names of outer functions it uses, then each with its place in cells; closure() makes __closure__ and co_freevars of them, when somebody asks
    AttrMap& of(int id);                                              // where the attribute is: own has those that every function has, which are not in its __dict__
    FuncObj() : Obj(K_FUNC) { gc_track(this); }
};
struct NativeObj : Obj { const char* name; NF fn; const char* mod = nullptr; Kind kind = K_NONOBJ; bool meth = false, of_class = false;      /* of_class: a class method as vars(cls) shows it */ int8_t lo = -1, hi = 0, most = 0;   /* the counts of arguments it takes, when they are checked before the call: see arity() */ Obj* owner = nullptr;   /* owner: the built-in class of a __new__; methods bind to the instance, builtin functions do not */
    NativeObj(const char* n, NF f) : Obj(K_NATIVE), name(n), fn(f) {} };
inline void c_function(const V& f) { if (f.is(K_FUNC)) f.as<FuncObj>()->nobind = true; }      // f is written in C in CPython: no method when found in a class
struct BoundObj : Obj { V self, fn; bool made; BoundObj(const V& s, const V& f, bool made = false) : Obj(K_BOUND), self(s), fn(f), made(made) { gc_track(this); } void gc_visit(const Visitor& g) override { g(self); g(fn); } bool c_method() const { return fn.is(K_NATIVE) && !made; } };      // made: types.MethodType(len, x)
struct ClassObj : Obj {
    std::string name, qual; std::vector<V> bases; std::vector<ClassObj*> mro;
    AttrMap attrs; std::unordered_map<int, V> cache; int64_t cache_ver = -1;
    struct Fast { int id = -1; const V* p = nullptr; } fast[64];   // direct-mapped front of `cache`
    Kind native = K_NONOBJ;                        // builtin payload type for instances
    bool native_scalar = false;                    // payload is int/float
    bool is_exc = false; int8_t exc_kind = -1; bool builtin = false; bool own_get = false;     // own_get: defines __getattribute__
    const char* tp_name = nullptr;                 // of a type of a package written in C: errors call it so
    bool slotted = false, own_slots = false, in_c = false;      // in_c: from a module that is written in C in CPython
    std::vector<int> slots;  // slotted: instances have no __dict__, only `slots` can be set
    NF ctor = nullptr; V meta; V module;
    size_t nattr = 0;                              // attributes of the largest instance so far
    static std::vector<ClassObj*>& all() { static auto* v = new std::vector<ClassObj*>(); return *v; }   // for __subclasses__
    ClassObj() : Obj(K_CLASS) { all().push_back(this); gc_track(this); }
    void gc_visit(const Visitor& g) override { g(bases); g(attrs); for (auto& e : cache) g(e.second); g(meta); g(module); }
    void gc_clear() override { std::unordered_map<int, V> old; old.swap(cache); cache_ver = -1; for (auto& f : fast) f = Fast(); core_.ver = -1; attrs.drop(); }      // the bases stay: `mro` needs them
    ~ClassObj() override { auto& v = all(); for (size_t i = v.size(); i--;) if (v[i] == this) { v.erase(v.begin() + i); break; } }
    __attribute__((always_inline)) const V* lookup(int id) { Fast& q = fast[id & 63]; return __builtin_expect(q.id == id && cache_ver == class_ver, 1) ? q.p : lookup_slow(id); }
    const V* lookup_slow(int id);
    struct Core { int64_t ver = -1; const V *init, *neu, *del, *seta, *hash; bool abs, simple; char hashed; } core_;   // what creating, dropping and hashing instances needs; hashed: see fill_core
    struct Miss { int id = -1; int64_t ver = -1; } miss[32], lacks[8];       // names that neither the class nor __getattr__ nor object know: see try_getattr
    const Core& core() { if (__builtin_expect(core_.ver != class_ver, 0)) fill_core(); return core_; }
    void fill_core();
    bool subof(const ClassObj* c) const { for (auto m : mro) if (m == c) return true; return false; }
};
struct TbEntry { int line, fn; uint64_t lo = 0; V names; };   // lo, names: see LocalsOf
//                 // one call in a traceback; fn: see add_functions
struct InstObj : Obj { V cls; AttrMap attrs; V payload; InstObj() : Obj(K_INST) { gc_track(this); } void gc_visit(const Visitor& g) override { g(cls); g(attrs); g(payload); } inline void gc_clear() override; virtual std::vector<TbEntry>* trace() { return nullptr; } ClassObj* c() const { return cls.as<ClassObj>(); } };
void InstObj::gc_clear() { attrs.drop(); if (cls.set() && c()->is_exc) { V old = std::move(payload); payload = V(TupleObj::make(0)); } }
struct IterObj : Obj { const char* tname = "iterator"; uint8_t role = 0; /* 1 generator, 2 coroutine_wrapper, 3 coroutine */ IterObj() : Obj(K_ITER) {} virtual bool next(V& out) = 0; virtual std::string show() { return {}; }
    virtual V hint() { return V(); } virtual V reduce() { return V(); } virtual void seek(const V&) {} virtual V value() { return V::Nil(); } };      // show: repr(), if it is not the usual one; value: what `await` or `yield from` gives at its end; __length_hint__, __reduce__ and __setstate__
struct ModuleObj : Obj { std::string name; std::unordered_map<int, V*> ext; std::vector<int> order; AttrMap attrs; V vars; bool absent = false, loading = false; ModuleObj() : Obj(K_MODULE) { gc_track(this); } inline ~ModuleObj() override; V* place(int id);      /* the variable of a compiled module with this name, or null */ void gc_visit(const Visitor& g) override { g(attrs); g(vars); } void gc_clear() override { attrs.drop(); V x = std::move(vars); vars = V(); } };
struct ModulePlace { const ModuleObj* m = nullptr; int id = 0; V* p = nullptr; }; extern ModulePlace module_places[256];      // the last ones asked for
ModuleObj::~ModuleObj() { if (!ext.empty()) for (auto& x : module_places) if (x.m == this) x = {}; }
struct MemberObj : Obj { V cls; int id; MemberObj(const V& c, int i) : Obj(K_MEMBER), cls(c), id(i) { gc_track(this); } void gc_visit(const Visitor& g) override { g(cls); } };      // what a class has for a name in its __slots__
struct PropObj : Obj { V get, set, del, doc, name; bool own_doc = false; /* given, not that of the getter */ PropObj() : Obj(K_PROP) { gc_track(this); } void gc_visit(const Visitor& g) override { g(get); g(set); g(del); g(doc); g(name); } };
struct WrapObj : Obj { V fn, dict; WrapObj(Kind k, const V& f) : Obj(k), fn(f) { gc_track(this); } void gc_visit(const Visitor& g) override { g(fn); g(dict); } };       // dict: attributes of its own, once it has some
struct SuperObj : Obj { V cls, self; SuperObj() : Obj(K_SUPER) { gc_track(this); } void gc_visit(const Visitor& g) override { g(cls); g(self); } };
struct ViewObj : Obj { V d; int what; bool od = false;      /* of an OrderedDict */ ViewObj(const V& x, int w) : Obj(K_VIEW), d(x), what(w) { gc_track(this); } void gc_visit(const Visitor& g) override { g(d); } };

// ---------- exceptions ----------
extern int cur_line;                               // module index << LINE_BITS | line
// Tracebacks: while an exception travels, every Frame it leaves adds its line, and the catching function its own.
extern bool tb_on;
void tb_start(const V& e, bool again);             // again: thrown on by the function that had caught it
void tb_add(int fn); void code_info(int fn, const FuncInfo* fi);        // code_info: for the code of frames
struct PyExc { V v; int line; explicit PyExc(const V& x) : v(x), line(cur_line) { tb_start(x, false); } PyExc(const V& x, int l) : v(x), line(l) { tb_start(x, true); } };
const V& caught(const PyExc& e, int fn);           // the exception, now that function fn has caught it
V traceback_of(const V& e);                        // e.__traceback__
int add_functions(std::initializer_list<const char*> names, std::initializer_list<int> lines);   // index of the first one; lines: where each begins
#define VP_EXC(X) \
    X(BaseException, "") X(Exception, BaseException) X(SystemExit, BaseException) \
    X(KeyboardInterrupt, BaseException) X(GeneratorExit, BaseException) \
    X(ArithmeticError, Exception) X(ZeroDivisionError, ArithmeticError) \
    X(OverflowError, ArithmeticError) X(FloatingPointError, ArithmeticError) \
    X(LookupError, Exception) X(IndexError, LookupError) X(KeyError, LookupError) \
    X(ValueError, Exception) X(UnicodeError, ValueError) X(UnicodeDecodeError, UnicodeError) \
    X(UnicodeEncodeError, UnicodeError) X(TypeError, Exception) X(AttributeError, Exception) \
    X(NameError, Exception) X(UnboundLocalError, NameError) X(RuntimeError, Exception) \
    X(NotImplementedError, RuntimeError) X(RecursionError, RuntimeError) \
    X(StopIteration, Exception) X(AssertionError, Exception) X(ImportError, Exception) \
    X(ModuleNotFoundError, ImportError) X(EOFError, Exception) X(MemoryError, Exception) \
    X(SystemError, Exception) X(ReferenceError, Exception) X(StopAsyncIteration, Exception) \
    X(SyntaxError, Exception) X(IndentationError, SyntaxError) X(TabError, IndentationError) \
    X(PythonFinalizationError, RuntimeError) X(UnicodeTranslateError, UnicodeError) \
    X(BufferError, Exception) X(OSError, Exception) X(FileNotFoundError, OSError) \
    X(FileExistsError, OSError) X(PermissionError, OSError) X(IsADirectoryError, OSError) \
    X(NotADirectoryError, OSError) X(TimeoutError, OSError) X(ConnectionError, OSError) \
    X(Warning, Exception) X(UserWarning, Warning) X(DeprecationWarning, Warning) \
    X(RuntimeWarning, Warning) X(BytesWarning, Warning) X(EncodingWarning, Warning) \
    X(FutureWarning, Warning) X(ImportWarning, Warning) X(PendingDeprecationWarning, Warning) \
    X(ResourceWarning, Warning) X(SyntaxWarning, Warning) X(UnicodeWarning, Warning) \
    X(BlockingIOError, OSError) X(ChildProcessError, OSError) X(InterruptedError, OSError) \
    X(ProcessLookupError, OSError) X(BrokenPipeError, ConnectionError) \
    X(ConnectionAbortedError, ConnectionError) X(ConnectionRefusedError, ConnectionError) \
    X(ConnectionResetError, ConnectionError)
#define X(n, p) extern V E_##n;
VP_EXC(X)
#undef X
[[noreturn]] void raise(const V& cls, const std::string& msg); [[noreturn]] void raise(const V& cls);
[[noreturn]] void no_module(const char* name, const char* why = ""); [[noreturn]] void no_name(const V& m, int id);      // failed import
[[noreturn]] void raise_key(const V& key);
// An exception that this same function (fn) handles: false when ex and line have it, and the handlers can begin. Without a C++ throw.
bool unseen();                                     // the AttributeError that this function is about to raise is for hasattr() or a getattr() with a default
V raise_soft(V&& x);                               // raise, in a function where nothing is left to do: see Soft in the runtime
bool call_near(const V& f, const V* a, int n, V& out, V& ex, int& line, int fn); bool callm_near(const V* a, int n, int id, V& out, V& ex, int& line, int fn); bool next_near(const V& next, const V& it, V& out, V& ex, int& line, int fn);
bool raise_near(const V& x, V& ex, int& line, int fn);      // always false: the code goes to the handlers
bool item_near(const V& c, const V& k, V& out, V& ex, int& line, int fn);      // out = c[k], or false
// A __getattr__ that was called only to know whether it finds something (getattr with a default, hasattr) may return V() instead of raising AttributeError.
bool item_tail(const V& c, const V& k, V& out); V super_get(const V& o, const V& name);      // in a __getitem__, a __getattribute__; false and V(): return V()
bool super_item(const V& o, const V& k, V& out, V& ex, int& line, int fn);      // item_near of super().__getitem__(k)
bool soft_raise(V& x); bool soft_again(const V& e, int line);
bool find_attr(const V& o, int id, V& out);        // hasattr
V getattr_tail(const V& o, int id);                // return getattr(o, name), in a __getattr__
bool getattr_near(const V& o, int id, V& out, V& ex, int& line, int fn);      // as item_near
[[noreturn]] void raise_stmt(const V& exc);
[[noreturn]] void raise_from(const V& exc, const V& cause);
bool bare_raise(const V& e);                       // e comes from a bare `raise`
[[noreturn]] void reraise();                       // bare `raise`
bool exc_match(const V& exc, const V& spec);
void set_current_exc(const V& e); void add_context(const V& e);      /* what is being handled becomes its __context__ */ V current_exc();                                   // the exception being handled, or an unset value
// memoryview: a window on a bytes or bytearray
struct MemObj : Obj {
    V base, snap, hashed /* the bytes that gave the hash: it stays after release() */; int64_t off, n, step; bool ro, open = true, native = false, counted;     // n: number of items, step: bytes from one to the next, native: the format was written with @
    char fmt = 'B'; int64_t size1 = 1; std::vector<int64_t> dims;                          // format and size of an item; dims: only when there is not exactly one dimension
    bool flat = true;                                           // one dimension
    char* raw = nullptr; int64_t size = 0; V owner;             // memory of someone else, alive as long as `base` is
    MemObj(const V& b, int64_t o, int64_t k, int64_t s, bool r) : Obj(K_MEM), base(b), off(o), n(k), step(s), ro(r), counted(b.is(K_BYTES)) { if (counted) ++b.as<BytesObj>()->views; gc_track(this); }
    MemObj(const MemObj& m, int64_t o, int64_t k, int64_t s, bool r) : MemObj(m.base, o, k, s, r) { raw = m.raw; size = m.size; owner = m.owner; native = m.native; fmt = m.fmt; size1 = m.size1; dims = m.dims; flat = m.flat; }
    ~MemObj() { uncount(); }
    void gc_visit(const Visitor& g) override { g(base); g(owner); }
    void gc_clear() override { release(); V b, o; std::swap(b, base); std::swap(o, owner); }
    void uncount() { if (counted) { --base.as<BytesObj>()->views; counted = false; } }
    void release() { open = false; uncount(); if (raw) { base = V(); owner = V(); } }
    char* item(int64_t i) {
        if (!open) raise(E_ValueError, "operation forbidden on released memoryview object"); int64_t p = off + i * step;
        if (raw) { if (p < 0 || p + size1 > size) raise(E_IndexError, "memoryview: out of bounds"); return raw + p; }
        auto& s = base.as<BytesObj>()->s; if (p < 0 || p + size1 > (int64_t)s.size()) raise(E_IndexError, "memoryview: underlying buffer was resized"); return &s[p];
    }
    std::string copy() {
        if (!open) raise(E_ValueError, "operation forbidden on released memoryview object"); if (!n) return {}; if (step == size1) { item(n - 1); return std::string(item(0), (size_t)(n * size1)); }
        std::string r; r.reserve((size_t)(n * size1)); for (int64_t i = 0; i < n; ++i) r.append(item(i), (size_t)size1); return r;
    }
};
V mem_value(char format, const char* p); void mem_store(char format, char* p, const V& v);      // one item of a buffer
int64_t mem_size(char format);                                  // 0: not a format of memoryview
struct ExcBase { V exc; ExcBase* up; };
struct ExcScope { V prev; explicit ExcScope(const V& e); ~ExcScope(); };
[[noreturn]] void unbound(const char* n, bool local);
__attribute__((always_inline)) inline const V& ck(const V& v, const char* n) { if (__builtin_expect(v.t == UNDEF, 0)) unbound(n, true); return v; }
[[noreturn]] void unbound_free(const char* n);
[[noreturn]] void genexpr_out(PyExc& e);              // what leaves a generator expression
__attribute__((always_inline)) inline const V& ckf(const V& v, const char* n) { if (__builtin_expect(v.t == UNDEF, 0)) unbound_free(n); return v; }
__attribute__((always_inline)) inline const V& ckg(const V& v, const char* n) { if (__builtin_expect(v.t == UNDEF, 0)) unbound(n, false); return v; }

extern int64_t rec_depth, rec_limit;
[[noreturn]] void too_deep();
struct Frame {
    int saved, fn; Frame* prev; static Frame* top;     // saved: the line of the caller; top: the innermost call of this thread
    explicit Frame(int f = 0) : saved(cur_line), fn(f), prev(top) { if (__builtin_expect(++rec_depth > rec_limit, 0)) deep(); top = this; }
    static void deep();
    ~Frame() { --rec_depth; if (__builtin_expect(tb_on, 0)) tb_add(fn); cur_line = saved; top = prev; }
};

V FuncObj::run(const V* a) { if (!code) return body(a); if (fi->gen) return code(cells.data(), a); Frame fr(fn); return code(cells.data(), a); }

// The local names of a function, in modules that hand eval or exec around or that ask frames for f_locals.
struct LocalsOf {
    Frame* at; uint64_t id; virtual V names() = 0; explicit LocalsOf(Frame* f); virtual ~LocalsOf(); LocalsOf(const LocalsOf&) = delete;
    static LocalsOf* of(Frame* f); static LocalsOf* of(uint64_t id); static void ends(uint64_t id, const V& names);        // ends: the names it had, for frames that outlive it and for the traceback
};
template <class F> struct LocalsBy : LocalsOf { F f; explicit LocalsBy(F g) : LocalsOf(Frame::top), f(g) {} ~LocalsBy() override { ends(id, f()); } V names() override { return f(); } };
template <class F> struct GenLocals : LocalsOf {     // of a generator: the promise knows the latest
    F f; LocalsOf*& now; LocalsOf* old; GenLocals(LocalsOf*& p, F g) : LocalsOf(nullptr), f(g), now(p), old(p) { p = this; } ~GenLocals() override { now = old; if (!old) return; ends(id, f()); } V names() override { return f(); }
};

// ---------- threads ----------
// One thread at a time runs Python code, the holder of the global lock. It gives the lock away around calls that
// block (Unlocked) and, when others wait, between iterations of compiled loops (tick).
#ifdef _WIN32
struct Mutex { void* p = nullptr; void lock(); void unlock(); };         // those of Windows: the ones of MinGW call the kernel every time
struct CondVar { void* p = nullptr; void wait(std::unique_lock<Mutex>& l); bool wait_ms(std::unique_lock<Mutex>& l, uint32_t ms); void notify_one(); void notify_all(); };      // wait_ms: false if the time is over
#else
using Mutex = std::mutex;
struct CondVar { std::condition_variable c; void wait(std::unique_lock<Mutex>& l) { c.wait(l); } bool wait_ms(std::unique_lock<Mutex>& l, uint32_t ms) { return c.wait_for(l, std::chrono::milliseconds(ms)) == std::cv_status::no_timeout; } void notify_one() { c.notify_one(); } void notify_all() { c.notify_all(); } };
#endif
extern std::atomic<bool> lock_wanted;
void lock_yield();
void run_signals(); bool signals_pending(); bool main_waits(); void wait_seconds(double s);
inline void tick() { if (__builtin_expect(lock_wanted.load(std::memory_order_relaxed), 0)) lock_yield(); }
struct Unlocked {                                  // no V may be created, copied or destroyed while one is alive
    bool on; int line; int64_t depth; ExcBase* top; Frame* frame; V exc; void *gen, *fold;
    Unlocked(); ~Unlocked();                       // keeps errno and GetLastError()
    enum Other { STACK }; explicit Unlocked(Other); bool stack = false; void* shown = nullptr;      // the same for another stack of this thread, that begins with nothing: the lock stays
};
struct Locked { explicit Locked(int64_t depth); ~Locked(); };   // native code calling back: takes the lock on any thread
// Where the threads that wait for a lock of the program sleep. Waking one while holding the global lock costs a call of the system and the sleeper finds the global lock taken: wake_later() leaves it to
// whoever gives the global lock away, or to a tick() not much later. uses: of the lock and of the wakes to come; the memory is that of malloc, for it may be freed without the global lock.
struct Park { Mutex m; CondVar cv; uint64_t released = 0; std::atomic<int> uses{1}; void leave() { if (--uses == 0) { this->~Park(); std::free(this); } } };
void wake_later(Park* p);
void use_threads();                                // from now on Unlocked really gives the lock away
extern void (*on_fault)();                         // called first on a memory fault; may jump away
struct Importing { V m; Importing(const V& m); ~Importing(); };   // no switch in tick(): others would have to wait
extern int importing; void import_wait(const V& m);      // until the thread that imports m has it whole
inline char main_name[12] = "__main__";                 // __mp_main__ in a process of multiprocessing
extern const V& (*main_entry)();                    // runs the program from the top
bool mp_child();                                    // whether this process belongs to multiprocessing
void* signal_event();                               // Windows: set when a signal arrives; null on the other threads
void run_signals();
void helper_thread(void (*f)(void*), void* p);      // native code only, never holds the global lock: memory from malloc
void start_thread(const V& f);                     // calls f() on a new thread

// ---------- constructors ----------
V str(std::string s); char* few_decimals(char* q, double d);      // the repr() of a float with a few decimals, at q (32 bytes); null: it is another kind
V bytes(std::string s);
V bigint(const char* dec);
V list(std::vector<V> v);
V tuple(std::vector<V> v); V tuple(std::initializer_list<V> v);
V dict();
V set_(bool frozen = false);
V set_const(std::vector<V> v);                     // literal made only of constants
V slice(const V& a, const V& b, const V& s);
void set_closure(const V& f, const int* free);
V mkfunc(const FuncInfo* fi, Body b, std::vector<V> defs = {}, std::vector<V> kwdefs = {});
V mkfunc(const FuncInfo* fi, int fn, FnCode c); V mkfunc(const FuncInfo* fi, int fn, FnCode c, std::initializer_list<Cell> cells, std::vector<V> defs, std::vector<V> kwdefs);
V bi(const char* name, V* at = nullptr);           // at: a variable that follows the builtin when the program replaces it
                           // builtin by name
extern V NotImplemented, EllipsisV;

// ---------- protocol ----------
bool truth_slow(const V& v);
inline bool truth(const V& v) {
    if (v.t == BOOL) return v.b;
    if (v.t == INT) return v.i != 0;
    if (v.t == NONE) return false;
    return truth_slow(v);
}
std::string to_str(const V& v);
std::string repr(const V& v);
std::string format(const V& v, const std::string& spec);
V fstr(std::initializer_list<V> parts); V repr_v(const V& v); V str_v(const V& v); V format_v(const V& v, const std::string& spec); V format_v(const V& v);      // the text as the object gives it, which may be of a subclass of str
int64_t hash_slow(const V& v);
inline int64_t hash(const V& v) { if (v.is(K_STR) && v.as<StrObj>()->hashed) return v.as<StrObj>()->h; return hash_slow(v); }
bool eq(const V& a, const V& b);
bool is_(const V& a, const V& b);
int64_t len(const V& v);
V type_of(const V& v);
bool isinstance(const V& v, const V& cls);
bool issubclass(const V& s, const V& cls);
inline V unsupported(const char* n) { raise(E_NotImplementedError, std::string("builtin '") + n + "' is not supported by Viper"); return V(); }

enum Op { ADD, SUB, MUL, DIV, FDIV, MOD, POW, LSH, RSH, AND, OR, XOR, MATMUL };
enum Cmp { LT, LE, EQ, NE, GT, GE };
V binop(Op op, const V& a, const V& b);
void iop(Op op, V& a, const V& b);                 // augmented assignment
V compare(Cmp op, const V& a, const V& b);
V neg(const V& a); V pos(const V& a); V invert(const V& a);
bool contains(const V& c, const V& x);

__attribute__((always_inline)) inline void drop(V& a) { V h = std::move(a); }      // the operands of an operator go away as soon as there is the result
__attribute__((always_inline)) inline void drop(V& a, V& b) { drop(a); drop(b); }
inline V add(const V& a, const V& b) {
    if (a.t == INT && b.t == INT) { int64_t r; if (!__builtin_add_overflow(a.i, b.i, &r)) return V::Int(r); }
    else if (a.t == FLOAT && b.t == FLOAT) return V::Flt(a.f + b.f);
    return binop(ADD, a, b);
}
inline V sub(const V& a, const V& b) {
    if (a.t == INT && b.t == INT) { int64_t r; if (!__builtin_sub_overflow(a.i, b.i, &r)) return V::Int(r); }
    else if (a.t == FLOAT && b.t == FLOAT) return V::Flt(a.f - b.f);
    return binop(SUB, a, b);
}
inline V mul(const V& a, const V& b) {
    if (a.t == INT && b.t == INT) { int64_t r; if (!__builtin_mul_overflow(a.i, b.i, &r)) return V::Int(r); }
    else if (a.t == FLOAT && b.t == FLOAT) return V::Flt(a.f * b.f);
    return binop(MUL, a, b);
}
inline V mod(const V& a, const V& b) {
    if (a.t == INT && b.t == INT && b.i > 0) { int64_t r = a.i % b.i; return V::Int(r < 0 ? r + b.i : r); }
    return binop(MOD, a, b);
}
inline V div_(const V& a, const V& b) {
    if (a.t == FLOAT && b.t == FLOAT && b.f != 0) return V::Flt(a.f / b.f);
    return binop(DIV, a, b);
}
inline V fdiv(const V& a, const V& b) {
    if (a.t == INT && b.t == INT && b.i > 0) { int64_t q = a.i / b.i; return V::Int(a.i % b.i < 0 ? q - 1 : q); }
    return binop(FDIV, a, b);
}
inline void iadd(V& a, const V& b) {
    if (a.t == INT && b.t == INT) { int64_t r; if (!__builtin_add_overflow(a.i, b.i, &r)) { a.i = r; return; } }
    else if (a.t == FLOAT && b.t == FLOAT) { a.f += b.f; return; }
    iop(ADD, a, b);
}
#define VP_CMP(fn, OP, sym) \
    inline bool fn(const V& a, const V& b) { \
        if (a.t == INT && b.t == INT) return a.i sym b.i; \
        if (a.t == FLOAT && b.t == FLOAT) return a.f sym b.f; \
        return truth(compare(OP, a, b)); }
VP_CMP(lt, LT, <) VP_CMP(le, LE, <=) VP_CMP(gt, GT, >) VP_CMP(ge, GE, >=) VP_CMP(eq_num, EQ, ==)
#undef VP_CMP
inline bool eq_(const V& a, const V& b) {
    if (a.is(K_STR) && b.is(K_STR)) { auto &x = a.as<StrObj>()->s, &y = b.as<StrObj>()->s; return x.size() == y.size() && (a.o == b.o || __builtin_memcmp(x.data(), y.data(), x.size()) == 0); }
    return eq_num(a, b);
}
inline bool ne_(const V& a, const V& b) {
    if (a.t == INT && b.t == INT) return a.i != b.i;
    if (a.t == FLOAT && b.t == FLOAT) return a.f != b.f;
    if (a.is(K_STR) && b.is(K_STR)) return !eq_(a, b);
    return truth(compare(NE, a, b));                // not the opposite of ==: classes may define __ne__
}

V getitem_slow(const V& c, const V& k);
void setitem_slow(const V& c, const V& k, const V& v);
void delitem(const V& c, const V& k);
inline V getitem(const V& c, const V& k) {
    if (k.t == INT && c.is(K_LIST)) {
        auto& v = c.as<ListObj>()->v; int64_t n = (int64_t)v.size(), i = k.i < 0 ? k.i + n : k.i;
        if (i >= 0 && i < n) return v[i];
    }
    return getitem_slow(c, k);
}
inline V getitem(V&& c, const V& k) { V h = std::move(c); return getitem((const V&)h, k); }      // an object that was only on its way: it goes away here, not at the end of the statement
inline void setitem(const V& c, const V& k, const V& x) {
    if (k.t == INT && c.is(K_LIST)) {
        auto& v = c.as<ListObj>()->v; int64_t n = (int64_t)v.size(), i = k.i < 0 ? k.i + n : k.i;
        if (i >= 0 && i < n) { V old = x; std::swap(v[i], old); return; }
    }
    setitem_slow(c, k, x);
}
V getattr(const V& o, int id);
void setattr(const V& o, int id, const V& v);
// One per `x.name` in the source: where the attribute was found last time. Valid while the instance has the same
// class and no class has changed; it never caches properties, descriptors or anything found in the class.
struct Site { const Obj* cls = nullptr; int64_t ver = -1; size_t slot = 0; const Obj* key = nullptr; };      // key: the name, when slot is a place in __dict__ (IN_DICT)
V getattr_miss(const V& o, int id, Site& s); const V* plain_value(const V& o, int id, bool items);
void setattr_miss(const V& o, int id, const V& v, Site& s);
__attribute__((always_inline)) inline V* site_hit(const V& o, int id, const Site& s) {
    if (!o.is(K_INST)) return nullptr;
    auto i = o.as<InstObj>(); if (i->cls.o != s.cls || s.ver != class_ver || !i->attrs.p || s.slot >= i->attrs.p->n) return nullptr;
    auto& e = i->attrs.p->at()[s.slot]; return e.id() == id ? &e.v : nullptr;
}
#ifdef __OPTIMIZE_SIZE__                           // in the code of libraries: one copy, made for speed
V getattr_at(const V& o, int id, Site& s); void setattr_at(const V& o, int id, const V& v, Site& s);
__attribute__((always_inline)) inline V getattr(const V& o, int id, Site& s) { return getattr_at(o, id, s); }
#else
inline V getattr(const V& o, int id, Site& s) { if (V* p = site_hit(o, id, s)) return *p; return getattr_miss(o, id, s); }
#endif
inline V getattr(V&& o, int id, Site& s) { V h = std::move(o); return getattr((const V&)h, id, s); }
#ifdef __OPTIMIZE_SIZE__
__attribute__((always_inline)) inline void setattr(const V& o, int id, const V& v, Site& s) { setattr_at(o, id, v, s); }
#else
inline void setattr(const V& o, int id, const V& v, Site& s) { if (V* p = site_hit(o, id, s)) { *p = v; return; } setattr_miss(o, id, v, s); }
#endif
bool try_getattr(const V& o, int id, V& out);
// o.__dict__ in the forms that need no dict: o.__dict__[k], k in o.__dict__, .get(), .pop(), .update(), .copy() and a.__dict__ = b.__dict__.copy()
bool own_find(const V& o, const V& k, V& out, V& in);      // false: k has to be asked of `in`
void own_set(const V& o, const V& k, const V& v); void own_del(const V& o, const V& k); bool own_has(const V& o, const V& k);
V own_get(const V& o, const V& k, const V& other); V own_pop(const V& o, const V& k, const V& other); V own_update(const V& o, const V& d); V own_copy(const V& o); V own_clear(const V& o); void own_same(const V& a, const V& b);
int name_id(const V& s);                          // of the name of an attribute; TypeError if it is not a str
void delattr(const V& o, int id);

// ---------- iteration ----------
V iter(const V& v);
bool iter_next(const V& it, V& out);
std::vector<V> to_vec(const V& v);
std::string format_time(const std::string& f, const std::tm& t);       // strftime
std::vector<V> star_vec(const V& v);               // for [*v]
V call(const V& f, const Args& a);
bool str_next(const V& s, int64_t& byte, V& out);   // next character
struct ForIter {
    int mode; int64_t cur = 0, step = 0, left = 0; V src;
    ForIter() : mode(0) {}
    explicit ForIter(const V& v) { start(v); }
    ForIter(const V& range, std::initializer_list<V> a) { start(range, a); }
    void start(const V& range, std::initializer_list<V> a) {      // for ... in range(...), without building the range
        const V* p = a.begin(); bool ints = true; for (auto& x : a) ints &= x.t == INT;
        mode = 0; if (ints && !(a.size() == 3 && !p[2].i)) { cur = a.size() > 1 ? p[0].i : 0; step = a.size() > 2 ? p[2].i : 1; left = range_len(cur, a.size() > 1 ? p[1].i : p[0].i, step); if (left >= 0) return; cur = 0; }
        start(call(range, Args{p, (int)a.size(), nullptr}));
    }
    void start(const V& v) {
        if (v.is(K_RANGE) && !v.as<RangeObj>()->big()) { auto r = v.as<RangeObj>(); mode = 0; cur = r->a; step = r->s; left = r->n; }
        else if (v.is(K_LIST)) { mode = 1; src = v; }
        else if (v.is(K_TUPLE)) { mode = 2; src = v; }
        else if (v.is(K_STR)) { mode = 4; src = v; }
        else { mode = 3; src = iter(v); }
    }
    bool next(V& out) {
        if (mode == 0) { if (left <= 0) return false; --left; if (out.t == INT) out.i = cur; else out = V::Int(cur); cur = (int64_t)((uint64_t)cur + (uint64_t)step); return true; }
        if (mode == 1) { auto& v = src.as<ListObj>()->v; if (cur >= (int64_t)v.size()) { cur = INT64_MAX; return false; } out = v[cur++]; return true; }
        if (mode == 2) { auto& v = src.as<TupleObj>()->v; if (cur >= (int64_t)v.size()) return false; out = v[cur++]; return true; }
        return mode == 3 ? iter_next(src, out) : str_next(src, cur, out);
    }
};
std::vector<V> unpack(const V& v, int n);
template <int N> struct Unpack {                   // the N values of x, for `a, b = x`
    V v[N ? N : 1]; const V& operator[](int i) const { return v[i]; }
    explicit Unpack(const V& x) { if (x.is(K_TUPLE) && x.as<TupleObj>()->v.size() == N) { auto p = x.as<TupleObj>()->v.data(); for (int i = 0; i < N; ++i) v[i] = p[i]; return; } auto r = unpack(x, N); for (int i = 0; i < N; ++i) v[i] = std::move(r[i]); }
};
std::vector<V> unpack_star(const V& v, int before, int after);

// ---------- calling ----------
V call(const V& f, const Args& a);
V call_method(const V* a, int n, int id, const KW* kw);   // a[0] is self
// A method looked up before its arguments are evaluated.
struct Meth { V f; V (*nf)(const Args&) = nullptr; char self = 0; };      // self: 0 f is bound, 1 it wants the object first, 2 the value inside it, 3 the object of a super()
Meth method_of(const V& o, int id);
Meth exit_of(const V& cm);                         // __exit__ of a context manager
V call_meth(const Meth& m, const V* a, int n, const KW* kw);   // a[0] is the object
// Calls where the last arguments have names: k is how many, and which.
V call_keys(const V& f, V* a, int n, const int* k); V method_keys(V* a, int n, int id, const int* k); V meth_keys(const Meth& m, V* a, int n, const int* k);
V tuple_from(V* v, size_t n); V list_from(V* v, size_t n); V dict_from(V* v, size_t n); V text_from(const V* v, size_t n);      // take the values; dict_from: key, value, key, value...; text_from: f"..."
void unpack_to(V x, V* const* to, int n);

// The calls of the generated code. One function for every number of arguments, whatever they are: a program goes through a great many of these calls, and the processor finds the way only to the code it has seen lately.
// g: which of them are given away, a bit for each, from the first V on.
__attribute__((always_inline)) inline V taken(const V& x, unsigned given) { V r; r.t = x.t; r.i = x.i; if (given & 1) const_cast<V&>(x).t = UNDEF; else if (r.t == OBJ) ++r.o->rc; return r; }
template <class... A> constexpr unsigned given() { static_assert(sizeof...(A) < 32); unsigned g = 0, b = 1; ((g |= std::is_lvalue_reference_v<A> ? 0 : b, b <<= 1), ...); return g; }
// What was given away holds nothing now: said to the compiler, that would look otherwise when the variable goes.
template <class T> __attribute__((always_inline)) inline void gone(const V& x) { if constexpr (!std::is_lvalue_reference_v<T>) if (x.t != UNDEF) __builtin_unreachable(); }
template <class T> __attribute__((always_inline)) inline void gone(const Meth& x) { gone<T>(x.f); }
template <int N> struct Few { V v[N]; };
template <> struct Few<0> { V* v = nullptr; };
#define VP_CALL template <class... A> __attribute__((noinline)) V
#define VP_FEW Few<sizeof...(A)> x{{(g >>= 1, taken(a, g))...}}; constexpr int n = (int)sizeof...(A)
#define VP_FEW1 g <<= 1; VP_FEW                    // when there is nothing before them
VP_CALL callv_(unsigned g, const V& f0, const A&... a) { V f = taken(f0, g); if constexpr (!sizeof...(A)) return call(f, Args{nullptr, 0, nullptr}); else { VP_FEW; return call(f, Args{x.v, n, nullptr}); } }
VP_CALL callm_(unsigned g, int id, const A&... a) { VP_FEW1; return call_method(x.v, n, id, nullptr); }
VP_CALL callmm_(unsigned g, const Meth& m0, const A&... a) { Meth m{taken(m0.f, g), m0.nf, m0.self}; VP_FEW; return call_meth(m, x.v, n, nullptr); }
VP_CALL callk_(unsigned g, const int* k, const V& f0, const A&... a) { V f = taken(f0, g); VP_FEW; return call_keys(f, x.v, n, k); }
VP_CALL callkm_(unsigned g, const int* k, int id, const A&... a) { VP_FEW1; return method_keys(x.v, n, id, k); }
VP_CALL callkmm_(unsigned g, const int* k, const Meth& m0, const A&... a) { Meth m{taken(m0.f, g), m0.nf, m0.self}; VP_FEW; return meth_keys(m, x.v, n, k); }
VP_CALL tuple_of_(unsigned g, const A&... a) { VP_FEW1; return tuple_from(x.v, n); }
VP_CALL list_of_(unsigned g, const A&... a) { VP_FEW1; return list_from(x.v, n); }
VP_CALL dict_of_(unsigned g, const A&... a) { VP_FEW1; return dict_from(x.v, n); }
VP_CALL fstring_of_(unsigned g, const A&... a) { VP_FEW1; return text_from(x.v, n); }
template <class... A> __attribute__((noinline)) void unpack_into_(unsigned g, const V& x, A&... to) { V* const p[] = {&to...}; unpack_to(taken(x, g), p, (int)sizeof...(A)); }
#define VP_PASS static_cast<const V&>(a)...
#define VP_GONE (gone<A>(a), ...); return r
// With many arguments g has no bit for each: they are put together here.
#define VP_MANY(...) if constexpr (sizeof...(A) > 24) { V x[] = {V(std::forward<A>(a))...}; constexpr int n = (int)sizeof...(A); __VA_ARGS__; } else
#define VP_INLINE template <class... A> __attribute__((always_inline)) inline
#define VP_INLINE1 template <class F, class... A> __attribute__((always_inline)) inline
VP_INLINE1 V callv(F&& f, A&&... a) { VP_MANY(V h(std::forward<F>(f)); return call(h, Args{x, n, nullptr})) { V r = callv_(given<F, A...>(), static_cast<const V&>(f), VP_PASS); gone<F>(f); VP_GONE; } }
VP_INLINE1 V callm(F&& o, int id, A&&... a) { if constexpr (sizeof...(A) > 24) { V x[] = {V(std::forward<F>(o)), V(std::forward<A>(a))...}; return call_method(x, 1 + (int)sizeof...(A), id, nullptr); } else { V r = callm_(given<F, A...>(), id, static_cast<const V&>(o), VP_PASS); gone<F>(o); VP_GONE; } }
VP_INLINE1 V callmm(F&& m, A&&... a) { VP_MANY(Meth h(std::forward<F>(m)); return call_meth(h, x, n, nullptr)) { V r = callmm_(given<F, A...>(), static_cast<const Meth&>(m), VP_PASS); gone<F>(m); VP_GONE; } }
VP_INLINE1 V callk(F&& f, const int* k, A&&... a) { VP_MANY(V h(std::forward<F>(f)); return call_keys(h, x, n, k)) { V r = callk_(given<F, A...>(), k, static_cast<const V&>(f), VP_PASS); gone<F>(f); VP_GONE; } }
VP_INLINE V callkm(int id, const int* k, A&&... a) { VP_MANY(return method_keys(x, n, id, k)) { V r = callkm_(given<A...>(), k, id, VP_PASS); VP_GONE; } }
VP_INLINE1 V callkmm(F&& m, const int* k, A&&... a) { VP_MANY(Meth h(std::forward<F>(m)); return meth_keys(h, x, n, k)) { V r = callkmm_(given<F, A...>(), k, static_cast<const Meth&>(m), VP_PASS); gone<F>(m); VP_GONE; } }
VP_INLINE V tuple_of(A&&... a) { VP_MANY(return tuple_from(x, n)) { V r = tuple_of_(given<A...>(), VP_PASS); VP_GONE; } }
VP_INLINE V list_of(A&&... a) { VP_MANY(return list_from(x, n)) { V r = list_of_(given<A...>(), VP_PASS); VP_GONE; } }
VP_INLINE V dict_of(A&&... a) { VP_MANY(return dict_from(x, n)) { V r = dict_of_(given<A...>(), VP_PASS); VP_GONE; } }
VP_INLINE V fstring_of(A&&... a) { VP_MANY(return text_from(x, n)) { V r = fstring_of_(given<A...>(), VP_PASS); VP_GONE; } }
VP_INLINE1 void unpack_into(F&& x, A&... to) { unpack_into_(given<F>(), static_cast<const V&>(x), to...); gone<F>(x); }      // a, b = x
#undef VP_CALL
#undef VP_FEW
#undef VP_FEW1
#undef VP_PASS
#undef VP_GONE
#undef VP_MANY
#undef VP_INLINE
#undef VP_INLINE1
// A function of the same module, known to be f, with the number fn.
template <class... A> inline V direct(FnCode f, int fn, A&&... a) {
    if constexpr (sizeof...(A) == 0) { Frame fr(fn); return f(nullptr, nullptr); }
    else { const V arr[] = {V(std::forward<A>(a))...}; Frame fr(fn); return f(nullptr, arr); }
}
// In the code of libraries: see dense() in compiler.py.
void let_go(V& v) noexcept; void let_go(V* v, int n) noexcept;      // the n variables of a function, in Python's order
void put(V& to, V& x) noexcept;                    // to = std::move(x), where x is a Raw
bool truth_of(V& x);                               // the same for truth(x)
struct Raw { union { V v; }; ~Raw() {} };
struct HeldV { union { V v; }; __attribute__((always_inline)) ~HeldV() { if (__builtin_expect(v.t == OBJ, 0)) let_go(v); } };
struct HeldMeth { union { Meth v; }; __attribute__((always_inline)) ~HeldMeth() { if (__builtin_expect(v.f.t == OBJ, 0)) let_go(v.f); } };
void clear_all(V* v, int n) noexcept;
template <int N> struct Locals { union { V v[N]; }; __attribute__((always_inline)) Locals() { if constexpr (N > 3) clear_all(v, N); else for (int i = 0; i < N; ++i) new (v + i) V; } __attribute__((always_inline)) ~Locals() { let_go(v, N); } };

struct Forget { V& v; ~Forget() { V old; std::swap(old, v); } };
struct ForgetAttr { AttrMap& m; int id; ~ForgetAttr() { m.erase(id); } };
void iop_at(Op op, V& at, V& old, const V& b);     // at op= b, where old was read before b was evaluated
[[noreturn]] inline V raise_expr(const V& t, const char* msg) { raise(t, msg); }
struct CallBuf {
    std::vector<V> a; KW k;
    struct Called { const V* f = nullptr; int id = -1; Called() = default; Called(const V* x) : f(x) {} Called(int x) : id(x) {} } called;      // what it is for: a function, or a method of a[0]
    std::string who() const;                       // its name, for errors
    void add(const V& v) { a.push_back(v); }
    void star(const V& v);
    void kw(int id, const V& v);
    void dstar(const V& v);
    V go(const V& f) { return call(f, Args{a.data(), (int)a.size(), &k}); }
    V gom(const Meth& m) { return call_meth(m, a.data(), (int)a.size(), &k); }
    V gom(int id) { return call_method(a.data(), (int)a.size(), id, &k); }   // a[0] is self
};

// ---------- classes / modules ----------
void prepare_class(const char* name, const std::vector<V>& bases, AttrMap& ns, const KW& kw);
void keep_field_docs(const AttrMap& ns, const std::vector<V>& docs);      // name, text, name, text...: for pydantic
V make_class(const char* name, const std::vector<V>& bases, AttrMap& ns, const Cell* cell, const KW& kw);
V super_(const V& cls, const V& self);
V super_here(const V& cls, const V& self, bool found);      // super() with no arguments
V absent(const char* name);                        // module (or name in it) that could not be translated
V left_out(const char* name);                      // library function the compiler found unused
void add_native(const char* name, V (*make)());     // modules of linked extensions
void runs_again(const V& m, void (*run)());       // importlib.reload
void add_compiled(const char* name, const V& (*get)(), int package);   // translated modules, for importlib; package: 1 with an __init__.py, 2 without
void add_resource(const char* name, std::string data);     // package data files
V native_module(const char* name);                 // UNDEF if unknown
void forget_module(const V& m); void add_module(const V& m, int file, bool in_c);   // in sys.modules; file: from add_file, << LINE_BITS; in_c: written in C in CPython, so without frames
void bind_submodule(const V& m);                       // a.b becomes the attribute b of a, once loaded
void star_rest(const V& m, const V& to);               // the names that m gave itself while it ran
bool star_has(const V& m, int id);                     // whether __all__ has that name
void halt(int id); V imported(const V& m); bool from_replaced(const V& m, int id, V& out);        // `from m import x` when the module put something else in sys.modules
V virtual_path(const char* rel);                       // the path a source or data file would have next to the executable
extern bool shows_docs;                                // may something in the program show docstrings?
void python_version(int major, int minor, int micro);   // version whose standard library was translated
V complex_(double re, double im);
V module_dict(const V& m);                         // globals()
V module_name(const V& m, int id); V module_name(const V& m, int id, const V& builtin);
V ns_dict(const AttrMap& ns);                      // locals() in a class body
V names_of(const V& d);                            // dir() without arguments
V new_module(const char* name, std::vector<std::pair<const char*, V*>> vars);
bool match_class(const V& subj, const V& cls);
V match_args(const V& cls, int n);
bool match_arg(const V& subj, const V& cls, const V& names, int i, V& out);
bool match_attr(const V& subj, const V& cls, const V& names, int npos, int id, V& out);
void match_same_key(const V& key, std::initializer_list<V> before);
V yield_iter(const V& v, bool coro);                 // what `yield from v` goes through; coro: in a function made with types.coroutine
bool is_seq(const V& v); bool is_map(const V& v);
bool map_get(const V& m, const V& k, V& out);
V map_rest(const V& m, std::initializer_list<V> keys);
void merge_dict(const V& d, const V& src);

// ---------- generators ----------
// The variables of a suspended generator, for the cycle collector: every GenVars in its frame joins a list that starts in the promise.
struct GenKeep {
    GenKeep** head; GenKeep* up; int nv, nc;
    GenKeep(GenKeep*& h, int v, int c) : head(&h), up(h), nv(v), nc(c) { h = this; }
    ~GenKeep() { *head = up; }
    GenKeep(const GenKeep&) = delete;
    inline void visit(const Visitor& g) const;
};
template <int N> struct GenVars : GenKeep {        // the places of nv values, then of cells
    const void* p[N];
    template <class... A> GenVars(GenKeep*& h, int v, const A*... a) : GenKeep(h, v, N - v), p{a...} {}
};
void GenKeep::visit(const Visitor& g) const { auto p = static_cast<const GenVars<1>*>(this)->p; for (int i = 0; i < nv; ++i) g(*static_cast<const V*>(p[i])); for (int i = 0; i < nc; ++i) g(*static_cast<const Cell*>(p[nv + i])); }
struct GenHere {}; struct Ready {};                // co_await GenHere{}: the head of the list; co_yield Ready{}: what is in `cur` already
struct Inner { const V& v; V* exc; };              // a value on its way out of an inner iterator
[[noreturn]] void throw_here(const V& e);         // as raise: what is being handled becomes its context
[[noreturn]] void throw_in(const V& e);            // e: exception instance or class
struct GenCo {
    struct promise_type {
        V cur, sent, thrown, ret; std::exception_ptr ex; GenKeep* keep = nullptr; LocalsOf* locals = nullptr;
        struct Here { promise_type* p; bool await_ready() noexcept { return true; } void await_suspend(std::coroutine_handle<>) noexcept {} promise_type& await_resume() noexcept { return *p; } };
        Here await_transform(GenHere) noexcept { return {this}; } std::suspend_always await_transform(std::suspend_always s) noexcept { return s; }
        GenCo get_return_object() { return GenCo{std::coroutine_handle<promise_type>::from_promise(*this)}; }
        // Bodies start by copying their arguments, then suspend explicitly. Passing many
        // V parameters to a coroutine by value crashes with GCC on Windows.
        std::suspend_never initial_suspend() noexcept { return {}; }
        std::suspend_always final_suspend() noexcept { return {}; }
        void unhandled_exception() { ex = std::current_exception(); }
        void return_value(const V& v) { ret = v; }
        struct Y {
            promise_type* p;
            bool await_ready() noexcept { return false; }
            void await_suspend(std::coroutine_handle<>) noexcept {}
            V await_resume() {
                if (p->thrown.set()) { V e = std::move(p->thrown); p->thrown = V(); throw_here(e); }
                V s = p->sent; p->sent = V::Nil(); return s;
            }
        };
        Y yield_value(const V& v) { cur = v; return Y{this}; }
        Y yield_value(Ready) { return Y{this}; }
        struct D : Y {                             // inside `yield from` and `await` the inner iterator gets the exception
            V* exc;
            V await_resume() { if (this->p->thrown.set()) { *exc = std::move(this->p->thrown); this->p->thrown = V(); return V::Nil(); } return Y::await_resume(); }
        };
        D yield_value(const Inner& x) { cur = x.v; return D{{this}, x.exc}; }
    };
    std::coroutine_handle<promise_type> h;
};
V mkgen(GenCo g, const char* name, int kind = 1, int fn = 0, int line = 0);   // kind: as FuncInfo::gen; line: of the def
bool coro_step(const V& it, V& exc, V& out, V& result);   // coro.send(None), or coro.throw(exc) if exc is set; false: it has ended, with that result
struct TbKept { bool on, skip; std::vector<TbEntry> t; TbKept(); ~TbKept(); };      // around code that runs while an exception travels
bool gen_step(const V& it, const V& sent, V& exc, V& out, V& result);  // for `yield from`; exc: thrown into the generator
V await_iter(const V& v);                          // the iterator that `await v` runs
V agen_value(const V& v);                          // marks what an async generator yields itself
V async_iter(const V& v); V async_next(const V& it);   // `async for`
V async_enter(const V& cm); V async_exit(const V& cm, const V& t, const V& v, const V& tb);   // `async with`

void rt_init(int argc, char** argv);
int run_main(int argc, char** argv, void (*body)());
constexpr int LINE_BITS = 17, LINE_MASK = (1 << LINE_BITS) - 1;      // a place in the program: file << LINE_BITS | line
int add_file(const char* name);                    // index of a source file, for tracebacks
V literal(const char* data);                       // large constant list, tuple, set or dict
}  // namespace vp
