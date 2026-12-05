/* Python binding for quickxorhash.c: the pyquickxorhash.quickxorhash type. */

#include <Python.h>

#include "quickxorhash.h"


/* Same threshold as hashlib's HASHLIB_GIL_MINSIZE: the GIL is released while
 * hashing data of at least this many bytes. */
#define QXH_GIL_MINSIZE 2048


typedef struct {
    PyObject_HEAD
    PyMutex mutex;      /* protects qxh_ctx when the GIL is released or disabled */
    qxh qxh_ctx;
} QuickXorHashObject;


/* Same checks, order and messages as hashlib's GET_BUFFER_VIEW_OR_ERROR.
 * On success the caller owns the view and must call PyBuffer_Release(). */
static int
quickxorhash_get_buffer(PyObject *obj, Py_buffer *view)
{
    if (PyUnicode_Check(obj)) {
        PyErr_SetString(PyExc_TypeError, "Strings must be encoded before hashing");
        return -1;
    }
    if (!PyObject_CheckBuffer(obj)) {
        PyErr_SetString(PyExc_TypeError, "object supporting the buffer API required");
        return -1;
    }
    if (PyObject_GetBuffer(obj, view, PyBUF_SIMPLE) < 0) {
        return -1;
    }
    if (view->ndim > 1) {
        PyErr_SetString(PyExc_BufferError, "Buffer must be single dimension");
        PyBuffer_Release(view);
        return -1;
    }
    return 0;
}


/* The object is fully built here (there is no tp_init), so like hashlib's
 * hash objects it cannot be re-initialized after construction. */
static PyObject *
quickxorhash_new(PyTypeObject *type, PyObject *args, PyObject *kwds)
{
    static char *kwlist[] = {"data", NULL};
    PyObject *data = NULL;
    if (!PyArg_ParseTupleAndKeywords(args, kwds, "|O:quickxorhash", kwlist, &data)) {
        return NULL;
    }

    /* Zeroed only to avoid a compiler warning; used only when data != NULL. */
    Py_buffer view = {0};
    if (data != NULL && quickxorhash_get_buffer(data, &view) < 0) {
        return NULL;
    }

    QuickXorHashObject *self = (QuickXorHashObject *)type->tp_alloc(type, 0);
    if (self == NULL) {
        if (data != NULL) {
            PyBuffer_Release(&view);
        }
        return NULL;
    }
    qxh_init(&self->qxh_ctx);

    if (data != NULL) {
        if (view.len >= QXH_GIL_MINSIZE) {
            /* No lock needed: no other thread can see the object yet. */
            Py_BEGIN_ALLOW_THREADS
            qxh_update(&self->qxh_ctx, (const uint8_t *)view.buf, (size_t)view.len);
            Py_END_ALLOW_THREADS
        }
        else {
            qxh_update(&self->qxh_ctx, (const uint8_t *)view.buf, (size_t)view.len);
        }
        PyBuffer_Release(&view);
    }
    return (PyObject *)self;
}

/* The functions below take PyObject * and cast inside, so that they match the
 * slot and method types exactly and the tables need no function-pointer casts. */

static void
quickxorhash_dealloc(PyObject *op)
{
    Py_TYPE(op)->tp_free(op);
}

static PyObject *
quickxorhash_update(PyObject *op, PyObject *obj)
{
    QuickXorHashObject *self = (QuickXorHashObject *)op;
    Py_buffer view;
    if (quickxorhash_get_buffer(obj, &view) < 0) {
        return NULL;
    }
    if (view.len >= QXH_GIL_MINSIZE) {
        Py_BEGIN_ALLOW_THREADS
        PyMutex_Lock(&self->mutex);
        qxh_update(&self->qxh_ctx, (const uint8_t *)view.buf, (size_t)view.len);
        PyMutex_Unlock(&self->mutex);
        Py_END_ALLOW_THREADS
    }
    else {
        /* Still locked: another thread may be in the branch above without the GIL. */
        PyMutex_Lock(&self->mutex);
        qxh_update(&self->qxh_ctx, (const uint8_t *)view.buf, (size_t)view.len);
        PyMutex_Unlock(&self->mutex);
    }
    PyBuffer_Release(&view);
    Py_RETURN_NONE;
}

static PyObject *
quickxorhash_digest(PyObject *op, PyObject *Py_UNUSED(ignored))
{
    QuickXorHashObject *self = (QuickXorHashObject *)op;
    uint8_t digest[QXH_HASH_LEN];
    PyMutex_Lock(&self->mutex);
    qxh_final(&self->qxh_ctx, digest);
    PyMutex_Unlock(&self->mutex);
    PyObject *res = PyBytes_FromStringAndSize((const char *)digest, QXH_HASH_LEN);
    return res;
}

static const char HEX_DIGITS[] = "0123456789abcdef";
static void byte_to_hex(uint8_t byte, char *hex_out) {
    hex_out[0] = HEX_DIGITS[(byte >> 4) & 0x0F];
    hex_out[1] = HEX_DIGITS[byte & 0x0F];
}

static PyObject *
quickxorhash_hexdigest(PyObject *op, PyObject *Py_UNUSED(ignored))
{
    QuickXorHashObject *self = (QuickXorHashObject *)op;
    uint8_t digest[QXH_HASH_LEN];
    PyMutex_Lock(&self->mutex);
    qxh_final(&self->qxh_ctx, digest);
    PyMutex_Unlock(&self->mutex);
    char hex_digest[QXH_HASH_LEN * 2];
    for (int i = 0; i < QXH_HASH_LEN; ++i) {
        byte_to_hex(digest[i], &hex_digest[i * 2]);
    }
    return PyUnicode_FromStringAndSize(hex_digest, QXH_HASH_LEN * 2);
}

static PyObject *
quickxorhash_copy(PyObject *op, PyObject *Py_UNUSED(ignored))
{
    QuickXorHashObject *self = (QuickXorHashObject *)op;
    QuickXorHashObject *cpy_obj = (QuickXorHashObject *)Py_TYPE(op)->tp_alloc(Py_TYPE(op), 0);
    if (cpy_obj == NULL) {
        return NULL;
    }
    /* The copy's own mutex was zeroed (unlocked) by tp_alloc. */
    PyMutex_Lock(&self->mutex);
    cpy_obj->qxh_ctx = self->qxh_ctx;
    PyMutex_Unlock(&self->mutex);
    return (PyObject *)cpy_obj;
}

static PyMethodDef quickxorhash_methods[] = {
    /* The "name(...)\n--\n\n" prefix is what gives the method a __text_signature__. */
    {
        "update", quickxorhash_update, METH_O,
        "update($self, data, /)\n--\n\n"
        "Update this hash object's state with the provided bytes-like object.\n"
        "\n"
        "Repeated calls are equivalent to a single call with the concatenation\n"
        "of all the arguments: h.update(a); h.update(b) is equivalent to\n"
        "h.update(a + b). A str must be encoded to bytes first."
    },
    {
        "digest", quickxorhash_digest, METH_NOARGS,
        "digest($self, /)\n--\n\n"
        "Return the digest value as a bytes object.\n"
        "\n"
        "The result covers all the data hashed so far and is digest_size (20)\n"
        "bytes long. The hash object is not changed, so more data can be added\n"
        "with update() afterwards."
    },
    {
        "hexdigest", quickxorhash_hexdigest, METH_NOARGS,
        "hexdigest($self, /)\n--\n\n"
        "Return the digest value as a string of hexadecimal digits.\n"
        "\n"
        "Like digest(), but the result is a str of 40 lowercase hexadecimal\n"
        "digits."
    },
    {
        "copy", quickxorhash_copy, METH_NOARGS,
        "copy($self, /)\n--\n\n"
        "Return a copy of the hash object.\n"
        "\n"
        "The copy starts in the current state and is independent of the\n"
        "original. Use it to hash several inputs that share a common prefix."
    },
    {NULL}  /* Sentinel */
};

static PyObject *
quickxorhash_get_digest_size(PyObject *Py_UNUSED(op), void *Py_UNUSED(closure)) {
    // return 20
    return PyLong_FromLong(QXH_HASH_LEN);
}

static PyObject *
quickxorhash_get_block_size(PyObject *Py_UNUSED(op), void *Py_UNUSED(closure)) {
    // return 160: the XOR position repeats every QXH_WIDTH bytes
    return PyLong_FromLong(QXH_WIDTH);
}

static PyObject *
quickxorhash_get_name(PyObject *Py_UNUSED(op), void *Py_UNUSED(closure)) {
    // return 'quickxorhash'
    return PyUnicode_FromString("quickxorhash");
}

static PyGetSetDef quickxorhash_getsetters[] = {
    /* {name, getter, setter (NULL: read-only), doc, closure (unused)} */
    {
        "digest_size", quickxorhash_get_digest_size, NULL,
        "The size of the digest in bytes (20).", NULL
    },
    {
        "block_size", quickxorhash_get_block_size, NULL,
        "The internal block size of the hash algorithm in bytes (160).\n"
        "\n"
        "The position at which input bytes are XORed into the state repeats\n"
        "every 160 bytes, so the input is effectively processed as 160-byte\n"
        "blocks.", NULL
    },
    {
        "name", quickxorhash_get_name, NULL,
        "The canonical name of the hash algorithm ('quickxorhash').", NULL
    },
    {NULL}  /* Sentinel */
};

static PyTypeObject quickxorhash_type = {
    PyVarObject_HEAD_INIT(NULL, 0)
    .tp_name = "pyquickxorhash.quickxorhash",
    .tp_basicsize = sizeof(QuickXorHashObject),
    .tp_dealloc = quickxorhash_dealloc,
    /* No Py_TPFLAGS_BASETYPE: like hashlib's types, it cannot be subclassed. */
    .tp_flags = Py_TPFLAGS_DEFAULT,
    .tp_doc = "quickxorhash(data=b'')\n--\n\n"
              "Return a new QuickXorHash hash object; optionally initialized with data.\n"
              "\n"
              "data, if given, is hashed as if it had been passed to update().\n"
              "\n"
              "QuickXorHash is the non-cryptographic hash that OneDrive reports for\n"
              "the contents of a file. The object has the same interface as the hash\n"
              "objects in hashlib: pass bytes-like objects to update(), then read the\n"
              "result with digest() or hexdigest().\n"
              "\n"
              "The digest is 20 bytes long. Microsoft Graph returns it encoded as\n"
              "base64, so encode digest() the same way before comparing the two.",
    .tp_methods = quickxorhash_methods,
    .tp_getset = quickxorhash_getsetters,
    .tp_new = quickxorhash_new
};

static struct PyModuleDef quickxorhash_module = {
    PyModuleDef_HEAD_INIT,
    .m_name = "pyquickxorhash.pyquickxorhash_core",
    .m_doc = "C implementation of QuickXorHash, the file hash used by OneDrive.\n"
             "\n"
             "This is the extension module behind the pyquickxorhash package.\n"
             "Import quickxorhash from the package instead of from this module.",
    .m_size = -1    /* the module keeps its state in globals (the static type) */
};

PyMODINIT_FUNC PyInit_pyquickxorhash_core(void) {
    PyObject *m;
    if (PyType_Ready(&quickxorhash_type) < 0){
        return NULL;
    }
    m = PyModule_Create(&quickxorhash_module);
    if (m == NULL) {
        return NULL;
    }
#ifdef Py_GIL_DISABLED
    /* Every object locks its own state, so free-threaded Python can keep the
     * GIL disabled. Without this it turns the GIL back on at import. */
    if (PyUnstable_Module_SetGIL(m, Py_MOD_GIL_NOT_USED) < 0) {
        Py_DECREF(m);
        return NULL;
    }
#endif
    /* PyModule_AddObject steals the reference only on success. */
    Py_INCREF(&quickxorhash_type);
    if (PyModule_AddObject(m, "quickxorhash", (PyObject *)&quickxorhash_type) < 0) {
        Py_DECREF(&quickxorhash_type);
        Py_DECREF(m);
        return NULL;
    }
    return m;
}
