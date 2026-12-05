# pyquickxorhash

English | [繁體中文](https://github.com/OwOb/pyquickxorhash/blob/main/README.zh-TW.md)

QuickXorHash for Python: a C extension with the same interface as the hash objects in [`hashlib`](https://docs.python.org/3/library/hashlib.html).

QuickXorHash is the hash that Microsoft Graph reports for files stored in OneDrive and SharePoint, as the [`quickXorHash`](https://learn.microsoft.com/en-us/graph/api/resources/hashes) property. This package computes the same value locally, so you can check that a file was uploaded or downloaded intact.

**QuickXorHash is not a cryptographic hash.** It detects accidental changes to a file. It does not protect against deliberate tampering.

## Features

- **`hashlib`-style objects.** `update()`, `digest()`, `hexdigest()` and `copy()`, with the `name`, `digest_size` and `block_size` attributes. The class also works with `hashlib.file_digest()`.
- **Any bytes-like input.** `bytes`, `bytearray`, `memoryview` and other objects that support the buffer protocol.
- **Thread-friendly.** The GIL is released while hashing 2048 bytes or more, and each object has its own lock, so one object can be shared between threads. Free-threaded builds of Python are supported.
- **Typed.** Type stubs are included.

## Requirements

Python 3.13 or later (CPython).

Prebuilt wheels are built and tested for:

- Linux: x86_64 and aarch64, with glibc or musl
- Windows: x64, x86 and ARM64
- macOS: x86_64 (Intel) and arm64 (Apple silicon)

They cover the free-threaded builds of Python 3.14 and later as well.

If there is no wheel for your platform or your build of Python, pip compiles the extension when it installs the package. That needs a C compiler:

- Windows: Microsoft C++ Build Tools
- Linux: GCC and the Python development headers (for example `python3-dev`)
- macOS: Xcode Command Line Tools

Platforms that are not listed above should work with a standard C compiler but have not been verified.

## Installation

```
pip install pyquickxorhash
```

To install the development version from GitHub instead, which always compiles the extension:

```
pip install git+https://github.com/OwOb/pyquickxorhash.git
```

## Usage

### Hashing data

```python
>>> from pyquickxorhash import quickxorhash
>>> h = quickxorhash()
>>> h.update(b"hello ")
>>> h.update(b"world")
>>> h.hexdigest()
'6828031bd8f00610dce10d726b03190000000000'
```

Data can also be passed to the constructor:

```python
>>> quickxorhash(b"hello world").hexdigest()
'6828031bd8f00610dce10d726b03190000000000'
```

### Comparing with OneDrive

Microsoft Graph returns the hash as a base64 string, so encode the digest the same way before comparing:

```python
>>> import base64
>>> base64.b64encode(h.digest()).decode("ascii")
'aCgDG9jwBhDc4Q1yawMZAAAAAAA='
```

### Hashing a file

```python
import base64
import hashlib

from pyquickxorhash import quickxorhash


def onedrive_hash(path):
    """Return the QuickXorHash of a file, in the base64 form used by Microsoft Graph."""
    with open(path, "rb") as f:
        digest = hashlib.file_digest(f, quickxorhash).digest()
    return base64.b64encode(digest).decode("ascii")
```

To hash data as it arrives, for example while downloading, call `update()` for each chunk:

```python
h = quickxorhash()
with open("report.docx", "rb") as f:
    while chunk := f.read(1024 * 1024):
        h.update(chunk)
```

## API

| Member | Description |
| --- | --- |
| `quickxorhash(data=b"")` | Create a hash object, optionally hashing `data` straight away. |
| `update(data, /)` | Hash more data. Calling it repeatedly is the same as one call with the pieces joined together. |
| `digest()` | Return the hash of the data so far as 20 `bytes`. |
| `hexdigest()` | Return the same value as a string of 40 hexadecimal digits. |
| `copy()` | Return an independent copy of the object in its current state. |
| `name` | `"quickxorhash"` |
| `digest_size` | `20` |
| `block_size` | `160` |

`digest()` and `hexdigest()` do not change the object, so you can keep calling `update()` afterwards.

### Behaviour shared with `hashlib`

- A `str` must be encoded first. Passing one raises `TypeError`.
- Objects cannot be reset. Create a new object to start over, or use `copy()` to branch from the current state.
- Objects cannot be subclassed or pickled.

### Differences from `hashlib`

- The constructor accepts only `data`. The `usedforsecurity` and `string` parameters of the `hashlib` constructors are not supported.
- The algorithm is not registered with `hashlib`, so `hashlib.new("quickxorhash")` does not work. Import the class from this package instead.

## About the algorithm

QuickXorHash keeps a 160-bit state. Each input byte is XORed into the state at a bit offset that advances by 11 bits per byte, wrapping around at 160 bits. At the end, the total length in bytes is XORed into the last 8 bytes of the 20-byte result as a 64-bit little-endian integer.

Microsoft describes the algorithm, with a C# reference implementation, in the [OneDrive developer documentation](https://learn.microsoft.com/en-us/onedrive/developer/code-snippets/quickxorhash).

## Running the tests

The tests use [pytest](https://docs.pytest.org/) and run against the installed package. From a local clone:

```
pip install .
pip install --group test
pytest
```

`--group` needs pip 25.1 or later. With an older pip, run `pip install pytest` instead. Install the package again after changing the C code.

One test hashes more than 4 GiB of data and is not run by default. To run it, use `pytest -m slow`.

## License

[MIT](https://github.com/OwOb/pyquickxorhash/blob/main/LICENSE).

The implementation is a C port of the C# reference implementation in Microsoft's OneDrive developer documentation (Copyright (c) Microsoft Corporation, MIT License).
