"""Thread safety.

The GIL is released while large inputs are hashed, so it is the lock inside each
object, not the GIL, that keeps concurrent calls on one object from corrupting it.
"""

import os
import random
import subprocess
import sys
import sysconfig
import threading
import time

import pytest

from pyquickxorhash import quickxorhash

# Large enough for the GIL to be released on every update.
CHUNK = random.Random(5).randbytes(1024 * 1024 + 5)


def run_in_threads(*functions):
    """Run each function in its own thread and re-raise the first exception, if any."""
    errors = []

    def guarded(function):
        try:
            function()
        except BaseException as error:      # noqa: BLE001 - reported to the main thread
            errors.append(error)

    threads = [threading.Thread(target=guarded, args=(function,)) for function in functions]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    if errors:
        raise errors[0]


def test_concurrent_updates_on_one_object():
    writers, updates = 4, 30

    # Every writer feeds the same chunk, so the result does not depend on the
    # order in which the updates happen, only on each one being applied whole.
    # `whole` holds the digest after each possible number of whole updates.
    expected = quickxorhash()
    whole = {expected.digest()}
    for _ in range(writers * updates):
        expected.update(CHUNK)
        whole.add(expected.digest())

    shared = quickxorhash()
    writers_left = [writers]
    finished = threading.Lock()
    seen = set()

    def write():
        try:
            for _ in range(updates):
                shared.update(CHUNK)
        finally:
            with finished:
                writers_left[0] -= 1

    def reader(snapshot):
        # One thread for each way of reading, so that none of them is always
        # called just after another one has released the object's lock.
        def read():
            while writers_left[0] > 0:
                seen.add(snapshot())
        return read

    readers = [
        reader(shared.digest),
        reader(lambda: bytes.fromhex(shared.hexdigest())),
        reader(lambda: shared.copy().digest()),
    ]
    run_in_threads(*readers, *[write] * writers)
    assert shared.digest() == expected.digest()

    # A read that is not kept out while an update runs sees a half-updated state.
    torn = seen - whole
    assert not torn, f"{len(torn)} of {len(seen)} snapshots were taken in the middle of an update"


def test_separate_objects_in_parallel():
    rng = random.Random(6)
    inputs = [rng.randbytes(300_000 + index) for index in range(8)]
    expected = [quickxorhash(data).digest() for data in inputs]
    results = [None] * len(inputs)

    def worker(index):
        def work():
            h = quickxorhash(inputs[index][:1000])      # small: hashed with the GIL held
            h.update(inputs[index][1000:])              # large: hashed with the GIL released
            results[index] = h.digest()
        return work

    run_in_threads(*[worker(index) for index in range(len(inputs))])
    assert results == expected


def resumed_during(call):
    """Run call() in a thread; tell whether the main thread got to run before it was half done."""
    started = threading.Event()
    span = []

    def work():
        started.set()
        begin = time.perf_counter()
        call()
        span.append((begin, time.perf_counter()))

    thread = threading.Thread(target=work)
    thread.start()
    # The worker holds the GIL from set() until call() gives it up, so this
    # thread wakes up inside call() if that releases the GIL, and after it if not.
    started.wait()
    resumed = time.perf_counter()
    thread.join()
    begin, end = span[0]
    return resumed < (begin + end) / 2


@pytest.mark.skipif(
    not sys._is_gil_enabled(),      # pylint: disable=protected-access
    reason="the GIL is disabled, so there is nothing to release",
)
@pytest.mark.parametrize("target", ["constructor", "update"])
def test_gil_is_released_while_hashing_large_data(target):
    data = bytes(64 * 1024 * 1024)      # takes tens of milliseconds to hash
    hash_it = quickxorhash if target == "constructor" else quickxorhash().update
    # A busy machine can keep the main thread waiting once, hence the retries.
    assert any(resumed_during(lambda: hash_it(data)) for _ in range(3))


@pytest.mark.skipif(
    not sysconfig.get_config_var("Py_GIL_DISABLED"),
    reason="needs a free-threaded build of Python",
)
def test_importing_the_package_keeps_the_gil_disabled():
    # Free-threaded Python turns the GIL back on when it imports an extension
    # module that has not declared that it is safe without it.
    # A new process, so that this one's -X gil and PYTHON_GIL settings do not count.
    code = "import sys, pyquickxorhash; print(sys._is_gil_enabled())"
    environment = {name: value for name, value in os.environ.items() if name != "PYTHON_GIL"}
    result = subprocess.run(
        [sys.executable, "-c", code],
        env=environment, capture_output=True, text=True, check=True,
    )
    assert result.stdout.strip() == "False", result.stderr
