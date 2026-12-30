#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Compares the web page with PeppyMeter's own drawing: compare.py [folder/meter ...]

Needs a running peppy-http, Chromium and the installed PeppyMeter. Writes the images to out/compare
(PeppyMeter, web and difference next to each other).
"""
import argparse
import asyncio
import json
import os
import sys
from pathlib import Path
from urllib.parse import urlencode

os.environ['SDL_VIDEODRIVER'] = 'dummy'
sys.dont_write_bytecode = True
NATIVE = '/opt/peppymeter'
sys.path.append(NATIVE)
from browser import browser  # noqa: E402
import pygame  # noqa: E402
from configfileparser import *  # noqa: E402,F403
from meterfactory import MeterFactory  # noqa: E402
from meterutil import MeterUtil  # noqa: E402

DEFAULT = ['800x480/' + m for m in ('blue', 'bar', 'dash', 'vintage', 'vertical-circular', 'big-bang',
                                    'vertical-linear', 'steam-punk', 'relax', 'fantasy', 'chillout')]
OUT = Path(__file__).resolve().parents[1] / 'out' / 'compare'


class Source:
    """Fixed levels, with the text sources that a meter may ask for."""
    text_sources = {r: type('Text', (), {'path': ''}) for r in TEXT_READOUTS}
    data = (0, 0, 0)

    def get_current_data(self): return self.data
    def get_current_left_channel_data(self): return self.data[0]
    def get_current_right_channel_data(self): return self.data[1]
    def get_current_mono_channel_data(self): return self.data[2]


def native(folder: str, name: str, level: float) -> pygame.Surface:
    parser = object.__new__(ConfigFileParser)
    width, height = parser.get_meter_size(folder)
    raw = ConfigParser()
    raw.read(f'{NATIVE}/{folder}/meters.txt')
    kind = raw.get(name, METER_TYPE)
    section = (parser.get_linear_section if kind == TYPE_LINEAR else parser.get_circular_section)(raw, name, kind)
    util = MeterUtil()
    util.PYGAME_SCREEN = pygame.display.set_mode((width, height))
    util.PYGAME_SCREEN.fill((0, 0, 0))
    util.meter_config = {METER: name, name: section, BASE_PATH: NATIVE, USE_CACHE: False, CACHE_SIZE: 0,
                         SCREEN_INFO: {METER_FOLDER: folder, WIDTH: width, HEIGHT: height, DEPTH: 32},
                         SCREEN_RECT: pygame.Rect(0, 0, width, height)}
    source = Source()
    meter = MeterFactory(util, util.meter_config, source, {}, {}, {}, {}, {}, {}).create_meter()
    meter.set_volume(100.0)
    meter.start()
    source.data = (level, level, level)
    meter.run()
    return util.PYGAME_SCREEN.copy()


async def web(base: str, cases: list, files: list[Path]):
    """Screenshots of all cases, in three browsers."""
    todo = list(zip(cases, files))

    async def work():
        async with browser() as (new_page, _pid):  # its own browser: a page in the background doesn't draw
            await shoot(await new_page())

    async def shoot(page):
        while todo:
            (folder, name, level), file = todo.pop()
            width, height = map(int, folder.split('-')[0].split('x'))
            query = urlencode({'folder': folder, 'meter': name, 'levels': f'{level},{level},{level}'})
            await page.open(f'{base}/?{query}', width, height)
            await page.wait_for(f'document.title.startsWith({json.dumps(name + " - ")}) '
                                f'&& location.search === {json.dumps("?" + query)}')
            await page.run('new Promise((done) => setTimeout(() => requestAnimationFrame(() => '
                           'requestAnimationFrame(done)), 60))')
            await page.screenshot(file)

    await asyncio.gather(*[work() for _ in range(3)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('meters', nargs='*', default=DEFAULT)
    parser.add_argument('--url', default='http://localhost:8002')
    parser.add_argument('--levels', default='0,55,90')
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    pygame.display.init()
    cases = [(*m.split('/'), float(v)) for m in args.meters for v in args.levels.split(',')]
    files = [OUT / f'{folder}_{name}_{level:g}.png' for folder, name, level in cases]
    asyncio.run(web(args.url, cases, files))
    print(f'{"meter":34}{"level":>6}{"pixels that differ clearly":>30}')
    for (folder, name, level), file in zip(cases, files):
        expected = native(folder, name, level)
        actual = pygame.image.load(file).convert(expected)
        size = expected.get_size()
        # threshold counts the pixels within 60 of the expected colour
        same = pygame.transform.threshold(None, actual, None, (60, 60, 60), None, 0, expected)
        difference = expected.copy()
        difference.blit(actual, (0, 0), special_flags=pygame.BLEND_RGB_SUB)
        sheet = pygame.Surface((size[0] * 3, size[1]))
        for i, surface in enumerate((expected, actual, difference)):
            sheet.blit(surface, (i * size[0], 0))
        pygame.image.save(sheet, file)
        print(f'{folder + "/" + name:34}{level:6g}{100 * (1 - same / (size[0] * size[1])):29.2f}%')


if __name__ == '__main__':
    main()
