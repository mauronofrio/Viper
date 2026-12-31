/* httptools.parser.url_parser: what the package writes in Cython, between http-parser (compiled from its own sources) and Python. */
#include <Python.h>
#include "http_parser.h"

typedef struct { PyObject_HEAD PyObject *schema, *host, *port, *path, *query, *fragment, *userinfo; } URL;
static PyObject* URLError;
static void dealloc(PyObject* self) { PyObject** f = &((URL*)self)->schema; for (int i = 0; i < 7; ++i) Py_XDECREF(f[i]); Py_TYPE(self)->tp_free(self); }
static PyObject* new_url(PyTypeObject* type, PyObject* args, PyObject* kw) {
    static char* words[] = {"schema", "host", "port", "path", "query", "fragment", "userinfo", NULL}; PyObject* v[7];
    if (!PyArg_ParseTupleAndKeywords(args, kw, "OOOOOOO", words, v, v + 1, v + 2, v + 3, v + 4, v + 5, v + 6)) return NULL;
    for (int i = 0; i < 7; ++i) if (i != 2 && v[i] != Py_None && !PyBytes_CheckExact(v[i])) return PyErr_Format(PyExc_TypeError, "Argument '%s' has incorrect type (expected bytes, got %s)", words[i], Py_TYPE(v[i])->tp_name);
    PyObject* o = type->tp_alloc(type, 0); if (!o) return NULL;
    for (int i = 0; i < 7; ++i) (&((URL*)o)->schema)[i] = Py_NewRef(v[i]);
    return o;
}
static PyObject* repr(PyObject* self) {
    URL* u = (URL*)self;
    return PyUnicode_FromFormat("<URL schema: %R, host: %R, port: %R, path: %R, query: %R, fragment: %R, userinfo: %R>", u->schema, u->host, u->port, u->path, u->query, u->fragment, u->userinfo);
}
static PyObject* field(PyObject* self, void* at) { return Py_NewRef(*(PyObject**)((char*)self + (size_t)at)); }
#define FIELD(X) {#X, field, NULL, NULL, (void*)offsetof(URL, X)}
static PyGetSetDef members[] = {FIELD(schema), FIELD(host), FIELD(port), FIELD(path), FIELD(query), FIELD(fragment), FIELD(userinfo), {NULL}};
static PyTypeObject Type = {PyVarObject_HEAD_INIT(NULL, 0) .tp_name = "httptools.parser.url_parser.URL", .tp_basicsize = sizeof(URL), .tp_dealloc = dealloc, .tp_repr = repr,
    .tp_flags = Py_TPFLAGS_DEFAULT | Py_TPFLAGS_BASETYPE, .tp_getset = members, .tp_new = new_url};

static PyObject* parse_url(PyObject* m, PyObject* args, PyObject* kw) {
    static char* words[] = {"url", NULL}; PyObject *url, *r = NULL; Py_buffer b; struct http_parser_url u;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "O", words, &url)) return NULL;
    if (PyObject_GetBuffer(url, &b, PyBUF_SIMPLE) < 0) return NULL;
    http_parser_url_init(&u);
    if (b.len > 65535) PyErr_Format(URLError, "url is too long: url length of %zd bytes exceeds the maximum of 65535 bytes", b.len);
    else if (http_parser_parse_url((const char*)b.buf, (size_t)b.len, 0, &u)) PyErr_Format(URLError, "invalid url %R", url);
    else if ((r = Type.tp_alloc(&Type, 0))) {
        static const int part[7] = {UF_SCHEMA, UF_HOST, UF_PORT, UF_PATH, UF_QUERY, UF_FRAGMENT, UF_USERINFO};
        for (int i = 0; i < 7; ++i) {
            PyObject* v = !(u.field_set & (1 << part[i])) ? Py_NewRef(Py_None) : part[i] == UF_PORT ? PyLong_FromLong(u.port)
                : PyBytes_FromStringAndSize((const char*)b.buf + u.field_data[part[i]].off, u.field_data[part[i]].len);
            if (!v) { Py_CLEAR(r); break; }
            (&((URL*)r)->schema)[i] = v;
        }
    }
    PyBuffer_Release(&b); return r;
}
static PyMethodDef functions[] = {{"parse_url", (PyCFunction)(void*)parse_url, METH_VARARGS | METH_KEYWORDS, NULL}, {NULL}};
static struct PyModuleDef def = {PyModuleDef_HEAD_INIT, "url_parser", NULL, -1, functions};

PyMODINIT_FUNC PyInit_url_parser(void) {
    PyObject *errors = PyImport_ImportModule("httptools.parser.errors"), *m; if (!errors) return NULL;
    URLError = PyObject_GetAttrString(errors, "HttpParserInvalidURLError"); Py_DECREF(errors);
    if (!URLError || !(m = PyModule_Create(&def)) || PyModule_AddType(m, &Type) < 0) return NULL;
    PyModule_AddObject(m, "__all__", Py_BuildValue("(s)", "parse_url"));
    return m;
}
