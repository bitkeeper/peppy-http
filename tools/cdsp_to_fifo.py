#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Feeds CamillaDSP's playback peaks into a private FIFO, in the format of peppy-alsa.

For development and demonstration while CamillaDSP doesn't play through moOde's peppy device.
Only reads from CamillaDSP. The levels fall as fast as those of peppy-alsa with decay_ms 400.
"""
import argparse
import os
import struct
import time

from camilladsp import CamillaClient

INTERVAL = 0.02
DECAY = INTERVAL / 0.4

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('pipe')
parser.add_argument('--host', default='127.0.0.1')
parser.add_argument('--port', type=int, default=1234)
args = parser.parse_args()

if not os.path.exists(args.pipe):
    os.mkfifo(args.pipe)
client = CamillaClient(args.host, args.port)
fd = None
levels = [0.0, 0.0]
while True:
    time.sleep(INTERVAL)
    if fd is None:
        try:
            fd = os.open(args.pipe, os.O_WRONLY | os.O_NONBLOCK)
        except OSError:  # nobody reads
            time.sleep(0.2)
            continue
    try:
        if not client.is_connected():
            client.connect()
        peaks = [100 * 10 ** (db / 20) for db in client.levels.playback_peak()[:2]]
    except Exception:  # CamillaDSP stops between tracks and formats
        peaks = []
    peaks = peaks if len(peaks) == 2 else [0.0, 0.0]
    levels = [min(100.0, max(new, old * (1 - DECAY))) for new, old in zip(peaks, levels)]
    try:
        os.write(fd, struct.pack('<HH', *map(int, levels)))
    except BlockingIOError:
        pass
    except BrokenPipeError:
        os.close(fd)
        fd = None
