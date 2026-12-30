// _aio: what asyncio does at every step of a task. The functions below take the place of methods of the Python classes (see setup), and leave
// to them whatever is unusual: debug mode, loops with a call_soon of their own, tasks to cancel, odd things that a coroutine yields.
#include "viper_ext.hpp"
namespace vp {
using namespace ext;
#define FN [](const Args& a) -> V
namespace {
#define ID(n) static const int n = intern(#n)
struct Names {
    int state = intern("_state"), result = intern("_result"), exception = intern("_exception"), tb = intern("_exception_tb"), loop = intern("_loop"), callbacks = intern("_callbacks"), log = intern("_Future__log_traceback"), blocking = intern("_asyncio_future_blocking"),
        cancelled_exc = intern("_cancelled_exc"), cancel_message = intern("_cancel_message"), must_cancel = intern("_must_cancel"), waiter = intern("_fut_waiter"), coro = intern("_coro"), context = intern("_context"), name = intern("_name"), requested = intern("_num_cancels_requested"),
        closed = intern("_closed"), debug = intern("_debug"), ready = intern("_ready"), call_soon = intern("call_soon"), call_soon_ = intern("_call_soon"), get_debug = intern("get_debug"), get_loop = intern("get_loop"), add_done = intern("add_done_callback"), kw_context = intern("context"),
        append = intern("append"), popleft = intern("popleft"), run = intern("run"), run_ = intern("_run"), callback = intern("_callback"), args = intern("_args"), cancelled = intern("_cancelled"), repr = intern("_repr"), source = intern("_source_traceback"),
        cancel = intern("cancel"), msg = intern("msg"), make_error = intern("_make_cancelled_error"), with_tb = intern("with_traceback"), get = intern("get"), log_pending = intern("_log_destroy_pending");
};
const Names& N() { static Names n; return n; }
V *cls_future, *cls_task, *cls_handle, *cls_timer, *cls_loop, *finished, *invalid_state, *cancelled_error, *current_tasks, *register_task, *enter_task, *leave_task, *counter, *copy_context, *step_fn, *wakeup_fn;      // never freed
enum Slot { SOON, HRUN, DONE, RESULT, EXCEPTION, SCHEDULE, SETRES, ADDDONE, FDEL, TDEL, TINIT, STEP, WAKEUP, SLOTS };
V* old[SLOTS]; V *old_soon_, *old_debug, *old_get_loop, *my_soon, *my_add, *my_run;
V rest(int slot, const Args& a) { V f = *old[slot]; return call(f, a); }
V hook(const V& cls, int slot, const char* name, NF f) {
    auto& at = cls.as<ClassObj>()->attrs; int id = intern(name); V* p = at.get(id); old[slot] = p ? new V(*p) : nullptr; auto n = new NativeObj(name, f); V m(n); n->meth = true; at.put(id, m); ++class_ver; return m;
}
bool same(const V* p, const V* q) { return p && q && p->t == OBJ && q->t == OBJ && p->o == q->o; }
bool own(const V& v) { return v.is(K_INST) && v.as<InstObj>()->c()->subof(cls_future->as<ClassObj>()); }
bool exact(const V& v) { return v.is(K_INST) && (v.as<InstObj>()->cls.o == cls_future->o || v.as<InstObj>()->cls.o == cls_task->o); }
V* at(const V& v, int id) { return v.as<InstObj>()->attrs.get(id); }
bool is_text(const V* s, const char* t) { return s && s->is(K_STR) && s->as<StrObj>()->s == t; }
bool pending(const V& f) { V* s = at(f, N().state); return !s || is_text(s, "PENDING"); }
void put(const V& v, int id, const V& x) { v.as<InstObj>()->attrs.put(id, x); }
bool on(const V* v) { return v && truth(*v); }
// Whether callbacks may go straight into the queue of this loop: call_soon is that of BaseEventLoop, the loop is open and not in debug mode.
bool quick(const V& loop, bool whole = true) {
    if (!loop.is(K_INST)) return false; auto i = loop.as<InstObj>(); auto c = i->c(); static ClassObj* last = nullptr; static int64_t ver = -1; static bool good = false, soon = false;
    if (c != last || ver != class_ver) { last = c; ver = class_ver; good = !c->own_get && same(c->lookup(N().call_soon_), old_soon_) && same(c->lookup(N().get_debug), old_debug); soon = same(c->lookup(N().call_soon), my_soon); }
    if (!good || (whole && (!soon || i->attrs.get(N().call_soon)))) return false; V *x = i->attrs.get(N().closed), *d = i->attrs.get(N().debug), *r = i->attrs.get(N().ready); return x && x->t == BOOL && !x->b && d && d->t == BOOL && !d->b && r && r->is(K_DEQUE);
}
V enqueue(const V& loop, const V& f, V args, V ctx) {
    static const int ids[] = {N().context, N().loop, N().callback, N().args, N().cancelled, N().repr, N().source}; if (!ctx.set() || ctx.none()) ctx = callv(*copy_context);
    auto i = new InstObj; V h(i); i->cls = *cls_handle; i->attrs.start(ids, {std::move(ctx), loop, f, std::move(args), V::Bool(false), V::Nil(), V::Nil()}); V ready = *at(loop, N().ready); callm(ready, N().append, h); return h;
}
void soon(const V& loop, const V& f, std::initializer_list<V> args, const V& ctx) {
    if (quick(loop)) { enqueue(loop, f, tuple(args), ctx); return; }
    std::vector<V> v{f}; v.insert(v.end(), args.begin(), args.end()); KW kw; kw.v.emplace_back(N().kw_context, ctx); call(getattr(loop, N().call_soon), Args{v.data(), (int)v.size(), &kw});
}
V call_soon(const Args& a) {
    if (a.n >= 2 && quick(a[0], false)) { V ctx; bool odd = false; if (a.kw) for (auto& p : a.kw->v) if (p.first == N().kw_context) ctx = p.second; else odd = true; if (!odd) return enqueue(a[0], a[1], tuple(std::vector<V>(a.a + 2, a.a + a.n)), ctx); }
    return rest(SOON, a);
}
// ---------- handles ----------
bool leaves(const V& e) { return exc_match(e, E_KeyboardInterrupt) || exc_match(e, E_SystemExit); }
bool handle(const V& h) { return h.is(K_INST) && (h.as<InstObj>()->cls.o == cls_handle->o || h.as<InstObj>()->cls.o == cls_timer->o); }
void run_handle(const V& h) {
    V *c = at(h, N().context), *f = at(h, N().callback), *g = at(h, N().args); if (!c || !f || !g || !g->is(K_TUPLE)) { callv(*old[HRUN], h); return; } ID(_failed);
    std::vector<V> v; auto t = g->as<TupleObj>(); v.reserve(t->v.size() + 2); v.push_back(*c); v.push_back(*f); for (auto& x : t->v) v.push_back(x); V bad;
    try { call_method(v.data(), (int)v.size(), N().run, nullptr); } catch (PyExc& e) { bad = caught(e, 0); if (leaves(bad)) throw PyExc(bad); }
    if (bad.set()) { ExcScope s(bad); callm(h, _failed, bad); }
}
V handle_run(const Args& a) { if (a.n != 1 || a.named() || !handle(a[0])) return rest(HRUN, a); V h = a[0]; run_handle(h); return V::Nil(); }
V run_ready(const Args& a) {                       // (loop, how many handles); how many are left when somebody turns the debug mode on
    int64_t n = integer(a[1]); V loop = a[0];
    for (; n > 0; --n) {
        V* d = at(loop, N().debug); if (on(d)) break; V ready = getattr(loop, N().ready), h = callm(ready, N().popleft);
        if (handle(h)) { if (on(at(h, N().cancelled))) continue; if (same(h.as<InstObj>()->c()->lookup(N().run_), my_run)) { run_handle(h); continue; } } else if (truth(getattr(h, N().cancelled))) continue; callm(h, N().run_);
    }
    return V::Int(n);
}
// ---------- futures ----------
void schedule(const V& f) {
    V* c = at(f, N().callbacks); if (!c || !c->is(K_LIST)) { callv(*old[SCHEDULE], f); return; } auto l = c->as<ListObj>(); if (l->v.empty()) return; V loop = getattr(f, N().loop); std::vector<V> v(l->v.begin(), l->v.end()); l->v.clear();
    for (auto& p : v) { auto& t = p.as<TupleObj>()->v; soon(loop, t[0], {f}, t[1]); }
}
[[noreturn]] void invalid(const char* what) { raise(*invalid_state, what); }
void set_result(const V& f, const V& r) { if (!pending(f)) invalid("invalid state"); put(f, N().result, r); put(f, N().state, *finished); schedule(f); }
void seen(const V& f) { if (V* l = at(f, N().log)) *l = V::Bool(false); }
// The exception of a future that has one, ready to be raised, or an unset value. The traceback it was set with comes back only the first time, as in CPython.
V error_of(const V& f) {
    V* s = at(f, N().state); if (is_text(s, "CANCELLED")) return callm(f, N().make_error); if (!is_text(s, "FINISHED")) invalid("Result is not set."); seen(f);
    V* e = at(f, N().exception); if (!e || e->none()) return V(); V x = *e, tb = V::Nil(); if (V* t = at(f, N().tb)) { tb = *t; *t = V::Nil(); } callm(x, N().with_tb, tb); return x;
}
V value_of(const V& f) { V e = error_of(f); if (e.set()) raise_stmt(e); V* r = at(f, N().result); return r ? *r : V::Nil(); }
void add_done(const V& f, const V& cb, V ctx) {
    V* c = at(f, N().callbacks); if (!pending(f)) { soon(getattr(f, N().loop), cb, {f}, ctx); return; } if (!c || !c->is(K_LIST)) raise(E_RuntimeError, "Future object is not initialized.");
    V l = *c; if (!ctx.set() || ctx.none()) ctx = callv(*copy_context); l.as<ListObj>()->v.push_back(tuple({cb, ctx}));
}
struct FutureIter : IterObj {
    V f, r = V::Nil(); explicit FutureIter(const V& x) : f(x) { tname = "_asyncio.FutureIter"; gc_track(this); } void gc_visit(const Visitor& g) override { g(f); g(r); } void gc_clear() override { V x, y; std::swap(x, f); std::swap(y, r); }
    V value() override { return r; }
    bool next(V& out) override {
        if (!f.set()) { r = V::Nil(); return false; } if (pending(f)) { if (truth(getattr(f, N().blocking))) raise(E_RuntimeError, "await wasn't used with future"); put(f, N().blocking, V::Bool(true)); out = f; return true; }
        V x; std::swap(x, f); r = value_of(x); return false;
    }
};
// ---------- tasks ----------
void future_cancel(const V& t, const V& msg) { static V f = *cls_future->as<ClassObj>()->attrs.get(N().cancel); callv(f, t, msg); }
void future_error(const V& t, const V& e) { ID(set_exception); static V f = *cls_future->as<ClassObj>()->attrs.get(set_exception); callv(f, t, e); }
V bound(const V& t, const V& f) { return V(new BoundObj(t, f)); }
void yielded(const V& t, const V& r) {
    ID(_odd_yield); V loop = *at(t, N().loop), ctx = *at(t, N().context); if (r.none()) { soon(loop, bound(t, *step_fn), {}, ctx); return; }
    if (own(r) && !is_(r, t)) {
        auto c = r.as<InstObj>()->c(); V *b = at(r, N().blocking), *l = at(r, N().loop);
        if (!c->own_get && b && b->t == BOOL && b->b && same(l, &loop) && same(c->lookup(N().get_loop), old_get_loop) && same(c->lookup(N().add_done), my_add)) {
            *b = V::Bool(false); add_done(r, bound(t, *wakeup_fn), ctx); put(t, N().waiter, r); if (!on(at(t, N().must_cancel))) return;
            V m = getattr(t, N().cancel_message); KW kw; kw.v.emplace_back(N().msg, m); if (truth(call(getattr(r, N().cancel), Args{nullptr, 0, &kw}))) put(t, N().must_cancel, V::Bool(false)); return;
        }
    }
    callm(t, _odd_yield, r);
}
void step(const V& self, V exc) {
    V t = self; V *co = at(t, N().coro), *lp = at(t, N().loop); if (!pending(t) || !co || !lp) { callv(*old[STEP], t, exc.set() ? exc : V::Nil()); return; } V coro = *co, loop = *lp;
    if (on(at(t, N().must_cancel))) { if (!exc.set() || !exc_match(exc, *cancelled_error)) exc = callm(t, N().make_error); put(t, N().must_cancel, V::Bool(false)); }
    put(t, N().waiter, V::Nil()); V tasks = *current_tasks; auto d = tasks.is(K_DICT) ? tasks.as<DictObj>() : nullptr; if (V* c = d ? d->get(loop) : nullptr; d && (!c || c->none())) d->put(loop, t); else callv(*enter_task, loop, t);
    auto leave = [&] { V* c = d ? d->get(loop) : nullptr; if (c && c->t == OBJ && c->o == t.o) { delitem(tasks, loop); return; } callv(*leave_task, loop, t); };
    V out, res, bad; bool more = false, gone = false; try { more = coro_step(coro, exc, out, res); } catch (PyExc& e) { bad = caught(e, 0); }
    try {
        if (bad.set()) { ExcScope s(bad); if (exc_match(bad, *cancelled_error)) { put(t, N().cancelled_exc, bad); future_cancel(t, V::Nil()); } else { gone = leaves(bad); future_error(t, bad); } }
        else if (more) yielded(t, out);
        else if (on(at(t, N().must_cancel))) { put(t, N().must_cancel, V::Bool(false)); future_cancel(t, getattr(t, N().cancel_message)); }
        else set_result(t, res);
    } catch (PyExc&) { TbKept k; leave(); throw; }
    leave(); if (gone) throw PyExc(bad);
}
bool fresh_coro(const V& c) { return c.is(K_ITER) && c.as<IterObj>()->role == 3; }
V task_init(const Args& a) {
    ID(coro); ID(loop); ID(name); ID(eager_start); V c = a.opt(1, "coro"), l, n, ctx; if (a.n == 1 && !c.set()) raise(E_TypeError, "Task() missing required argument 'coro' (pos 1)"); bool odd = a.n < 1 || a.n > 2;
    if (a.kw) for (auto& p : a.kw->v) if (p.first == loop) l = p.second; else if (p.first == name) n = p.second; else if (p.first == N().kw_context) ctx = p.second; else if (p.first == eager_start) odd |= truth(p.second); else if (p.first != coro || a.n > 1) odd = true;
    if (odd || !l.set() || !quick(l) || !fresh_coro(c) || !own(a[0]) || a[0].as<InstObj>()->attrs.p) return rest(TINIT, a);
    static const int ids[] = {N().loop, N().callbacks, N().name, N().requested, N().must_cancel, N().waiter, N().coro, N().context, N().state};
    if (!n.set() || n.none()) n = str("Task-" + to_str(callv(*counter))); else if (!n.is(K_STR)) n = str(to_str(n)); if (!ctx.set() || ctx.none()) ctx = callv(*copy_context);
    V t = a[0]; static const V waits = str("PENDING"); t.as<InstObj>()->attrs.start(ids, {l, list({}), n, V::Int(0), V::Bool(false), V::Nil(), c, ctx, waits}); enqueue(l, bound(t, *step_fn), tuple({}), ctx); callv(*register_task, t); return V::Nil();
}
template <int S> V del(const Args& a) {            // nothing to say about a future that is finished, or that never began
    if (a.n == 1 && own(a[0]) && !on(at(a[0], N().log)) && (S == FDEL || !pending(a[0]) || !at(a[0], N().loop))) return V::Nil(); return rest(S, a);
}
}
V mod_aio() {
    V m = new_module("_aio", {});
    def(m, "run_ready", run_ready);
    def(m, "setup_handles", FN { cls_handle = new V(a[0]); cls_timer = new V(a[1]); copy_context = new V(a[2]); my_run = new V(hook(a[0], HRUN, "_run", handle_run)); return V::Nil(); });
    def(m, "setup_loop", FN {
        cls_loop = new V(a[0]); auto& t = a[0].as<ClassObj>()->attrs; old_soon_ = new V(*t.get(N().call_soon_)); old_debug = new V(*t.get(N().get_debug)); my_soon = new V(hook(a[0], SOON, "call_soon", call_soon)); return V::Nil(); });
    def(m, "setup_future", FN {                    // (Future, "FINISHED", InvalidStateError, CancelledError)
        const V& f = a[0]; cls_future = new V(f); cls_task = new V(f); finished = new V(a[1]); invalid_state = new V(a[2]); cancelled_error = new V(a[3]); old_get_loop = new V(*f.as<ClassObj>()->attrs.get(N().get_loop));
        hook(f, DONE, "done", FN { if (a.n != 1 || !own(a[0])) return rest(DONE, a); return V::Bool(!pending(a[0])); });
        hook(f, RESULT, "result", FN { if (a.n != 1 || !own(a[0])) return rest(RESULT, a); return value_of(a[0]); });
        hook(f, SCHEDULE, "_Future__schedule_callbacks", FN { schedule(a[0]); return V::Nil(); });
        hook(f, SETRES, "set_result", FN { if (a.n != 2 || a.named() || !own(a[0])) return rest(SETRES, a); set_result(a[0], a[1]); return V::Nil(); });
        my_add = new V(hook(f, ADDDONE, "add_done_callback", FN { V c = a.kwget("context"); if (a.n != 2 || !own(a[0]) || (a.kw && a.kw->v.size() != (size_t)c.set())) return rest(ADDDONE, a); add_done(a[0], a[1], c); return V::Nil(); }));
        hook(f, FDEL, "__del__", del<FDEL>);
        V it = iter_type("_asyncio.FutureIter", nullptr); auto method = [&](const char* name, NF g) { auto x = new NativeObj(name, g); x->meth = true; it.as<ClassObj>()->attrs.put(intern(name), V(x)); };      // for those who move it on by hand
        method("send", FN { ID(__next__); if (a.n != 2) raise(E_TypeError, "FutureIter.send() takes exactly one argument (" + std::to_string(a.n - 1) + " given)"); return callm(a[0], __next__); });
        method("throw", FN {
            if (a.n < 2 || a.n > 4) raise(E_TypeError, std::string("throw expected at ") + (a.n < 2 ? "least 1 argument" : "most 3 arguments") + ", got " + std::to_string(a.n - 1)); V e = a[1]; if (e.is(K_CLASS) && a.n > 2 && !a[2].none()) e = callv(e, a[2]);
            auto i = static_cast<FutureIter*>(a[0].o); V gone; std::swap(gone, i->f); raise_stmt(e); return V::Nil(); });
        method("close", FN { V gone; std::swap(gone, static_cast<FutureIter*>(a[0].o)->f); return V::Nil(); });
        auto n = new NativeObj("__await__", FN { return V(new FutureIter(a[0])); }); V aw(n); n->meth = true; for (const char* k : {"__await__", "__iter__"}) f.as<ClassObj>()->attrs.put(intern(k), aw); ++class_ver; return V::Nil(); });
    def(m, "setup_task", FN {                      // (Task, _current_tasks, _register_task, _enter_task, _leave_task, _task_name_counter)
        const V& t = a[0]; *cls_task = t; current_tasks = new V(a[1]); register_task = new V(a[2]); enter_task = new V(a[3]); leave_task = new V(a[4]); counter = new V(a[5]);
        step_fn = new V(hook(t, STEP, "_Task__step", FN { if (a.n < 1 || a.n > 2 || a.named() || !own(a[0])) return rest(STEP, a); step(a[0], a.n > 1 && !a[1].none() ? a[1] : V()); return V::Nil(); }));
        wakeup_fn = new V(hook(t, WAKEUP, "_Task__wakeup", FN {
            if (a.n != 2 || !own(a[0])) return rest(WAKEUP, a); V e; if (exact(a[1])) { e = error_of(a[1]); } else { ID(result); try { callm(a[1], result); } catch (PyExc& x) { e = caught(x, 0); } } step(a[0], e); return V::Nil(); }));
        hook(t, TINIT, "__init__", task_init); hook(t, TDEL, "__del__", del<TDEL>); return V::Nil(); });
    return m;
}
}
