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
#define Py_SIZE(o) (((PyVarObject*)(o))->ob_size)
#define Py_IS_TYPE(o, t) (Py_TYPE(o) == (t))
#define Py_SET_TYPE(o, t) (Py_TYPE(o) = (t))
#define Py_SET_SIZE(o, n) (Py_SIZE(o) = (n))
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
typedef struct { getbufferproc bf_getbuffer; releasebufferproc bf_releasebuffer; } PyBufferProcs;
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
#define Py_TPFLAGS_BASETYPE (1UL << 10)
#define Py_TPFLAGS_HAVE_GC (1UL << 14)
#define _PyCFunction_CAST(f) ((PyCFunction)(void (*)(void))(f))
struct _typeobject {
    PyVarObject ob_base; const char* tp_name; Py_ssize_t tp_basicsize, tp_itemsize; destructor tp_dealloc; Py_ssize_t tp_vectorcall_offset; getattrfunc tp_getattr; setattrfunc tp_setattr; void* tp_as_async; reprfunc tp_repr;
    void* tp_as_number; PySequenceMethods* tp_as_sequence; PyMappingMethods* tp_as_mapping; hashfunc tp_hash; ternaryfunc tp_call; reprfunc tp_str; getattrofunc tp_getattro; setattrofunc tp_setattro; PyBufferProcs* tp_as_buffer;
    unsigned long tp_flags; const char* tp_doc; traverseproc tp_traverse; inquiry tp_clear; richcmpfunc tp_richcompare; Py_ssize_t tp_weaklistoffset; getiterfunc tp_iter; iternextfunc tp_iternext;
    PyMethodDef* tp_methods; PyMemberDef* tp_members; PyGetSetDef* tp_getset; PyTypeObject* tp_base; PyObject* tp_dict; descrgetfunc tp_descr_get; descrsetfunc tp_descr_set; Py_ssize_t tp_dictoffset; initproc tp_init; allocfunc tp_alloc; newfunc tp_new; freefunc tp_free;
    inquiry tp_is_gc; PyObject *tp_bases, *tp_mro, *tp_cache; void* tp_subclasses; PyObject* tp_weaklist; destructor tp_del; unsigned int tp_version_tag; destructor tp_finalize; void* tp_vectorcall;
};
extern PyTypeObject PyType_Type, PyBaseObject_Type, PyLong_Type, PyBool_Type, PyFloat_Type, PyUnicode_Type, PyBytes_Type, PyByteArray_Type, PyTuple_Type, PyList_Type, PyDict_Type, PySlice_Type, PyCapsule_Type;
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
#define PyMem_Malloc(n) malloc((n) ? (n) : 1)
#define PyMem_Calloc(n, k) calloc((n) ? (n) : 1, (k) ? (k) : 1)
#define PyMem_Realloc(p, n) realloc(p, (n) ? (n) : 1)
#define PyMem_Free free
#define PyMem_Del free
#define PyMem_FREE free
#define PyMem_MALLOC PyMem_Malloc
#define PyMem_RawMalloc PyMem_Malloc
#define PyMem_RawFree free
#define PyMem_New(T, n) ((size_t)(n) > PY_SSIZE_T_MAX / sizeof(T) ? NULL : (T*)PyMem_Malloc((n) * sizeof(T)))
#define PyMem_Resize(p, T, n) ((p) = (size_t)(n) > PY_SSIZE_T_MAX / sizeof(T) ? NULL : (T*)PyMem_Realloc(p, (n) * sizeof(T)))
#define PyObject_Malloc PyMem_Malloc
#define PyObject_Realloc PyMem_Realloc
#define PyObject_Free free

/* ---- modules ---- */
struct PyModuleDef; typedef struct PyModuleDef_Base { PyObject ob_base; } PyModuleDef_Base;
#define PyModuleDef_HEAD_INIT {{1, NULL, 0, 0}}
typedef struct { int slot; void* value; } PyModuleDef_Slot;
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
#define PyModule_AddIntMacro(m, c) PyModule_AddIntConstant(m, #c, c)
PyObject* PyImport_ImportModule(const char* name);

/* ---- errors ---- */
#define X(n) extern PyObject* PyExc_##n;
#define VIPER_EXCEPTIONS X(BaseException) X(Exception) X(ArithmeticError) X(AssertionError) X(AttributeError) X(BufferError) X(EOFError) X(FileNotFoundError) X(ImportError) X(IndexError) X(KeyError) X(KeyboardInterrupt) X(LookupError) X(MemoryError) \
    X(NotImplementedError) X(OSError) X(OverflowError) X(RecursionError) X(RuntimeError) X(StopIteration) X(SyntaxError) X(SystemError) X(TimeoutError) X(TypeError) X(UnicodeError) X(ValueError) X(ZeroDivisionError) X(Warning) X(UserWarning) X(DeprecationWarning) X(RuntimeWarning)
VIPER_EXCEPTIONS
#undef X
#define PyExc_IOError PyExc_OSError
void PyErr_SetString(PyObject* t, const char* s); void PyErr_SetObject(PyObject* t, PyObject* v); void PyErr_SetNone(PyObject* t); PyObject* PyErr_Format(PyObject* t, const char* f, ...); PyObject* PyErr_FormatV(PyObject* t, const char* f, va_list a);
PyObject* PyErr_Occurred(void); void PyErr_Clear(void); int PyErr_ExceptionMatches(PyObject* t); int PyErr_GivenExceptionMatches(PyObject* e, PyObject* t); PyObject* PyErr_NoMemory(void); PyObject* PyErr_SetFromErrno(PyObject* t); void PyErr_Print(void); void PyErr_WriteUnraisable(PyObject* o);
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
#define PyLong_AS_LONG PyLong_AsLong
PyObject* PyFloat_FromDouble(double x); double PyFloat_AsDouble(PyObject* o);
#define PyFloat_AS_DOUBLE PyFloat_AsDouble
int PyNumber_Check(PyObject* o); int PyIndex_Check(PyObject* o); Py_ssize_t PyNumber_AsSsize_t(PyObject* o, PyObject* exc); PyObject* PyNumber_Index(PyObject* o); PyObject* PyNumber_Long(PyObject* o); PyObject* PyNumber_Float(PyObject* o);

/* ---- text and bytes ---- */
PyObject* PyUnicode_FromString(const char* s); PyObject* PyUnicode_FromStringAndSize(const char* s, Py_ssize_t n); PyObject* PyUnicode_FromFormat(const char* f, ...); PyObject* PyUnicode_FromFormatV(const char* f, va_list a); PyObject* PyUnicode_FromWideChar(const wchar_t* w, Py_ssize_t n); PyObject* PyUnicode_InternFromString(const char* s);
PyObject* PyUnicode_DecodeASCII(const char* s, Py_ssize_t n, const char* errors); PyObject* PyUnicode_DecodeUTF8(const char* s, Py_ssize_t n, const char* errors); PyObject* PyUnicode_DecodeLatin1(const char* s, Py_ssize_t n, const char* errors); PyObject* PyUnicode_AsLatin1String(PyObject* o); PyObject* PyUnicode_AsUTF8String(PyObject* o); PyObject* PyUnicode_AsASCIIString(PyObject* o);
const char* PyUnicode_AsUTF8(PyObject* o); const char* PyUnicode_AsUTF8AndSize(PyObject* o, Py_ssize_t* n); Py_UCS4* PyUnicode_AsUCS4Copy(PyObject* o); Py_ssize_t PyUnicode_GetLength(PyObject* o); Py_UCS4 PyUnicode_ReadChar(PyObject* o, Py_ssize_t i); int PyUnicode_FSConverter(PyObject* o, void* to); PyObject* PyUnicode_DecodeFSDefault(const char* s); int PyUnicode_CompareWithASCIIString(PyObject* o, const char* s);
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
PyObject* PyUnicode_New(Py_ssize_t n, Py_UCS4 widest);       /* the empty string only: strings cannot be filled in */
PyObject* PyUnicode_FromKindAndData(int kind, const void* data, Py_ssize_t n); PyObject* PyUnicode_Substring(PyObject* o, Py_ssize_t a, Py_ssize_t b); PyObject* PyUnicode_Join(PyObject* sep, PyObject* items); PyObject* PyUnicode_Concat(PyObject* a, PyObject* b); PyObject* PyUnicode_FromObject(PyObject* o);
PyObject* PyLong_FromString(const char* s, char** end, int base); PyObject* PyLong_FromUnicodeObject(PyObject* o, int base); PyObject* PyBytes_FromObject(PyObject* o);
#define Py_MEMCPY memcpy
PyObject* PyBytes_FromStringAndSize(const char* s, Py_ssize_t n); PyObject* PyBytes_FromString(const char* s); char* PyBytes_AsString(PyObject* o); int PyBytes_AsStringAndSize(PyObject* o, char** s, Py_ssize_t* n); Py_ssize_t PyBytes_Size(PyObject* o); int _PyBytes_Resize(PyObject** o, Py_ssize_t n);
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
PyObject* PyCapsule_New(void* p, const char* name, PyCapsule_Destructor d); void* PyCapsule_GetPointer(PyObject* o, const char* name); int PyCapsule_IsValid(PyObject* o, const char* name); int PyCapsule_SetContext(PyObject* o, void* c); void* PyCapsule_GetContext(PyObject* o); const char* PyCapsule_GetName(PyObject* o);
#define PyCapsule_CheckExact(o) Py_IS_TYPE(o, &PyCapsule_Type)

/* ---- arguments ---- */
int PyArg_ParseTuple(PyObject* a, const char* format, ...); int PyArg_VaParse(PyObject* a, const char* format, va_list v); int PyArg_ParseTupleAndKeywords(PyObject* a, PyObject* k, const char* format, char* const* names, ...); int PyArg_Parse(PyObject* a, const char* format, ...); int PyArg_UnpackTuple(PyObject* a, const char* name, Py_ssize_t least, Py_ssize_t most, ...);
PyObject* Py_BuildValue(const char* format, ...); PyObject* Py_VaBuildValue(const char* format, va_list v);

/* ---- threads: SaveThread gives the lock of the runtime away, RestoreThread takes it back ---- */
typedef struct _ts PyThreadState; typedef int PyGILState_STATE; typedef struct { char unused; } PyMutex;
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
#define PyMutex_Lock(m) ((void)(m))
#define PyMutex_Unlock(m) ((void)(m))
#define Py_BEGIN_CRITICAL_SECTION(o) {
#define Py_END_CRITICAL_SECTION() }
#define Py_BEGIN_CRITICAL_SECTION2(a, b) {
#define Py_END_CRITICAL_SECTION2() }
#define PyFPE_START_PROTECT(e, v)
#define PyFPE_END_PROTECT(v)
// Pillow 12 makes one only to pass its encoding, that is not known yet, to PyArg_ParseTupleAndKeywords
typedef struct { wchar_t* filesystem_encoding; } PyConfig;
static inline void PyConfig_InitPythonConfig(PyConfig* c) { c->filesystem_encoding = 0; }
static inline void PyConfig_Clear(PyConfig* c) { (void)c; }
#ifdef __cplusplus
}
#endif
#endif
