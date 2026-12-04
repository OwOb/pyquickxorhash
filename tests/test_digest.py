"""Digest values: known answers, an independent model, and the structure of the algorithm."""

import base64
import os
import random

import pytest

from pyquickxorhash import quickxorhash
from reference import reference_digest, replace_length

# (input, digest) pairs, both base64-encoded, for inputs of 0 to 333 bytes.
# They come from the QuickXorHash tests of rclone (https://github.com/rclone/rclone,
# MIT License, Copyright (C) 2012 by Nick Craig-Wood), so they were not produced
# by this implementation.
KNOWN_ANSWERS = [
    ("", "AAAAAAAAAAAAAAAAAAAAAAAAAAA="),
    ("Sg==", "SgAAAAAAAAAAAAAAAQAAAAAAAAA="),
    ("tbQ=", "taAFAAAAAAAAAAAAAgAAAAAAAAA="),
    ("0pZP", "0rDEEwAAAAAAAAAAAwAAAAAAAAA="),
    ("jRRDVA==", "jaDAEKgAAAAAAAAABAAAAAAAAAA="),
    ("eAV52qE=", "eChAHrQRCgAAAAAABQAAAAAAAAA="),
    ("g8VtAh+2Kf4k0kY5tzji2i2zmA==", "wDNrgwHWAVukwB8kg4YRcnALHIg="),
    ("T6LYJIfDh81JrAK309H2JMJTXis=", "zBTHrspn3mEcohlJdIUAbjGNaNg="),
    ("DWAAX5/CIfrmErgZa8ot6ZraeSbu", "LR2Z0PjuRYGKQB/mhQAuMrAGZbQ="),
    (
        "L+LSB8kmGMnHaWVA5P/+qFnfQliXvgJW7d2JGAgT6+koi5NQujFW1bwQVoXrBVyob/gBxGizUoJM"
        "gid5gGNo",
        "ndX/KZBtFoeO3xKeo1ajO/Jy+rY=",
    ),
    (
        "Mb7EGva2rEE5fENDL85P+BsapHEEjv2/siVhKjvAQe02feExVOQSkfmuYzU/kTF1MaKjPmKF/w+c"
        "bvwfdWL8aQ==",
        "n1anP5NfvD4XDYWIeRPW3ZkPv1Y=",
    ),
    (
        "jyibxJSzO6ZiZ0O1qe3tG/bvIAYssvukh9suIT5wEy1JBINVgPiqdsTW0cOpP0aUfP7mgqLfADkz"
        "I/m/GgCuVhr8oFLrOCoTx1/psBOWwhltCbhUx51Icm9aH8tY4Z3ccU+6BKpYQkLCy0B/A9Zc",
        "hZfLIilSITC6N3e3tQ/iSgEzkto=",
    ),
    (
        "ikwCorI7PKWz17EI50jZCGbV9JU2E8bXVfxNMg5zdmqSZ2NlsQPp0kqYIPjzwTg1MBtfWPg53k0h"
        "0P2naJNEVgrqpoHTfV2b3pJ4m0zYPTJmUX4Bg/lOxcnCxAYKU29Y5F0U8Quz7ZXFBEweftXxJ7RS"
        "4r6N7BzJrPsLhY7hgck=",
        "imAoFvCWlDn4yVw3/oq1PDbbm6U=",
    ),
    (
        "PfxMcUd0vIW6VbHG/uj/Y0W6qEoKmyBD0nYebEKazKaKG+UaDqBEcmQjbfQeVnVLuodMoPp7P7TR"
        "1htX5n2VnkHh22xDyoJ8C/ZQKiSNqQfXvh83judf4RVr9exJCud8Uvgip6aVZTaPrJHVjQhMCp/d"
        "EnGvqg0oN5OVkM2qqAXvA0teKUDhgNM71sDBVBCGXxNOR2bpbD1iM4dnuT0ey4L+loXEHTL0fqMe"
        "UcEi2asgImnlNakwenDzz0x57aBwyq3AspCFGB1ncX4yYCr/OaCcS5OKi/00WH+wNQU3",
        "QX/YEpG0gDsmhEpCdWhsxDzsfVE=",
    ),
    (
        "qwGf2ESubE5jOUHHyc94ORczFYYbc2OmEzo+hBIyzJiNwAzC8PvJqtTzwkWkSslgHFGWQZR2BV5+"
        "uYTrYT7HVwRM40vqfj0dBgeDENyTenIOL1LHkjtDKoXEnQ0mXAHoJ8PjbNC93zi5TovVRXTNzfGE"
        "s5dpWVqxUzb5lc7dwkyvOluBw482mQ4xrzYyIY1t+//OrNi1ObGXuUw2jBQOFfJVj2Y6BOyYmfB1"
        "y36eBxi3zxeG5d5NYjm2GSh6e08QMAwu3zrINcqIzLOuNIiGXBtl7DjKt7b5wqi4oFiRpZsCyx2s"
        "mhSrdrtK/CkdU6nDN+34vSR/M8rZpWQdBE7a8g==",
        "WYT9JY3JIo/pEBp+tIM6Gt2nyTM=",
    ),
    (
        "w0LGhqU1WXFbdavqDE4kAjEzWLGGzmTNikzqnsiXHx2KRReKVTxkv27u3UcEz9+lbMvYl4xFf2Z4"
        "aE1xRBBNd1Ke5C0zToSaYw5o4B/7X99nKK2/XaUX1byLow2aju2XJl2OpKpJg+tSJ2fmjIJTkfuY"
        "Uz574dFX6/VXxSxwGH/xQEAKS5TCsBK3CwnuG1p5SAsQq3gGVozDWyjEBcWDMdy8/AIFrj/y03Lf"
        "c/RNRCQTAfZbnf2QwV7sluw4fH3XJr07UoD0YqN+7XZzidtrwqMY26fpLZnyZjnBEt1FAZWO7RnK"
        "G5asg8xRk9YaDdedXdQSJAOy6bWEWlABj+tVAigBxavaluUH8LOj+yfCFldJjNLdi90fVHkUD/m4"
        "Mr5OtmupNMXPwuG3EQlqWUVpQoYpUYKLsk7a5Mvg6UFkiH596y5IbJEVCI1Kb3D1",
        "e3+wo77iKcILiZegnzyUNcjCdoQ=",
    ),
]

# quickxorhash.c hands the input to its core in chunks of this many bytes.
INTERNAL_CHUNK = 160 * 256

# module.c releases the GIL while it hashes an input of at least this many bytes.
GIL_RELEASE_SIZE = 2048


def b64(data):
    """Encode bytes as a base64 string."""
    return base64.b64encode(data).decode("ascii")


def assert_result(h, expected, context=None):
    """Check both ways of reading the result: digest() and hexdigest()."""
    assert h.digest() == expected, context
    assert h.hexdigest() == expected.hex(), context


@pytest.mark.parametrize(
    ("data_b64", "digest_b64"),
    KNOWN_ANSWERS,
    ids=[f"{len(base64.b64decode(data))}-bytes" for data, _ in KNOWN_ANSWERS],
)
def test_known_answers(data_b64, digest_b64):
    h = quickxorhash(base64.b64decode(data_b64))
    assert b64(h.digest()) == digest_b64
    assert h.hexdigest() == base64.b64decode(digest_b64).hex()


def test_reference_model_matches_known_answers():
    # The tests below trust the model, so check the model itself first.
    for data_b64, digest_b64 in KNOWN_ANSWERS:
        assert b64(reference_digest(base64.b64decode(data_b64))) == digest_b64


def test_hexdigest_for_every_byte_value_at_every_position():
    # A lone non-zero byte at an index that is a multiple of 8 lands on a byte
    # boundary of the state, so these inputs put each of the 256 byte values
    # through each of the 20 positions of the hexadecimal conversion.
    seen = [set() for _ in range(20)]
    for index in range(0, 160, 8):
        for value in range(256):
            data = bytes(index) + bytes([value])
            expected = reference_digest(data)
            assert_result(quickxorhash(data), expected, (index, value))
            for position, byte in enumerate(expected):
                seen[position].add(byte)
    # Make sure the inputs really covered what the comment above says they do.
    assert all(len(values) == 256 for values in seen)


def test_every_length_up_to_700_bytes():
    rng = random.Random(1)
    for length in range(701):
        data = rng.randbytes(length)
        assert_result(quickxorhash(data), reference_digest(data), length)


@pytest.mark.parametrize(
    "length",
    [
        INTERNAL_CHUNK - 1,
        INTERNAL_CHUNK,
        INTERNAL_CHUNK + 1,
        2 * INTERNAL_CHUNK,
        2 * INTERNAL_CHUNK + 1,
        100_000,
    ],
)
def test_lengths_around_the_internal_chunk_size(length):
    data = random.Random(length).randbytes(length)
    assert_result(quickxorhash(data), reference_digest(data))


@pytest.mark.parametrize(
    "length",
    [
        0, 1, 20, 159, 160, 161,
        GIL_RELEASE_SIZE - 1, GIL_RELEASE_SIZE, GIL_RELEASE_SIZE + 1,
        INTERNAL_CHUNK - 1, INTERNAL_CHUNK, INTERNAL_CHUNK + 1,
        100_000,
    ],
)
def test_every_way_of_feeding_the_data_gives_the_same_result(length):
    """The constructor, one update(), several update() calls, or a mix of them."""
    rng = random.Random(length)
    data = rng.randbytes(length)

    one_update = quickxorhash()
    one_update.update(data)

    several_updates = quickxorhash()
    position = 0
    while position < length:
        step = rng.randrange(1, length // 3 + 2)
        several_updates.update(data[position:position + step])
        position += step

    half = length // 2
    constructor_then_update = quickxorhash(data[:half])
    constructor_then_update.update(data[half:])

    expected = reference_digest(data)
    assert_result(quickxorhash(data), expected, "constructor")
    assert_result(one_update, expected, "one update")
    assert_result(several_updates, expected, "several updates")
    assert_result(constructor_then_update, expected, "constructor, then update")


def test_split_updates_give_the_same_digest():
    rng = random.Random(2)
    steps = [1, 2, 7, 19, 20, 63, 64, 159, 160, 161, 319, 320, 1000]
    for _ in range(200):
        data = rng.randbytes(rng.randrange(5000))
        h = quickxorhash()
        position = 0
        while position < len(data):
            step = rng.choice(steps)
            h.update(data[position:position + step])
            position += step
        assert_result(h, reference_digest(data), len(data))


def test_split_updates_across_internal_chunks():
    rng = random.Random(3)
    data = rng.randbytes(4 * INTERNAL_CHUNK + 123)
    expected = reference_digest(data)
    for _ in range(20):
        h = quickxorhash()
        position = 0
        while position < len(data):
            step = rng.randrange(1, 2 * INTERNAL_CHUNK)
            h.update(data[position:position + step])
            position += step
        assert_result(h, expected)


def test_empty_updates_change_nothing():
    h = quickxorhash(b"abc")
    before = h.digest()
    h.update(b"")
    h.update(bytearray())
    assert h.digest() == before
    assert quickxorhash(b"").digest() == quickxorhash().digest() == bytes(20)


def test_input_is_processed_in_blocks_of_block_size_bytes():
    """XORing the 160-byte blocks of a message together leaves the same state."""
    rng = random.Random(4)
    block_size = quickxorhash().block_size
    for _ in range(50):
        data = rng.randbytes(rng.randrange(block_size + 1, 3000))
        folded = bytearray(block_size)
        for index, byte in enumerate(data):
            folded[index % block_size] ^= byte
        expected = quickxorhash(bytes(folded)).digest()
        assert replace_length(quickxorhash(data).digest(), len(data), block_size) == expected


@pytest.mark.slow
def test_total_length_above_4_gib():
    """The length is a 64-bit count and the position stays right beyond 2**32 bytes."""
    chunk = os.urandom(160 * 419_430)       # about 64 MiB, a whole number of blocks
    tail = b"the end"
    repeats = 70                            # an even count, so the chunks cancel out
    h = quickxorhash()
    for _ in range(repeats):
        h.update(chunk)
    h.update(tail)
    total = repeats * len(chunk) + len(tail)
    assert total > 2**32
    assert_result(h, replace_length(quickxorhash(tail).digest(), len(tail), total))
