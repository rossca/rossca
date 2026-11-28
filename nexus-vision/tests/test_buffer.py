import threading

import pytest

from nexus_vision.camera.buffer import BoundedBuffer, LatestSlot


def test_capacity_must_be_positive() -> None:
    with pytest.raises(ValueError):
        BoundedBuffer[int](0)


def test_drops_oldest_when_full() -> None:
    buf = BoundedBuffer[int](3)
    for i in range(5):
        buf.put(i)
    assert len(buf) == 3
    assert buf.dropped == 2
    assert [buf.get(0), buf.get(0), buf.get(0)] == [2, 3, 4]
    assert buf.get(0) is None


def test_never_exceeds_capacity_under_concurrency() -> None:
    buf = BoundedBuffer[int](4)

    def producer() -> None:
        for i in range(10_000):
            buf.put(i)
            assert len(buf) <= 4

    threads = [threading.Thread(target=producer) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(buf) <= 4
    assert buf.dropped == 40_000 - len(buf)


def test_latest_slot_keeps_newest() -> None:
    slot = LatestSlot[str]()
    slot.put("a")
    slot.put("b")
    assert slot.peek_latest() == "b"
    assert slot.get(0) == "b"


def test_close_wakes_blocked_getter() -> None:
    buf = BoundedBuffer[int](1)
    result: list[int | None] = []
    t = threading.Thread(target=lambda: result.append(buf.get(timeout=5)))
    t.start()
    buf.close()
    t.join(1)
    assert not t.is_alive()
    assert result == [None]
