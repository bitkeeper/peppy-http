#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Opens the page with live levels in headless Chromium and measures movement, frame times and CPU use."""
import argparse
import asyncio
import os
import subprocess
from pathlib import Path

from browser import browser

OUT = Path(__file__).resolve().parents[1] / 'out'
MEASURE = """new Promise((done) => {
  const moving = [...document.querySelectorAll('.moving')];
  let moves = 0, frames = 0, longest = 0, last = performance.now();
  const start = last, watch = new MutationObserver(() => moves++);
  for (const element of moving) watch.observe(element, { attributes: true, attributeFilter: ['style'] });
  const frame = (now) => {
    frames++; longest = Math.max(longest, now - last); last = now;
    if (now - start < SECONDS * 1000) requestAnimationFrame(frame);
    else done({ drawsPerSecond: +(moves / SECONDS).toFixed(1), pageFps: +(frames / SECONDS).toFixed(1),
                longestFrameMs: Math.round(longest) });
  };
  requestAnimationFrame(frame);
})"""


def cpu(root: int) -> float:
    """CPU seconds of a process and its children."""
    table = [line.split() for line in subprocess.check_output(['ps', '-eo', 'pid=,ppid='], text=True).splitlines()]
    pids, total = {root}, 0.0
    for _ in range(4):
        pids |= {int(pid) for pid, parent in table if int(parent) in pids}
    for pid in pids:
        try:
            fields = Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()
            total += (int(fields[11]) + int(fields[12])) / os.sysconf('SC_CLK_TCK')
        except OSError:
            pass
    return total


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', nargs='?', default='?folder=800x480&meter=blue')
    parser.add_argument('--url', default='http://localhost:8002')
    parser.add_argument('--size', default='800x480')
    parser.add_argument('--seconds', type=int, default=8)
    parser.add_argument('--server-pid', type=int)
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True)
    async with browser() as (new_page, pid):
        page = await new_page()
        await page.open(f'{args.url}/{args.path}', *map(int, args.size.split('x')))
        await asyncio.sleep(3)
        pids = {'browser': pid, **({'server': args.server_pid} if args.server_pid else {})}
        before = {name: cpu(p) for name, p in pids.items()}
        await asyncio.sleep(args.seconds)  # CPU without the frame counter, which keeps the page awake
        for name, p in pids.items():
            print(f'{name} CPU: {100 * (cpu(p) - before[name]) / args.seconds:.1f}% of one core')
        print(await page.run(MEASURE.replace('SECONDS', '4')))
        await page.screenshot(OUT / 'live.png')

asyncio.run(main())
