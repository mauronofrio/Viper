// The cycle collector. Reference counts free nearly everything at once; what is left are objects that refer to each other.
// As in CPython: from the count of every tracked object, take away the references found inside other tracked objects. Where
// something remains, somebody outside holds the object: it stays, with all it leads to. The rest is garbage.
// References the collector does not see (locals of suspended generators, native closures) count as outside: it may keep
// too much, never too little. It runs only where a Python function starts or a loop turns, or in gc.collect().
// Most collections look only at the objects made since the last one (from gc_old on), as most garbage is young: a reference
// from an older object counts as outside. What was in use then gets a second look (from gc_mid on) at every fourth collection,
// before it counts as old. All objects are looked at again when the old ones have grown by half.
Obj** gc_tab = nullptr; uint32_t gc_n = 1, gc_lim = 0, gc_old = 1, gc_mid = 1;           // the tracked objects, from 1; every one knows its place
static uint32_t gc_cap = 0, gc_next = 20000, gc_grown = 20000; static bool gc_on = true, gc_due = false, gc_busy = false; static int64_t gc_runs = 0, gc_freed = 0;
enum : uint8_t { GC_FINAL = 1, GC_HELD = 2, HAS_WEAK = 4 };      // Obj::state: __del__ was called; held by the collector; there may be weak references
static void gc_arm() { gc_lim = gc_on && !gc_due ? std::min(gc_cap, gc_next) : gc_cap; }
namespace ext { void gc_weight(uint32_t n) { gc_next = gc_next > gc_n + n ? gc_next - n : gc_n; gc_arm(); } }
void gc_full() {
    if (gc_n >= gc_cap) {
        uint32_t cap = gc_cap ? gc_cap * 2 : 4096; auto t = (Obj**)std::realloc(gc_tab, cap * sizeof(Obj*)); if (!t) throw std::bad_alloc(); gc_tab = t; gc_cap = cap;
    }
    if (gc_on && gc_n >= gc_next && !gc_busy) { gc_due = true; lock_wanted = true; rec_limit = -1; }       // the next tick() or Frame looks
    gc_arm();
}
namespace gc {
static std::vector<int64_t> refs; static std::vector<uint8_t> seen; static std::vector<uint32_t> todo;
struct Box { CellBox* p; int64_t refs; bool seen; }; static std::vector<Box> boxes; static Visitor count, mark;
static bool busy_object(Obj* o) { return o->rc <= 0 || o->rc >= 1 << 29; }        // being made or being destroyed
static uint32_t gc_from = 1;                       // the first object this collection looks at
static void live(Obj* o) { if (o->gc >= gc_from && !seen[o->gc - gc_from]) { seen[o->gc - gc_from] = 1; todo.push_back(o->gc); } }
static void live_box(CellBox* b) { if (b->gc && !boxes[b->gc - 1].seen) { boxes[b->gc - 1].seen = true; if (b->v.t == OBJ) live(b->v.o); } }
// Fills `out` and `cells` with what nobody outside refers to. Objects in state GC_HELD have one reference that is ours.
static void find(std::vector<Obj*>& out, std::vector<CellBox*>& cells, int depth) {       // depth: 0 new objects, 1 also those of the middle, 2 all
    const uint32_t from = gc_from = depth == 2 ? 1 : depth ? gc_mid : gc_old; refs.assign(gc_n - from, 0); seen.assign(gc_n - from, 0); todo.clear(); boxes.clear();
    for (uint32_t i = from; i < gc_n; ++i) refs[i - from] = gc_tab[i]->rc - (gc_tab[i]->state & GC_HELD ? 1 : 0);
    count.obj = [](Obj* o) { if (o->gc >= gc_from) --refs[o->gc - gc_from]; };
    count.cell = [](CellBox* b) { if (!b->gc) { boxes.push_back({b, b->rc - b->held, false}); b->gc = (uint32_t)boxes.size(); if (b->v.t == OBJ && b->v.o->gc >= gc_from) --refs[b->v.o->gc - gc_from]; } --boxes[b->gc - 1].refs; };
    mark.obj = live; mark.cell = live_box;
    for (uint32_t i = from; i < gc_n; ++i) if (!busy_object(gc_tab[i])) gc_tab[i]->gc_visit(count);
    for (uint32_t i = from; i < gc_n; ++i) if (refs[i - from] > 0 || busy_object(gc_tab[i])) live(gc_tab[i]);
    for (size_t i = 0; i < boxes.size(); ++i) if (boxes[i].refs > 0) live_box(boxes[i].p);
    while (!todo.empty()) { Obj* o = gc_tab[todo.back()]; todo.pop_back(); if (!busy_object(o)) o->gc_visit(mark); }
    for (uint32_t i = from; i < gc_n; ++i) if (!seen[i - from]) out.push_back(gc_tab[i]);
    for (auto& b : boxes) { b.p->gc = 0; if (!b.seen) cells.push_back(b.p); }
}
// Tuples of plain values can never be part of a cycle: no need to look at them again.
static void forget_plain_tuples(uint32_t from) {
    for (uint32_t i = gc_n; --i >= from;) { Obj* o = gc_tab[i]; if (o->kind != K_TUPLE || busy_object(o)) continue; auto& v = static_cast<TupleObj*>(o)->v; bool plain = !v.empty(); for (auto& x : v) if (x.t == OBJ && x.o->kind != K_STR && x.o->kind != K_BIG) { plain = false; break; } if (plain) gc_untrack(o); }
}
static void hold(std::vector<Obj*>& v, std::vector<CellBox*>& c) { for (auto o : v) { ++o->rc; o->state |= GC_HELD; } for (auto b : c) { ++b->rc; b->held = 1; } }
static int64_t collect(bool all = true) {
    if (gc_busy) return 0; static int rounds = 0; const int depth = all || gc_mid >= gc_grown ? 2 : ++rounds % 4 == 0;  struct Busy { Busy() { gc_busy = true; } ~Busy() { gc_busy = false; } } busy; gc_due = false; ++gc_runs;
    std::vector<Obj*> dead; std::vector<CellBox*> cells; find(dead, cells, depth); int64_t n = (int64_t)(dead.size() + cells.size());
    if (n) {
        hold(dead, cells); std::optional<TbSaved> ts; if (tb_on) ts.emplace(); bool ran = false;
        if (weak_n) {                              // weak references go first; a callback that is garbage too is not called
            std::vector<std::pair<V, V>> cbs;
            for (auto o : dead) { if (!(o->state & 4)) continue; auto r = weaks().equal_range(o); if (r.first == r.second) continue;
                for (auto i = r.first; i != r.second; ++i) { auto w = i->second; w->target = nullptr; --weak_n; if (w->cb.set() && !w->cb.none() && !(w->state & GC_HELD)) cbs.push_back({w->cb, w->owner ? V(w->owner) : V::Nil()}); }
                weaks().erase(o); }
            for (auto& c : cbs) { ran = true; try { callv(c.first, c.second); } catch (PyExc& e) { unraisable(caught(e, 0), c.first); } }
        }
        for (auto o : dead) if (o->kind == K_INST && !(o->state & GC_FINAL)) if (const V* f = static_cast<InstObj*>(o)->c()->core().del) {
            o->state |= GC_FINAL; ran = true; V g = *f, self(o); try { call_unbound(g, self); } catch (PyExc& e) { unraisable(caught(e, 0), g); }
        }
        auto gen = [](Obj* o) -> GenObj* { return o->kind == K_ITER && static_cast<IterObj*>(o)->role & 1 ? static_cast<GenObj*>(o) : nullptr; };
        bool agens = false; for (auto o : dead) if (auto x = gen(o)) { if (x->kind == 3) agens = true; else ran |= x->finalize(); }
        if (agens) {                               // asynchronous ones only if their finalizer has not taken them back
            std::vector<Obj*> d; std::vector<CellBox*> c; find(d, c, depth); for (auto o : d) if (auto x = gen(o); x && o->state & GC_HELD) ran |= x->finalize();
        }
        std::vector<Obj*> still; std::vector<CellBox*> boxes2;
        if (ran) { std::vector<Obj*> d; std::vector<CellBox*> c; find(d, c, depth); for (auto o : d) if (o->state & GC_HELD) still.push_back(o); for (auto b : c) if (b->held) boxes2.push_back(b); }      // some may be in use again
        auto& go = ran ? still : dead; auto& gob = ran ? boxes2 : cells; bool classes = false; for (auto o : go) classes |= o->kind == K_CLASS; class_ver += classes;
        for (auto o : go) o->gc_clear(); class_ver += classes; for (auto b : gob) { V x = std::move(b->v); b->v = V(); }
        for (auto o : dead) { o->state &= ~GC_HELD; if (--o->rc == 0) destroy(o); } for (auto b : cells) { b->held = 0; if (--b->rc == 0) delete b; }
        gc_freed += n;
    }
    forget_plain_tuples(gc_old); if (depth) gc_mid = gc_old; gc_old = gc_n; gc_next = gc_n + 20000; if (depth == 2) gc_grown = gc_mid + std::max<uint32_t>(20000, gc_mid / 2); gc_arm();
    if (refs.capacity() > 50000) { std::vector<int64_t>().swap(refs); std::vector<uint8_t>().swap(seen); std::vector<uint32_t>().swap(todo); }
    return n;
}
}
static void gc_look();
