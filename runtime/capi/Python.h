/* The C API of Python as Viper offers it: C modules of packages are compiled with this header and run on Viper's runtime.
   Written for Viper; only what is declared here exists, and a module that needs more does not compile. */
#ifndef Py_PYTHON_H
#define Py_PYTHON_H
#include <assert.h>
#include <ctype.h>
#include <errno.h>
#include <float.h>
#include <limits.h>
#include <math.h>
#include <stdarg.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <wchar.h>
#include <sys/types.h>
#include <unistd.h>
#include <sched.h>
#define STDC_HEADERS 1
#define HAVE_PROTOTYPES 1
#define HAVE_STDLIB_H 1
#define HAVE_STDDEF_H 1
#define HAVE_STRING_H 1
#define HAVE_UNISTD_H 1

#define PYTHONCAPI_COMPAT      /* the header of that name, which many packages carry, adds what older versions lack: nothing here */
#define PY_MAJOR_VERSION 3
#define PY_MINOR_VERSION 13
#define PY_MICRO_VERSION 0
#define PY_VERSION_HEX 0x030D00F0
#define PY_VERSION "3.13.0"
#ifdef __cplusplus
#define PyAPI_FUNC(t) extern "C" t
#define PyAPI_DATA(t) extern "C" t
#define PyMODINIT_FUNC extern "C" PyObject*
extern "C" {
#else
#define PyAPI_FUNC(t) extern t
#define PyAPI_DATA(t) extern t
#define PyMODINIT_FUNC PyObject*
#endif

typedef intptr_t Py_ssize_t; typedef intptr_t Py_intptr_t; typedef uintptr_t Py_uintptr_t; typedef Py_ssize_t Py_hash_t; typedef size_t Py_uhash_t;
typedef uint32_t Py_UCS4; typedef uint16_t Py_UCS2; typedef uint8_t Py_UCS1; typedef wchar_t Py_UNICODE;
#define PY_LONG_LONG long long
#define PY_SSIZE_T_MAX INTPTR_MAX
#define PY_SSIZE_T_MIN INTPTR_MIN
#define PY_FORMAT_SIZE_T "z"
#define Py_UNUSED(x) x##_unused __attribute__((unused))
#define Py_MIN(a, b) ((a) < (b) ? (a) : (b))
#define Py_MAX(a, b) ((a) > (b) ? (a) : (b))
#define Py_ABS(a) ((a) < 0 ? -(a) : (a))
#define Py_CHARMASK(c) ((unsigned char)(c))
#define Py_LOCAL(t) static t
#define Py_LOCAL_INLINE(t) static inline t
#define PyDoc_STR(s) s
#define PyDoc_VAR(n) static const char n[]
#define PyDoc_STRVAR(n, s) PyDoc_VAR(n) = s
#define Py_STRINGIFY_(x) #x
#define Py_STRINGIFY(x) Py_STRINGIFY_(x)

/* ---- objects ---- */
struct _typeobject; typedef struct _typeobject PyTypeObject;
/* viper: what the program holds for a C object, while it holds it. kind: 0 an object of a C type, 1 a value of the program, others constants */
typedef struct _object { Py_ssize_t ob_refcnt; PyTypeObject* ob_type; void* viper; int kind; } PyObject;
typedef struct { PyObject ob_base; Py_ssize_t ob_size; } PyVarObject;
typedef PyObject PyBytesObject; typedef PyObject PyTupleObject; typedef PyObject PyListObject; typedef PyObject PyDictObject; typedef PyObject PyUnicodeObject; typedef PyObject PyLongObject; typedef PyObject PyFloatObject;      /* only their pointers mean something */
#define PyObject_HEAD PyObject ob_base;
#define PyObject_VAR_HEAD PyVarObject ob_base;
#define PyObject_HEAD_INIT(t) {1, t, 0, 0},
#define PyVarObject_HEAD_INIT(t, size) {{1, t, 0, 0}, size},
#define _PyObject_CAST(o) ((PyObject*)(o))
#define Py_REFCNT(o) (_PyObject_CAST(o)->ob_refcnt)
#define Py_TYPE(o) (_PyObject_CAST(o)->ob_type)
Py_ssize_t Py_SIZE_(PyObject* o); void Py_SET_SIZE_(PyObject* o, Py_ssize_t n);      /* of values too: a new bytes object can be made shorter */
#define Py_SIZE(o) Py_SIZE_(_PyObject_CAST(o))
#define PyUnstable_Object_IsUniquelyReferenced(o) (Py_REFCNT(o) == 1)
#define Py_IS_TYPE(o, t) (Py_TYPE(o) == (t))
#define Py_SET_TYPE(o, t) (Py_TYPE(o) = (t))
#define Py_SET_SIZE(o, n) Py_SET_SIZE_(_PyObject_CAST(o), n)
void _Py_Dealloc(PyObject* o);
static inline void Py_INCREF_(PyObject* o) { ++o->ob_refcnt; }
static inline void Py_DECREF_(PyObject* o) { if (--o->ob_refcnt == 0) _Py_Dealloc(o); }
#define Py_INCREF(o) Py_INCREF_(_PyObject_CAST(o))
#define Py_DECREF(o) Py_DECREF_(_PyObject_CAST(o))
static inline void Py_XINCREF_(PyObject* o) { if (o) Py_INCREF_(o); }
static inline void Py_XDECREF_(PyObject* o) { if (o) Py_DECREF_(o); }
#define Py_XINCREF(o) Py_XINCREF_(_PyObject_CAST(o))
#define Py_XDECREF(o) Py_XDECREF_(_PyObject_CAST(o))
static inline PyObject* Py_NewRef_(PyObject* o) { Py_INCREF_(o); return o; }
static inline PyObject* Py_XNewRef_(PyObject* o) { Py_XINCREF_(o); return o; }
#define Py_NewRef(o) Py_NewRef_(_PyObject_CAST(o))
#define Py_XNewRef(o) Py_XNewRef_(_PyObject_CAST(o))
#define Py_CLEAR(o) do { PyObject* old_ = _PyObject_CAST(o); if (old_) { (o) = NULL; Py_DECREF_(old_); } } while (0)
#define Py_SETREF(d, s) do { PyObject* old_ = _PyObject_CAST(d); (d) = (s); Py_DECREF(old_); } while (0)
#define Py_XSETREF(d, s) do { PyObject* old_ = _PyObject_CAST(d); (d) = (s); Py_XDECREF(old_); } while (0)
extern PyObject _Py_NoneStruct, _Py_TrueStruct, _Py_FalseStruct, _Py_NotImplementedStruct, _Py_EllipsisObject;
#define Py_None (&_Py_NoneStruct)
#define Py_True (&_Py_TrueStruct)
#define Py_False (&_Py_FalseStruct)
#define Py_NotImplemented (&_Py_NotImplementedStruct)
#define Py_Ellipsis (&_Py_EllipsisObject)
#define Py_Is(a, b) (_PyObject_CAST(a) == _PyObject_CAST(b))
#define Py_IsNone(o) Py_Is(o, Py_None)
#define Py_IsTrue(o) Py_Is(o, Py_True)
#define Py_IsFalse(o) Py_Is(o, Py_False)
#define Py_RETURN_NONE return Py_NewRef(Py_None)
#define Py_RETURN_TRUE return Py_NewRef(Py_True)
#define Py_RETURN_FALSE return Py_NewRef(Py_False)
#define Py_RETURN_NOTIMPLEMENTED return Py_NewRef(Py_NotImplemented)

typedef PyObject* (*PyCFunction)(PyObject*, PyObject*);
typedef PyObject* (*PyCFunctionWithKeywords)(PyObject*, PyObject*, PyObject*);
typedef PyObject* (*PyCFunctionFast)(PyObject*, PyObject* const*, Py_ssize_t);
typedef PyObject* (*PyCFunctionFastWithKeywords)(PyObject*, PyObject* const*, Py_ssize_t, PyObject*); typedef PyCFunctionFast _PyCFunctionFast; typedef PyCFunctionFastWithKeywords _PyCFunctionFastWithKeywords;
typedef PyObject* (*unaryfunc)(PyObject*); typedef PyObject* (*binaryfunc)(PyObject*, PyObject*); typedef PyObject* (*ternaryfunc)(PyObject*, PyObject*, PyObject*);
typedef int (*inquiry)(PyObject*); typedef Py_ssize_t (*lenfunc)(PyObject*); typedef PyObject* (*ssizeargfunc)(PyObject*, Py_ssize_t);
typedef PyObject* (*ssizessizeargfunc)(PyObject*, Py_ssize_t, Py_ssize_t); typedef int (*ssizessizeobjargproc)(PyObject*, Py_ssize_t, Py_ssize_t, PyObject*); typedef int (*ssizeobjargproc)(PyObject*, Py_ssize_t, PyObject*); typedef int (*objobjargproc)(PyObject*, PyObject*, PyObject*); typedef int (*objobjproc)(PyObject*, PyObject*);
typedef void (*destructor)(PyObject*); typedef void (*freefunc)(void*); typedef PyObject* (*getattrfunc)(PyObject*, char*); typedef int (*setattrfunc)(PyObject*, char*, PyObject*);
typedef PyObject* (*getattrofunc)(PyObject*, PyObject*); typedef int (*setattrofunc)(PyObject*, PyObject*, PyObject*); typedef PyObject* (*reprfunc)(PyObject*); typedef Py_hash_t (*hashfunc)(PyObject*);
typedef PyObject* (*richcmpfunc)(PyObject*, PyObject*, int); typedef PyObject* (*getiterfunc)(PyObject*); typedef PyObject* (*iternextfunc)(PyObject*);
typedef PyObject* (*descrgetfunc)(PyObject*, PyObject*, PyObject*); typedef int (*descrsetfunc)(PyObject*, PyObject*, PyObject*); typedef int (*initproc)(PyObject*, PyObject*, PyObject*);
typedef PyObject* (*newfunc)(PyTypeObject*, PyObject*, PyObject*); typedef PyObject* (*allocfunc)(PyTypeObject*, Py_ssize_t);
typedef int (*visitproc)(PyObject*, void*); typedef int (*traverseproc)(PyObject*, visitproc, void*);
typedef PyObject* (*getter)(PyObject*, void*); typedef int (*setter)(PyObject*, PyObject*, void*);
#define Py_VISIT(o) do { if (o) { int r_ = visit(_PyObject_CAST(o), arg); if (r_) return r_; } } while (0)
#define Py_LT 0
#define Py_LE 1
#define Py_EQ 2
#define Py_NE 3
#define Py_GT 4
#define Py_GE 5

typedef struct { void* buf; PyObject* obj; Py_ssize_t len, itemsize; int readonly, ndim; char* format; Py_ssize_t *shape, *strides, *suboffsets; void* internal; } Py_buffer;
typedef int (*getbufferproc)(PyObject*, Py_buffer*, int); typedef void (*releasebufferproc)(PyObject*, Py_buffer*);
#define PyBUF_SIMPLE 0
#define PyBUF_WRITABLE 1
#define PyBUF_FORMAT 4
#define PyBUF_ND 8
#define PyBUF_STRIDES (0x10 | PyBUF_ND)
#define PyBUF_C_CONTIGUOUS (0x20 | PyBUF_STRIDES)
#define PyBUF_CONTIG (PyBUF_ND | PyBUF_WRITABLE)
#define PyBUF_CONTIG_RO PyBUF_ND
#define PyBUF_INDIRECT (0x100 | PyBUF_STRIDES)
#define PyBUF_FULL (PyBUF_INDIRECT | PyBUF_WRITABLE | PyBUF_FORMAT)
#define PyBUF_FULL_RO (PyBUF_INDIRECT | PyBUF_FORMAT)
#define PyBUF_STRIDED (PyBUF_STRIDES | PyBUF_WRITABLE)
#define PyBUF_STRIDED_RO PyBUF_STRIDES
#define PyBUF_RECORDS (PyBUF_STRIDES | PyBUF_WRITABLE | PyBUF_FORMAT)
#define PyBUF_RECORDS_RO (PyBUF_STRIDES | PyBUF_FORMAT)
#define PyBUF_READ 0x100
#define PyBUF_WRITE 0x200
typedef struct { getbufferproc bf_getbuffer; releasebufferproc bf_releasebuffer; } PyBufferProcs;
typedef struct { binaryfunc nb_add; binaryfunc nb_subtract; binaryfunc nb_multiply; binaryfunc nb_remainder; binaryfunc nb_divmod; ternaryfunc nb_power; unaryfunc nb_negative; unaryfunc nb_positive; unaryfunc nb_absolute; inquiry nb_bool; unaryfunc nb_invert; binaryfunc nb_lshift; binaryfunc nb_rshift; binaryfunc nb_and; binaryfunc nb_xor; binaryfunc nb_or; unaryfunc nb_int; void*nb_reserved; unaryfunc nb_float; binaryfunc nb_inplace_add; binaryfunc nb_inplace_subtract; binaryfunc nb_inplace_multiply; binaryfunc nb_inplace_remainder; ternaryfunc nb_inplace_power; binaryfunc nb_inplace_lshift; binaryfunc nb_inplace_rshift; binaryfunc nb_inplace_and; binaryfunc nb_inplace_xor; binaryfunc nb_inplace_or; binaryfunc nb_floor_divide; binaryfunc nb_true_divide; binaryfunc nb_inplace_floor_divide; binaryfunc nb_inplace_true_divide; unaryfunc nb_index; binaryfunc nb_matrix_multiply; binaryfunc nb_inplace_matrix_multiply; } PyNumberMethods;
typedef struct { lenfunc sq_length; binaryfunc sq_concat; ssizeargfunc sq_repeat, sq_item; void* was_sq_slice; ssizeobjargproc sq_ass_item; void* was_sq_ass_slice; objobjproc sq_contains; binaryfunc sq_inplace_concat; ssizeargfunc sq_inplace_repeat; } PySequenceMethods;
typedef struct { lenfunc mp_length; binaryfunc mp_subscript; objobjargproc mp_ass_subscript; } PyMappingMethods;
typedef struct PyMethodDef { const char* ml_name; PyCFunction ml_meth; int ml_flags; const char* ml_doc; } PyMethodDef;
typedef struct PyMemberDef { const char* name; int type; Py_ssize_t offset; int flags; const char* doc; } PyMemberDef;
enum { Py_T_SHORT, Py_T_INT, Py_T_LONG, Py_T_FLOAT, Py_T_DOUBLE, Py_T_STRING, _Py_T_OBJECT, Py_T_CHAR, Py_T_BYTE, Py_T_UBYTE, Py_T_USHORT, Py_T_UINT, Py_T_ULONG, Py_T_STRING_INPLACE, Py_T_BOOL, Py_T_OBJECT_EX = 16, Py_T_LONGLONG, Py_T_ULONGLONG, Py_T_PYSSIZET };
#define Py_READONLY 1
typedef struct PyGetSetDef { const char* name; getter get; setter set; const char* doc; void* closure; } PyGetSetDef;
#define METH_VARARGS 1
#define METH_KEYWORDS 2
#define METH_NOARGS 4
#define METH_O 8
#define METH_CLASS 16
#define METH_STATIC 32
#define METH_COEXIST 64
#define METH_FASTCALL 128
#define Py_TPFLAGS_DEFAULT 0UL
#define Viper_TPFLAGS_VALUE (1UL << 3)      /* its objects are also a str, a dict... of the program */
#define Py_TPFLAGS_BASETYPE (1UL << 10)
#define Py_TPFLAGS_HAVE_GC (1UL << 14)
#define Py_TPFLAGS_READY (1UL << 12)
#define Py_TPFLAGS_HEAPTYPE (1UL << 9)
#define Py_TPFLAGS_IMMUTABLETYPE (1UL << 8)
#define Py_TPFLAGS_DISALLOW_INSTANTIATION (1UL << 7)
#define _PyCFunction_CAST(f) ((PyCFunction)(void (*)(void))(f))
struct _typeobject {
    PyVarObject ob_base; const char* tp_name; Py_ssize_t tp_basicsize, tp_itemsize; destructor tp_dealloc; Py_ssize_t tp_vectorcall_offset; getattrfunc tp_getattr; setattrfunc tp_setattr; void* tp_as_async; reprfunc tp_repr;
    PyNumberMethods* tp_as_number; PySequenceMethods* tp_as_sequence; PyMappingMethods* tp_as_mapping; hashfunc tp_hash; ternaryfunc tp_call; reprfunc tp_str; getattrofunc tp_getattro; setattrofunc tp_setattro; PyBufferProcs* tp_as_buffer;
    unsigned long tp_flags; const char* tp_doc; traverseproc tp_traverse; inquiry tp_clear; richcmpfunc tp_richcompare; Py_ssize_t tp_weaklistoffset; getiterfunc tp_iter; iternextfunc tp_iternext;
    PyMethodDef* tp_methods; PyMemberDef* tp_members; PyGetSetDef* tp_getset; PyTypeObject* tp_base; PyObject* tp_dict; descrgetfunc tp_descr_get; descrsetfunc tp_descr_set; Py_ssize_t tp_dictoffset; initproc tp_init; allocfunc tp_alloc; newfunc tp_new; freefunc tp_free;
    inquiry tp_is_gc; PyObject *tp_bases, *tp_mro, *tp_cache; void* tp_subclasses; PyObject* tp_weaklist; destructor tp_del; unsigned int tp_version_tag; destructor tp_finalize; void* tp_vectorcall;
};
extern PyTypeObject PyType_Type, PyBaseObject_Type, PyLong_Type, PyBool_Type, PyFloat_Type, PyUnicode_Type, PyBytes_Type, PyByteArray_Type, PyTuple_Type, PyList_Type, PyDict_Type, PySlice_Type, PyCapsule_Type;
enum { Py_bf_getbuffer = 1, Py_bf_releasebuffer, Py_mp_ass_subscript, Py_mp_length, Py_mp_subscript, Py_nb_absolute = 6, Py_nb_add, Py_nb_and, Py_nb_bool, Py_nb_divmod, Py_nb_float, Py_nb_floor_divide, Py_nb_index, Py_nb_inplace_add, Py_nb_inplace_and, Py_nb_inplace_floor_divide, Py_nb_inplace_lshift, Py_nb_inplace_multiply, Py_nb_inplace_or, Py_nb_inplace_power, Py_nb_inplace_remainder, Py_nb_inplace_rshift, Py_nb_inplace_subtract, Py_nb_inplace_true_divide, Py_nb_inplace_xor, Py_nb_int, Py_nb_invert, Py_nb_lshift, Py_nb_multiply, Py_nb_negative, Py_nb_or, Py_nb_positive, Py_nb_power, Py_nb_remainder, Py_nb_rshift, Py_nb_subtract, Py_nb_true_divide, Py_nb_xor, Py_sq_ass_item = 39, Py_sq_concat, Py_sq_contains, Py_sq_inplace_concat, Py_sq_inplace_repeat, Py_sq_item, Py_sq_length, Py_sq_repeat, Py_tp_alloc, Py_tp_base, Py_tp_bases, Py_tp_call,
    Py_tp_clear, Py_tp_dealloc, Py_tp_del, Py_tp_descr_get, Py_tp_descr_set, Py_tp_doc, Py_tp_getattr, Py_tp_getattro, Py_tp_hash, Py_tp_init, Py_tp_is_gc, Py_tp_iter, Py_tp_iternext, Py_tp_methods, Py_tp_new, Py_tp_repr, Py_tp_richcompare, Py_tp_setattr, Py_tp_setattro, Py_tp_str, Py_tp_traverse,
    Py_tp_members, Py_tp_getset, Py_tp_free, Py_tp_finalize = 80, Py_nb_matrix_multiply = 75, Py_nb_inplace_matrix_multiply = 76 };
#define Py_bf_getbuffer Py_bf_getbuffer              /* Cython asks whether they are defined */
#define Py_bf_releasebuffer Py_bf_releasebuffer
typedef struct { int slot; void* pfunc; } PyType_Slot; typedef struct { const char* name; int basicsize, itemsize; unsigned int flags; PyType_Slot* slots; } PyType_Spec;
struct PyModuleDef;
PyObject* PyType_FromSpec(PyType_Spec* s); PyObject* PyType_FromSpecWithBases(PyType_Spec* s, PyObject* bases); PyObject* PyType_FromModuleAndSpec(PyObject* m, PyType_Spec* s, PyObject* bases); int PyModule_AddType(PyObject* m, PyTypeObject* t);
PyObject* PyType_GetModule(PyTypeObject* t); void* PyType_GetModuleState(PyTypeObject* t); PyObject* PyType_GetModuleByDef(PyTypeObject* t, struct PyModuleDef* d); int PyType_Check_(PyObject* o); int PyModule_Check_(PyObject* o);
#define PyType_Check(o) PyType_Check_(_PyObject_CAST(o))
#define PyModule_Check(o) PyModule_Check_(_PyObject_CAST(o))
#define PY_LITTLE_ENDIAN 1            /* every machine Viper builds for */
#define PY_BIG_ENDIAN 0
#ifndef SIZEOF_VOID_P
#define SIZEOF_VOID_P __SIZEOF_POINTER__
#define SIZEOF_SIZE_T __SIZEOF_SIZE_T__
#define SIZEOF_LONG __SIZEOF_LONG__
#define SIZEOF_INT __SIZEOF_INT__
#define SIZEOF_LONG_LONG __SIZEOF_LONG_LONG__
#endif
Py_hash_t PyObject_HashNotImplemented(PyObject* o);
int PyType_Ready(PyTypeObject* t); int PyType_IsSubtype(PyTypeObject* a, PyTypeObject* b); int PyObject_TypeCheck(PyObject* o, PyTypeObject* t);
PyObject* PyType_GenericNew(PyTypeObject* t, PyObject* a, PyObject* k); PyObject* PyType_GenericAlloc(PyTypeObject* t, Py_ssize_t n);
PyObject* _PyObject_New(PyTypeObject* t); PyObject* PyObject_Init(PyObject* o, PyTypeObject* t);
#define PyObject_New(T, t) ((T*)_PyObject_New(t))
#define PyObject_NEW(T, t) PyObject_New(T, t)
#define PyObject_GC_New(T, t) PyObject_New(T, t)
#define PyObject_GC_Track(o) ((void)(o))
#define PyObject_GC_UnTrack(o) ((void)(o))
#define PyObject_GC_Del PyObject_Free
#define PyObject_Del PyObject_Free
#define PyObject_DEL PyObject_Free

/* ---- memory ---- */
static inline void* PyMem_Malloc(size_t n) { return malloc(n ? n : 1); }
static inline void* PyMem_Calloc(size_t n, size_t k) { return calloc(n ? n : 1, k ? k : 1); }
static inline void* PyMem_Realloc(void* p, size_t n) { return realloc(p, n ? n : 1); }
static inline void PyMem_Free(void* p) { free(p); }
#define PyMem_Del PyMem_Free
#define PyMem_FREE PyMem_Free
#define PyMem_MALLOC PyMem_Malloc
#define PyMem_RawMalloc PyMem_Malloc
#define PyMem_RawCalloc PyMem_Calloc
#define PyMem_RawRealloc PyMem_Realloc
#define PyMem_RawFree PyMem_Free
#define PyMem_New(T, n) ((size_t)(n) > PY_SSIZE_T_MAX / sizeof(T) ? NULL : (T*)PyMem_Malloc((n) * sizeof(T)))
#define PyMem_Resize(p, T, n) ((p) = (size_t)(n) > PY_SSIZE_T_MAX / sizeof(T) ? NULL : (T*)PyMem_Realloc(p, (n) * sizeof(T)))
#define PyObject_Malloc PyMem_Malloc
#define PyObject_Realloc PyMem_Realloc
#define PyObject_Calloc PyMem_Calloc
#define PyObject_Free PyMem_Free

/* ---- modules ---- */
struct PyModuleDef; typedef struct PyModuleDef_Base { PyObject ob_base; } PyModuleDef_Base;
#define PyModuleDef_HEAD_INIT {{1, NULL, 0, 0}}
typedef struct PyModuleDef_Slot { int slot; void* value; } PyModuleDef_Slot;
typedef struct PyModuleDef { PyModuleDef_Base m_base; const char *m_name, *m_doc; Py_ssize_t m_size; PyMethodDef* m_methods; PyModuleDef_Slot* m_slots; traverseproc m_traverse; inquiry m_clear; freefunc m_free; } PyModuleDef;
#define Py_mod_create 1
#define Py_mod_exec 2
#define Py_mod_multiple_interpreters 3
#define Py_mod_gil 4
#define Py_MOD_GIL_USED ((void*)0)
#define Py_MOD_GIL_NOT_USED ((void*)1)
#define Py_MOD_MULTIPLE_INTERPRETERS_NOT_SUPPORTED ((void*)0)
#define Py_MOD_MULTIPLE_INTERPRETERS_SUPPORTED ((void*)1)
#define Py_MOD_PER_INTERPRETER_GIL_SUPPORTED ((void*)2)
#define PYTHON_API_VERSION 1013
PyObject* PyModuleDef_Init(PyModuleDef* d); PyObject* PyModule_Create2(PyModuleDef* d, int version);
#define PyModule_Create(d) PyModule_Create2(d, PYTHON_API_VERSION)
void* PyModule_GetState(PyObject* m); PyObject* PyModule_GetDict(PyObject* m);      /* the dict of a module is the module itself: only setting items works */
int PyModule_AddObjectRef(PyObject* m, const char* n, PyObject* v); int PyModule_AddObject(PyObject* m, const char* n, PyObject* v); int PyModule_AddIntConstant(PyObject* m, const char* n, long v); int PyModule_AddStringConstant(PyObject* m, const char* n, const char* v);
PyModuleDef* PyModule_GetDef(PyObject* m); PyObject* PyState_FindModule(PyModuleDef* d); PyObject* PyCFunction_NewEx(PyMethodDef* m, PyObject* self, PyObject* mod);
#define PyCFunction_New(m, self) PyCFunction_NewEx(m, self, NULL)
#define PyModule_AddStringMacro(m, c) PyModule_AddStringConstant(m, #c, c)
#define PyModule_AddIntMacro(m, c) PyModule_AddIntConstant(m, #c, c)
PyObject* PyImport_ImportModule(const char* name);

/* ---- errors ---- */
#define X(n) extern PyObject* PyExc_##n;
#define VIPER_EXCEPTIONS X(BaseException) X(Exception) X(ArithmeticError) X(AssertionError) X(AttributeError) X(BufferError) X(EOFError) X(FileNotFoundError) X(ImportError) X(IndexError) X(KeyError) X(KeyboardInterrupt) X(LookupError) X(MemoryError) \
    X(NotImplementedError) X(OSError) X(OverflowError) X(RecursionError) X(RuntimeError) X(StopIteration) X(SyntaxError) X(SystemError) X(TimeoutError) X(TypeError) X(UnicodeError) X(ValueError) X(ZeroDivisionError) X(Warning) X(UserWarning) X(DeprecationWarning) X(RuntimeWarning) \
    X(NameError) X(UnboundLocalError) X(GeneratorExit) X(StopAsyncIteration) X(ReferenceError) X(FutureWarning) X(ImportWarning) X(SyntaxWarning) X(UnicodeWarning) X(BytesWarning) X(PendingDeprecationWarning) X(ResourceWarning) X(UnicodeDecodeError) X(UnicodeEncodeError) X(ModuleNotFoundError) X(FloatingPointError) X(SystemExit)
VIPER_EXCEPTIONS
#undef X
#define PyExc_IOError PyExc_OSError
void PyErr_SetString(PyObject* t, const char* s); void PyErr_SetObject(PyObject* t, PyObject* v); void PyErr_SetNone(PyObject* t); PyObject* PyErr_Format(PyObject* t, const char* f, ...); PyObject* PyErr_FormatV(PyObject* t, const char* f, va_list a);
PyObject* PyErr_Occurred(void); void PyErr_Clear(void); int PyErr_ExceptionMatches(PyObject* t); int PyErr_GivenExceptionMatches(PyObject* e, PyObject* t); PyObject* PyErr_NoMemory(void); PyObject* PyErr_SetFromErrno(PyObject* t); void PyErr_Print(void); void PyErr_WriteUnraisable(PyObject* o);
PyObject* PyErr_SetFromErrnoWithFilename(PyObject* t, const char* file); PyObject* PyErr_SetFromErrnoWithFilenameObject(PyObject* t, PyObject* file); PyObject* PyErr_NewExceptionWithDoc(const char* name, const char* doc, PyObject* base, PyObject* dict);
#ifdef _WIN32
PyObject* PyErr_SetFromWindowsErr(int code); PyObject* PyErr_SetFromWindowsErrWithFilename(int code, const char* file); PyObject* PyErr_SetExcFromWindowsErr(PyObject* t, int code); PyObject* PyErr_SetExcFromWindowsErrWithFilename(PyObject* t, int code, const char* file); PyObject* PyErr_SetExcFromWindowsErrWithFilenameObject(PyObject* t, int code, PyObject* file);
#endif
void PyErr_Fetch(PyObject** t, PyObject** v, PyObject** tb); void PyErr_Restore(PyObject* t, PyObject* v, PyObject* tb); PyObject* PyErr_GetRaisedException(void); void PyErr_SetRaisedException(PyObject* e);
int PyErr_WarnEx(PyObject* t, const char* s, Py_ssize_t level); int PyErr_BadArgument(void); void PyErr_BadInternalCall(void); PyObject* PyErr_NewException(const char* name, PyObject* base, PyObject* dict); int PyErr_CheckSignals(void);

/* ---- numbers ---- */
#define VIPER_IS(name, T) int name(PyObject* o);
int PyLong_Check_(PyObject* o); int PyFloat_Check_(PyObject* o); int PyUnicode_Check_(PyObject* o); int PyBytes_Check_(PyObject* o); int PyByteArray_Check_(PyObject* o); int PyTuple_Check_(PyObject* o); int PyList_Check_(PyObject* o); int PyDict_Check_(PyObject* o);
#define PyLong_Check(o) PyLong_Check_(_PyObject_CAST(o))
#define PyFloat_Check(o) PyFloat_Check_(_PyObject_CAST(o))
#define PyUnicode_Check(o) PyUnicode_Check_(_PyObject_CAST(o))
#define PyBytes_Check(o) PyBytes_Check_(_PyObject_CAST(o))
#define PyByteArray_Check(o) PyByteArray_Check_(_PyObject_CAST(o))
#define PyTuple_Check(o) PyTuple_Check_(_PyObject_CAST(o))
#define PyList_Check(o) PyList_Check_(_PyObject_CAST(o))
#define PyDict_Check(o) PyDict_Check_(_PyObject_CAST(o))
#define PyBool_Check(o) Py_IS_TYPE(o, &PyBool_Type)
#define PySlice_Check(o) Py_IS_TYPE(o, &PySlice_Type)
#define PyLong_CheckExact(o) Py_IS_TYPE(o, &PyLong_Type)
#define PyFloat_CheckExact(o) Py_IS_TYPE(o, &PyFloat_Type)
#define PyUnicode_CheckExact(o) Py_IS_TYPE(o, &PyUnicode_Type)
#define PyBytes_CheckExact(o) Py_IS_TYPE(o, &PyBytes_Type)
#define PyTuple_CheckExact(o) Py_IS_TYPE(o, &PyTuple_Type)
#define PyList_CheckExact(o) Py_IS_TYPE(o, &PyList_Type)
#define PyDict_CheckExact(o) Py_IS_TYPE(o, &PyDict_Type)
PyObject* PyBool_FromLong(long x); PyObject* PyLong_FromLong(long x); PyObject* PyLong_FromUnsignedLong(unsigned long x); PyObject* PyLong_FromLongLong(long long x); PyObject* PyLong_FromUnsignedLongLong(unsigned long long x); PyObject* PyLong_FromSsize_t(Py_ssize_t x); PyObject* PyLong_FromSize_t(size_t x); PyObject* PyLong_FromDouble(double x); PyObject* PyLong_FromVoidPtr(void* p);
long PyLong_AsLong(PyObject* o); unsigned long PyLong_AsUnsignedLong(PyObject* o); long long PyLong_AsLongLong(PyObject* o); unsigned long long PyLong_AsUnsignedLongLong(PyObject* o); Py_ssize_t PyLong_AsSsize_t(PyObject* o); size_t PyLong_AsSize_t(PyObject* o); int PyLong_AsInt(PyObject* o); double PyLong_AsDouble(PyObject* o); void* PyLong_AsVoidPtr(PyObject* o);
unsigned long PyLong_AsUnsignedLongMask(PyObject* o); unsigned long long PyLong_AsUnsignedLongLongMask(PyObject* o);
long PyLong_AsLongAndOverflow(PyObject* o, int* over); long long PyLong_AsLongLongAndOverflow(PyObject* o, int* over); PyObject* _PyLong_FromByteArray(const unsigned char* p, size_t n, int little, int is_signed);
#define PyLong_AS_LONG PyLong_AsLong
#define PyLong_FromPid PyLong_FromLong
#define PyLong_AsPid PyLong_AsLong
#define _Py_PARSE_PID "i"
#define Py_HUGE_VAL HUGE_VAL
#define Py_NAN ((double)NAN)
#define Py_IS_NAN(x) isnan(x)
#define Py_IS_INFINITY(x) isinf(x)
#define Py_IS_FINITE(x) isfinite(x)
PyObject* PyFloat_FromDouble(double x); double PyFloat_AsDouble(PyObject* o);
#define PyFloat_AS_DOUBLE PyFloat_AsDouble
#define X(n) PyObject* PyNumber_##n(PyObject* a, PyObject* b);
X(Add) X(Subtract) X(Multiply) X(FloorDivide) X(TrueDivide) X(Remainder) X(Lshift) X(Rshift) X(And) X(Or) X(Xor)
#undef X
PyObject* PyNumber_Negative(PyObject* a); PyObject* PyNumber_Positive(PyObject* a); PyObject* PyNumber_Absolute(PyObject* a); PyObject* PyNumber_Invert(PyObject* a); PyObject* PyNumber_ToBase(PyObject* o, int base);
int PyNumber_Check(PyObject* o); int PyIndex_Check(PyObject* o); Py_ssize_t PyNumber_AsSsize_t(PyObject* o, PyObject* exc); PyObject* PyNumber_Index(PyObject* o); PyObject* PyNumber_Long(PyObject* o); PyObject* PyNumber_Float(PyObject* o);

/* ---- text and bytes ---- */
PyObject* PyUnicode_FromString(const char* s); PyObject* PyUnicode_FromStringAndSize(const char* s, Py_ssize_t n); PyObject* PyUnicode_FromFormat(const char* f, ...); PyObject* PyUnicode_FromFormatV(const char* f, va_list a); PyObject* PyUnicode_FromWideChar(const wchar_t* w, Py_ssize_t n); PyObject* PyUnicode_InternFromString(const char* s);
PyObject* PyUnicode_DecodeASCII(const char* s, Py_ssize_t n, const char* errors); PyObject* PyUnicode_DecodeUTF8(const char* s, Py_ssize_t n, const char* errors); PyObject* PyUnicode_DecodeLatin1(const char* s, Py_ssize_t n, const char* errors); PyObject* PyUnicode_AsLatin1String(PyObject* o); PyObject* PyUnicode_AsUTF8String(PyObject* o); PyObject* PyUnicode_AsASCIIString(PyObject* o);
const char* PyUnicode_AsUTF8(PyObject* o); const char* PyUnicode_AsUTF8AndSize(PyObject* o, Py_ssize_t* n); Py_UCS4* PyUnicode_AsUCS4Copy(PyObject* o); Py_ssize_t PyUnicode_GetLength(PyObject* o); Py_UCS4 PyUnicode_ReadChar(PyObject* o, Py_ssize_t i); int PyUnicode_FSConverter(PyObject* o, void* to); PyObject* PyUnicode_DecodeFSDefault(const char* s); int PyUnicode_CompareWithASCIIString(PyObject* o, const char* s);
PyObject* PyUnicode_DecodeFSDefaultAndSize(const char* s, Py_ssize_t n); PyObject* PyUnicode_Decode(const char* s, Py_ssize_t n, const char* how, const char* errors); PyObject* PyUnicode_AsEncodedString(PyObject* o, const char* how, const char* errors); wchar_t* PyUnicode_AsWideCharString(PyObject* o, Py_ssize_t* n);
int PyUnicode_IS_ASCII_(PyObject* o); int PyUnicode_Compare(PyObject* a, PyObject* b);
#define PyUnicode_IS_ASCII(o) PyUnicode_IS_ASCII_(_PyObject_CAST(o))
#define PyUnicode_IS_COMPACT_ASCII PyUnicode_IS_ASCII
#define PyUnicode_1BYTE_DATA(o) ((Py_UCS1*)PyUnicode_DATA(o))
#define PyUnicode_2BYTE_DATA(o) ((Py_UCS2*)PyUnicode_DATA(o))
#define PyUnicode_4BYTE_DATA(o) ((Py_UCS4*)PyUnicode_DATA(o))
#define Py_ISSPACE(c) isspace(Py_CHARMASK(c))
#define Py_ISDIGIT(c) isdigit(Py_CHARMASK(c))
#define Py_ISALPHA(c) isalpha(Py_CHARMASK(c))
#define PyUnicode_GET_LENGTH PyUnicode_GetLength
#define PyUnicode_READ_CHAR PyUnicode_ReadChar
#define PyUnicode_READY(o) 0
#define PyUnicode_1BYTE_KIND 1
#define PyUnicode_2BYTE_KIND 2
#define PyUnicode_4BYTE_KIND 4
/* the characters with 1, 2 or 4 bytes each, as the widest needs: only to be read, and as long as the object is held */
const void* PyUnicode_DATA_(PyObject* o); int PyUnicode_KIND_(PyObject* o);
#define PyUnicode_DATA(o) ((void*)PyUnicode_DATA_(_PyObject_CAST(o)))
#define PyUnicode_KIND(o) PyUnicode_KIND_(_PyObject_CAST(o))
#define PyUnicode_READ(kind, data, i) ((Py_UCS4)((kind) == 1 ? ((const Py_UCS1*)(data))[i] : (kind) == 2 ? ((const Py_UCS2*)(data))[i] : ((const Py_UCS4*)(data))[i]))
int Py_UNICODE_ISSPACE(Py_UCS4 c);
PyObject* PyUnicode_New(Py_ssize_t n, Py_UCS4 widest);       /* to be filled in at once: after any other function has seen it, writing changes nothing */
int PyUnicode_WriteChar(PyObject* o, Py_ssize_t i, Py_UCS4 c); Py_ssize_t PyUnicode_CopyCharacters(PyObject* to, Py_ssize_t at, PyObject* from, Py_ssize_t start, Py_ssize_t n); int PyUnicode_Resize(PyObject** o, Py_ssize_t n);
#define PyUnicode_WRITE(kind, data, i, c) do { if ((kind) == 1) ((Py_UCS1*)(data))[i] = (Py_UCS1)(c); else if ((kind) == 2) ((Py_UCS2*)(data))[i] = (Py_UCS2)(c); else ((Py_UCS4*)(data))[i] = (Py_UCS4)(c); } while (0)
PyObject* PyUnicode_FromKindAndData(int kind, const void* data, Py_ssize_t n); PyObject* PyUnicode_Substring(PyObject* o, Py_ssize_t a, Py_ssize_t b); PyObject* PyUnicode_Join(PyObject* sep, PyObject* items); PyObject* PyUnicode_Concat(PyObject* a, PyObject* b); PyObject* PyUnicode_FromObject(PyObject* o);
PyObject* PyLong_FromString(const char* s, char** end, int base); PyObject* PyLong_FromUnicodeObject(PyObject* o, int base); PyObject* PyBytes_FromObject(PyObject* o);
#define Py_MEMCPY memcpy
PyObject* PyBytes_FromStringAndSize(const char* s, Py_ssize_t n); PyObject* PyBytes_FromString(const char* s); char* PyBytes_AsString(PyObject* o); int PyBytes_AsStringAndSize(PyObject* o, char** s, Py_ssize_t* n); Py_ssize_t PyBytes_Size(PyObject* o); int _PyBytes_Resize(PyObject** o, Py_ssize_t n);
PyObject* PyByteArray_FromStringAndSize(const char* s, Py_ssize_t n); PyObject* PyByteArray_FromObject(PyObject* o); int PyByteArray_Resize(PyObject* o, Py_ssize_t n);
char* PyByteArray_AsString(PyObject* o); Py_ssize_t PyByteArray_Size(PyObject* o);
#define PyBytes_AS_STRING(o) PyBytes_AsString(_PyObject_CAST(o))
#define PyBytes_GET_SIZE(o) PyBytes_Size(_PyObject_CAST(o))
#define PyByteArray_AS_STRING PyByteArray_AsString
#define PyByteArray_GET_SIZE PyByteArray_Size
#define PyOS_snprintf snprintf
#define PyOS_vsnprintf vsnprintf

/* ---- containers ---- */
PyObject* PyTuple_New(Py_ssize_t n); PyObject* PyTuple_GetItem(PyObject* o, Py_ssize_t i); int PyTuple_SetItem(PyObject* o, Py_ssize_t i, PyObject* v); Py_ssize_t PyTuple_Size(PyObject* o); PyObject* PyTuple_Pack(Py_ssize_t n, ...);
#define PyTuple_GET_ITEM(o, i) PyTuple_GetItem(_PyObject_CAST(o), i)
#define PyTuple_SET_ITEM(o, i, v) ((void)PyTuple_SetItem(_PyObject_CAST(o), i, v))
#define PyTuple_GET_SIZE(o) PyTuple_Size(_PyObject_CAST(o))
PyObject* PyList_New(Py_ssize_t n); PyObject* PyList_GetItem(PyObject* o, Py_ssize_t i); PyObject* PyList_GetItemRef(PyObject* o, Py_ssize_t i); int PyList_SetItem(PyObject* o, Py_ssize_t i, PyObject* v); int PyList_Append(PyObject* o, PyObject* v); Py_ssize_t PyList_Size(PyObject* o); PyObject* PyList_AsTuple(PyObject* o);
#define PyList_GET_ITEM(o, i) PyList_GetItem(_PyObject_CAST(o), i)
#define PyList_SET_ITEM(o, i, v) ((void)PyList_SetItem(_PyObject_CAST(o), i, v))
#define PyList_GET_SIZE(o) PyList_Size(_PyObject_CAST(o))
PyObject* PyDict_New(void); int PyDict_SetItem(PyObject* d, PyObject* k, PyObject* v); int PyDict_SetItemString(PyObject* d, const char* k, PyObject* v); PyObject* PyDict_GetItem(PyObject* d, PyObject* k); PyObject* PyDict_GetItemString(PyObject* d, const char* k); PyObject* PyDict_GetItemWithError(PyObject* d, PyObject* k);
int PyDict_GetItemRef(PyObject* d, PyObject* k, PyObject** v); int PyDict_GetItemStringRef(PyObject* d, const char* k, PyObject** v); Py_ssize_t PyDict_Size(PyObject* d); int PyDict_DelItem(PyObject* d, PyObject* k); int PyDict_Contains(PyObject* d, PyObject* k); int PyDict_Next(PyObject* d, Py_ssize_t* place, PyObject** k, PyObject** v); PyObject* PyDict_Copy(PyObject* d); PyObject* PyDict_Keys(PyObject* d); PyObject* PyDict_Values(PyObject* d); PyObject* PyDict_Items(PyObject* d);
PyObject* PyMapping_Keys(PyObject* d); PyObject* PyMapping_Values(PyObject* d); PyObject* PyMapping_Items(PyObject* d); int PyList_Reverse(PyObject* o); int PyList_Sort(PyObject* o); PyObject* PySequence_GetSlice(PyObject* o, Py_ssize_t a, Py_ssize_t b);
PyObject* PySet_New(PyObject* items); PyObject* PyFrozenSet_New(PyObject* items); int PySet_Add(PyObject* s, PyObject* x); int PySet_Contains(PyObject* s, PyObject* x); Py_ssize_t PySet_Size(PyObject* s); int PySequence_Contains(PyObject* o, PyObject* x); int PyDict_DelItemString(PyObject* d, const char* k); int PyList_SetSlice(PyObject* o, Py_ssize_t a, Py_ssize_t b, PyObject* v);
int PySlice_Unpack(PyObject* s, Py_ssize_t* a, Py_ssize_t* b, Py_ssize_t* step); Py_ssize_t PySlice_AdjustIndices(Py_ssize_t n, Py_ssize_t* a, Py_ssize_t* b, Py_ssize_t step); PyObject* PyObject_Type(PyObject* o); PyObject* PyObject_SelfIter(PyObject* o); int PyIter_Check(PyObject* o);
int PyMemoryView_Check_(PyObject* o); PyObject* PyMemoryView_FromObject(PyObject* o); Py_buffer* PyMemoryView_GET_BUFFER(PyObject* o);
#define PyMemoryView_Check(o) PyMemoryView_Check_(_PyObject_CAST(o))
#define PyVectorcall_NARGS(n) ((Py_ssize_t)((n) & ~((size_t)1 << (8 * sizeof(size_t) - 1))))
#define Py_RETURN_RICHCOMPARE(a, b, op) do { switch (op) { case Py_EQ: if ((a) == (b)) Py_RETURN_TRUE; Py_RETURN_FALSE; case Py_NE: if ((a) != (b)) Py_RETURN_TRUE; Py_RETURN_FALSE; case Py_LT: if ((a) < (b)) Py_RETURN_TRUE; Py_RETURN_FALSE; \
    case Py_GT: if ((a) > (b)) Py_RETURN_TRUE; Py_RETURN_FALSE; case Py_LE: if ((a) <= (b)) Py_RETURN_TRUE; Py_RETURN_FALSE; case Py_GE: if ((a) >= (b)) Py_RETURN_TRUE; Py_RETURN_FALSE; default: Py_UNREACHABLE(); } } while (0)
#define Py_UNREACHABLE() __builtin_unreachable()
int PySequence_Check(PyObject* o); Py_ssize_t PySequence_Size(PyObject* o); PyObject* PySequence_GetItem(PyObject* o, Py_ssize_t i); PyObject* PySequence_Fast(PyObject* o, const char* error); PyObject* PySequence_Tuple(PyObject* o); PyObject* PySequence_List(PyObject* o); PyObject* PySequence_Fast_GET_ITEM(PyObject* o, Py_ssize_t i);
#define PySequence_Length PySequence_Size
#define PySequence_ITEM PySequence_GetItem
#define PySequence_Fast_GET_SIZE PySequence_Size
int PySlice_GetIndicesEx(PyObject* s, Py_ssize_t n, Py_ssize_t* a, Py_ssize_t* b, Py_ssize_t* step, Py_ssize_t* len);

/* ---- any object ---- */
PyObject* PyObject_GetAttrString(PyObject* o, const char* n); PyObject* PyObject_GetAttr(PyObject* o, PyObject* n); int PyObject_HasAttrString(PyObject* o, const char* n); int PyObject_GetOptionalAttrString(PyObject* o, const char* n, PyObject** v); int PyObject_SetAttrString(PyObject* o, const char* n, PyObject* v); int PyObject_SetAttr(PyObject* o, PyObject* n, PyObject* v);
PyObject* PyObject_GenericGetAttr(PyObject* o, PyObject* n); PyObject* Py_GenericAlias(PyObject* o, PyObject* a);
#define PyObject_ClearWeakRefs(o) ((void)(o))      /* the runtime keeps them */
PyObject* PyObject_Call(PyObject* f, PyObject* a, PyObject* k); PyObject* PyObject_CallObject(PyObject* f, PyObject* a); PyObject* PyObject_CallNoArgs(PyObject* f); PyObject* PyObject_CallOneArg(PyObject* f, PyObject* a); PyObject* PyObject_CallFunction(PyObject* f, const char* format, ...); PyObject* PyObject_CallFunctionObjArgs(PyObject* f, ...); PyObject* PyObject_CallMethod(PyObject* o, const char* name, const char* format, ...);
int PyCallable_Check(PyObject* o); int PyObject_IsTrue(PyObject* o); int PyObject_IsInstance(PyObject* o, PyObject* t); Py_ssize_t PyObject_Size(PyObject* o); PyObject* PyObject_Str(PyObject* o); PyObject* PyObject_Repr(PyObject* o); Py_hash_t PyObject_Hash(PyObject* o); int PyObject_RichCompareBool(PyObject* a, PyObject* b, int op); PyObject* PyObject_RichCompare(PyObject* a, PyObject* b, int op);
PyObject* PyObject_GetItem(PyObject* o, PyObject* k); int PyObject_SetItem(PyObject* o, PyObject* k, PyObject* v); PyObject* PyObject_GetIter(PyObject* o); PyObject* PyIter_Next(PyObject* it); int PyObject_Print(PyObject* o, FILE* f, int flags);
#define PyObject_Length PyObject_Size
#define Py_PRINT_RAW 1
int PyObject_CheckBuffer(PyObject* o); int PyObject_GetBuffer(PyObject* o, Py_buffer* b, int flags); void PyBuffer_Release(Py_buffer* b); int PyBuffer_FillInfo(Py_buffer* b, PyObject* o, void* buf, Py_ssize_t n, int readonly, int flags);
int PyFile_WriteString(const char* s, PyObject* f); PyObject* PySys_GetObject(const char* name);
typedef void (*PyCapsule_Destructor)(PyObject*);
PyObject* PyCapsule_New(void* p, const char* name, PyCapsule_Destructor d); void* PyCapsule_GetPointer(PyObject* o, const char* name); int PyCapsule_IsValid(PyObject* o, const char* name); void* PyCapsule_Import(const char* name, int no_block); int PyCapsule_SetPointer(PyObject* o, void* p); int PyCapsule_SetName(PyObject* o, const char* name); int PyCapsule_SetDestructor(PyObject* o, PyCapsule_Destructor d); int PyCapsule_SetContext(PyObject* o, void* c); void* PyCapsule_GetContext(PyObject* o); const char* PyCapsule_GetName(PyObject* o);
#define PyCapsule_CheckExact(o) Py_IS_TYPE(o, &PyCapsule_Type)

/* ---- arguments ---- */
int PyArg_ParseTuple(PyObject* a, const char* format, ...); int PyArg_VaParse(PyObject* a, const char* format, va_list v); int PyArg_ParseTupleAndKeywords(PyObject* a, PyObject* k, const char* format, char* const* names, ...); int PyArg_Parse(PyObject* a, const char* format, ...); int PyArg_UnpackTuple(PyObject* a, const char* name, Py_ssize_t least, Py_ssize_t most, ...);
PyObject* Py_BuildValue(const char* format, ...); PyObject* Py_VaBuildValue(const char* format, va_list v);

/* ---- threads: SaveThread gives the lock of the runtime away, RestoreThread takes it back ---- */
typedef struct _ts PyThreadState; typedef int PyGILState_STATE; typedef struct { unsigned char _bits; } PyMutex;
PyThreadState* PyEval_SaveThread(void); void PyEval_RestoreThread(PyThreadState* t); PyThreadState* PyThreadState_Get(void); PyThreadState* PyThreadState_Swap(PyThreadState* t); PyGILState_STATE PyGILState_Ensure(void); void PyGILState_Release(PyGILState_STATE s);
#define Py_BEGIN_ALLOW_THREADS { PyThreadState* _save = PyEval_SaveThread();
#define Py_END_ALLOW_THREADS PyEval_RestoreThread(_save); }
#define Py_BLOCK_THREADS PyEval_RestoreThread(_save);
#define Py_UNBLOCK_THREADS _save = PyEval_SaveThread();
typedef void* PyThread_type_lock; PyThread_type_lock PyThread_allocate_lock(void); void PyThread_free_lock(PyThread_type_lock l); int PyThread_acquire_lock(PyThread_type_lock l, int wait); void PyThread_release_lock(PyThread_type_lock l); unsigned long PyThread_get_thread_ident(void);
#define WAIT_LOCK 1
#define NOWAIT_LOCK 0
#ifndef TIME_UTC                /* MinGW with msvcrt */
#define TIME_UTC 1
static inline int timespec_get(struct timespec* t, int base) { return base == TIME_UTC && !clock_gettime(CLOCK_REALTIME, t) ? base : 0; }
#endif
/* who waits lets the others go on: the global lock guards the bit itself */
static inline void PyMutex_Lock(PyMutex* m) { while (m->_bits & 1) { PyThreadState* s = PyEval_SaveThread(); sched_yield(); PyEval_RestoreThread(s); } m->_bits = 1; }
static inline void PyMutex_Unlock(PyMutex* m) { m->_bits = 0; }
#define _Py_LOCKED 1
#define _Py_atomic_load_uint8(p) (*(const volatile unsigned char*)(p))
#define Py_BEGIN_CRITICAL_SECTION(o) {
#define Py_END_CRITICAL_SECTION() }
#define Py_BEGIN_CRITICAL_SECTION2(a, b) {
#define Py_END_CRITICAL_SECTION2() }
#define PyFPE_START_PROTECT(e, v)
#define PyFPE_END_PROTECT(v)
/* ---- what the C that Cython writes uses besides, in its mode for the limited API ---- */
#define PY_INT32_T int32_t
#define PY_UINT32_T uint32_t
#define PY_INT64_T int64_t
#define PY_UINT64_T uint64_t
typedef PyObject* (*vectorcallfunc)(PyObject*, PyObject* const*, size_t, PyObject*);
typedef PyObject* (*PyCMethod)(PyObject*, PyTypeObject*, PyObject* const*, size_t, PyObject*);
typedef enum { PYGEN_RETURN = 0, PYGEN_ERROR = -1, PYGEN_NEXT = 1 } PySendResult; typedef PySendResult (*sendfunc)(PyObject*, PyObject*, PyObject**);
typedef struct { unaryfunc am_await, am_aiter, am_anext; sendfunc am_send; } PyAsyncMethods;
typedef PyObject PyBaseExceptionObject; typedef PyObject PyCodeObject; typedef struct _is PyInterpreterState;
#define PY_VECTORCALL_ARGUMENTS_OFFSET ((size_t)1 << (8 * sizeof(size_t) - 1))
#define PyBUF_F_CONTIGUOUS (0x40 | PyBUF_STRIDES)
#define PyBUF_ANY_CONTIGUOUS (0x80 | PyBUF_STRIDES)
#define Py_TPFLAGS_IS_ABSTRACT (1UL << 20)
#define Py_TPFLAGS_HAVE_FINALIZE 0UL
#define Py_TPFLAGS_HAVE_NEWBUFFER 0UL
#define Py_TPFLAGS_CHECKTYPES 0UL
#define Py_TPFLAGS_HAVE_INDEX 0UL
#define Py_TPFLAGS_HAVE_INPLACEOPS 0UL
#define Py_TPFLAGS_HAVE_VERSION_TAG 0UL
#define Py_TPFLAGS_SEQUENCE (1UL << 5)
#define Py_TPFLAGS_MAPPING (1UL << 6)
#define Py_TPFLAGS_HAVE_VECTORCALL (1UL << 11)
#define Py_TPFLAGS_METHOD_DESCRIPTOR (1UL << 17)
#define Py_TPFLAGS_LONG_SUBCLASS (1UL << 24)
#define Py_TPFLAGS_LIST_SUBCLASS (1UL << 25)
#define Py_TPFLAGS_TUPLE_SUBCLASS (1UL << 26)
#define Py_TPFLAGS_BYTES_SUBCLASS (1UL << 27)
#define Py_TPFLAGS_UNICODE_SUBCLASS (1UL << 28)
#define Py_TPFLAGS_DICT_SUBCLASS (1UL << 29)
#define Py_TPFLAGS_BASE_EXC_SUBCLASS (1UL << 30)
#define Py_TPFLAGS_TYPE_SUBCLASS (1UL << 31)
#define CO_OPTIMIZED 1
#define CO_NEWLOCALS 2
#define CO_VARARGS 4
#define CO_VARKEYWORDS 8
#define CO_GENERATOR 0x20
#define CO_COROUTINE 0x80
#define CO_ITERABLE_COROUTINE 0x100
#define CO_ASYNC_GENERATOR 0x200
#define Py_eval_input 258
#define Py_file_input 257
enum { Py_am_await = 77, Py_am_aiter, Py_am_anext, Py_am_send = 81, Py_tp_vectorcall = 82 };
extern PyTypeObject PyCFunction_Type, PyMethodDescr_Type, PyComplex_Type, PySet_Type, PyFrozenSet_Type, PyModule_Type, PyMemoryView_Type, PyProperty_Type, PySuper_Type, PyEnum_Type, PyRange_Type;
int PyType_HasFeature(PyTypeObject* t, unsigned long f); unsigned long PyType_GetFlags(PyTypeObject* t); void* PyType_GetSlot(PyTypeObject* t, int slot); void PyType_Modified(PyTypeObject* t); PyObject* PyType_GetName(PyTypeObject* t); PyObject* PyType_GetQualName(PyTypeObject* t);
PyObject* PyType_FromMetaclass(PyTypeObject* meta, PyObject* m, PyType_Spec* s, PyObject* bases);
#define PyType_IS_GC(t) PyType_HasFeature(t, Py_TPFLAGS_HAVE_GC)
#define PyType_CheckExact(o) (Py_TYPE(o) == &PyType_Type)
#define Py_SET_REFCNT(o, n) (_PyObject_CAST(o)->ob_refcnt = (n))
PyObject* PyObject_Vectorcall(PyObject* f, PyObject* const* a, size_t n, PyObject* names); PyObject* PyObject_VectorcallDict(PyObject* f, PyObject* const* a, size_t n, PyObject* k); PyObject* PyObject_VectorcallMethod(PyObject* name, PyObject* const* a, size_t n, PyObject* names); PyObject* PyVectorcall_Call(PyObject* f, PyObject* a, PyObject* k);
PyObject* PyObject_CallMethodObjArgs(PyObject* o, PyObject* name, ...); PyObject* PyObject_CallMethodNoArgs(PyObject* o, PyObject* name); PyObject* PyObject_CallMethodOneArg(PyObject* o, PyObject* name, PyObject* a);
int PyObject_HasAttr(PyObject* o, PyObject* n); int PyObject_HasAttrWithError(PyObject* o, PyObject* n); int PyObject_HasAttrStringWithError(PyObject* o, const char* n); int PyObject_GetOptionalAttr(PyObject* o, PyObject* n, PyObject** v); int PyObject_DelAttr(PyObject* o, PyObject* n); int PyObject_DelAttrString(PyObject* o, const char* n); int PyObject_GenericSetAttr(PyObject* o, PyObject* n, PyObject* v);
PyObject* PyObject_GenericGetDict(PyObject* o, void* c); int PyObject_GenericSetDict(PyObject* o, PyObject* v, void* c); int PyObject_IsSubclass(PyObject* a, PyObject* b); PyObject* PyObject_Dir(PyObject* o); PyObject* PyObject_Format(PyObject* o, PyObject* spec); PyObject* PyObject_Bytes(PyObject* o); PyObject* PyObject_ASCII(PyObject* o); int PyObject_DelItem(PyObject* o, PyObject* k); int PyObject_DelItemString(PyObject* o, const char* k); int PyObject_Not(PyObject* o);
PySendResult PyIter_Send(PyObject* it, PyObject* v, PyObject** r); int PyAIter_Check(PyObject* o); PyObject* PyObject_GetAIter(PyObject* o);
int PyCFunction_Check(PyObject* o); PyCFunction PyCFunction_GetFunction(PyObject* f); PyObject* PyCFunction_GetSelf(PyObject* f); int PyCFunction_GetFlags(PyObject* f); PyObject* PyCMethod_New(PyMethodDef* m, PyObject* self, PyObject* mod, PyTypeObject* c);
int PyMapping_Check(PyObject* o); Py_ssize_t PyMapping_Size(PyObject* o); PyObject* PyMapping_GetItemString(PyObject* o, const char* k); int PyMapping_GetOptionalItem(PyObject* o, PyObject* k, PyObject** v); int PyMapping_GetOptionalItemString(PyObject* o, const char* k, PyObject** v); int PySequence_SetItem(PyObject* o, Py_ssize_t i, PyObject* v); int PySequence_DelItem(PyObject* o, Py_ssize_t i); int PySequence_SetSlice(PyObject* o, Py_ssize_t a, Py_ssize_t b, PyObject* v); int PySequence_DelSlice(PyObject* o, Py_ssize_t a, Py_ssize_t b); PyObject* PySequence_Concat(PyObject* a, PyObject* b); PyObject* PySequence_InPlaceConcat(PyObject* a, PyObject* b); PyObject* PySequence_Repeat(PyObject* o, Py_ssize_t n); PyObject* PySequence_InPlaceRepeat(PyObject* o, Py_ssize_t n); Py_ssize_t PySequence_Index(PyObject* o, PyObject* v); Py_ssize_t PySequence_Count(PyObject* o, PyObject* v);
int PyList_Insert(PyObject* o, Py_ssize_t i, PyObject* v); PyObject* PyList_GetSlice(PyObject* o, Py_ssize_t a, Py_ssize_t b); int PyList_Extend(PyObject* o, PyObject* v); int PyList_Clear(PyObject* o); PyObject* PyTuple_GetSlice(PyObject* o, Py_ssize_t a, Py_ssize_t b); void PyDict_Clear(PyObject* d); int PyDict_Update(PyObject* d, PyObject* o); int PyDict_Merge(PyObject* d, PyObject* o, int over); PyObject* PyDict_SetDefault(PyObject* d, PyObject* k, PyObject* v); int PyDict_SetDefaultRef(PyObject* d, PyObject* k, PyObject* v, PyObject** r); int PyDict_Pop(PyObject* d, PyObject* k, PyObject** v); int PyDict_ContainsString(PyObject* d, const char* k); PyObject* PyDictProxy_New(PyObject* d);
int PySet_Check_(PyObject* o); int PyFrozenSet_Check_(PyObject* o); int PySet_Clear(PyObject* s); PyObject* PySet_Pop(PyObject* s); int PySet_Discard(PyObject* s, PyObject* x); PyObject* PySlice_New(PyObject* a, PyObject* b, PyObject* step); PyObject* PySeqIter_New(PyObject* o); PyObject* PyMemoryView_GetContiguous(PyObject* o, int kind, char order);
#define PySet_Check(o) PySet_Check_(_PyObject_CAST(o))
#define PySet_CheckExact(o) Py_IS_TYPE(o, &PySet_Type)
#define PyFrozenSet_Check(o) PyFrozenSet_Check_(_PyObject_CAST(o))
#define PyFrozenSet_CheckExact(o) Py_IS_TYPE(o, &PyFrozenSet_Type)
#define PyAnySet_Check(o) (PySet_Check(o) || PyFrozenSet_Check(o))
#define PyAnySet_CheckExact(o) (PySet_CheckExact(o) || PyFrozenSet_CheckExact(o))
#define PySet_GET_SIZE(o) PySet_Size(_PyObject_CAST(o))
#define PyDict_GET_SIZE(o) PyDict_Size(_PyObject_CAST(o))
#define PyByteArray_CheckExact(o) Py_IS_TYPE(o, &PyByteArray_Type)
#define PyComplex_CheckExact(o) Py_IS_TYPE(o, &PyComplex_Type)
#define PyComplex_Check(o) PyObject_TypeCheck(_PyObject_CAST(o), &PyComplex_Type)
PyObject* PyComplex_FromDoubles(double a, double b); double PyComplex_RealAsDouble(PyObject* o); double PyComplex_ImagAsDouble(PyObject* o);
#define X(n) PyObject* PyNumber_InPlace##n(PyObject* a, PyObject* b);
X(Add) X(Subtract) X(Multiply) X(FloorDivide) X(TrueDivide) X(Remainder) X(Lshift) X(Rshift) X(And) X(Or) X(Xor) X(MatrixMultiply)
#undef X
PyObject* PyNumber_MatrixMultiply(PyObject* a, PyObject* b); PyObject* PyNumber_Divmod(PyObject* a, PyObject* b); PyObject* PyNumber_Power(PyObject* a, PyObject* b, PyObject* m); PyObject* PyNumber_InPlacePower(PyObject* a, PyObject* b, PyObject* m); PyObject* PyFloat_FromString(PyObject* o); double PyOS_string_to_double(const char* s, char** end, PyObject* over); char* PyOS_double_to_string(double x, char code, int precision, int flags, int* kind);
#define Py_DTSF_SIGN 1
#define Py_DTSF_ADD_DOT_0 2
#define Py_DTSF_ALT 4
#define Py_DTST_FINITE 0
#define Py_DTST_INFINITE 1
#define Py_DTST_NAN 2
 PyObject* PyOS_FSPath(PyObject* o);
PyObject* PyBytes_FromFormat(const char* f, ...); int PyUnicode_Contains(PyObject* o, PyObject* x); Py_ssize_t PyUnicode_FindChar(PyObject* o, Py_UCS4 c, Py_ssize_t a, Py_ssize_t b, int way); Py_ssize_t PyUnicode_Find(PyObject* o, PyObject* x, Py_ssize_t a, Py_ssize_t b, int way); Py_ssize_t PyUnicode_Tailmatch(PyObject* o, PyObject* x, Py_ssize_t a, Py_ssize_t b, int way); Py_ssize_t PyUnicode_Count(PyObject* o, PyObject* x, Py_ssize_t a, Py_ssize_t b);
PyObject* PyUnicode_Format(PyObject* f, PyObject* a); PyObject* PyUnicode_FromOrdinal(int c); void PyUnicode_InternInPlace(PyObject** o); PyObject* PyUnicode_Split(PyObject* o, PyObject* sep, Py_ssize_t n); PyObject* PyUnicode_Splitlines(PyObject* o, int keep); PyObject* PyUnicode_Replace(PyObject* o, PyObject* a, PyObject* b, Py_ssize_t n); PyObject* PyUnicode_RichCompare(PyObject* a, PyObject* b, int op); int PyUnicode_EqualToUTF8(PyObject* o, const char* s); int PyUnicode_EqualToUTF8AndSize(PyObject* o, const char* s, Py_ssize_t n); void PyUnicode_Append(PyObject** a, PyObject* b);
PyObject* PyUnicode_DecodeUTF16(const char* s, Py_ssize_t n, const char* errors, int* order); PyObject* PyUnicode_DecodeUTF32(const char* s, Py_ssize_t n, const char* errors, int* order); PyObject* PyUnicode_FromEncodedObject(PyObject* o, const char* how, const char* errors);
#define PyUnicode_MAX_CHAR_VALUE(o) (PyUnicode_IS_ASCII(o) ? 0x7fu : PyUnicode_KIND(o) == 1 ? 0xffu : PyUnicode_KIND(o) == 2 ? 0xffffu : 0x10ffffu)
int PyArg_ValidateKeywordArguments(PyObject* k); int PyErr_WarnFormat(PyObject* t, Py_ssize_t level, const char* f, ...); int PyErr_WarnExplicit(PyObject* t, const char* text, const char* file, int line, const char* mod, PyObject* reg); void PyErr_NormalizeException(PyObject** t, PyObject** v, PyObject** tb); void PyErr_PrintEx(int keep); void PyErr_Display(PyObject* t, PyObject* v, PyObject* tb); void PyErr_FormatUnraisable(const char* f, ...);
void PyErr_GetExcInfo(PyObject** t, PyObject** v, PyObject** tb); void PyErr_SetExcInfo(PyObject* t, PyObject* v, PyObject* tb); PyObject* PyErr_GetHandledException(void); void PyErr_SetHandledException(PyObject* e); PyObject* PyErr_SetImportError(PyObject* text, PyObject* name, PyObject* path); int PyTraceBack_Check(PyObject* o); struct _frame; int PyTraceBack_Here(struct _frame* f); void Py_FatalError(const char* text);
int PyExceptionClass_Check_(PyObject* o); int PyExceptionInstance_Check_(PyObject* o); PyObject* PyException_GetTraceback(PyObject* e); int PyException_SetTraceback(PyObject* e, PyObject* tb); PyObject* PyException_GetCause(PyObject* e); void PyException_SetCause(PyObject* e, PyObject* c); PyObject* PyException_GetContext(PyObject* e); void PyException_SetContext(PyObject* e, PyObject* c); PyObject* PyException_GetArgs(PyObject* e);
#define PyExceptionClass_Check(o) PyExceptionClass_Check_(_PyObject_CAST(o))
#define PyExceptionInstance_Check(o) PyExceptionInstance_Check_(_PyObject_CAST(o))
#define PyExceptionInstance_Class(o) ((PyObject*)Py_TYPE(o))
PyObject* PyEval_GetBuiltins(void); PyObject* PyEval_EvalCode(PyObject* c, PyObject* g, PyObject* l); PyObject* Py_CompileString(const char* s, const char* file, int start); int Py_EnterRecursiveCall(const char* where); void Py_LeaveRecursiveCall(void); PyObject* PyThreadState_GetDict(void); PyThreadState* PyThreadState_GetUnchecked(void); PyInterpreterState* PyInterpreterState_Get(void); int64_t PyInterpreterState_GetID(PyInterpreterState* i); int _PyEval_SliceIndex(PyObject* o, Py_ssize_t* i);
PyObject* PyImport_AddModule(const char* name); PyObject* PyImport_AddModuleRef(const char* name); PyObject* PyImport_GetModule(PyObject* name); PyObject* PyImport_GetModuleDict(void); PyObject* PyImport_Import(PyObject* name); PyObject* PyImport_ImportModuleLevelObject(PyObject* name, PyObject* g, PyObject* l, PyObject* from, int level); PyObject* PyImport_ImportModuleLevel(const char* name, PyObject* g, PyObject* l, PyObject* from, int level); PyObject* PyModule_NewObject(PyObject* name); PyObject* PyModule_New(const char* name); const char* PyModule_GetName(PyObject* m); PyObject* PyModule_GetNameObject(PyObject* m); int PyModule_SetDocString(PyObject* m, const char* s); int PyModule_AddFunctions(PyObject* m, PyMethodDef* f); int PyState_AddModule(PyObject* m, PyModuleDef* d);
PyObject* PyDescr_NewMethod(PyTypeObject* t, PyMethodDef* m); PyObject* PyDescr_NewClassMethod(PyTypeObject* t, PyMethodDef* m); PyObject* PyMethod_New(PyObject* f, PyObject* self); PyObject* PyStaticMethod_New(PyObject* f); PyObject* PyClassMethod_New(PyObject* f); PyObject* PyWeakref_NewRef(PyObject* o, PyObject* call); PyObject* PyWeakref_NewProxy(PyObject* o, PyObject* call); int PyWeakref_GetRef(PyObject* r, PyObject** o);
#define PyGILState_Check() 1
#define Py_IsInitialized() 1
#define Py_IsFinalizing() 0
int PyGC_Enable(void); int PyGC_Disable(void); int PyGC_IsEnabled(void); Py_ssize_t PyGC_Collect(void); int PyObject_GC_IsTracked(PyObject* o); int PyObject_GC_IsFinalized(PyObject* o); int PyObject_CallFinalizerFromDealloc(PyObject* o); void* PyObject_GetTypeData(PyObject* o, PyTypeObject* t);
const char* Viper_EmbeddedFile(const char* path, size_t* n);      /* a data file of a package that is in the program, or NULL; it needs no lock */
extern int Py_OptimizeFlag; extern const unsigned long Py_Version; const char* Py_GetVersion(void);
/* What the Argument Clinic of Python writes into modules */
typedef struct _PyArg_Parser { const char* format; const char* const* keywords; const char *fname, *custom_msg; int pos, min, max, initialized; PyObject* kwtuple; struct _PyArg_Parser* next; } _PyArg_Parser;
void _PyArg_BadArgument(const char* name, const char* what, const char* expected, PyObject* given); int _PyArg_CheckPositional(const char* name, Py_ssize_t n, Py_ssize_t least, Py_ssize_t most); PyObject* _PyNumber_Index(PyObject* o);
PyObject* const* _PyArg_UnpackKeywords(PyObject* const* args, Py_ssize_t n, PyObject* kw, PyObject* names, struct _PyArg_Parser* p, int least, int most, int least_kw, PyObject** to);
PyObject** Viper_TupleItems(PyObject* t);      /* good while the arguments of a call are read */
typedef struct { PyObject** ob_item; } Viper_Tuple; static inline Viper_Tuple Viper_TupleOf(PyObject* t) { Viper_Tuple v; v.ob_item = Viper_TupleItems(t); return v; }
#define _PyTuple_CAST(o) (&(Viper_Tuple[1]){Viper_TupleOf(_PyObject_CAST(o))}[0])
#define Py_ARRAY_LENGTH(a) ((Py_ssize_t)(sizeof(a) / sizeof((a)[0])))
#define Py_CONSTANT_EMPTY_BYTES 8
#define Py_GetConstant(n) ((n) == Py_CONSTANT_EMPTY_BYTES ? PyBytes_FromStringAndSize("", 0) : (PyErr_SetString(PyExc_SystemError, "this constant is not supported by Viper"), (PyObject*)NULL))
static inline int PyModule_Add(PyObject* m, const char* n, PyObject* v) { int r = PyModule_AddObjectRef(m, n, v); Py_XDECREF(v); return r; }
// Of Python 3.15, that pythoncapi_compat.h gives to the older ones (Pillow 13.1)
typedef struct { PyObject* obj; } PyBytesWriter;
static inline PyBytesWriter* PyBytesWriter_Create(Py_ssize_t n) {
    if (n < 0) { PyErr_SetString(PyExc_ValueError, "size must be >= 0"); return NULL; }
    PyObject* o = PyBytes_FromStringAndSize(NULL, n); if (!o) return NULL;
    PyBytesWriter* w = (PyBytesWriter*)PyMem_Malloc(sizeof(PyBytesWriter)); if (!w) { Py_DECREF(o); PyErr_NoMemory(); return NULL; }
    w->obj = o; return w;
}
static inline void PyBytesWriter_Discard(PyBytesWriter* w) { if (w) { Py_XDECREF(w->obj); PyMem_Free(w); } }
static inline void* PyBytesWriter_GetData(PyBytesWriter* w) { return PyBytes_AS_STRING(w->obj); }
static inline Py_ssize_t PyBytesWriter_GetSize(PyBytesWriter* w) { return PyBytes_GET_SIZE(w->obj); }
static inline int PyBytesWriter_Resize(PyBytesWriter* w, Py_ssize_t n) { if (n < 0) { PyErr_SetString(PyExc_ValueError, "size must be >= 0"); return -1; } return _PyBytes_Resize(&w->obj, n); }
static inline int PyBytesWriter_Grow(PyBytesWriter* w, Py_ssize_t n) {
    Py_ssize_t had = PyBytesWriter_GetSize(w); if (n < 0 && had + n < 0) { PyErr_SetString(PyExc_ValueError, "invalid size"); return -1; }
    if (n > PY_SSIZE_T_MAX - had) { PyErr_NoMemory(); return -1; } return _PyBytes_Resize(&w->obj, had + n);
}
static inline void* PyBytesWriter_GrowAndUpdatePointer(PyBytesWriter* w, Py_ssize_t n, void* at) { Py_ssize_t o = (char*)at - (char*)PyBytesWriter_GetData(w); return PyBytesWriter_Grow(w, n) < 0 ? NULL : (char*)PyBytesWriter_GetData(w) + o; }
static inline int PyBytesWriter_WriteBytes(PyBytesWriter* w, const void* s, Py_ssize_t n) { Py_ssize_t had = PyBytesWriter_GetSize(w); if (n < 0) n = (Py_ssize_t)strlen((const char*)s); if (PyBytesWriter_Grow(w, n) < 0) return -1; memcpy((char*)PyBytesWriter_GetData(w) + had, s, (size_t)n); return 0; }
static inline PyObject* PyBytesWriter_FinishWithSize(PyBytesWriter* w, Py_ssize_t n) { PyObject* r = NULL; if (PyBytesWriter_Resize(w, n) == 0) { r = w->obj; w->obj = NULL; } PyBytesWriter_Discard(w); return r; }
static inline PyObject* PyBytesWriter_Finish(PyBytesWriter* w) { return PyBytesWriter_FinishWithSize(w, PyBytesWriter_GetSize(w)); }
static inline PyObject* PyBytesWriter_FinishWithPointer(PyBytesWriter* w, void* end) {
    Py_ssize_t n = (char*)end - (char*)PyBytesWriter_GetData(w); if (n < 0 || n > PyBytesWriter_GetSize(w)) { PyBytesWriter_Discard(w); PyErr_SetString(PyExc_ValueError, "invalid end pointer"); return NULL; }
    return PyBytesWriter_FinishWithSize(w, n);
}
// Pillow 12 makes one only to pass its encoding, that is not known yet, to PyArg_ParseTupleAndKeywords
typedef struct { wchar_t* filesystem_encoding; } PyConfig;
static inline void PyConfig_InitPythonConfig(PyConfig* c) { c->filesystem_encoding = 0; }
static inline void PyConfig_Clear(PyConfig* c) { (void)c; }
#ifdef __cplusplus
}
#endif
#endif
