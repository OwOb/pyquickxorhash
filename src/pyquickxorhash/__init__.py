"""QuickXorHash, the file hash used by OneDrive, with a hashlib-style interface.

The package provides one class, quickxorhash:

    >>> from pyquickxorhash import quickxorhash
    >>> quickxorhash(b"hello world").hexdigest()
    '6828031bd8f00610dce10d726b03190000000000'

QuickXorHash is not a cryptographic hash. It detects accidental changes
to a file but does not protect against deliberate tampering.
"""

from .pyquickxorhash_core import quickxorhash

__all__ = ['quickxorhash']
