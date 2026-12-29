// Faster C++ exceptions on 64-bit Windows with GCC. libgcc raises them through the system's SEH, which searches the
// stack again at every cleanup. This replaces that part of libgcc (unwind-seh.c), and works with the same tables:
// what to do at each return address is looked up once and remembered.
#if defined(_WIN64) && defined(__x86_64__) && defined(__SEH__) && defined(__GNUC__) && !defined(__clang__)
#include <cxxabi.h>
#include <typeinfo>
#include <unwind.h>
extern "C" {
// Context of one frame, as the C++ personality routine sees it through the functions below.
struct _Unwind_Context { uint64_t ip, reg[2]; uint64_t base, start; void* lsda; };
typedef _Unwind_Reason_Code (*UwPersonality)(int, _Unwind_Action, _Unwind_Exception_Class, _Unwind_Exception*, _Unwind_Context*);
EXCEPTION_DISPOSITION __gxx_personality_seh0(PEXCEPTION_RECORD, void*, PCONTEXT, PDISPATCHER_CONTEXT);
}
namespace {
struct UwRegs { uint64_t r[16]; uint64_t rip; alignas(16) M128A x[10]; };       // r: rax rcx rdx rbx rsp rbp rsi rdi r8..r15; x: xmm6..xmm15
struct UwStep { uint8_t op, reg; uint32_t at; };                                // 0 push, 1 allocate, 2 frame pointer, 3 save, 4 save xmm
// One return address. A frame whose shape is not plain is left to RtlVirtualUnwind.
struct UwPc { uint64_t pc, base; RUNTIME_FUNCTION* fn; void* lsda; UwStep* steps; int nsteps; bool plain;
              const std::type_info* type; bool catches; uint64_t pad, sel; uint64_t hpad, hsel; int64_t hoff;     // the last seven: known result for this exception type
              UwPc* next; };                      // another address with the same place in the table
std::atomic<UwPc*> uw_table[1 << 14];

UwPc* uw_make(uint64_t pc) {
    auto e = new UwPc{}; e->pc = pc; e->fn = RtlLookupFunctionEntry(pc, &e->base, nullptr); if (!e->fn) return e;
    auto u = (const uint8_t*)(e->base + e->fn->UnwindData); int flags = u[0] >> 3, prolog = u[1], n = u[2], fpr = u[3] & 15; auto c = (const uint16_t*)(u + 4);
    if ((flags & 3) && !(flags & 4)) { auto h = (const uint32_t*)(c + ((n + 1) & ~1)); if (e->base + h[0] == (uint64_t)&__gxx_personality_seh0) e->lsda = (void*)(h + 1); }
    e->plain = !(flags & 4) && (u[0] & 7) == 1 && pc - e->base - e->fn->BeginAddress >= (uint64_t)prolog; std::vector<UwStep> s;
    for (int i = 0; i < n && e->plain;) {
        int op = c[i] >> 8 & 15, info = c[i] >> 12;
        switch (op) {
            case 0: s.push_back({0, (uint8_t)info, 0}); i += 1; break;                                            // push register
            case 1: if (info) { s.push_back({1, 0, c[i + 1] | (uint32_t)c[i + 2] << 16}); i += 3; } else { s.push_back({1, 0, c[i + 1] * 8u}); i += 2; } break;
            case 2: s.push_back({1, 0, info * 8u + 8}); i += 1; break;                                             // small allocation
            case 3: s.push_back({2, (uint8_t)fpr, (u[3] >> 4) * 16u}); i += 1; break;                              // frame pointer
            case 4: s.push_back({3, (uint8_t)info, c[i + 1] * 8u}); i += 2; break;
            case 5: s.push_back({3, (uint8_t)info, c[i + 1] | (uint32_t)c[i + 2] << 16}); i += 3; break;
            case 8: s.push_back({4, (uint8_t)info, c[i + 1] * 16u}); i += 2; break;
            case 9: s.push_back({4, (uint8_t)info, c[i + 1] | (uint32_t)c[i + 2] << 16}); i += 3; break;
            default: e->plain = false;
        }
    }
    for (auto& x : s) if (x.op == 4 && (x.reg < 6)) e->plain = false;
    e->nsteps = (int)s.size(); e->steps = new UwStep[s.size() + 1]; std::copy(s.begin(), s.end(), e->steps); return e;
}
inline UwPc* uw_find(uint64_t pc) {                // entries live for ever: another thread may be using them
    auto& slot = uw_table[(pc ^ pc >> 13) & ((1 << 14) - 1)]; UwPc* first = slot.load(std::memory_order_acquire);
    for (UwPc* e = first; e; e = e->next) if (__builtin_expect(e->pc == pc, 1)) return e;
    UwPc* e = uw_make(pc); do e->next = first; while (!slot.compare_exchange_weak(first, e, std::memory_order_acq_rel)); return e;
}
// Saved registers are relative to the stack pointer after the prolog, or to the frame pointer when there is one.
void uw_step(UwRegs& g, const UwPc* e) {
    if (__builtin_expect(e->plain, 1)) {
        uint64_t sp = g.r[4], fixed = sp; for (int i = 0; i < e->nsteps; ++i) if (e->steps[i].op == 2) fixed = g.r[e->steps[i].reg] - e->steps[i].at;
        for (int i = 0; i < e->nsteps; ++i) {
            const UwStep& s = e->steps[i];
            switch (s.op) {
                case 0: g.r[s.reg] = *(uint64_t*)sp; sp += 8; break;
                case 1: sp += s.at; break;
                case 2: sp = g.r[s.reg] - s.at; break;
                case 3: g.r[s.reg] = *(uint64_t*)(fixed + s.at); break;
                case 4: g.x[s.reg - 6] = *(M128A*)(fixed + s.at); break;
            }
        }
        g.rip = *(uint64_t*)sp; g.r[4] = sp + 8; return;
    }
    if (!e->fn) { g.rip = *(uint64_t*)g.r[4]; g.r[4] += 8; return; }                                           // a leaf function
    alignas(16) CONTEXT c{}; c.ContextFlags = CONTEXT_FULL; std::memcpy(&c.Rax, g.r, sizeof g.r); c.Rip = g.rip; std::memcpy(&c.Xmm6, g.x, sizeof g.x); void* h; DWORD64 f;
    RtlVirtualUnwind(0, e->base, g.rip, e->fn, &c, &h, &f, nullptr);
    std::memcpy(g.r, &c.Rax, sizeof g.r); g.rip = c.Rip; std::memcpy(g.x, &c.Xmm6, sizeof g.x);
}
// The personality routine is private to libstdc++: it reaches us through _GCC_specific_handler.
UwPersonality uw_personality = nullptr;
void uw_learn(const UwPc* e) {
    EXCEPTION_RECORD r{}; r.ExceptionCode = 0x56495045; CONTEXT c{}; DISPATCHER_CONTEXT d{}; __gxx_personality_seh0(&r, nullptr, &c, &d); (void)e;
}
_Unwind_Reason_Code uw_ask(const UwPc* e, int action, _Unwind_Exception* x, _Unwind_Context& c) {
    if (__builtin_expect(!uw_personality, 0)) uw_learn(e);
    c = {e->pc, {0, 0}, e->base, e->base + e->fn->BeginAddress, e->lsda}; return uw_personality(1, (_Unwind_Action)action, x->exception_class, x, &c);
}
// The type of a thrown object stands before the header, in the layout of libstdc++ (checked once).
struct UwHeader { const std::type_info* type; void *a, *b, *c, *next; int d, e; const void *f, *g; uint64_t h; void* p; _Unwind_Exception x; };
const std::type_info* uw_type(_Unwind_Exception* x) {
    static const bool ok = [] { void* p = abi::__cxa_allocate_exception(8); abi::__cxa_init_primary_exception(p, const_cast<std::type_info*>(&typeid(int)), nullptr); bool r = ((UwHeader*)p - 1)->type == &typeid(int); abi::__cxa_free_exception(p); return r; }();
    if (!ok) return nullptr; auto h = (UwHeader*)((char*)x - offsetof(UwHeader, x)); return (x->exception_class & 255) ? ((UwHeader*)h->type - 1)->type : h->type;       // a dependent exception starts with the object
}
[[noreturn]] __attribute__((noinline)) void uw_jump(const UwRegs& g, uint64_t to, uint64_t rax, uint64_t rdx) {
    register uint64_t r8 asm("r8") = to; register uint64_t ra asm("rax") = rax; register uint64_t rd asm("rdx") = rdx; register const UwRegs* rc asm("rcx") = &g;
    asm volatile("movaps 0x90(%%rcx), %%xmm6\n movaps 0xa0(%%rcx), %%xmm7\n movaps 0xb0(%%rcx), %%xmm8\n movaps 0xc0(%%rcx), %%xmm9\n movaps 0xd0(%%rcx), %%xmm10\n"
                 "movaps 0xe0(%%rcx), %%xmm11\n movaps 0xf0(%%rcx), %%xmm12\n movaps 0x100(%%rcx), %%xmm13\n movaps 0x110(%%rcx), %%xmm14\n movaps 0x120(%%rcx), %%xmm15\n"
                 "movq 0x18(%%rcx), %%rbx\n movq 0x28(%%rcx), %%rbp\n movq 0x30(%%rcx), %%rsi\n movq 0x38(%%rcx), %%rdi\n movq 0x60(%%rcx), %%r12\n movq 0x68(%%rcx), %%r13\n"
                 "movq 0x70(%%rcx), %%r14\n movq 0x78(%%rcx), %%r15\n movq 0x20(%%rcx), %%rsp\n jmpq *%%r8\n" :: "r"(r8), "r"(ra), "r"(rd), "r"(rc) : "memory");
    __builtin_unreachable();
}
// The registers of the calling function, in one instruction sequence: g.rip is inside it.
#define UW_CAPTURE(g) asm volatile("leaq 1f(%%rip), %%rax\n movq %%rax, 0x80(%0)\n movq %%rbx, 0x18(%0)\n movq %%rsp, 0x20(%0)\n movq %%rbp, 0x28(%0)\n movq %%rsi, 0x30(%0)\n movq %%rdi, 0x38(%0)\n" \
    "movq %%r12, 0x60(%0)\n movq %%r13, 0x68(%0)\n movq %%r14, 0x70(%0)\n movq %%r15, 0x78(%0)\n movaps %%xmm6, 0x90(%0)\n movaps %%xmm7, 0xa0(%0)\n movaps %%xmm8, 0xb0(%0)\n movaps %%xmm9, 0xc0(%0)\n" \
    "movaps %%xmm10, 0xd0(%0)\n movaps %%xmm11, 0xe0(%0)\n movaps %%xmm12, 0xf0(%0)\n movaps %%xmm13, 0x100(%0)\n movaps %%xmm14, 0x110(%0)\n movaps %%xmm15, 0x120(%0)\n1:\n" :: "r"(&(g)) : "rax", "memory")
static_assert(offsetof(UwRegs, rip) == 0x80 && offsetof(UwRegs, x) == 0x90);
// Fills in what this exception type meets at e: a catch, a cleanup, or nothing (pad 0).
void uw_result(UwPc* e, const std::type_info* t, _Unwind_Exception* x) {
    if (t && e->type == t) return; _Unwind_Context c; bool catches = uw_ask(e, _UA_SEARCH_PHASE, x, c) == _URC_HANDLER_FOUND; uint64_t pad = 0, sel = 0;
    if (!catches && uw_ask(e, _UA_CLEANUP_PHASE, x, c) == _URC_INSTALL_CONTEXT) { pad = c.ip; sel = c.reg[1]; }
    e->type = nullptr; e->hpad = 0; e->catches = catches; e->pad = pad; e->sel = sel; e->type = t;
}
// Runs the cleanups up to the frame of the handler, one at a time: each ends in _Unwind_Resume.
[[noreturn]] void uw_go(UwRegs& g, _Unwind_Exception* x) {
    const std::type_info* t = uw_type(x);
    for (;;) {
        UwPc* e = uw_find(g.rip);
        if (e->lsda) {
            if (g.r[4] == x->private_[1]) uw_jump(g, x->private_[2], (uint64_t)x, x->private_[3]);
            uw_result(e, t, x); if (e->pad) uw_jump(g, e->pad, (uint64_t)x, e->sel);
        }
        uw_step(g, e); if (!g.rip) std::abort();
    }
}
}
extern "C" {
uint64_t _Unwind_GetGR(_Unwind_Context* c, int i) { return c->reg[i]; }
void _Unwind_SetGR(_Unwind_Context* c, int i, uint64_t v) { c->reg[i] = v; }
uint64_t _Unwind_GetIP(_Unwind_Context* c) { return c->ip; }
uint64_t _Unwind_GetIPInfo(_Unwind_Context* c, int* before) { *before = 0; return c->ip; }
void _Unwind_SetIP(_Unwind_Context* c, uint64_t v) { c->ip = v; }
void* _Unwind_GetLanguageSpecificData(_Unwind_Context* c) { return c->lsda; }
uint64_t _Unwind_GetRegionStart(_Unwind_Context* c) { return c->start; }
uint64_t _Unwind_GetTextRelBase(_Unwind_Context* c) { return c->base; }
uint64_t _Unwind_GetDataRelBase(_Unwind_Context*) { return 0; }
void _Unwind_DeleteException(_Unwind_Exception* x) { if (x->exception_cleanup) x->exception_cleanup(_URC_FOREIGN_EXCEPTION_CAUGHT, x); }
EXCEPTION_DISPOSITION _GCC_specific_handler(PEXCEPTION_RECORD r, void*, PCONTEXT, PDISPATCHER_CONTEXT, UwPersonality p) { if (r->ExceptionCode == 0x56495045) uw_personality = p; return ExceptionContinueSearch; }   // anything else is a crash: not ours
__attribute__((noinline)) _Unwind_Reason_Code _Unwind_RaiseException(_Unwind_Exception* x) {
    UwRegs g, h; UW_CAPTURE(g); uw_step(g, uw_find(g.rip)); h = g; const std::type_info* t = uw_type(x);
    for (;;) {                                     // find the handler first: without one, std::terminate sees the whole stack
        UwPc* e = uw_find(h.rip); if (!e->fn && !h.rip) return _URC_END_OF_STACK;
        if (e->lsda) {
            uw_result(e, t, x);
            if (e->catches) {
                auto hd = (UwHeader*)((char*)x - offsetof(UwHeader, x)); char* obj = (x->exception_class & 255) ? (char*)hd->type : (char*)(x + 1);
                if (t && e->hpad) { hd->p = obj + e->hoff; x->private_[1] = h.r[4]; x->private_[2] = e->hpad; x->private_[3] = e->hsel; uw_go(g, x); }
                _Unwind_Context c; uw_ask(e, _UA_SEARCH_PHASE, x, c); if (uw_ask(e, _UA_CLEANUP_PHASE | _UA_HANDLER_FRAME, x, c) != _URC_INSTALL_CONTEXT) std::abort();
                if (t && !t->__is_pointer_p()) { e->hsel = c.reg[1]; e->hoff = (char*)hd->p - obj; e->hpad = c.ip; }
                x->private_[1] = h.r[4]; x->private_[2] = c.ip; x->private_[3] = c.reg[1]; uw_go(g, x);
            }
        }
        uw_step(h, e); if (!h.rip) return _URC_END_OF_STACK;
    }
}
_Unwind_Reason_Code _Unwind_Resume_or_Rethrow(_Unwind_Exception* x) { return _Unwind_RaiseException(x); }
__attribute__((noinline)) void _Unwind_Resume(_Unwind_Exception* x) { UwRegs g; UW_CAPTURE(g); uw_step(g, uw_find(g.rip)); uw_go(g, x); }
}
// The memory of exceptions and the two words that libstdc++ keeps for every thread. Its own versions take a malloc for each
// exception and, for the words, several calls at every throw and catch.
namespace {
constexpr size_t EH_HEAD = 192, EH_USUAL = 128, EH_SPARE = 1024;       // room before the object (libstdc++ needs less), usual size of the object, size of the blocks for when memory is over
static_assert(sizeof(UwHeader) + 16 <= EH_HEAD);
std::atomic<void*> eh_free[4]; alignas(16) char eh_reserve[64][EH_SPARE]; std::atomic<uint64_t> eh_taken{0};
void* eh_block(size_t n) {
    if (void* p = std::malloc(n)) return p;
    if (n <= EH_SPARE) for (int i = 0; i < 64; ++i) if (!(eh_taken.fetch_or(1ull << i) >> i & 1)) return eh_reserve[i];
    std::terminate();
}
void eh_give(void* p) { size_t d = (size_t)((char*)p - &eh_reserve[0][0]); if (d < sizeof eh_reserve) eh_taken.fetch_and(~(1ull << d / EH_SPARE)); else std::free(p); }
// Two neighbouring slots of the thread block (TEB), which every thread has at hand.
std::atomic<uint32_t> eh_slots{0};                 // offset in the block, 0 before the first use
uint32_t eh_find_slots() {
    DWORD got[64]; int n = 0; uint32_t at = 0; while (n < 64) { DWORD i = TlsAlloc(); if (i == TLS_OUT_OF_INDEXES) break; if (i >= 64) { TlsFree(i); break; } got[n++] = i; if (n > 1 && got[n - 2] + 1 == i) { at = 0x1480 + got[n - 2] * 8; n -= 2; break; } }
    for (int i = 0; i < n; ++i) TlsFree(got[i]); if (!at) std::abort();
    uint32_t none = 0; if (eh_slots.compare_exchange_strong(none, at)) return at; TlsFree((at - 0x1480) / 8); TlsFree((at - 0x1480) / 8 + 1); return none;      // another thread was faster
}
}
extern "C" {
void* __cxa_get_globals() noexcept { uint32_t at = eh_slots.load(std::memory_order_acquire); if (__builtin_expect(!at, 0)) at = eh_find_slots(); return (char*)NtCurrentTeb() + at; }
void* __cxa_get_globals_fast() noexcept { return __cxa_get_globals(); }
void* __cxa_allocate_exception(size_t n) noexcept {
    void* p = nullptr; if (n <= EH_USUAL) { for (auto& f : eh_free) if (f.load(std::memory_order_relaxed) && (p = f.exchange(nullptr, std::memory_order_acquire))) break; if (!p) p = eh_block(EH_HEAD + EH_USUAL); } else p = eh_block(EH_HEAD + n);
    std::memset(p, 0, EH_HEAD); *(size_t*)p = n; return (char*)p + EH_HEAD;       // the size stays in the part that libstdc++ does not use
}
void __cxa_free_exception(void* x) noexcept {
    void* p = (char*)x - EH_HEAD; if (*(size_t*)p <= EH_USUAL && !((char*)p >= &eh_reserve[0][0] && (char*)p < &eh_reserve[0][0] + sizeof eh_reserve)) for (auto& f : eh_free) { void* none = nullptr; if (!f.load(std::memory_order_relaxed) && f.compare_exchange_strong(none, p, std::memory_order_release)) return; }
    eh_give(p);
}
void* __cxa_allocate_dependent_exception() noexcept { void* p = eh_block(256); std::memset(p, 0, 256); return p; }
void __cxa_free_dependent_exception(void* p) noexcept { eh_give(p); }
}
#endif
