/* httptools.parser.parser: what the package writes in Cython, between llhttp (compiled from its own sources) and Python. */
#include <Python.h>
#include <structmember.h>
#include "llhttp.h"

enum { ON_BEGIN, ON_URL, ON_STATUS, ON_HEADER, ON_HEADERS, ON_BODY, ON_COMPLETE, ON_CHUNK, ON_CHUNK_END, N_CALLS };
static const char* const names[N_CALLS] = {"on_message_begin", "on_url", "on_status", "on_header", "on_headers_complete", "on_body", "on_message_complete", "on_chunk_header", "on_chunk_complete"};
typedef struct { PyObject_HEAD llhttp_t parser; llhttp_settings_t settings; PyObject *call[N_CALLS], *name, *value, *error; } Parser;
static PyObject *Error, *CallbackError, *StatusError, *MethodError, *URLError, *Upgrade;

/* The exception of a callback waits for the end of llhttp_execute */
static int failed(Parser* p) { PyObject* e = PyErr_GetRaisedException(); Py_XSETREF(p->error, e); return -1; }
static int failed_at(llhttp_t* h, const char* why) { failed((Parser*)h->data); llhttp_set_error_reason(h, why); return HPE_USER; }
static int call0(Parser* p, int which) {
    if (!p->call[which]) return 0;
    PyObject* r = PyObject_CallNoArgs(p->call[which]);
    if (!r) return -1;
    Py_DECREF(r); return 0;
}
static int give(Parser* p, int which, const char* at, size_t n) {
    PyObject* b = PyBytes_FromStringAndSize(at, (Py_ssize_t)n); if (!b) return -1;
    PyObject* r = PyObject_CallOneArg(p->call[which], b); Py_DECREF(b);
    if (!r) return -1;
    Py_DECREF(r); return 0;
}
static int header_done(Parser* p) {
    if (!p->value) return 0;
    PyObject *k = p->name, *v = p->value, *r; p->name = p->value = NULL;
    if (!p->call[ON_HEADER]) { Py_XDECREF(k); Py_DECREF(v); return 0; }
    r = PyObject_CallFunctionObjArgs(p->call[ON_HEADER], k ? k : Py_None, v, NULL);
    Py_XDECREF(k); Py_DECREF(v);
    if (!r) return -1;
    Py_DECREF(r); return 0;
}
static int more(PyObject** to, const char* at, size_t n) {
    Py_ssize_t had = *to ? PyBytes_GET_SIZE(*to) : 0; PyObject* b = PyBytes_FromStringAndSize(*to ? NULL : at, had + (Py_ssize_t)n); if (!b) return -1;
    if (*to) { memcpy(PyBytes_AS_STRING(b), PyBytes_AS_STRING(*to), (size_t)had); memcpy(PyBytes_AS_STRING(b) + had, at, n); }
    Py_XSETREF(*to, b); return 0;
}
#define SELF Parser* p = (Parser*)h->data
static int cb_begin(llhttp_t* h) { SELF; return call0(p, ON_BEGIN) ? failed(p) : 0; }
static int cb_complete(llhttp_t* h) { SELF; return call0(p, ON_COMPLETE) ? failed(p) : 0; }
static int cb_url(llhttp_t* h, const char* at, size_t n) { SELF; return give(p, ON_URL, at, n) ? failed_at(h, "`on_url` callback error") : 0; }
static int cb_status(llhttp_t* h, const char* at, size_t n) { SELF; return give(p, ON_STATUS, at, n) ? failed_at(h, "`on_status` callback error") : 0; }
static int cb_body(llhttp_t* h, const char* at, size_t n) { SELF; return give(p, ON_BODY, at, n) ? failed_at(h, "`on_body` callback error") : 0; }
static int cb_field(llhttp_t* h, const char* at, size_t n) { SELF; return header_done(p) || more(&p->name, at, n) ? failed_at(h, "`on_header_field` callback error") : 0; }
static int cb_value(llhttp_t* h, const char* at, size_t n) { SELF; return more(&p->value, at, n) ? failed_at(h, "`on_header_value` callback error") : 0; }
static int cb_headers(llhttp_t* h) { SELF; return header_done(p) || call0(p, ON_HEADERS) ? failed(p) : h->upgrade ? 1 : 0; }
static int cb_chunk(llhttp_t* h) {
    SELF;
    if (p->name || p->value) { PyErr_SetString(Error, "invalid headers state"); return failed(p); }
    return call0(p, ON_CHUNK) ? failed(p) : 0;
}
static int cb_chunk_end(llhttp_t* h) { SELF; return header_done(p) || call0(p, ON_CHUNK_END) ? failed(p) : 0; }

static int clear(PyObject* self) {
    Parser* p = (Parser*)self; int i;
    for (i = 0; i < N_CALLS; ++i) Py_CLEAR(p->call[i]);
    Py_CLEAR(p->name); Py_CLEAR(p->value); Py_CLEAR(p->error); return 0;
}
static int traverse(PyObject* self, visitproc visit, void* arg) {
    Parser* p = (Parser*)self; int i;
    for (i = 0; i < N_CALLS; ++i) Py_VISIT(p->call[i]);
    Py_VISIT(p->error); return 0;
}
static void dealloc(PyObject* self) { PyObject_GC_UnTrack(self); clear(self); Py_TYPE(self)->tp_free(self); }
static int start(PyObject* self, PyObject* args, PyObject* kw, llhttp_type_t mode) {
    static char* words[] = {"protocol", NULL}; Parser* p = (Parser*)self; PyObject* protocol; int i;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "O", words, &protocol)) return -1;
    clear(self);
    llhttp_settings_init(&p->settings); llhttp_init(&p->parser, mode, &p->settings); p->parser.data = p;
    for (i = 0; i < N_CALLS; ++i) {
        if (i == (mode == HTTP_REQUEST ? ON_STATUS : ON_URL)) continue;
        if (PyObject_GetOptionalAttrString(protocol, names[i], &p->call[i]) < 0) return -1;
        if (p->call[i] == Py_None) Py_CLEAR(p->call[i]);
    }
    llhttp_settings_t* s = &p->settings;
    if (p->call[ON_HEADER]) { s->on_header_field = cb_field; s->on_header_value = cb_value; }
    if (p->call[ON_BODY]) s->on_body = cb_body;
    if (p->call[ON_BEGIN]) s->on_message_begin = cb_begin;
    if (p->call[ON_COMPLETE]) s->on_message_complete = cb_complete;
    if (p->call[ON_URL]) s->on_url = cb_url;
    if (p->call[ON_STATUS]) s->on_status = cb_status;
    s->on_headers_complete = cb_headers; s->on_chunk_header = cb_chunk; s->on_chunk_complete = cb_chunk_end;
    return 0;
}
static int request_init(PyObject* self, PyObject* args, PyObject* kw) { return start(self, args, kw, HTTP_REQUEST); }
static int response_init(PyObject* self, PyObject* args, PyObject* kw) { return start(self, args, kw, HTTP_RESPONSE); }

static PyObject* lenient(PyObject* self, PyObject* args, PyObject* kw) {
    static char* words[] = {"lenient_headers", "lenient_chunked_length", "lenient_keep_alive", "lenient_transfer_encoding", "lenient_version", "lenient_data_after_close", "lenient_optional_lf_after_cr",
        "lenient_optional_cr_before_lf", "lenient_optional_crlf_after_chunk", "lenient_spaces_after_chunk_size", NULL};
    static void (*const set[])(llhttp_t*, int) = {llhttp_set_lenient_headers, llhttp_set_lenient_chunked_length, llhttp_set_lenient_keep_alive, llhttp_set_lenient_transfer_encoding, llhttp_set_lenient_version, llhttp_set_lenient_data_after_close,
        llhttp_set_lenient_optional_lf_after_cr, llhttp_set_lenient_optional_cr_before_lf, llhttp_set_lenient_optional_crlf_after_chunk, llhttp_set_lenient_spaces_after_chunk_size};
    PyObject* v[10] = {0}; int i;
    if (!PyArg_ParseTupleAndKeywords(args, kw, "|OOOOOOOOOO", words, v, v + 1, v + 2, v + 3, v + 4, v + 5, v + 6, v + 7, v + 8, v + 9)) return NULL;
    for (i = 0; i < 10; ++i) if (v[i] && v[i] != Py_None) {
        long on = PyLong_AsLong(v[i]); if (on == -1 && PyErr_Occurred()) return NULL;
        set[i](&((Parser*)self)->parser, (int)on);
    }
    Py_RETURN_NONE;
}
static PyObject* version(PyObject* self, PyObject* no) { llhttp_t* h = &((Parser*)self)->parser; return PyUnicode_FromFormat("%d.%d", (int)h->http_major, (int)h->http_minor); }
static PyObject* keep_alive(PyObject* self, PyObject* no) { return PyBool_FromLong(llhttp_should_keep_alive(&((Parser*)self)->parser)); }
static PyObject* upgrades(PyObject* self, PyObject* no) { return PyBool_FromLong(((Parser*)self)->parser.upgrade); }
static PyObject* method(PyObject* self, PyObject* no) { return PyBytes_FromString(llhttp_method_name((llhttp_method_t)((Parser*)self)->parser.method)); }
static PyObject* status(PyObject* self, PyObject* no) { return PyLong_FromLong(((Parser*)self)->parser.status_code); }
static PyObject* feed(PyObject* self, PyObject* data) {
    Parser* p = (Parser*)self; llhttp_t* h = &p->parser; Py_buffer b;
    if (!h->data) { PyErr_SetString(PyExc_RuntimeError, "the parser was not initialized"); return NULL; }
    if (PyObject_GetBuffer(data, &b, PyBUF_SIMPLE) < 0) return NULL;
    Py_INCREF(self);
    llhttp_errno_t err = llhttp_execute(h, (const char*)b.buf, (size_t)b.len); PyObject* r = NULL;
    if (h->upgrade == 1 && err == HPE_PAUSED_UPGRADE) {
        Py_ssize_t at = llhttp_get_error_pos(h) - (const char*)b.buf; llhttp_resume_after_upgrade(h);
        PyObject* n = PyLong_FromSsize_t(at); if (n) { PyErr_SetObject(Upgrade, n); Py_DECREF(n); }
    } else if (err == HPE_OK) r = Py_NewRef(Py_None);
    else {
        PyObject* cls = Error; int back = 0; const char* why = llhttp_get_error_reason(h);
        switch (h->error) {
            case HPE_CB_MESSAGE_BEGIN: case HPE_CB_HEADERS_COMPLETE: case HPE_CB_MESSAGE_COMPLETE: case HPE_CB_CHUNK_HEADER: case HPE_CB_CHUNK_COMPLETE: case HPE_USER: cls = CallbackError; back = 1; break;
            case HPE_INVALID_STATUS: cls = StatusError; break;
            case HPE_INVALID_METHOD: cls = MethodError; break;
            case HPE_INVALID_URL: cls = URLError; break;
        }
        PyObject* text = PyUnicode_DecodeLatin1(why ? why : "", why ? (Py_ssize_t)strlen(why) : 0, NULL);
        PyObject* e = text ? PyObject_CallOneArg(cls, text) : NULL; Py_XDECREF(text);
        if (e) {
            if (back && p->error) { PyObject_SetAttrString(e, "__context__", p->error); Py_CLEAR(p->error); }
            PyErr_SetObject(cls, e); Py_DECREF(e);
        }
    }
    PyBuffer_Release(&b); Py_DECREF(self); return r;
}

#define COMMON {"set_dangerous_leniencies", (PyCFunction)(void*)lenient, METH_VARARGS | METH_KEYWORDS, NULL}, {"get_http_version", version, METH_NOARGS, NULL}, {"should_keep_alive", keep_alive, METH_NOARGS, NULL}, \
    {"should_upgrade", upgrades, METH_NOARGS, NULL}, {"feed_data", feed, METH_O, NULL}
static PyMethodDef request_methods[] = {COMMON, {"get_method", method, METH_NOARGS, NULL}, {NULL}};
static PyMethodDef response_methods[] = {COMMON, {"get_status_code", status, METH_NOARGS, NULL}, {NULL}};
#define TYPE(NAME, INIT, METHODS) {PyVarObject_HEAD_INIT(NULL, 0) .tp_name = "httptools.parser.parser." NAME, .tp_basicsize = sizeof(Parser), .tp_dealloc = dealloc, .tp_traverse = traverse, .tp_clear = clear, \
    .tp_flags = Py_TPFLAGS_DEFAULT | Py_TPFLAGS_BASETYPE | Py_TPFLAGS_HAVE_GC, .tp_methods = METHODS, .tp_init = INIT, .tp_new = PyType_GenericNew}
static PyTypeObject Request = TYPE("HttpRequestParser", request_init, request_methods), Response = TYPE("HttpResponseParser", response_init, response_methods);
static struct PyModuleDef def = {PyModuleDef_HEAD_INIT, "parser", NULL, -1, NULL};

PyMODINIT_FUNC PyInit_parser(void) {
    PyObject *errors = PyImport_ImportModule("httptools.parser.errors"), *m; if (!errors) return NULL;
    const struct { PyObject** to; const char* name; } all[] = {{&Error, "HttpParserError"}, {&CallbackError, "HttpParserCallbackError"}, {&StatusError, "HttpParserInvalidStatusError"}, {&MethodError, "HttpParserInvalidMethodError"},
        {&URLError, "HttpParserInvalidURLError"}, {&Upgrade, "HttpParserUpgrade"}};
    for (int i = 0; i < 6; ++i) if (!(*all[i].to = PyObject_GetAttrString(errors, all[i].name))) return NULL;
    Py_DECREF(errors);
    if (!(m = PyModule_Create(&def)) || PyModule_AddType(m, &Request) < 0 || PyModule_AddType(m, &Response) < 0) return NULL;
    PyModule_AddObject(m, "__all__", Py_BuildValue("(ss)", "HttpRequestParser", "HttpResponseParser"));
    return m;
}
