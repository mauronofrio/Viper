// _rawcall: calls the C functions of a package that knows only their addresses, for pylib/_pycryptodome.py.
#include "viper_ext.hpp"
namespace vp {
using namespace ext;
#define FN [](const Args& a) -> V
namespace {
struct Function : Obj { void* at; char returns; Function(void* p, char r) : Obj(K_ELLIPSIS), at(p), returns(r) {} };      // returns: 'v'oid, 'i'nt, any other: 64 bits
const int MOST = 20;
struct Lent { BytesObj* b[MOST]; int n = 0; ~Lent() { while (n) --b[--n]->views; } };      // bytearrays that must not change their size, whatever other threads do meanwhile
// Integers and pointers go the same way in both conventions of x86-64 (and of ARM64), and a function does not look at arguments it does not have.
V call(const Args& a);
void* address(const V& v) {                 // of a function that is itself an argument
    if (!v.is(K_BOUND)) return nullptr; auto b = v.as<BoundObj>(); return b->fn.is(K_NATIVE) && b->fn.as<NativeObj>()->fn == call ? static_cast<Function*>(b->self.o)->at : nullptr;
}
V call(const Args& a) {
    auto f = static_cast<Function*>(a[0].o); int64_t x[MOST] = {}; if (a.n - 1 > MOST) raise(E_TypeError, "too many arguments"); Lent lent;
    for (int i = 1; i < a.n; ++i) {
        const V& v = a[i].is(K_MEM) ? a[i] : unwrapped(a[i]); int64_t& to = x[i - 1];
        if (v.t == INT || v.t == BOOL) to = integer(v); else if (v.none()) to = 0;
        else if (v.is(K_BIG)) { auto b = v.as<BigObj>(); if (b->neg || b->d.size() > 2) raise(E_OverflowError, "int too big to convert"); to = (int64_t)((uint64_t)b->d[1] << 32 | b->d[0]); }
        else if (v.is(K_BYTES)) { auto b = v.as<BytesObj>(); if (b->mut) { ++b->views; lent.b[lent.n++] = b; } to = (int64_t)(intptr_t)b->s.data(); }
        else if (v.is(K_MEM)) { auto m = v.as<MemObj>(); if (!m->open) raise(E_ValueError, "operation forbidden on released memoryview object"); if (m->flat && m->n > 1 && m->step != m->size1) raise(E_BufferError, "memoryview: underlying buffer is not C-contiguous"); to = (int64_t)(intptr_t)(m->n ? m->item(0) : ""); }
        else if (void* f = address(v)) to = (int64_t)(intptr_t)f;
        else raise(E_TypeError, "Object type " + type_name(a[i]) + " cannot be passed to C code");
    }
    typedef int64_t I; I r; { Unlocked u; r = reinterpret_cast<I (*)(I, I, I, I, I, I, I, I, I, I, I, I, I, I, I, I, I, I, I, I)>(f->at)(x[0], x[1], x[2], x[3], x[4], x[5], x[6], x[7], x[8], x[9], x[10], x[11], x[12], x[13], x[14], x[15], x[16], x[17], x[18], x[19]); }
    return f->returns == 'v' ? V::Nil() : V::Int(f->returns == 'i' ? (int64_t)(int32_t)r : r);
}
}
V mod_rawcall() {
    V m = new_module("_rawcall", {});
    def(m, "function", FN { return V(new BoundObj(V(new Function((void*)(intptr_t)integer(a[0]), data(a[1])[0])), V(new NativeObj("call", call)))); });       // (address, kind of its result)
    def(m, "module", FN { return native_module(text(a[0]).c_str()); });
    return m;
}
}
