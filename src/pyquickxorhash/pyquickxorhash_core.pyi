"""C implementation of QuickXorHash, the file hash used by OneDrive.

This is the extension module behind the pyquickxorhash package.
Import quickxorhash from the package instead of from this module.
"""

from collections.abc import Buffer
from typing import Self, final


@final
class quickxorhash:
    """Return a new QuickXorHash hash object; optionally initialized with data.

    data, if given, is hashed as if it had been passed to update().

    QuickXorHash is the non-cryptographic hash that OneDrive reports for
    the contents of a file. The object has the same interface as the hash
    objects in hashlib: pass bytes-like objects to update(), then read the
    result with digest() or hexdigest().

    The digest is 20 bytes long. Microsoft Graph returns it encoded as
    base64, so encode digest() the same way before comparing the two.
    """

    def __new__(cls, data: Buffer = b"") -> Self:
        """Return a new QuickXorHash hash object; optionally initialized with data.

        data, if given, is hashed as if it had been passed to update().
        """

    @property
    def name(self) -> str:
        """The canonical name of the hash algorithm ('quickxorhash')."""

    @property
    def digest_size(self) -> int:
        """The size of the digest in bytes (20)."""

    @property
    def block_size(self) -> int:
        """The internal block size of the hash algorithm in bytes (160).

        The position at which input bytes are XORed into the state repeats
        every 160 bytes, so the input is effectively processed as 160-byte
        blocks.
        """

    def update(self, data: Buffer, /) -> None:
        """Update this hash object's state with the provided bytes-like object.

        Repeated calls are equivalent to a single call with the concatenation
        of all the arguments: h.update(a); h.update(b) is equivalent to
        h.update(a + b). A str must be encoded to bytes first.
        """

    def digest(self) -> bytes:
        """Return the digest value as a bytes object.

        The result covers all the data hashed so far and is digest_size (20)
        bytes long. The hash object is not changed, so more data can be added
        with update() afterwards.
        """

    def hexdigest(self) -> str:
        """Return the digest value as a string of hexadecimal digits.

        Like digest(), but the result is a str of 40 lowercase hexadecimal
        digits.
        """

    def copy(self) -> Self:
        """Return a copy of the hash object.

        The copy starts in the current state and is independent of the
        original. Use it to hash several inputs that share a common prefix.
        """
