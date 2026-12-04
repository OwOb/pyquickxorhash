"""The hashlib-style interface: construction, methods, attributes and error handling."""

import array
import ctypes
import gc
import hashlib
import inspect
import pickle
import sys

import pytest

import pyquickxorhash
from pyquickxorhash import quickxorhash

DATA = b"The quick brown fox jumps over the lazy dog"

# ctypes exports this with two dimensions even when asked for a flat buffer.
# (A two-dimensional memoryview does not, so hashlib accepts that one.)
TWO_DIMENSIONAL = (ctypes.c_ubyte * 2 * 2)()

# Inputs that hashlib refuses, with the exception it raises for each.
REJECTED_INPUTS = [
    pytest.param("text", TypeError, id="str"),
    pytest.param(None, TypeError, id="None"),
    pytest.param(123, TypeError, id="int"),
    pytest.param([b"a"], TypeError, id="list"),
    pytest.param(memoryview(DATA)[::2], BufferError, id="non-contiguous"),
    pytest.param(TWO_DIMENSIONAL, BufferError, id="two-dimensional"),
]


# --- attributes ---------------------------------------------------------------

def test_attribute_values():
    h = quickxorhash()
    assert h.name == "quickxorhash"
    assert h.digest_size == 20
    assert h.block_size == 160


@pytest.mark.parametrize("attribute", ["name", "digest_size", "block_size"])
def test_attributes_are_read_only(attribute):
    with pytest.raises(AttributeError):
        setattr(quickxorhash(), attribute, 1)


def test_public_names():
    assert pyquickxorhash.__all__ == ["quickxorhash"]
    assert quickxorhash.__module__ == "pyquickxorhash"
    assert quickxorhash.__name__ == "quickxorhash"


def test_signatures():
    assert str(inspect.signature(quickxorhash)) == "(data=b'')"
    assert str(inspect.signature(quickxorhash.update)) == "(self, data, /)"
    for method in (quickxorhash.digest, quickxorhash.hexdigest, quickxorhash.copy):
        assert str(inspect.signature(method)) == "(self, /)"


# --- construction and update ----------------------------------------------------

def test_constructor_data_is_the_same_as_update():
    updated = quickxorhash()
    updated.update(DATA)
    assert quickxorhash(DATA).digest() == updated.digest()
    assert quickxorhash(data=DATA).digest() == updated.digest()


@pytest.mark.parametrize("kwargs", [{"string": DATA}, {"usedforsecurity": False}, {"other": 1}])
def test_constructor_accepts_only_data(kwargs):
    # hashlib's "string" and "usedforsecurity" parameters are deliberately not supported.
    with pytest.raises(TypeError):
        quickxorhash(**kwargs)
    with pytest.raises(TypeError):
        quickxorhash(DATA, DATA)


def test_update_returns_none():
    assert quickxorhash().update(DATA) is None


def test_update_takes_exactly_one_positional_argument():
    h = quickxorhash()
    with pytest.raises(TypeError):
        h.update()
    with pytest.raises(TypeError):
        h.update(DATA, DATA)
    with pytest.raises(TypeError):
        h.update(data=DATA)


# --- digest, hexdigest, copy -------------------------------------------------------

def test_digest_and_hexdigest_agree():
    h = quickxorhash(DATA)
    digest = h.digest()
    hexdigest = h.hexdigest()
    assert isinstance(digest, bytes) and len(digest) == h.digest_size
    assert isinstance(hexdigest, str) and len(hexdigest) == 2 * h.digest_size
    assert hexdigest == digest.hex()
    assert hexdigest == hexdigest.lower()


def test_digest_does_not_change_the_state():
    h = quickxorhash(DATA)
    assert h.digest() == h.digest()
    assert h.hexdigest() == h.hexdigest()
    h.update(DATA)
    assert h.digest() == quickxorhash(DATA + DATA).digest()


def test_copy_is_independent():
    original = quickxorhash(DATA)
    clone = original.copy()
    assert isinstance(clone, quickxorhash)
    assert clone.digest() == original.digest()

    clone.update(b"more")
    assert original.digest() == quickxorhash(DATA).digest()
    assert clone.digest() == quickxorhash(DATA + b"more").digest()

    original.update(b"other")
    assert clone.digest() == quickxorhash(DATA + b"more").digest()


def test_init_does_not_reset_the_object():
    # As with hashlib objects, the state is set up once, when the object is created.
    h = quickxorhash(DATA)
    before = h.digest()
    h.__init__(b"something else")
    h.__init__()
    assert h.digest() == before


# --- accepted and rejected input ------------------------------------------------------

@pytest.mark.parametrize(
    "make",
    [bytes, bytearray, memoryview, lambda data: array.array("B", data)],
    ids=["bytes", "bytearray", "memoryview", "array"],
)
def test_bytes_like_objects_are_accepted(make):
    expected = quickxorhash(DATA).digest()
    assert quickxorhash(make(DATA)).digest() == expected
    h = quickxorhash()
    h.update(make(DATA))
    assert h.digest() == expected


def test_buffers_are_hashed_as_raw_bytes():
    numbers = array.array("I", [1, 2, 3, 0xDEADBEEF])
    assert numbers.itemsize > 1
    assert quickxorhash(numbers).digest() == quickxorhash(numbers.tobytes()).digest()


@pytest.mark.parametrize(("value", "error"), REJECTED_INPUTS)
def test_invalid_input_is_rejected(value, error):
    with pytest.raises(error):
        quickxorhash(value)
    with pytest.raises(error):
        quickxorhash().update(value)


@pytest.mark.parametrize(("value", "error"), REJECTED_INPUTS)
def test_hashlib_rejects_the_same_input(value, error):
    # Keeps REJECTED_INPUTS honest: these are hashlib's own exception types.
    with pytest.raises(error):
        hashlib.sha256(value)


@pytest.mark.parametrize(
    ("value", "message"),
    [
        pytest.param("text", "Strings must be encoded before hashing", id="str"),
        pytest.param(123, "object supporting the buffer API required", id="int"),
        pytest.param(TWO_DIMENSIONAL, "Buffer must be single dimension", id="two-dimensional"),
    ],
)
def test_error_messages(value, message):
    # The wording is hashlib's (GET_BUFFER_VIEW_OR_ERROR in CPython's Modules/hashlib.h).
    for call in (quickxorhash, quickxorhash().update):
        with pytest.raises((TypeError, BufferError), match=f"^{message}$"):
            call(value)


def test_a_failed_update_leaves_the_state_alone():
    h = quickxorhash(DATA)
    with pytest.raises(TypeError):
        h.update("text")
    assert h.digest() == quickxorhash(DATA).digest()


# --- resources ---------------------------------------------------------------------------

# 5000 bytes is above the size at which the GIL is released, 10 bytes is below it.
@pytest.mark.parametrize("size", [10, 5000])
def test_input_buffer_is_released(size):
    data = bytearray(size)
    h = quickxorhash(data)
    h.update(data)
    data.append(0)      # raises BufferError if the buffer is still exported


@pytest.mark.skipif(not hasattr(sys, "getrefcount"), reason="needs sys.getrefcount")
def test_arguments_are_not_leaked():
    accepted = [bytes(5000), bytearray(10)]
    # The last one is rejected only after its buffer has been obtained.
    rejected = [str(len(DATA) * 1000), object(), (ctypes.c_ubyte * 2 * 2)()]
    arguments = accepted + rejected

    def exercise():
        for value in accepted:
            h = quickxorhash(value)
            h.update(value)
            h.copy().digest()
        for value in rejected:
            for call in (quickxorhash, quickxorhash().update):
                with pytest.raises((TypeError, BufferError)):
                    call(value)

    exercise()
    gc.collect()
    before = [sys.getrefcount(value) for value in arguments]
    for _ in range(100):
        exercise()
    gc.collect()
    assert [sys.getrefcount(value) for value in arguments] == before


# --- what the type does not allow -------------------------------------------------------------

def test_cannot_be_subclassed():
    with pytest.raises(TypeError):
        type("Subclass", (quickxorhash,), {})


def test_cannot_be_pickled():
    with pytest.raises(TypeError):
        pickle.dumps(quickxorhash(DATA))


def test_no_new_attributes():
    with pytest.raises(AttributeError):
        quickxorhash().extra = 1
    with pytest.raises(TypeError):
        quickxorhash.extra = 1


# --- use with hashlib -----------------------------------------------------------------------------

def test_works_with_hashlib_file_digest(tmp_path):
    data = bytes(range(256)) * 2000         # larger than file_digest's read buffer
    path = tmp_path / "data.bin"
    path.write_bytes(data)
    with path.open("rb") as file:
        result = hashlib.file_digest(file, quickxorhash)
    assert result.digest() == quickxorhash(data).digest()
