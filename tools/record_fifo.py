#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Record the peppy-alsa FIFO as text lines: <seconds> <left> <right>."""
import argparse
import os
import select
import struct
import time

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--pipe', default='/tmp/peppymeter')
parser.add_argument('--seconds', type=float, default=10)
args = parser.parse_args()

fd = os.open(args.pipe, os.O_RDONLY | os.O_NONBLOCK)
start = time.monotonic()
while (now := time.monotonic() - start) < args.seconds:
    if not select.select([fd], [], [], 0.2)[0]:
        continue
    data = os.read(fd, 65536)
    if not data:
        time.sleep(0.01)
        continue
    for left, right in struct.iter_unpack('<HH', data[:len(data) // 4 * 4]):
        print(f'{now:.4f} {left} {right}')
