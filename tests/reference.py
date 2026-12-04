"""A deliberately simple model of QuickXorHash, used as the reference in the tests.

It follows the description of the algorithm rather than the structure of the C
code: the state is a ring of 160 bits, every input byte is XORed into it 11 bits
further along than the previous one, and the length is XORed in at the end.
"""

WIDTH = 160     # size of the state in bits
SHIFT = 11      # bits the position advances per input byte
DIGEST_SIZE = WIDTH // 8


def reference_digest(data):
    """Return the QuickXorHash digest of data, computed the slow and obvious way."""
    state = 0
    for index, byte in enumerate(data):
        shifted = byte << (index * SHIFT % WIDTH)
        # Bits pushed past the top of the ring wrap around to the bottom.
        state ^= (shifted & ((1 << WIDTH) - 1)) | (shifted >> WIDTH)
    return replace_length(state.to_bytes(DIGEST_SIZE, "little"), 0, len(data))


def replace_length(digest, old_length, new_length):
    """Return digest as if new_length had been XORed into it instead of old_length."""
    out = bytearray(digest)
    old = old_length.to_bytes(8, "little")
    new = new_length.to_bytes(8, "little")
    for i in range(8):
        out[DIGEST_SIZE - 8 + i] ^= old[i] ^ new[i]
    return bytes(out)
