# SPDX-License-Identifier: GPL-3.0-only
# The level processing follows datasource.py of PeppyMeter, Copyright 2016-2024 PeppyMeter peppy.player@gmail.com
"""Levels from the peppy-alsa FIFO, processed as PeppyMeter does."""
import asyncio
import logging
import math
import os
import struct
from collections import deque
from typing import Awaitable, Callable

from settings import LevelSettings

logger = logging.getLogger(__name__)
Levels = tuple[float, float, float]
SILENCE: Levels = (0.0, 0.0, 0.0)
MAX_LEVEL = 100.0


class LevelProcessor:
    """Turns raw FIFO values into left, right and mono levels of 0-100."""

    def __init__(self, cfg: LevelSettings):
        self._cfg = cfg
        self._gain = 10.0 ** (cfg.volume_gain_db / 20.0)
        self._curve = max(0.0, cfg.volume_curve)
        self.reset()

    def reset(self):
        self._previous: Levels = SILENCE
        size = self._cfg.smooth_buffer_size
        self._buffer = deque([SILENCE] * size, size) if size > 0 else None

    def process(self, raw_left: int, raw_right: int, extra_gain: float = 1.0) -> Levels:
        left, right = self._scale(raw_left, extra_gain), self._scale(raw_right, extra_gain)
        mono = max(left, right) if self._cfg.mono_algorithm == 'maximum' else (left + right) / 2
        levels = tuple(self._channel(p, n) for p, n in zip(self._previous, (left, right, mono)))
        if self._buffer is not None:
            self._buffer.append(levels)
            levels = tuple(sum(channel) / len(self._buffer) for channel in zip(*self._buffer))
        self._previous = levels
        return levels

    def _scale(self, raw: int, extra_gain: float) -> int:
        # in PeppyMeter's order: the rounding decides which whole number remains
        value = MAX_LEVEL * (raw / self._cfg.volume_max_in_pipe) * self._gain * extra_gain
        if self._curve > 0 and value > 0:
            value = MAX_LEVEL * math.log1p(self._curve * value / MAX_LEVEL) / math.log1p(self._curve)
        return int(value)

    def _channel(self, previous: float, new: float) -> float:
        algorithm = self._cfg.stereo_algorithm
        if algorithm == 'average':
            return (previous + new) / 2
        if algorithm == 'logarithm':
            if previous <= 0:
                db = 0.0
            else:
                db = 20 * math.log10(new / previous) if new > 0 else -20.0
            return (min(3.0, max(-20.0, db)) + 20) * (100 / 23)
        return new


class LevelSource:
    """Reads the FIFO while it is running and publishes each changed level."""

    def __init__(self, cfg: LevelSettings, publish: Callable[[list[float]], Awaitable[None]]):
        self._cfg = cfg
        self._publish = publish
        self._processor = LevelProcessor(cfg)
        self._task: asyncio.Task | None = None
        self._fd: int | None = None
        self._warned = False
        self.current: list[float] = [0.0, 0.0, 0.0]

    @property
    def running(self) -> bool:
        return self._task is not None

    def start(self):
        if self._task is None:
            self._task = asyncio.create_task(self._run(), name='levels')

    async def stop(self):
        task, self._task = self._task, None
        if task:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    async def _run(self):
        loop = asyncio.get_running_loop()
        self._processor.reset()
        self.current = [0.0, 0.0, 0.0]
        try:
            self._read_latest()  # old data
            due = loop.time()
            while True:
                due = max(due + self._cfg.sample_interval, loop.time())
                await asyncio.sleep(due - loop.time())
                levels = [round(v, 2) for v in
                          self._processor.process(*self._read_latest(), self._read_gain())]
                if levels != self.current:
                    self.current = levels
                    await self._publish(levels)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception('level source stopped')
        finally:
            self._close()

    def _open(self) -> bool:
        if self._fd is not None:
            return True
        try:
            self._fd = os.open(self._cfg.pipe, os.O_RDONLY | os.O_NONBLOCK)
        except OSError as exp:
            if not self._warned:
                logger.warning('no levels, retrying: %s', exp)
                self._warned = True
            return False
        self._warned = False
        logger.info('reading levels from %s', self._cfg.pipe)
        return True

    def _close(self):
        if self._fd is not None:
            os.close(self._fd)
            self._fd = None

    def _read_latest(self) -> tuple[int, int]:
        """The newest message in the FIFO, or silence when there is none."""
        latest = (0, 0)
        if not self._open():
            return latest
        # bounded: a runaway writer must not block the server
        for _ in range(64):
            try:
                data = os.read(self._fd, 65536)
            except BlockingIOError:
                break
            except OSError as exp:
                logger.warning('FIFO read failed: %s', exp)
                self._close()
                break
            if len(data) < 4:
                break
            latest = struct.unpack_from('<HH', data, len(data) // 4 * 4 - 4)
        return latest

    def _read_gain(self) -> float:
        if not self._cfg.volume_gain_db_source:
            return 1.0
        try:
            with open(self._cfg.volume_gain_db_source, encoding='ascii') as file:
                return 10.0 ** (float(file.read(64)) / 20.0)
        except (OSError, ValueError, OverflowError):
            return 1.0
