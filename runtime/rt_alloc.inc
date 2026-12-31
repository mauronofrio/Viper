// Allocator behind operator new. Python programs create and drop small objects all the time: blocks up to 1 KiB
// come from per-size free lists, which is several times faster than the system heap. Bigger ones go to malloc.
// Not thread safe: whoever allocates or frees must hold the global lock (inside `Unlocked`, and on helper threads, use malloc).
// With VIPER_CXXFLAGS=-DVIPER_CHECK_LOCK a program stops where this is not so.
#ifdef VIPER_CHECK_LOCK
extern bool vp_threads; extern thread_local bool vp_locked; [[noreturn]] void vp_no_lock();
#define CHECK_LOCK if (vp_threads && !vp_locked) vp_no_lock()
#else
#define CHECK_LOCK
#endif
#ifdef _WIN32
extern "C" __declspec(dllimport) void* __stdcall VirtualAlloc(void*, size_t, unsigned long, unsigned long);
#else
#include <sys/mman.h>
#endif
namespace vp_alloc {
constexpr size_t REGION = size_t(1) << 36, CHUNK = size_t(1) << 18, STEP = 16, MAX = 1024, FIRST = size_t(1) << 14;
struct Free { Free* next; };
static Free* lists[MAX / STEP];                        // blocks given back
static char *bump[MAX / STEP], *stop[MAX / STEP];      // rest of the current chunk of every size
static char *first[MAX / STEP], *usable[MAX / STEP];      // that chunk: where it begins, and up to where it has memory: 16 KiB at first, then twice as much each time, for many sizes are rare
static char *base, *next_chunk; static bool ready;
static uint8_t size_of[REGION / CHUNK];                // size class of every chunk
static void* slow(size_t c) {
    if (!ready) {
        ready = true;                                  // reserves addresses only, no memory
#ifdef _WIN32
        base = (char*)VirtualAlloc(nullptr, REGION, 0x2000, 1);
#else
        void* p = mmap(nullptr, REGION, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0); base = p == MAP_FAILED ? nullptr : (char*)p;
#endif
        next_chunk = base;
    }
    const size_t sz = (c + 1) * STEP; char* at = usable[c]; const bool fresh = !at || at == first[c] + CHUNK;
    if (fresh) { if (!base || next_chunk == base + REGION) return nullptr; at = next_chunk; }
    const size_t more = fresh ? FIRST : (size_t)(at - first[c]);
#ifdef _WIN32
    if (!VirtualAlloc(at, more, 0x1000, 4)) return nullptr;
#else
    if (mprotect(at, more, PROT_READ | PROT_WRITE)) return nullptr;
#endif
    if (fresh) { first[c] = bump[c] = at; size_of[(at - base) / CHUNK] = (uint8_t)c; next_chunk += CHUNK; }
    usable[c] = at + more; stop[c] = first[c] + (size_t)(usable[c] - first[c]) / sz * sz;
    char* p = bump[c]; bump[c] += sz; return p;
}
static void* big(size_t n) {
    for (;;) { if (void* p = std::malloc(n)) return p; if (auto h = std::get_new_handler()) h(); else throw std::bad_alloc(); }
}
}  // namespace vp_alloc
void* operator new(size_t n) {
    using namespace vp_alloc; CHECK_LOCK;
    if (__builtin_expect(n > MAX, 0)) return big(n);
    size_t c = n ? (n - 1) / STEP : 0;
    if (Free* f = lists[c]) { lists[c] = f->next; return f; }
    if (bump[c] != stop[c]) { char* p = bump[c]; bump[c] += (c + 1) * STEP; return p; }
    void* p = slow(c); return p ? p : big(n);
}
void operator delete(void* p) noexcept {
    using namespace vp_alloc; if (p) { CHECK_LOCK; }
    size_t d = (size_t)((char*)p - base);
    if (__builtin_expect(!base || d >= REGION, 0)) { std::free(p); return; }
    auto& l = lists[size_of[d / CHUNK]]; auto f = (Free*)p; f->next = l; l = f;
}
void operator delete(void* p, size_t) noexcept { operator delete(p); }
void* operator new[](size_t n) { return operator new(n); }
void operator delete[](void* p) noexcept { operator delete(p); }
void operator delete[](void* p, size_t) noexcept { operator delete(p); }
