// _picklert: writes and reads pickles of protocols 4 and 5 byte by byte as _pickle does. pylib/pickle.py's own classes do the older ones.
#include "viper_ext.hpp"
#include <cstdio>
namespace vp {
using namespace ext;
#define FN [](const Args& a) -> V
namespace {
enum : size_t { TARGET = 65536, HEADER = 9, NO_FRAME = SIZE_MAX, BATCH = 1000 };
V* tools;                                          // the class _Native of pickle.py. Never freed.
V tool(const char* name, std::initializer_list<V> args) { V f = getattr(*tools, intern(name)); return call(f, Args{args.begin(), (int)args.size(), nullptr}); }
[[noreturn]] void bad(const std::string& msg) { raise(getattr(*tools, intern("Unpickling")), msg); }
[[noreturn]] void bad_out(const std::string& msg) { raise(getattr(*tools, intern("Pickling")), msg); }
struct Deeper { Deeper() { if (++rec_depth > rec_limit) Frame::deep(); }      // the limit is also lowered to start the collector or a signal handler
    ~Deeper() { --rec_depth; } };
bool plain_object(const ClassObj* c) { return c->builtin && c->bases.empty(); }      // object itself
// Whether a class above object has one of these attributes.
bool defines_any(ClassObj* c, std::initializer_list<int> ids) { for (auto k : c->mro) if (!plain_object(k)) for (int id : ids) if (k->attrs.get(id)) return true; return false; }
struct Names { int reduce_ex = intern("__reduce_ex__"), reduce = intern("__reduce__"), getstate = intern("__getstate__"), args = intern("__getnewargs__"), args_ex = intern("__getnewargs_ex__"), neu = intern("__new__"), setstate = intern("__setstate__"),
    getattribute = intern("__getattribute__"), getattr_ = intern("__getattr__"), name = intern("__name__"), cls = intern("__class__"), dict = intern("__dict__"), slots = intern("__slots__"), seta = intern("__setattr__"); };
const Names& N() { static Names n; return n; }
bool simple_class(ClassObj* c) { return !c->builtin && c->native == K_NONOBJ && !c->native_scalar && !c->is_exc && !c->slotted && c->slots.empty() && !c->meta.set(); }

// ---------- writing ----------
struct Memo : Obj { std::unordered_map<Obj*, uint32_t> at; std::vector<V> keep; Memo() : Obj(K_ELLIPSIS) {} };
struct Writer {
    std::string o; size_t frame = NO_FRAME; bool framing = false; int proto; Memo& memo; V pid, override_, table; std::vector<V> alive; std::unordered_map<ClassObj*, bool> easy;
    Writer(int p, Memo& m) : proto(p), memo(m) {}
    void raw(const char* p, size_t n) { if (framing && frame == NO_FRAME) { frame = o.size(); o.append(HEADER, '\0'); } o.append(p, n); }
    void op(char c) { raw(&c, 1); }
    void num(uint64_t x, int n) { char b[8]; for (int i = 0; i < n; ++i) b[i] = (char)(x >> 8 * i); o.append(b, n); }          // after op()
    void close_frame() {
        if (!framing || frame == NO_FRAME) return; size_t n = o.size() - frame - HEADER;
        if (n >= 4) { o[frame] = '\x95'; for (int i = 0; i < 8; ++i) o[frame + 1 + i] = (char)((uint64_t)n >> 8 * i); } else o.erase(frame, HEADER); frame = NO_FRAME;
    }
    void sized(char small, char normal, char big, const std::string& s) {      // small: 0 if there is no such code
        size_t n = s.size(); bool apart = n >= TARGET, was = framing; if (apart) { close_frame(); framing = false; }
        if (small && n <= 255) { op(small); num(n, 1); } else if (normal && n <= 0xffffffffu) { op(normal); num(n, 4); } else { op(big); num(n, 8); } o += s; framing = was;
    }
    void get(uint32_t i) { if (i < 256) { op('h'); num(i, 1); } else { op('j'); num(i, 4); } }
    bool known(const V& v) { auto p = memo.at.find(v.o); if (p == memo.at.end()) return false; get(p->second); return true; }
    bool has(const V& v) { return v.t == OBJ && memo.at.count(v.o); }
    void remember(const V& v) { op('\x94'); if (v.t != OBJ) { memo.keep.push_back(v); return; } memo.at.emplace(v.o, (uint32_t)memo.keep.size()); memo.keep.push_back(v); }
    void integer_(const V& v) {
        int64_t x = v.i; if (x >= 0 && x <= 0xff) { op('K'); num((uint64_t)x, 1); return; } if (x >= 0 && x <= 0xffff) { op('M'); num((uint64_t)x, 2); return; } if (x >= INT32_MIN && x <= INT32_MAX) { op('J'); num((uint64_t)x, 4); return; }
        int n = 8; while (n > 1 && (x >> (8 * (n - 1) - 1)) == (x < 0 ? -1 : 0)) --n; op('\x8a'); num((uint64_t)n, 1); num((uint64_t)x, n);
    }
    void long_(const V& v) { std::string s = data(tool("encode_long", {v})); if (s.size() < 256) { op('\x8a'); num(s.size(), 1); } else { op('\x8b'); num(s.size(), 4); } o += s; }
    void save(const V& v0, bool ask = true) {
        V v = v0; if (framing && frame != NO_FRAME && o.size() - frame - HEADER >= TARGET) close_frame();
        if (ask && pid.set()) { V p = callv(pid, v); if (!p.none()) { save(p, false); op('Q'); return; } }
        switch (v.t) {
            case NONE: op('N'); return; case BOOL: op(v.b ? '\x88' : '\x89'); return; case INT: integer_(v); return;
            case FLOAT: { op('G'); uint64_t b; std::memcpy(&b, &v.f, 8); num(__builtin_bswap64(b), 8); return; } default: break;
        }
        if (v.is(K_BIG)) return long_(v); if (v.t != OBJ) bad_out("cannot pickle this value"); if (known(v)) return;
        switch (v.kind()) {
            case K_BYTES: { auto b = v.as<BytesObj>(); if (!b->mut) { sized('C', 'B', '\x8e', b->s); remember(v); return; }
                if (proto >= 5) { sized(0, 0, '\x96', b->s); remember(v); return; } reduced(v, bi("bytearray"), b->s.empty() ? tuple({}) : tuple({bytes(b->s)})); return; }
            case K_STR: sized('\x8c', 'X', '\x8d', v.as<StrObj>()->s); remember(v); return;
            default: break;
        }
        Deeper d;
        switch (v.kind()) {
            case K_DICT: op('}'); remember(v); pairs_of(v); return;
            case K_LIST: op(']'); remember(v); items_of(v); return;
            case K_TUPLE: return tuple_(v);
            case K_SET: return set_of(v);
            default: break;
        }
        if (override_.set()) { V r = callv(override_, v); if (!r.is(K_NOTIMPL)) return result(v, r); }
        if (v.is(K_CLASS) || v.is(K_FUNC)) {
            if (v.is(K_CLASS)) { V r = tool("odd_class", {v}); if (!r.none()) return reduced(v, type_of(type_of(v)), r); }
            if (!v.is(K_CLASS) || !v.as<ClassObj>()->meta.set() || !table_entry(v).set()) return global(v, V::Nil());
        }
        if (V f = table_entry(v); f.set()) return result(v, callv(f, v));
        if (v.is(K_CLASS)) return global(v, V::Nil());
        if (v.is(K_INST) && easy_class(v.as<InstObj>()->cls.as<ClassObj>())) return instance(v);
        result(v, tool("reduce", {v, V::Int(proto)}));
    }
    V table_entry(const V& v) {
        V t = type_of(v); if (table.set()) { V f = tool("entry", {table, t}); return f.is(K_NOTIMPL) ? V() : f; } static V* all = new V(getattr(*tools, intern("table"))); V* p = all->as<DictObj>()->live ? all->as<DictObj>()->get(t) : nullptr; return p ? *p : V();
    }
    bool easy_class(ClassObj* c) { auto p = easy.find(c); if (p != easy.end()) return p->second; auto& n = N(); return easy[c] = simple_class(c) && !defines_any(c, {n.reduce_ex, n.reduce, n.getstate, n.args, n.args_ex, n.getattribute, n.getattr_, n.cls, n.dict, n.slots}); }
    void instance(const V& v) {                    // what copyreg.__newobj__ and the attributes make
        save(v.as<InstObj>()->cls); save(tuple({})); op('\x81'); if (has(v)) { op('0'); known(v); } else remember(v);
        auto& at = v.as<InstObj>()->attrs; V d = dict(); if (at.has_dict()) merge_dict(d, at.d()); else for (auto& e : at) d.as<DictObj>()->put(name_val(e.id()), e.v);
        if (d.as<DictObj>()->live) { save(d); op('b'); }
    }
    void tuple_(const V& v) {
        auto& t = v.as<TupleObj>()->v; size_t n = t.size(); if (!n) { op(')'); return; }
        if (n > 3) op('('); for (auto& x : t) save(x);
        if (has(v)) { if (n > 3) op('1'); else for (size_t i = 0; i < n; ++i) op('0'); known(v); return; }
        op(n > 3 ? 't' : (char)(0x84 + n)); remember(v);
    }
    void items_of(const V& v) {
        auto& l = v.as<ListObj>()->v; if (l.empty()) return; if (l.size() == 1) { save(l[0]); op('a'); return; }
        size_t i = 0; do { size_t n = 0; op('('); while (i < l.size()) { save(l[i++]); if (++n == BATCH) break; } op('e'); } while (i < l.size());
    }
    void pairs_of(const V& v) {
        auto d = v.as<DictObj>(); int64_t size = d->live; if (!size) return; size_t i = 0;
        auto step = [&] { if (d->live != size) raise(E_RuntimeError, "dictionary changed size during iteration"); while (i < d->es.size() && !d->es[i].k.set()) ++i; if (i >= d->es.size()) return false; V k = d->es[i].k, x = d->es[i++].v; save(k); save(x); return true; };
        if (size == 1) { step(); op('s'); return; } size_t n; do { n = 0; op('('); while (n < BATCH && step()) ++n; op('u'); } while (n == BATCH);
    }
    void set_of(const V& v) {
        auto s = v.as<SetObj>(); size_t i = 0; int64_t size = s->used; auto step = [&] { if (s->used != size) raise(E_RuntimeError, "set changed size during iteration"); while (i < s->tab.size() && !s->tab[i].k.set()) ++i; if (i >= s->tab.size()) return false; V k = s->tab[i++].k; save(k); return true; };
        if (s->frozen) { op('('); while (step()) {} if (has(v)) { op('1'); known(v); return; } op('\x91'); remember(v); return; }
        op('\x8f'); remember(v); if (!size) return; size_t n; do { n = 0; op('('); while (n < BATCH && step()) ++n; op('\x90'); } while (n == BATCH);
    }
    void global(const V& v, const V& name) {
        V r = tool("where", {v, name}); auto t = to_vec(r); if (t.size() == 1) { uint64_t c = (uint64_t)t[0].i; if (c <= 0xff) { op('\x82'); num(c, 1); } else if (c <= 0xffff) { op('\x83'); num(c, 2); } else { op('\x84'); num(c, 4); } return; }
        alive.push_back(r); save(name_val(name_id(t[0]))); save(t[1]); op('\x93'); remember(v);
    }
    void result(const V& v, const V& r) {
        if (r.is(K_STR)) return global(v, r); if (!unwrapped(r).is(K_TUPLE)) bad_out("__reduce__ must return a string or tuple"); alive.push_back(r); std::vector<V> t = unwrapped(r).as<TupleObj>()->v;
        if (t.size() < 2 || t.size() > 6) bad_out("tuple returned by __reduce__ must contain 2 through 6 elements"); while (t.size() < 6) t.push_back(V::Nil()); reduced(v, t[0], t[1], &t[2]);
    }
    void reduced(const V& v, const V& f, const V& args, const V* more = nullptr) {       // more: state, items, pairs, setter
        if (!truth(callv(bi("callable"), f))) bad_out("first item of the tuple returned by __reduce__ must be callable"); if (!unwrapped(args).is(K_TUPLE)) bad_out("second item of the tuple returned by __reduce__ must be a tuple");
        if (more) { if (!more[1].none() && !iterator(more[1])) bad_out("fourth element of the tuple returned by __reduce__ must be an iterator, not " + type_name(more[1])); if (!more[2].none() && !iterator(more[2])) bad_out("fifth element of the tuple returned by __reduce__ must be an iterator, not " + type_name(more[2]));
            if (!more[3].none() && !truth(callv(bi("callable"), more[3]))) bad_out("sixth element of the tuple returned by __reduce__ must be a function, not " + type_name(more[3])); }
        V n; std::string name; if (try_getattr(f, N().name, n) && n.is(K_STR)) name = to_str(n); auto& t = unwrapped(args).as<TupleObj>()->v; V x;
        if (name == "__newobj_ex__") {
            if (t.size() != 3) bad_out("length of the NEWOBJ_EX argument tuple must be exactly 3, not " + std::to_string(t.size())); if (!t[0].is(K_CLASS)) bad_out("first item from NEWOBJ_EX argument tuple must be a class, not " + type_name(t[0]));
            if (!unwrapped(t[1]).is(K_TUPLE)) bad_out("second item from NEWOBJ_EX argument tuple must be a tuple, not " + type_name(t[1])); if (!unwrapped(t[2]).is(K_DICT)) bad_out("third item from NEWOBJ_EX argument tuple must be a dict, not " + type_name(t[2]));
            save(t[0]); save(t[1]); save(t[2]); op('\x92');
        } else if (name == "__newobj__") {
            if (t.empty()) bad_out("__newobj__ arglist is empty"); if (!t[0].is(K_CLASS)) bad_out("args[0] from __newobj__ args is not a type"); if (v.set() && try_getattr(v, N().cls, x) && !is_(x, t[0])) bad_out("args[0] from __newobj__ args has the wrong class");
            V rest = tuple(std::vector<V>(t.begin() + 1, t.end())); alive.push_back(rest); save(t[0]); save(rest); op('\x81');
        } else { save(f); save(args); op('R'); }
        if (v.set()) { if (has(v)) { op('0'); known(v); } else remember(v); } if (!more) return;
        if (!more[1].none()) batch(more[1], false); if (!more[2].none()) batch(more[2], true);
        if (more[0].none()) return; if (more[3].none()) { save(more[0]); op('b'); return; } save(more[3]); save(v); save(more[0]); op('\x86'); op('R'); op('0');
    }
    bool iterator(const V& v) { static int id = intern("__next__"); V f; return v.is(K_ITER) || try_getattr(v, id, f); }
    void batch(const V& it, bool pairs) {
        auto one = [&](const V& x) { if (!pairs) { save(x); return; } if (!unwrapped(x).is(K_TUPLE) || len(x) != 2) raise(E_TypeError, "dict items iterator must return 2-tuples"); alive.push_back(x); auto& p = unwrapped(x).as<TupleObj>()->v; save(p[0]); save(p[1]); };
        for (size_t n = 0;;) { V first, second; n = 0; if (!iter_next(it, first)) return; if (!iter_next(it, second)) { one(first); op(pairs ? 's' : 'a'); return; }
            op('('); one(first); n = 1; for (;;) { one(second); if (++n == BATCH || !iter_next(it, second)) break; } op(pairs ? 'u' : 'e'); if (n != BATCH) return; }
    }
};

// ---------- reading ----------
struct Reader {
    std::string held; const std::string* in; size_t at = 0; size_t frame_end = SIZE_MAX; V file_read, file_line; V self; bool files; int proto = 0;       // files: `held` is what the current frame has given
    std::vector<V> st; std::vector<size_t> marks; std::vector<V>& memo;
    Reader(const std::string* s, std::vector<V>& m) : in(s), files(!s), memo(m) { if (files) in = &held; }
    [[noreturn]] void cut() { bad("pickle data was truncated"); }
    const char* take(size_t n) {
        if (n <= in->size() - at) { const char* p = in->data() + at; at += n; return p; }
        if (!files) cut(); if (at < held.size()) bad("pickle exhausted before end of frame"); held = data(callv(file_read, V::Int((int64_t)n))); at = held.size(); if (at < n) cut(); return held.data();
    }
    std::string line(bool empty = false) {                           // without its end
        size_t e = in->find('\n', at); if (e != std::string::npos) { std::string r = in->substr(at, e - at); at = e + 1; if (r.empty() && !empty) cut(); return r; }
        if (!files) cut(); if (at < held.size()) bad("pickle exhausted before end of frame"); std::string r = data(callv(file_line)); if (r.size() < (empty ? 1u : 2u) || r.back() != '\n') cut(); r.pop_back(); return r;
    }
    uint64_t num(int n) { auto p = (const unsigned char*)take(n); uint64_t x = 0; for (int i = 0; i < n; ++i) x |= (uint64_t)p[i] << 8 * i; return x; }
    size_t floor() const { return marks.empty() ? 0 : marks.back(); }
    void need(size_t n) { if (st.size() < floor() + n) bad(marks.empty() ? "unpickling stack underflow" : "unexpected MARK found"); }
    V pop() { need(1); V v = std::move(st.back()); st.pop_back(); return v; }
    V& top() { need(1); return st.back(); }
    void push(V v) { st.push_back(std::move(v)); }
    std::vector<V> since_mark() { if (marks.empty()) bad("could not find MARK"); size_t m = marks.back(); marks.pop_back(); std::vector<V> r(std::make_move_iterator(st.begin() + (std::ptrdiff_t)m), std::make_move_iterator(st.end())); st.resize(m); return r; }
    std::string chunk(uint64_t n, const char* what) { if (n > (uint64_t)INT64_MAX) raise(E_OverflowError, std::string(what) + " exceeds system's maximum size of 9223372036854775807 bytes"); const char* p = take((size_t)n); return std::string(p, (size_t)n); }
    V text(uint64_t n, const char* what) {
        std::string s = chunk(n, what); for (size_t i = 0; i < s.size(); ++i) if ((unsigned char)s[i] >= 0x80) return tool("text", {bytes(std::move(s))}); return str(std::move(s));
    }
    void recall(int64_t i) { if (i < 0 || (size_t)i >= memo.size() || !memo[(size_t)i].set()) bad("Memo value not found at index " + std::to_string(i)); push(memo[(size_t)i]); }
    void store(uint64_t i) { V v = top(); if (i >= memo.size()) { if (i > 100000000) raise(E_MemoryError); memo.resize((size_t)i + 1); } memo[(size_t)i] = v; }
    void put_memo() { size_t n = 0; if (!memo.empty() && !memo.back().set()) { for (auto& x : memo) n += x.set(); } else n = memo.size(); store(n); }       // as many as there are, whatever their numbers
    V make(const V& cls, const V& args, const V& kw) {
        if (!cls.is(K_CLASS)) bad(std::string(kw.set() ? "NEWOBJ_EX" : "NEWOBJ") + " class argument must be a type, not " + type_name(cls)); auto c = cls.as<ClassObj>(); if (!unwrapped(args).is(K_TUPLE)) bad(std::string(kw.set() ? "NEWOBJ_EX" : "NEWOBJ") + " args argument must be a tuple, not " + type_name(args));
        auto& t = unwrapped(args).as<TupleObj>()->v; if (!kw.set() && t.empty() && simple_class(c) && !c->core().neu && !c->core().abs) { auto o = new InstObj; V r(o); o->cls = cls; return r; }
        CallBuf b; b.add(cls); for (auto& x : t) b.add(x); if (kw.set()) b.dstar(kw); return b.go(getattr(cls, N().neu));
    }
    void build() {
        V state = pop(); V& o = top();
        if (o.is(K_INST) && state.is(K_DICT)) { auto c = o.as<InstObj>()->cls.as<ClassObj>(); auto& n = N();
            if (simple_class(c) && !defines_any(c, {n.setstate, n.getattribute, n.getattr_, n.dict}) && !o.as<InstObj>()->attrs.get(n.setstate)) { auto& at = o.as<InstObj>()->attrs; bool all = true; auto d = state.as<DictObj>(); for (auto& e : d->es) if (e.k.set() && !e.k.is(K_STR)) all = false;
                if (all) { if (!at.p) at.reserve((size_t)d->live); for (auto& e : d->es) if (e.k.set()) at.put(name_id(e.k), e.v); return; } } }
        V it = o; tool("build", {it, state});
    }
    V run() {
        for (;;) {
            if (at >= in->size()) { if (!files) raise(E_EOFError, "Ran out of input"); held = data(callv(file_read, V::Int(1))); at = 0; if (held.empty()) raise(E_EOFError, "Ran out of input"); }
            unsigned char c = (unsigned char)(*in)[at++];
            switch (c) {
                case 0x80: { uint64_t p = num(1); if (p > 5) raise(E_ValueError, "unsupported pickle protocol: " + std::to_string(p)); proto = (int)p; static int id = intern("proto"); setattr(self, id, V::Int(proto)); break; }
                case 0x95: { uint64_t n = num(8); if (n > (uint64_t)INT64_MAX) raise(E_OverflowError, "FRAME length exceeds system's maximum of 9223372036854775807 bytes"); if (files) { if (at < held.size()) bad("beginning of a new frame before end of current frame"); std::string f = data(callv(file_read, V::Int((int64_t)n))); if (f.size() < n) cut(); held.swap(f); at = 0; } else if (n > in->size() - at) cut(); break; }
                case '.': return pop();
                case '(': marks.push_back(st.size()); break;
                case 'N': push(V::Nil()); break; case 0x88: push(V::Bool(true)); break; case 0x89: push(V::Bool(false)); break;
                case 'K': push(V::Int((int64_t)num(1))); break; case 'M': push(V::Int((int64_t)num(2))); break; case 'J': push(V::Int((int32_t)num(4))); break;
                case 'G': { uint64_t b = __builtin_bswap64(num(8)); double d; std::memcpy(&d, &b, 8); push(V::Flt(d)); break; }
                case 0x8a: case 0x8b: { int64_t n = c == 0x8a ? (int64_t)num(1) : (int32_t)num(4); if (n < 0) bad("LONG pickle has negative byte count"); auto p = (const unsigned char*)take((size_t)n);
                    if (n <= 8) { uint64_t x = n && p[n - 1] & 0x80 ? ~uint64_t(0) : 0; for (int64_t i = n; i--;) x = x << 8 | p[i]; push(V::Int(n ? (int64_t)x : 0)); } else push(tool("decode_long", {bytes(std::string((const char*)p, (size_t)n))})); break; }
                case 0x8c: push(text(num(1), "BINUNICODE")); break; case 'X': push(text(num(4), "BINUNICODE")); break; case 0x8d: push(text(num(8), "BINUNICODE8")); break;
                case 'C': push(bytes(chunk(num(1), "BINBYTES"))); break; case 'B': push(bytes(chunk(num(4), "BINBYTES"))); break; case 0x8e: push(bytes(chunk(num(8), "BINBYTES8"))); break;
                case 0x96: push(V(new BytesObj(chunk(num(8), "BYTEARRAY8"), true))); break;
                case ')': push(tuple({})); break; case ']': push(list({})); break; case '}': push(dict()); break; case 0x8f: push(set_()); break;
                case 't': push(tuple(since_mark())); break; case 'l': push(list(since_mark())); break;
                case 0x85: case 0x86: case 0x87: { size_t n = c - 0x84u; need(n); std::vector<V> t(std::make_move_iterator(st.end() - (std::ptrdiff_t)n), std::make_move_iterator(st.end())); st.resize(st.size() - n); push(tuple(std::move(t))); break; }
                case 'd': { auto t = since_mark(); if (t.size() % 2) bad("odd number of items for DICT"); V d = dict(); for (size_t i = 0; i < t.size(); i += 2) d.as<DictObj>()->put(t[i], t[i + 1]); push(d); break; }
                case 0x91: push(callv(bi("frozenset"), list(since_mark()))); break;
                case 'a': { V x = pop(); append(top(), {x}); break; }
                case 'e': { auto t = since_mark(); append(top(), std::move(t)); break; }
                case 's': { need(3); V x = pop(), k = pop(); setitem(V(top()), k, x); break; }
                case 'u': { auto t = since_mark(); V d = top(); if (t.size() % 2) bad("odd number of items for SETITEMS"); if (d.is(K_DICT)) { for (size_t i = 0; i < t.size(); i += 2) d.as<DictObj>()->put(t[i], t[i + 1]); } else for (size_t i = 0; i < t.size(); i += 2) setitem(d, t[i], t[i + 1]); break; }
                case 0x90: { auto t = since_mark(); V s = top(); if (s.is(K_SET) && !s.as<SetObj>()->frozen) { for (auto& x : t) s.as<SetObj>()->add(x); } else { static int id = intern("add"); for (auto& x : t) callm(s, id, x); } break; }
                case 0x94: put_memo(); break; case 'q': store(num(1)); break; case 'r': store(num(4)); break;
                case 'h': recall((int64_t)num(1)); break; case 'j': recall((int64_t)num(4)); break;
                case 'g': { std::string s = line(); recall(std::strtoll(s.c_str(), nullptr, 10)); break; }
                case 'p': { std::string s = line(); need(1); int64_t i = std::strtoll(s.c_str(), nullptr, 10); if (i < 0) raise(E_ValueError, "negative PUT argument"); store((uint64_t)i); break; }
                case '0': if (st.size() == floor() && !marks.empty()) marks.pop_back(); else pop(); break;
                case '1': since_mark(); break; case '2': push(V(top())); break;
                case 'R': { V args = pop(); V f = top(); if (!unwrapped(args).is(K_TUPLE)) raise(E_TypeError, "argument list must be a tuple"); auto& t = unwrapped(args).as<TupleObj>()->v; V r = call(f, Args{t.data(), (int)t.size(), nullptr}); top() = r; break; }
                case 0x81: { V args = pop(), cls = pop(); push(make(cls, args, V())); break; }
                case 0x92: { V kw = pop(), args = pop(), cls = pop(); push(make(cls, args, kw)); break; }
                case 'b': build(); break;
                case 0x93: { V name = pop(), mod = pop(); if (!name.is(K_STR) || !mod.is(K_STR)) bad("STACK_GLOBAL requires str"); push(find(mod, name)); break; }
                case 'c': { V mod = tool("utf8", {bytes(line())}); V name = tool("utf8", {bytes(line())}); push(find(mod, name)); break; }
                case 'Q': { V id = pop(); static int pl = intern("persistent_load"); push(callm(self, pl, id)); break; }
                case 'I': case 'L': case 'F': case 'S': case 'V': case 'P': push(tool("line", {self, V::Int(c), bytes(line(c == 'V' || c == 'P'))})); break;
                case 'T': { int64_t n = (int32_t)num(4); if (n < 0) bad("BINSTRING pickle has negative byte count"); push(tool("old_text", {self, bytes(chunk((uint64_t)n, "BINSTRING"))})); break; }
                case 'U': push(tool("old_text", {self, bytes(chunk(num(1), "BINSTRING"))})); break;
                case 0x82: push(tool("extension", {self, V::Int((int64_t)num(1))})); break; case 0x83: push(tool("extension", {self, V::Int((int64_t)num(2))})); break; case 0x84: push(tool("extension", {self, V::Int((int32_t)num(4))})); break;
                case 'i': { V mod = tool("utf8", {bytes(line())}); V name = tool("utf8", {bytes(line())}); V cls = find(mod, name); push(tool("instance", {cls, tuple(since_mark())})); break; }
                case 'o': { auto t = since_mark(); if (t.empty()) bad("unpickling stack underflow"); V cls = t[0]; push(tool("instance", {cls, tuple(std::vector<V>(t.begin() + 1, t.end()))})); break; }
                case 0x97: push(tool("next_buffer", {self})); break; case 0x98: { V b = top(); top() = tool("readonly", {b}); break; }
                default: { char b[8]; if (c >= 0x20 && c < 0x7f && c != '\'' && c != '\\') std::snprintf(b, 8, "%c", c); else std::snprintf(b, 8, "\\x%02x", c); bad("invalid load key, '" + std::string(b) + "'."); }
            }
        }
    }
    V find(const V& mod, const V& name) { static int id = intern("find_class"); return callm(self, id, mod, name); }
    static void append(const V& l, std::vector<V> t) {
        if (l.is(K_LIST)) { auto& to = l.as<ListObj>()->v; to.insert(to.end(), std::make_move_iterator(t.begin()), std::make_move_iterator(t.end())); return; }
        static int ex = intern("extend"), ap = intern("append"); V to = l, f; if (try_getattr(to, ex, f)) { callv(f, list(std::move(t))); return; } f = getattr(to, ap); for (auto& x : t) callv(f, x);
    }
};
struct Seen : Obj { std::vector<V> v; Seen() : Obj(K_ELLIPSIS) {} };
}
V mod_picklert() {
    V m = new_module("_picklert", {});
    def(m, "setup", FN { tools = new V(a[0]); return V::Nil(); });
    def(m, "memo", FN { return V(new Memo); });
    def(m, "seen", FN { return V(new Seen); });
    def(m, "clear", FN { auto& k = *static_cast<Memo*>(a[0].o); k.at.clear(); std::vector<V> old; old.swap(k.keep); return V::Nil(); });
    def(m, "dump", FN {                            // (memo, object, protocol, persistent_id, reducer_override, dispatch_table); None for what there is not
        V keep = a[0]; Writer w((int)integer(a[2]), *static_cast<Memo*>(a[0].o)); if (!a[3].none()) w.pid = a[3]; if (!a[4].is(K_NOTIMPL)) w.override_ = a[4]; if (!a[5].none()) w.table = a[5];
        w.op('\x80'); w.num((uint64_t)w.proto, 1); w.framing = true; w.save(a[1]); w.op('.'); w.close_frame(); return bytes(std::move(w.o)); });
    def(m, "load", FN {                            // (unpickler, memo, bytes) or (unpickler, memo, read, readline)
        V keep = a[1]; auto& memo = static_cast<Seen*>(a[1].o)->v; if (a.n == 3) { std::string s = data(a[2]); Reader r(&s, memo); r.self = a[0]; return r.run(); }
        Reader r(nullptr, memo); r.self = a[0]; r.file_read = a[2]; r.file_line = a[3]; return r.run(); });
    return m;
}
}
