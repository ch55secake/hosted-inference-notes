/* Bounded display codec. The independent Python specification is gutter.py. */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <stdint.h>
#include <string.h>

enum { LIMIT = 16 << 20, HEAD = 13 };

static PyObject *invalid(void) {
    PyErr_SetString(PyExc_ValueError, "invalid display or folded run");
    return NULL;
}

static void put(char *p, uint32_t n) {
    for (int j = 3; j >= 0; --j) { p[j] = (char)(n & 255u); n >>= 8; }
}

static uint32_t get(const char *p) {
    uint32_t n = 0;
    for (int i = 0; i < 4; ++i) n = (n << 8) | (unsigned char)p[i];
    return n;
}

/* Count canonical leading spaces followed by up to nine digits. */
static unsigned label(const char *p, size_t n) {
    if (n < 7) return 0;
    size_t k = 0;
    while (k < 5 && p[k] == ' ') ++k;
    if (p[k] < '1' || p[k] > '9') return 0;
    unsigned v = 0;
    while (k < n && k < 9 && p[k] >= '0' && p[k] <= '9')
        v = v * 10u + (unsigned)(p[k++] - '0');
    if (k >= n || p[k] != '\t' || k < 6 || (k > 6 && p[0] == ' ')) return 0;
    return v;
}

static size_t width(unsigned v) {
    return 7u + (v >= 1000000u) + (v >= 10000000u) + (v >= 100000000u);
}

static size_t gap(unsigned first, unsigned count) {
    size_t extra = 7u * (size_t)count;
    for (unsigned t = 1000000u; t <= 100000000u; t *= 10u) {
        if (first >= t) extra += count;
        else if (first + count > t) extra += first + count - t;
    }
    return extra;
}

static PyObject *fold(PyObject *self, PyObject *arg) {
    (void)self;
    if (!PyBytes_CheckExact(arg)) return invalid();
    const char *s = PyBytes_AS_STRING(arg);
    size_t n = (size_t)PyBytes_GET_SIZE(arg);
    if (!n || n >= LIMIT) return invalid();
    unsigned start = 0, first = 0, count = 0, m = 0, pos = 0, base = 0;
    for (size_t i = 0; i < n;) {
        const char *q = memchr(s+i, '\n', n-i);
        if (!q) break;
        unsigned v = label(s+i, (size_t)(q-(s+i)));
        if (!v) m = 0;
        else {
            if (!m || v != base+m) { m = 0; pos = (unsigned)i; base = v; }
            if (++m > count) { count = m; first = base; start = pos; }
        }
        i = (size_t)(q-s) + 1;
    }
    if (count < 4) {
        PyObject *buf = PyBytes_FromStringAndSize(NULL, (Py_ssize_t)n+1);
        if (!buf) return NULL;
        char *d = PyBytes_AS_STRING(buf);
        d[0] = 0; memcpy(d+1, s, n);
        return buf;
    }
    size_t out = n - gap(first,count) + HEAD;
    PyObject *buf = PyBytes_FromStringAndSize(NULL, (Py_ssize_t)out);
    if (!buf) return NULL;
    char *d = PyBytes_AS_STRING(buf);
    d[0] = 1; put(d+1, start); put(d+5, first); put(d+9, count);
    memcpy(d+HEAD, s, start);
    size_t i = start, j = start + HEAD;
    for (unsigned a = 0; a < count; ++a) {
        i += width(first+a);
        const char *q = memchr(s+i, '\n', n-i);
        size_t k = (size_t)(q-(s+i))+1;
        memcpy(d+j, s+i, k); i += k; j += k;
    }
    memcpy(d+j, s+i, n-i);
    return buf;
}

static PyObject *expand(PyObject *self, PyObject *arg) {
    (void)self;
    if (!PyBytes_CheckExact(arg)) return invalid();
    const char *s = PyBytes_AS_STRING(arg);
    size_t n = (size_t)PyBytes_GET_SIZE(arg);
    if (n < 2 || n > LIMIT) return invalid();
    if (!s[0]) return PyBytes_FromStringAndSize(s+1, (Py_ssize_t)n-1);
    if (n < HEAD || s[0] != 1) return invalid();
    unsigned start = get(s+1), first = get(s+5), count = get(s+9);
    s += HEAD; n -= HEAD;
    if (start > n || (start && s[start-1] != '\n') ||
        count < 4 || count > n-start || !first || first > 1000000000u-count)
        return invalid();
    size_t out = n + gap(first,count);
    if (out >= LIMIT) return invalid();
    PyObject *buf = PyBytes_FromStringAndSize(NULL, (Py_ssize_t)out);
    if (!buf) return NULL;
    char *d = PyBytes_AS_STRING(buf);
    memcpy(d,s,start);
    size_t i = start, j = start;
    for (unsigned a = 0; a < count; ++a) {
        const char *q = memchr(s+i, '\n', n-i);
        if (!q) { Py_DECREF(buf); return invalid(); }
        unsigned v = first+a;
        size_t w = width(v), z = w-1;
        memset(d+j, ' ', z);
        d[j+z] = '\t';
        do { d[j+(--z)] = (char)('0' + v%10); v /= 10; } while (v);
        j += w;
        size_t k = (size_t)(q-(s+i))+1;
        memcpy(d+j, s+i, k); i += k; j += k;
    }
    memcpy(d+j, s+i, n-i);
    return buf;
}

static PyMethodDef methods[] = {
    {"pack", fold, METH_O, "Pack a consecutive run."},
    {"unpack", expand, METH_O, "Restore the exact bytes."},
    {NULL, NULL, 0, NULL}
};
static struct PyModuleDef spec = {
    PyModuleDef_HEAD_INIT, "gutter_native", NULL, -1, methods,
    NULL, NULL, NULL, NULL
};
PyMODINIT_FUNC PyInit_gutter_native(void) { return PyModule_Create(&spec); }
