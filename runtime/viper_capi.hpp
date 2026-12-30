// Between the C API for modules of packages (ext_capi.cpp) and Viper's own code.
#pragma once
#include "viper_rt.hpp"
#include "capi/Python.h"
#undef unsupported
namespace vp::capi {
PyObject* box(const V& v);                         // a new reference
V value(PyObject* p);                              // the reference stays with who has it
V take(PyObject* p, const char* who);              // the result of a C function: raises what it has set
V load(const char* name, PyObject* (*init)());     // the module of a PyInit_ function
}
