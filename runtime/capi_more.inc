// The part of the C API that the C written by Cython uses besides: included by ext_capi.cpp.
int Py_OptimizeFlag = 0; const unsigned long Py_Version = PY_VERSION_HEX;
const char* Viper_EmbeddedFile(const char* path, size_t* n) { auto f = embedded_file(path); if (!f) return nullptr; *n = f->size(); return f->data(); }
const char* Py_GetVersion(void) { return PY_VERSION; }
PyTypeObject PyCFunction_Type, PyMethodDescr_Type, PyComplex_Type, PySet_Type, PyFrozenSet_Type, PyModule_Type, PyMemoryView_Type, PyProperty_Type, PySuper_Type, PyEnum_Type, PyRange_Type;
static V asked(PyObject* o, const char* name, std::vector<V> a = {}) { a.insert(a.begin(), value(o)); return call_method(a.data(), (int)a.size(), intern(name), nullptr); }
static V range_of(Py_ssize_t a, Py_ssize_t b) { return callv(bi("slice"), V::Int(a), V::Int(b)); }
// types
unsigned long PyType_GetFlags(PyTypeObject* t) {
    unsigned long f = t->tp_flags; safe(0, [&] {
        const V& c = class_of_type(t); auto k = c.as<ClassObj>(); auto is = [&](const V& b, unsigned long bit) { if (k->subof(b.as<ClassObj>())) f |= bit; };
        is(bi("int"), Py_TPFLAGS_LONG_SUBCLASS); is(bi("list"), Py_TPFLAGS_LIST_SUBCLASS); is(bi("tuple"), Py_TPFLAGS_TUPLE_SUBCLASS); is(bi("bytes"), Py_TPFLAGS_BYTES_SUBCLASS); is(bi("str"), Py_TPFLAGS_UNICODE_SUBCLASS);
        is(bi("dict"), Py_TPFLAGS_DICT_SUBCLASS); is(E_BaseException, Py_TPFLAGS_BASE_EXC_SUBCLASS); is(bi("type"), Py_TPFLAGS_TYPE_SUBCLASS); if (!k->builtin && !k->in_c) f |= Py_TPFLAGS_HEAPTYPE | Py_TPFLAGS_BASETYPE; return 0; });
    return f;
}
int PyType_HasFeature(PyTypeObject* t, unsigned long f) { return (PyType_GetFlags(t) & f) != 0; }
void PyType_Modified(PyTypeObject*) {}
int PyType_Freeze(PyTypeObject*) { return 0; }
PyObject* PyType_GetName(PyTypeObject* t) { OBJECT(return box(getattr(class_of_type(t), intern("__name__")));); }
PyObject* PyType_GetQualName(PyTypeObject* t) { OBJECT(return box(getattr(class_of_type(t), intern("__qualname__")));); }
void* PyType_GetSlot(PyTypeObject* t, int slot) {
    switch (slot) {
        case Py_tp_bases: if (!t->tp_bases) t->tp_bases = safe((PyObject*)nullptr, [&] { return box(getattr(class_of_type(t), intern("__bases__"))); }); return t->tp_bases;
#define GIVE(n) case Py_##n: return (void*)t->n;
        GIVE(tp_alloc) GIVE(tp_base) GIVE(tp_call) GIVE(tp_clear) GIVE(tp_dealloc) GIVE(tp_del) GIVE(tp_descr_get) GIVE(tp_descr_set) GIVE(tp_doc) GIVE(tp_getattr) GIVE(tp_getattro) GIVE(tp_hash) GIVE(tp_init) GIVE(tp_is_gc) GIVE(tp_iter) GIVE(tp_iternext) GIVE(tp_methods)
        GIVE(tp_new) GIVE(tp_repr) GIVE(tp_richcompare) GIVE(tp_setattr) GIVE(tp_setattro) GIVE(tp_str) GIVE(tp_traverse) GIVE(tp_members) GIVE(tp_getset) GIVE(tp_free) GIVE(tp_finalize)
#undef GIVE
#define GIVE(n) case Py_##n: return t->tp_as_sequence ? (void*)t->tp_as_sequence->n : nullptr;
        GIVE(sq_ass_item) GIVE(sq_concat) GIVE(sq_contains) GIVE(sq_item) GIVE(sq_length) GIVE(sq_repeat)
#undef GIVE
#define GIVE(n) case Py_##n: return t->tp_as_mapping ? (void*)t->tp_as_mapping->n : nullptr;
        GIVE(mp_length) GIVE(mp_subscript) GIVE(mp_ass_subscript)
#undef GIVE
#define NB(n) case Py_nb_##n: return t->tp_as_number ? (void*)t->tp_as_number->nb_##n : nullptr;
        NB(absolute) NB(add) NB(and) NB(bool) NB(divmod) NB(float) NB(floor_divide) NB(index) NB(int) NB(invert) NB(lshift) NB(multiply) NB(negative) NB(or) NB(positive) NB(power) NB(remainder) NB(rshift) NB(subtract) NB(true_divide) NB(xor)
#undef NB
#define AM(n) case Py_##n: return t->tp_as_async ? (void*)static_cast<PyAsyncMethods*>(t->tp_as_async)->n : nullptr;
        AM(am_await) AM(am_aiter) AM(am_anext) AM(am_send)
#undef AM
    }
    PyErr_Format(PyExc_SystemError, "Viper does not support PyType_GetSlot() for slot %d", slot); return nullptr;
}
PyObject* PyType_FromMetaclass(PyTypeObject* meta, PyObject* m, PyType_Spec* s, PyObject* bases) {
    if (meta && meta != &PyType_Type && !std::strstr(meta->tp_name, "_common_types_metatype")) { PyErr_Format(PyExc_ImportError, "the type %s has the metaclass %s, written in C, which Viper does not support", s->name, meta->tp_name); return nullptr; }      // the one of Cython only forbids changes
    return PyType_FromModuleAndSpec(m, s, bases);
}
// calls
PyObject* PyObject_Vectorcall(PyObject* f, PyObject* const* a, size_t flags, PyObject* names) {
    auto t = Py_TYPE(f); if (f->kind == C_OBJECT && t->tp_flags & Py_TPFLAGS_HAVE_VECTORCALL && t->tp_vectorcall_offset > 0) { vectorcallfunc go; std::memcpy(&go, (char*)f + t->tp_vectorcall_offset, sizeof go); if (go) return go(f, a, flags, names); }
    OBJECT(Py_ssize_t n = PyVectorcall_NARGS(flags); std::vector<V> v; v.reserve((size_t)n); for (Py_ssize_t i = 0; i < n; ++i) v.push_back(value(a[i])); KW kw; if (names) for (auto& k : to_vec(value(names))) kw.v.push_back({name_id(k), value(a[n++])});
        return called(f, v, kw.v.empty() ? nullptr : &kw););
}
PyObject* PyObject_VectorcallDict(PyObject* f, PyObject* const* a, size_t flags, PyObject* k) {
    OBJECT(std::vector<V> v; for (Py_ssize_t i = 0; i < PyVectorcall_NARGS(flags); ++i) v.push_back(value(a[i])); KW kw; if (k) for (auto& n : to_vec(value(k))) kw.v.push_back({name_id(n), getitem(value(k), n)}); return called(f, v, kw.v.empty() ? nullptr : &kw););
}
PyObject* PyObject_VectorcallMethod(PyObject* name, PyObject* const* a, size_t flags, PyObject* names) {
    OBJECT(Py_ssize_t n = PyVectorcall_NARGS(flags); std::vector<V> v; for (Py_ssize_t i = 0; i < n; ++i) v.push_back(value(a[i])); KW kw; if (names) for (auto& k : to_vec(value(names))) kw.v.push_back({name_id(k), value(a[n++])});
        int id = name_id(value(name)); v[0] = owner_of(v[0], id); return box(call_method(v.data(), (int)v.size(), id, kw.v.empty() ? nullptr : &kw)););
}
PyObject* PyVectorcall_Call(PyObject* f, PyObject* a, PyObject* k) {      // what tp_call of such types is
    OBJECT(std::vector<PyObject*> v; auto drop = [&] { for (auto p : v) Py_DECREF(p); }; for (auto& x : to_vec(value(a))) v.push_back(box(x)); auto n = v.size(); std::vector<V> names; if (k) for (auto& x : to_vec(value(k))) { names.push_back(x); v.push_back(box(getitem(value(k), x))); }
        vectorcallfunc go; std::memcpy(&go, (char*)f + Py_TYPE(f)->tp_vectorcall_offset, sizeof go); PyObject* kn = names.empty() ? nullptr : box(vp::tuple(names)); PyObject* r = go(f, v.data(), n, kn); Py_XDECREF(kn); drop(); return r;);
}
PyObject* PyObject_CallMethodObjArgs(PyObject* o, PyObject* name, ...) { va_list l; va_start(l, name); std::vector<V> a{value(o)}; while (auto p = va_arg(l, PyObject*)) a.push_back(value(p)); va_end(l); OBJECT(int id = name_id(value(name)); a[0] = owner_of(a[0], id); return box(call_method(a.data(), (int)a.size(), id, nullptr));); }
PyObject* PyObject_CallMethodNoArgs(PyObject* o, PyObject* name) { return PyObject_CallMethodObjArgs(o, name, nullptr); }
PyObject* PyObject_CallMethodOneArg(PyObject* o, PyObject* name, PyObject* a) { return PyObject_CallMethodObjArgs(o, name, a, nullptr); }
int PyCFunction_Check(PyObject* o) { return PyObject_TypeCheck(o, &PyCFunction_Type); }
static PyObject* unknown(const char* what) { PyErr_Format(PyExc_SystemError, "Viper does not support %s()", what); return nullptr; }
PyCFunction PyCFunction_GetFunction(PyObject*) { unknown("PyCFunction_GetFunction"); return nullptr; }
PyObject* PyCFunction_GetSelf(PyObject*) { return unknown("PyCFunction_GetSelf"); }
int PyCFunction_GetFlags(PyObject*) { unknown("PyCFunction_GetFlags"); return -1; }
PyObject* PyCMethod_New(PyMethodDef* m, PyObject* self, PyObject* mod, PyTypeObject* c) { return m->ml_flags & 0x0200 || c ? unknown("PyCMethod_New") : PyCFunction_NewEx(m, self, mod); }
PyObject* PyDescr_NewMethod(PyTypeObject* t, PyMethodDef* m) { OBJECT(return box(function(m, V(), nullptr, true, t->tp_name));); }
PyObject* PyDescr_NewClassMethod(PyTypeObject* t, PyMethodDef* m) { OBJECT(return box(V(new WrapObj(K_CLASSM, function(m, V(), nullptr, true, t->tp_name))));); }
PyObject* PyMethod_New(PyObject* f, PyObject* self) { if (!self) { bad_call(); return nullptr; } OBJECT(return box(V(new BoundObj(value(self), value(f))));); }
PyObject* PyStaticMethod_New(PyObject* f) { OBJECT(return box(V(new WrapObj(K_STATICM, value(f))));); }
PyObject* PyClassMethod_New(PyObject* f) { OBJECT(return box(V(new WrapObj(K_CLASSM, value(f))));); }
// attributes
int PyObject_GetOptionalAttr(PyObject* o, PyObject* n, PyObject** v) { *v = nullptr; STATUS(V x; if (!find_attr(value(o), name_id(value(n)), x)) return 0; *v = box(x); return 1;); }
int PyObject_HasAttrWithError(PyObject* o, PyObject* n) { STATUS(V x; return find_attr(value(o), name_id(value(n)), x);); }
int PyObject_HasAttrStringWithError(PyObject* o, const char* n) { STATUS(V x; return find_attr(value(o), intern(n), x);); }
int PyObject_HasAttr(PyObject* o, PyObject* n) { int r = PyObject_HasAttrWithError(o, n); if (r < 0) PyErr_Clear(); return r > 0; }
int PyObject_DelAttr(PyObject* o, PyObject* n) { return PyObject_SetAttr(o, n, nullptr); }
int PyObject_DelAttrString(PyObject* o, const char* n) { return PyObject_SetAttrString(o, n, nullptr); }
int PyObject_GenericSetAttr(PyObject* o, PyObject* n, PyObject* v) { STATUS(if (v) callv(getattr(bi("object"), intern("__setattr__")), value(o), value(n), value(v)); else callv(getattr(bi("object"), intern("__delattr__")), value(o), value(n)); return 0;); }
PyObject* PyObject_GenericGetDict(PyObject* o, void*) { OBJECT(V v = value(o); if (!v.is(K_INST)) raise(E_AttributeError, "This object has no __dict__"); return box(v.as<InstObj>()->attrs.live());); }
int PyObject_GenericSetDict(PyObject* o, PyObject* v, void*) { STATUS(if (!v) raise(E_TypeError, "cannot delete __dict__"); V x = value(v), me = value(o); if (!x.is(K_DICT)) raise(E_TypeError, "__dict__ must be set to a dictionary, not a '" + type_name(x) + "'"); if (!me.is(K_INST)) raise(E_AttributeError, "This object has no __dict__");
    auto i = me.as<InstObj>(); i->attrs = AttrMap(); for (auto& e : x.as<DictObj>()->es) if (e.k.set()) i->attrs.put(name_id(e.k), e.v); return 0;); }
PyObject* PyObject_Dir(PyObject* o) { OBJECT(if (!o) raise(E_SystemError, "Viper does not support PyObject_Dir(NULL)"); return box(callv(bi("dir"), value(o)));); }
// any object
int PyObject_IsSubclass(PyObject* a, PyObject* b) { STATUS(return truth(callv(bi("issubclass"), value(a), value(b)));); }
PyObject* PyObject_Format(PyObject* o, PyObject* spec) { OBJECT(return box(spec ? callv(bi("format"), value(o), value(spec)) : callv(bi("format"), value(o)));); }
PyObject* PyObject_Bytes(PyObject* o) { OBJECT(if (!o) return PyBytes_FromString("<NULL>"); return box(callv(bi("bytes"), value(o)));); }
PyObject* PyObject_ASCII(PyObject* o) { OBJECT(return box(callv(bi("ascii"), value(o)));); }
int PyObject_DelItem(PyObject* o, PyObject* k) { STATUS(drop_item(value(o), value(k)); return 0;); }
int PyObject_DelItemString(PyObject* o, const char* k) { STATUS(drop_item(value(o), str(k)); return 0;); }
int PyObject_Not(PyObject* o) { int r = PyObject_IsTrue(o); return r < 0 ? r : !r; }
PySendResult PyIter_Send(PyObject* it, PyObject* v, PyObject** r) {
    *r = nullptr; if (it->kind == C_OBJECT && Py_TYPE(it)->tp_as_async) if (auto s = static_cast<PyAsyncMethods*>(Py_TYPE(it)->tp_as_async)->am_send) return s(it, v, r);
    V back; int k = safe(-1, [&] { V g = value(it), f; try { *r = box(value(v).none() && !find_attr(g, intern("send"), f) ? callv(bi("next"), g) : asked(it, "send", {value(v)})); return 1; } catch (const PyExc& e) { if (!exc_match(e.v, E_StopIteration)) throw; back = getattr(e.v, intern("value")); return 0; } });
    if (k < 0) return PYGEN_ERROR; if (k) return PYGEN_NEXT; *r = box(back); return PYGEN_RETURN;
}
int PyAIter_Check(PyObject* o) { return safe(0, [&] { V f; return (int)try_getattr(value(o), intern("__anext__"), f); }); }
PyObject* PyObject_GetAIter(PyObject* o) { OBJECT(return box(callv(bi("aiter"), value(o)));); }
// sequences and mappings
int PyMapping_Check(PyObject* o) { return o && safe(0, [&] { V v = value(o), f; const V& u = unwrapped(v); if (u.is(K_DICT) || u.is(K_STR) || u.is(K_BYTES) || u.is(K_LIST) || u.is(K_TUPLE) || u.is(K_RANGE) || u.is(K_MEM)) return 1; return (int)(v.is(K_INST) && try_getattr(type_of(v), intern("__getitem__"), f)); }); }
Py_ssize_t PyMapping_Size(PyObject* o) { return PyObject_Size(o); }
PyObject* PyMapping_GetItemString(PyObject* o, const char* k) { OBJECT(return box(getitem(value(o), str(k)));); }
int PyMapping_GetOptionalItem(PyObject* o, PyObject* k, PyObject** v) {
    *v = nullptr; if (V m = value(o); m.is(K_DICT) || m.is(K_MODULE)) return PyDict_GetItemRef(o, k, v); *v = PyObject_GetItem(o, k); if (*v) return 1; if (!PyErr_ExceptionMatches(PyExc_KeyError)) return -1; PyErr_Clear(); return 0;
}
int PyMapping_GetOptionalItemString(PyObject* o, const char* k, PyObject** v) { Held n(str(k)); return PyMapping_GetOptionalItem(o, n, v); }
int PySequence_SetItem(PyObject* o, Py_ssize_t i, PyObject* v) { STATUS(if (v) setitem(value(o), V::Int(i), value(v)); else delitem(value(o), V::Int(i)); return 0;); }
int PySequence_DelItem(PyObject* o, Py_ssize_t i) { return PySequence_SetItem(o, i, nullptr); }
int PySequence_SetSlice(PyObject* o, Py_ssize_t a, Py_ssize_t b, PyObject* v) { STATUS(if (v) setitem(value(o), range_of(a, b), value(v)); else delitem(value(o), range_of(a, b)); return 0;); }
int PySequence_DelSlice(PyObject* o, Py_ssize_t a, Py_ssize_t b) { return PySequence_SetSlice(o, a, b, nullptr); }
PyObject* PySequence_Concat(PyObject* a, PyObject* b) { return PyNumber_Add(a, b); }
PyObject* PySequence_InPlaceConcat(PyObject* a, PyObject* b) { return PyNumber_InPlaceAdd(a, b); }
PyObject* PySequence_Repeat(PyObject* o, Py_ssize_t n) { OBJECT(return box(binop(Op::MUL, value(o), V::Int(n)));); }
PyObject* PySequence_InPlaceRepeat(PyObject* o, Py_ssize_t n) { OBJECT(V v = value(o); iop(Op::MUL, v, V::Int(n)); return box(v);); }
Py_ssize_t PySequence_Index(PyObject* o, PyObject* x) { return safe((Py_ssize_t)-1, [&] { Py_ssize_t i = 0; V it = iter(value(o)), y; for (; iter_next(it, y); ++i) if (truth(compare(EQ, y, value(x)))) return i; raise(E_ValueError, "sequence.index(x): x not in sequence"); }); }
Py_ssize_t PySequence_Count(PyObject* o, PyObject* x) { return safe((Py_ssize_t)-1, [&] { Py_ssize_t n = 0; V it = iter(value(o)), y; while (iter_next(it, y)) n += truth(compare(EQ, y, value(x))); return n; }); }
int PyList_Insert(PyObject* o, Py_ssize_t i, PyObject* v) { if (!PyList_Check(o)) return bad_call(); STATUS(asked(o, "insert", {V::Int(i), value(v)}); return 0;); }
PyObject* PyList_GetSlice(PyObject* o, Py_ssize_t a, Py_ssize_t b) { OBJECT(return box(getitem(value(o), range_of(std::max<Py_ssize_t>(a, 0), std::max<Py_ssize_t>(b, 0))));); }
PyObject* PyTuple_GetSlice(PyObject* o, Py_ssize_t a, Py_ssize_t b) { return PyList_GetSlice(o, a, b); }
int PyList_Extend(PyObject* o, PyObject* v) { STATUS(asked(o, "extend", {value(v)}); return 0;); }
int PyList_Clear(PyObject* o) { STATUS(asked(o, "clear"); return 0;); }
void PyDict_Clear(PyObject* d) { safe(0, [&] { if (PyDict_Check(d)) callv(getattr(bi("dict"), intern("clear")), value(d)); return 0; }); }
int PyDict_Merge(PyObject* d, PyObject* o, int over) { STATUS(V to = value(d), from = value(o); if (!unwrapped(to).is(K_DICT)) return bad_call(); if (over) callv(getattr(bi("dict"), intern("update")), to, from); else for (auto& k : to_vec(callm(from, intern("keys")))) if (!contains(to, k)) setitem(unwrapped(to), k, getitem(from, k)); return 0;); }
int PyDict_Update(PyObject* d, PyObject* o) { return PyDict_Merge(d, o, 1); }
int PyDict_SetDefaultRef(PyObject* d, PyObject* k, PyObject* v, PyObject** r) { PyObject* x; int n = PyDict_GetItemRef(d, k, &x); if (!n && !PyDict_SetItem(d, k, v)) x = Py_NewRef(v); else if (n <= 0) n = -1; if (r) *r = n < 0 ? nullptr : x; else if (n >= 0) Py_XDECREF(x); return n; }
PyObject* PyDict_SetDefault(PyObject* d, PyObject* k, PyObject* v) { PyObject* r = PyDict_GetItemWithError(d, k); return r ? r : PyErr_Occurred() || PyDict_SetItem(d, k, v) ? nullptr : PyDict_GetItemWithError(d, k); }
int PyDict_Pop(PyObject* d, PyObject* k, PyObject** v) { PyObject* x; int n = PyDict_GetItemRef(d, k, &x); if (n > 0 && PyDict_DelItem(d, k)) { Py_DECREF(x); x = nullptr; n = -1; } if (v) *v = x; else Py_XDECREF(x); return n; }
int PyDict_ContainsString(PyObject* d, const char* k) { Held n(str(k)); return PyDict_Contains(d, n); }
PyObject* PyDictProxy_New(PyObject* d) { OBJECT(return box(callv(getattr(module_named("types"), intern("MappingProxyType")), value(d)));); }
CHECK(PySet_Check_, v.is(K_SET) && !v.as<SetObj>()->frozen) CHECK(PyFrozenSet_Check_, v.is(K_SET) && v.as<SetObj>()->frozen)
int PySet_Clear(PyObject* s) { STATUS(asked(s, "clear"); return 0;); }
PyObject* PySet_Pop(PyObject* s) { OBJECT(return box(asked(s, "pop"));); }
int PySet_Discard(PyObject* s, PyObject* x) { STATUS(bool was = contains(value(s), value(x)); if (was) asked(s, "discard", {value(x)}); return was;); }
PyObject* PySlice_New(PyObject* a, PyObject* b, PyObject* step) { OBJECT(auto or_none = [](PyObject* p) { return p ? value(p) : V::Nil(); }; return box(callv(bi("slice"), or_none(a), or_none(b), or_none(step)));); }
PyObject* PySeqIter_New(PyObject* o) { return PyObject_GetIter(o); }
PyObject* PyMemoryView_GetContiguous(PyObject* o, int, char) { return PyMemoryView_FromObject(o); }
// numbers
PyObject* PyComplex_FromDoubles(double a, double b) { OBJECT(return box(callv(bi("complex"), V::Flt(a), V::Flt(b)));); }
double PyComplex_RealAsDouble(PyObject* o) { return safe(-1.0, [&] { V v = value(o); return number(unwrapped(v).is(K_CPLX) ? getattr(v, intern("real")) : callv(bi("float"), v)); }); }
double PyComplex_ImagAsDouble(PyObject* o) { return safe(-1.0, [&] { V v = value(o); return unwrapped(v).is(K_CPLX) ? number(getattr(v, intern("imag"))) : 0.0; }); }
#define IN_PLACE(n, op) PyObject* PyNumber_InPlace##n(PyObject* a, PyObject* b) { OBJECT(V v = value(a); iop(Op::op, v, value(b)); return box(v);); }
IN_PLACE(Add, ADD) IN_PLACE(Subtract, SUB) IN_PLACE(Multiply, MUL) IN_PLACE(FloorDivide, FDIV) IN_PLACE(TrueDivide, DIV) IN_PLACE(Remainder, MOD) IN_PLACE(Lshift, LSH) IN_PLACE(Rshift, RSH) IN_PLACE(And, AND) IN_PLACE(Or, OR) IN_PLACE(Xor, XOR) IN_PLACE(MatrixMultiply, MATMUL)
NUMBER(MatrixMultiply, MATMUL)
PyObject* PyNumber_Divmod(PyObject* a, PyObject* b) { OBJECT(return box(callv(bi("divmod"), value(a), value(b)));); }
PyObject* PyNumber_Power(PyObject* a, PyObject* b, PyObject* m) { OBJECT(return box(m == Py_None ? binop(Op::POW, value(a), value(b)) : callv(bi("pow"), value(a), value(b), value(m)));); }
PyObject* PyNumber_InPlacePower(PyObject* a, PyObject* b, PyObject* m) { if (m != Py_None) return PyNumber_Power(a, b, m); OBJECT(V v = value(a); iop(Op::POW, v, value(b)); return box(v);); }
PyObject* PyFloat_FromString(PyObject* o) { return PyNumber_Float(o); }
double PyOS_string_to_double(const char* s, char** end, PyObject* over) {      // as strtod, but without spaces before the number and without hexadecimal
    const char* p = s + (*s == '-' || *s == '+'); char* e = nullptr; double d = -1; bool bad = std::isspace((unsigned char)*s) || *p == '0' && (p[1] | 32) == 'x';
    if (!bad) { d = std::strtod(s, &e); std::string word; for (auto q = p; q < e && std::isalpha((unsigned char)*q); ++q) word += (char)(*q | 32); bad = e == s || word == "nan" && *e == '(' || e > s && e[-1] == ')'; }
    if (bad || !end && *e) { if (end) *end = (char*)s; PyErr_Format(PyExc_ValueError, "could not convert string to float: '%.200s'", s); return -1; }
    if (end) *end = e; if (over && std::isinf(d) && std::isdigit((unsigned char)*p)) { PyErr_Format(over, "value too large to convert to float: '%.200s'", s); return -1; } return d;
}
char* PyOS_double_to_string(double x, char code, int precision, int flags, int* kind) {
    if (kind) *kind = std::isnan(x) ? 2 : std::isinf(x);
    return safe((char*)nullptr, [&] {
        std::string s; if (code == 'r') { s = to_str(callv(bi("repr"), V::Flt(x))); if (!(flags & Py_DTSF_ADD_DOT_0) && s.size() > 2 && !s.compare(s.size() - 2, 2, ".0")) s.resize(s.size() - 2); }
        else { s = to_str(binop(Op::MOD, str(std::string(flags & Py_DTSF_ALT ? "%#." : "%.") + std::to_string(precision) + code), V::Flt(x))); if (flags & Py_DTSF_ADD_DOT_0 && s.find_first_not_of("-0123456789") == std::string::npos) s += ".0"; }
        if (flags & Py_DTSF_SIGN && s[0] != '-' && !std::isnan(x)) s = "+" + s; auto r = (char*)PyMem_Malloc(s.size() + 1); if (!r) { PyErr_NoMemory(); return r; } std::memcpy(r, s.c_str(), s.size() + 1); return r; });
}
int _PyEval_SliceIndex(PyObject* o, Py_ssize_t* i) { if (!o || o == Py_None) return 1; if (!PyIndex_Check(o)) { PyErr_SetString(PyExc_TypeError, "slice indices must be integers or None or have an __index__ method"); return 0; } Py_ssize_t x = PyNumber_AsSsize_t(o, nullptr); if (x == -1 && PyErr_Occurred()) return 0; *i = x; return 1; }
PyObject* PyOS_FSPath(PyObject* o) {
    OBJECT(V v = value(o), f; if (unwrapped(v).is(K_STR) || unwrapped(v).is(K_BYTES) && !unwrapped(v).as<BytesObj>()->mut) return box(v); if (!try_getattr(type_of(v), intern("__fspath__"), f)) raise(E_TypeError, "expected str, bytes or os.PathLike object, not " + type_name(v));
        V r = callv(f, v); if (!unwrapped(r).is(K_STR) && !unwrapped(r).is(K_BYTES)) raise(E_TypeError, "expected " + type_name(v) + ".__fspath__() to return str or bytes, not " + type_name(r)); return box(r););
}
// text
PyObject* PyBytes_FromFormat(const char* f, ...) { Lists l; va_start(l.v, f); auto r = safe((PyObject*)nullptr, [&] { return box(bytes(formatted(f, l.v))); }); va_end(l.v); return r; }
int PyUnicode_Contains(PyObject* o, PyObject* x) { STATUS(if (!PyUnicode_Check(x)) raise(E_TypeError, "'in <string>' requires string as left operand, not " + type_name(value(x))); return contains(value(o), value(x));); }
Py_ssize_t PyUnicode_Find(PyObject* o, PyObject* x, Py_ssize_t a, Py_ssize_t b, int way) { return safe((Py_ssize_t)-2, [&] { return (Py_ssize_t)integer(asked(o, way > 0 ? "find" : "rfind", {value(x), V::Int(a), V::Int(b)})); }); }
PyObject* PyUnicode_FromOrdinal(int c) { OBJECT(return box(callv(bi("chr"), V::Int(c)));); }
Py_ssize_t PyUnicode_FindChar(PyObject* o, Py_UCS4 c, Py_ssize_t a, Py_ssize_t b, int way) { return safe((Py_ssize_t)-2, [&] { return (Py_ssize_t)integer(asked(o, way > 0 ? "find" : "rfind", {callv(bi("chr"), V::Int((int64_t)c)), V::Int(a), V::Int(b)})); }); }
Py_ssize_t PyUnicode_Tailmatch(PyObject* o, PyObject* x, Py_ssize_t a, Py_ssize_t b, int way) { return safe((Py_ssize_t)-1, [&] { return (Py_ssize_t)truth(asked(o, way > 0 ? "endswith" : "startswith", {value(x), V::Int(a), V::Int(b)})); }); }
Py_ssize_t PyUnicode_Count(PyObject* o, PyObject* x, Py_ssize_t a, Py_ssize_t b) { return safe((Py_ssize_t)-1, [&] { return (Py_ssize_t)integer(asked(o, "count", {value(x), V::Int(a), V::Int(b)})); }); }
PyObject* PyUnicode_Format(PyObject* f, PyObject* a) { OBJECT(return box(binop(Op::MOD, value(f), value(a)));); }
void PyUnicode_InternInPlace(PyObject**) {}
PyObject* PyUnicode_Split(PyObject* o, PyObject* sep, Py_ssize_t n) { OBJECT(return box(asked(o, "split", {sep ? value(sep) : V::Nil(), V::Int(n)}));); }
PyObject* PyUnicode_Splitlines(PyObject* o, int keep) { OBJECT(return box(asked(o, "splitlines", {V::Bool(keep)}));); }
PyObject* PyUnicode_Replace(PyObject* o, PyObject* a, PyObject* b, Py_ssize_t n) { OBJECT(return box(asked(o, "replace", {value(a), value(b), V::Int(n)}));); }
PyObject* PyUnicode_RichCompare(PyObject* a, PyObject* b, int op) { return PyObject_RichCompare(a, b, op); }
int PyUnicode_EqualToUTF8AndSize(PyObject* o, const char* s, Py_ssize_t n) { Py_ssize_t k; const char* x = PyUnicode_AsUTF8AndSize(o, &k); if (!x) { PyErr_Clear(); return 0; } return k == n && !std::memcmp(x, s, (size_t)n); }
int PyUnicode_EqualToUTF8(PyObject* o, const char* s) { return PyUnicode_EqualToUTF8AndSize(o, s, (Py_ssize_t)std::strlen(s)); }
void PyUnicode_Append(PyObject** a, PyObject* b) { if (!*a) return; PyObject* r = b ? PyUnicode_Concat(*a, b) : nullptr; Py_DECREF(*a); *a = r; }
static PyObject* wide_decoded(const char* s, Py_ssize_t n, const char* errors, int* order, const char* bits) {
    std::string how = std::string("utf-") + bits; int k = order ? *order : 0; if (k) how += k < 0 ? "-le" : "-be"; else if (order && n >= 2) { auto u = (const unsigned char*)s; if (u[0] == 0xff && u[1] == 0xfe) *order = -1; else if (u[0] == 0xfe && u[1] == 0xff || n >= 4 && !u[0] && !u[1] && u[2] == 0xfe && u[3] == 0xff) *order = 1; }
    return PyUnicode_Decode(s, n, how.c_str(), errors);
}
PyObject* PyUnicode_DecodeUTF16(const char* s, Py_ssize_t n, const char* errors, int* order) { return wide_decoded(s, n, errors, order, "16"); }
PyObject* PyUnicode_DecodeUTF32(const char* s, Py_ssize_t n, const char* errors, int* order) { return wide_decoded(s, n, errors, order, "32"); }
PyObject* PyUnicode_FromEncodedObject(PyObject* o, const char* how, const char* errors) { OBJECT(return box(callv(bi("str"), value(o), str(how ? how : "utf-8"), str(errors ? errors : "strict")));); }
// errors
int PyArg_ValidateKeywordArguments(PyObject* k) { STATUS(if (!PyDict_Check(k)) return bad_call(), 0; for (auto& n : to_vec(value(k))) if (!unwrapped(n).is(K_STR)) raise(E_TypeError, "keywords must be strings"); return 1;) == 1; }
int PyErr_WarnFormat(PyObject* t, Py_ssize_t level, const char* f, ...) { Lists l; va_start(l.v, f); std::string s; int r = safe(-1, [&] { s = formatted(f, l.v); return 0; }); va_end(l.v); return r ? r : PyErr_WarnEx(t ? t : PyExc_RuntimeWarning, s.c_str(), level); }
int PyErr_WarnExplicit(PyObject* t, const char* text, const char* file, int line, const char* mod, PyObject*) { STATUS(callm(module_named("warnings"), intern("warn_explicit"), str(text), value(t), str(file), V::Int(line), mod ? str(mod) : V::Nil()); return 0;); }
void PyErr_NormalizeException(PyObject** t, PyObject** v, PyObject** tb) {
    if (!*t || *v && PyExceptionInstance_Check(*v)) return; PyErr_Restore(*t, *v, *tb); *tb = nullptr; *v = PyErr_GetRaisedException(); *t = *v ? Py_NewRef(Py_TYPE(*v)) : nullptr;
}
void PyErr_PrintEx(int) { PyErr_Print(); }
void PyErr_Display(PyObject*, PyObject* v, PyObject*) { V before; std::swap(before, error()); if (v) { error() = value(v); PyErr_Print(); } std::swap(before, error()); }
void PyErr_FormatUnraisable(const char*, ...) { PyErr_Print(); }
PyObject* PyErr_GetHandledException(void) { V e = current_exc(); return e.t == OBJ ? box(e) : nullptr; }
void PyErr_SetHandledException(PyObject* e) { set_current_exc(e && e != Py_None ? value(e) : V()); }
void PyErr_GetExcInfo(PyObject** t, PyObject** v, PyObject** tb) { *v = PyErr_GetHandledException(); *t = *v ? Py_NewRef(Py_TYPE(*v)) : nullptr; *tb = *v ? PyException_GetTraceback(*v) : nullptr; }
void PyErr_SetExcInfo(PyObject* t, PyObject* v, PyObject* tb) { PyErr_SetHandledException(v); Py_XDECREF(t); Py_XDECREF(v); Py_XDECREF(tb); }
PyObject* PyErr_SetImportError(PyObject* text, PyObject* name, PyObject* path) { safe(0, [&] { V e = callv(E_ImportError, value(text)); if (name) setattr(e, intern("name"), value(name)); if (path) setattr(e, intern("path"), value(path)); error() = e; return 0; }); return nullptr; }
int PyTraceBack_Check(PyObject* o) { return o && safe(0, [&] { return (int)(type_name(value(o)) == "traceback"); }); }
int PyTraceBack_Here(struct _frame*) { return 0; }
int PyExceptionClass_Check_(PyObject* o) { return safe(0, [&] { V v = value(o); return (int)(v.is(K_CLASS) && v.as<ClassObj>()->is_exc); }); }
int PyExceptionInstance_Check_(PyObject* o) { return safe(0, [&] { V v = value(o); return (int)(v.is(K_INST) && v.as<InstObj>()->c()->is_exc); }); }
static PyObject* field(PyObject* e, const char* n) { OBJECT(V v = getattr(value(e), intern(n)); return v.none() ? nullptr : box(v);); }
PyObject* PyException_GetTraceback(PyObject* e) { return PyObject_GetAttrString(e, "__traceback__"); }      // None if there is none: functions of C leave no trace here, and the code of Cython counts on something
PyObject* PyException_GetCause(PyObject* e) { return field(e, "__cause__"); }
PyObject* PyException_GetContext(PyObject* e) { return field(e, "__context__"); }
PyObject* PyException_GetArgs(PyObject* e) { return PyObject_GetAttrString(e, "args"); }
int PyException_SetTraceback(PyObject* e, PyObject* tb) { return PyObject_SetAttrString(e, "__traceback__", tb ? tb : Py_None); }
void PyException_SetCause(PyObject* e, PyObject* c) { if (PyObject_SetAttrString(e, "__cause__", c ? c : Py_None)) PyErr_Clear(); Py_XDECREF(c); }
void PyException_SetContext(PyObject* e, PyObject* c) { if (PyObject_SetAttrString(e, "__context__", c ? c : Py_None)) PyErr_Clear(); Py_XDECREF(c); }
// the interpreter
PyObject* PyEval_GetBuiltins(void) { static PyObject* b = box(native_module("builtins")); return b; }
void Py_FatalError(const char* text) { std::fprintf(stderr, "Fatal Python error: %s\n", text); std::fflush(stderr); std::abort(); }
PyObject* PyEval_EvalCode(PyObject*, PyObject*, PyObject*) { return unknown("PyEval_EvalCode"); }
PyObject* Py_CompileString(const char*, const char*, int) { return unknown("Py_CompileString"); }
int Py_EnterRecursiveCall(const char* where) { if (rec_depth < rec_limit) { ++rec_depth; return 0; } PyErr_Format(PyExc_RecursionError, "maximum recursion depth exceeded%s", where ? where : ""); return -1; }
void Py_LeaveRecursiveCall(void) { --rec_depth; }
static thread_local PyObject* thread_dict = nullptr;
static void capi_thread_over() { Py_XDECREF(std::exchange(thread_dict, nullptr)); delete std::exchange(last_wide, nullptr); delete std::exchange(last_boxed, nullptr); delete std::exchange(pending, nullptr); }
static const bool thread_over_set = (thread_over = capi_thread_over, true);
PyObject* PyThreadState_GetDict(void) { if (!thread_dict) thread_dict = PyDict_New(); return thread_dict; }
PyThreadState* PyThreadState_GetUnchecked(void) { return PyThreadState_Get(); }
PyInterpreterState* PyInterpreterState_Get(void) { static int one; return reinterpret_cast<PyInterpreterState*>(&one); }
int64_t PyInterpreterState_GetID(PyInterpreterState*) { return 0; }
// modules
static PyObject* imported(const std::string& name, bool leaf) { OBJECT(V m = callv(bi("__import__"), str(name)); return box(leaf ? module_named(name.c_str()) : m);); }
PyObject* PyImport_Import(PyObject* name) { const char* s = PyUnicode_AsUTF8(name); return s ? imported(s, true) : nullptr; }
PyObject* PyImport_ImportModuleLevelObject(PyObject* name, PyObject* g, PyObject*, PyObject* from, int level) {
    OBJECT(std::string n = to_str(value(name)); if (level > 0) {
            V p, m = g ? value(g) : V(); auto has = [&](const char* k) { return m.is(K_MODULE) ? try_getattr(m, intern(k), p) : m.is(K_DICT) && map_get(m, str(k), p); }; if (!m.set() || !has("__package__") && !has("__name__")) raise(E_ImportError, "attempted relative import with no known parent package");
            std::string base = to_str(p); while (--level) { auto dot = base.rfind('.'); if (dot == std::string::npos) raise(E_ImportError, "attempted relative import beyond top-level package"); base.resize(dot); } n = n.empty() ? base : base + "." + n; }
        bool some = from && truth(value(from)); PyObject* r = imported(n, some); if (r && some) for (auto& x : to_vec(value(from))) { V got; if (to_str(x) != "*" && !find_attr(value(r), name_id(x), got)) try { callv(bi("__import__"), str(n + "." + to_str(x))); } catch (const PyExc& e) { if (!exc_match(e.v, E_ImportError)) { Py_DECREF(r); throw; } } } return r;);
}
PyObject* PyImport_ImportModuleLevel(const char* name, PyObject* g, PyObject* l, PyObject* from, int level) { Held n(str(name)); return PyImport_ImportModuleLevelObject(n, g, l, from, level); }
PyObject* PyImport_GetModuleDict(void) { static PyObject* d = safe((PyObject*)nullptr, [] { return box(getattr(native_module("sys"), intern("modules"))); }); return d; }
PyObject* PyImport_GetModule(PyObject* name) { PyObject* r; return PyDict_GetItemRef(PyImport_GetModuleDict(), name, &r) > 0 ? r : nullptr; }
PyObject* PyImport_AddModuleRef(const char* name) {
    if (!std::strcmp(name, "builtins")) return Py_NewRef(PyEval_GetBuiltins()); Held n(str(name)); if (PyObject* m = PyImport_GetModule(n)) return m; if (PyErr_Occurred()) return nullptr; PyObject* m = PyModule_New(name); if (m) PyDict_SetItem(PyImport_GetModuleDict(), n, m); return m;
}
PyObject* PyImport_AddModule(const char* name) { PyObject* m = PyImport_AddModuleRef(name); if (m) Py_DECREF(PyDict_GetItemString(PyImport_GetModuleDict(), name) ? m : Py_NewRef(m)); return m; }
PyObject* PyModule_New(const char* name) { OBJECT(return box(new_module(strdup(name), {}));); }
PyObject* PyModule_NewObject(PyObject* name) { const char* s = PyUnicode_AsUTF8(name); return s ? PyModule_New(s) : nullptr; }
PyObject* PyModule_GetNameObject(PyObject* m) { return PyObject_GetAttrString(m, "__name__"); }
const char* PyModule_GetName(PyObject* m) { V v = value(m); if (!v.is(K_MODULE)) { PyErr_BadArgument(); return nullptr; } return strdup(to_str(getattr(v, intern("__name__"))).c_str()); }
int PyModule_SetDocString(PyObject* m, const char* s) { return PyModule_AddStringConstant(m, "__doc__", s); }
int PyModule_AddFunctions(PyObject* m, PyMethodDef* f) { STATUS(V v = value(m); fill_module(v, f, strdup(to_str(getattr(v, intern("__name__"))).c_str())); return 0;); }
int PyState_AddModule(PyObject* m, PyModuleDef* d) { STATUS(V v = value(m); if (!states().count(v.as<ModuleObj>())) new_state(v, d); return 0;); }
// weak references
PyObject* PyWeakref_NewRef(PyObject* o, PyObject* call) { OBJECT(return box(callv(getattr(module_named("weakref"), intern("ref")), value(o), call ? value(call) : V::Nil()));); }
PyObject* PyWeakref_NewProxy(PyObject* o, PyObject* call) { OBJECT(return box(callv(getattr(module_named("weakref"), intern("proxy")), value(o), call ? value(call) : V::Nil()));); }
int PyWeakref_GetRef(PyObject* r, PyObject** o) { *o = nullptr; STATUS(V v = callv(value(r)); if (v.none()) return 0; *o = box(v); return 1;); }
// the collector
int PyGC_Enable(void) { return safe(0, [] { V m = native_module("gc"); bool was = truth(callm(m, intern("isenabled"))); callm(m, intern("enable")); return (int)was; }); }
int PyGC_Disable(void) { return safe(0, [] { V m = native_module("gc"); bool was = truth(callm(m, intern("isenabled"))); callm(m, intern("disable")); return (int)was; }); }
int PyGC_IsEnabled(void) { return safe(0, [] { return (int)truth(callm(native_module("gc"), intern("isenabled"))); }); }
Py_ssize_t PyGC_Collect(void) { return safe((Py_ssize_t)0, [] { return (Py_ssize_t)integer(callm(native_module("gc"), intern("collect"))); }); }
int PyObject_GC_IsTracked(PyObject*) { return 1; }
int PyObject_GC_IsFinalized(PyObject*) { return 0; }
int PyObject_CallFinalizerFromDealloc(PyObject* o) { auto f = Py_TYPE(o)->tp_finalize; if (!f) return 0; o->ob_refcnt = 1; f(o); return --o->ob_refcnt > 0 ? -1 : 0; }
void* PyObject_GetTypeData(PyObject* o, PyTypeObject* t) { return (char*)o + (t->tp_base ? t->tp_base->tp_basicsize : (Py_ssize_t)sizeof(PyObject)); }
