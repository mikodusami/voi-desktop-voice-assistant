"""Tests for :mod:`voi.audio.buffers` (R01, R02.2, R03.2, P08)."""

import asyncio
import threading
from array import array

import pytest
from hypothesis import given
from hypothesis import strategies as st

from voi.audio.buffers import MicrophoneBuffer, PlaybackBuffer


@pytest.mark.asyncio
async def test_frames_keep_their_order_across_threads() -> None:
    """Frames from the driver's thread arrive complete and in order."""
    buffer = MicrophoneBuffer(asyncio.get_running_loop(), 10)
    buffer.open()
    frames = [number.to_bytes(2, "big") for number in range(5000)]

    def deliver() -> None:
        """Push every frame, as the sound driver would."""
        for frame in frames:
            buffer.push(frame)

    driver = threading.Thread(target=deliver)
    driver.start()
    async with asyncio.timeout(10):
        received = [await buffer.get() for _ in frames]
    driver.join()

    assert received == frames
    assert not buffer.take_loss()


@pytest.mark.asyncio
async def test_full_buffer_remembers_the_loss_once() -> None:
    """Memory is bounded, old speech is kept, and the loss is reported."""
    buffer = MicrophoneBuffer(asyncio.get_running_loop(), 0.001)  # 32 bytes
    buffer.open()
    buffer.push(b"a" * 32)
    assert not buffer.take_loss()
    buffer.push(b"b")

    assert buffer.take_loss()
    assert not buffer.take_loss()
    assert (buffer.take(), buffer.take()) == (b"a" * 32, None)


@pytest.mark.asyncio
async def test_closed_buffer_holds_nothing() -> None:
    """Closing discards waiting audio and refuses more (R01.3)."""
    buffer = MicrophoneBuffer(asyncio.get_running_loop(), 1)
    buffer.push(b"before")
    buffer.open()
    buffer.push(b"during")
    buffer.close()
    buffer.push(b"after")

    assert buffer.take() is None


@pytest.mark.asyncio
async def test_peak_shows_how_loud_the_microphone_is() -> None:
    """The loudest sample since the last look is reported, then forgotten."""
    buffer = MicrophoneBuffer(asyncio.get_running_loop(), 1)
    buffer.open()
    assert buffer.take_peak() == 0
    buffer.push(array("h", [3, -32768, 7]).tobytes())
    buffer.push(array("h", [5]).tobytes())

    assert buffer.take_peak() == 32768
    assert buffer.take_peak() == 0


def test_interrupt_discards_and_refuses_stale_speech() -> None:
    """Nothing from an interrupted answer can be played afterwards."""
    buffer = PlaybackBuffer()
    old = buffer.generation
    assert buffer.write(old, b"old!")
    new = buffer.interrupt()

    assert not buffer.is_playing
    assert not buffer.write(old, b"late")
    assert buffer.write(new, b"new")
    assert buffer.pull(5) == b"new\0\0"
    assert not buffer.is_playing


def test_playback_is_bounded() -> None:
    """Speech beyond the limit is refused whole."""
    buffer = PlaybackBuffer(capacity_seconds=0.001)  # 48 bytes
    assert buffer.write(0, b"x" * 48)
    assert not buffer.write(0, b"x")


@given(
    chunks=st.lists(st.binary(max_size=50), max_size=20),
    sizes=st.lists(st.integers(min_value=1, max_value=40), max_size=60),
)
def test_playback_is_lossless_and_exact(chunks: list[bytes], sizes: list[int]) -> None:
    """The driver always gets the size it asked for, and no audio is altered."""
    buffer = PlaybackBuffer()
    for chunk in chunks:
        buffer.write(0, chunk)
    pulled = [buffer.pull(size) for size in sizes]

    assert [len(part) for part in pulled] == sizes
    expected = b"".join(chunks)
    heard = b"".join(pulled)
    assert heard == expected[: len(heard)].ljust(len(heard), b"\0")
