/* The dates of Python for C modules, as much of datetime.h as Viper offers. */
#ifndef DATETIME_H
#define DATETIME_H
#include "Python.h"
static PyObject* PyDateTime_Class;
#define PyDateTime_IMPORT do { PyObject* m_ = PyImport_ImportModule("datetime"); if (m_) { PyDateTime_Class = PyObject_GetAttrString(m_, "datetime"); Py_DECREF(m_); } } while (0)
#define PyDateTime_FromDateAndTime(y, m, d, h, min, s, us) PyObject_CallFunction(PyDateTime_Class, "iiiiiii", y, m, d, h, min, s, us)
#endif
