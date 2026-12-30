# SPDX-License-Identifier: GPL-3.0-only
# The meter rules follow configfileparser.py, meterfactory.py and needlefactory.py of PeppyMeter,
# Copyright 2016-2024 PeppyMeter peppy.player@gmail.com
"""PeppyMeter's skin folders as data for the browser, with all defaults and fallbacks resolved."""
import logging
import re
import struct
from configparser import ConfigParser, Error as ConfigError, SectionProxy
from pathlib import Path

logger = logging.getLogger(__name__)
METERS_FILE = 'meters.txt'
_FOLDER = re.compile(r'(\d+)x(\d+)')
_DIRECTIONS = ('left-right', 'right-left', 'bottom-top', 'top-bottom', 'edges-center', 'center-edges')


def image_size(path: Path) -> tuple[int, int]:
    """Width and height of a PNG or JPEG file, from its header."""
    with path.open('rb') as file:
        head = file.read(24)
        if head.startswith(b'\x89PNG\r\n\x1a\n') and len(head) == 24:
            return struct.unpack('>II', head[16:24])
        if head.startswith(b'\xff\xd8'):
            file.seek(2)
            while len(marker := file.read(4)) == 4 and marker[0] == 0xff:
                kind, length = marker[1], struct.unpack('>H', marker[2:])[0]
                if 0xc0 <= kind <= 0xcf and kind not in (0xc4, 0xc8, 0xcc):
                    height, width = struct.unpack('>xHH', file.read(5))
                    return width, height
                file.seek(length - 2, 1)
    raise ValueError(f'{path.name}: not a PNG or JPEG image')


def _boolean(section: SectionProxy, key: str) -> bool:
    return (section.get(key) or '').strip().lower() in ('1', 'true', 'yes', 'on')


class _Folder:
    def __init__(self, path: Path):
        self.path = path
        self.width, self.height = (int(v) for v in _FOLDER.match(path.name).groups())
        self.images: set[str] = set()
        self.meters: dict[str, dict] = {}
        self.mtime = (path / METERS_FILE).stat().st_mtime_ns
        parser = ConfigParser(interpolation=None, strict=False)
        parser.read(path / METERS_FILE, encoding='utf-8')
        for name in parser.sections():
            try:
                self.meters[name] = self._meter(parser[name])
            except (ValueError, KeyError, TypeError, OSError, ConfigError) as exp:
                logger.warning('%s: meter %s skipped: %s', path.name, name, exp)

    def _image(self, name: str | None) -> dict | None:
        if not name:
            return None
        if Path(name).name != name:
            raise ValueError(f'image {name!r} is outside the folder')
        width, height = image_size(self.path / name)
        self.images.add(name)
        return {'src': name, 'width': width, 'height': height}

    def _required_image(self, section: SectionProxy, key: str) -> dict:
        image = self._image(section[key])
        if image is None:
            raise ValueError(f'{key} is empty')
        return image

    def _meter(self, s: SectionProxy) -> dict:
        kind = s['meter.type']
        meter = {
            'type': kind,
            'x': s.getint('meter.x', 0),
            'y': s.getint('meter.y', 0),
            'screenBackground': self._image(s.get('screen.bgr')),
            'background': self._required_image(s, 'bgr.filename'),
            'foreground': self._image(s.get('fgr.filename')),
            'indicator': self._required_image(s, 'indicator.filename'),
        }
        if kind == 'circular':
            meter.update(self._circular(s))
        elif kind == 'linear':
            meter.update(self._linear(s))
        else:
            raise ValueError(f'unknown meter.type {kind!r}')
        return meter

    @staticmethod
    def _circular(s: SectionProxy) -> dict:
        start, stop = s.getint('start.angle'), s.getint('stop.angle')

        def needle(channel: int, side: str, first, last, flip: bool) -> dict:
            if first is None or last is None:
                raise ValueError('start.angle or stop.angle is missing')
            return {'channel': channel, 'x': int(s[f'{side}.origin.x']), 'y': int(s[f'{side}.origin.y']),
                    'start': first, 'stop': last, 'flip': flip}

        if int(s['channels']) == 1:
            needles = [needle(2, 'mono', start, stop, False)]
        else:
            left = (s.getint('left.start.angle', start), s.getint('left.stop.angle', stop))
            right = (s.getint('right.start.angle', start), s.getint('right.stop.angle', stop))
            left_flip = _boolean(s, 'left.needle.flip')
            # PeppyMeter reuses the left needle images when the angles are equal, also their flip
            right_flip = left_flip if left == right else _boolean(s, 'right.needle.flip')
            needles = [needle(0, 'left', *left, left_flip), needle(1, 'right', *right, right_flip)]
        # one range for both needles, also when the right one has other angles
        first = needles[0]['start'] if start is None else start
        last = needles[0]['stop'] if stop is None else stop
        steps = int(s['steps.per.degree'])
        if steps < 1:
            raise ValueError('steps.per.degree must be at least 1')
        return {'needles': needles, 'stepsPerDegree': steps, 'distance': int(s['distance']),
                'range': abs(first - last) if first != last else abs(first) + abs(last)}

    @staticmethod
    def _linear(s: SectionProxy) -> dict:
        direction = s.get('direction') or 'left-right'
        if direction not in _DIRECTIONS:
            raise ValueError(f'unknown direction {direction!r}')
        regular, overload = int(s['position.regular']), s.getint('position.overload', 0)
        width, overload_width = int(s['step.width.regular']), s.getint('step.width.overload', 0)
        # visible length per step; PeppyMeter shows at least one pixel
        lengths = [0] + [n * width for n in range(1, regular + 1)]
        lengths += [regular * width + n * overload_width for n in range(1, overload + 1)]
        return {'direction': direction, 'single': s.get('indicator.type') == 'single',
                'lengths': [length or 1 for length in lengths],
                'indicators': [{'channel': channel, 'x': int(s[f'{side}.x']), 'y': int(s[f'{side}.y']),
                                'flip': _boolean(s, f'flip.{side}.x')}
                               for channel, side in enumerate(('left', 'right'))]}


class SkinLibrary:
    """The skin folders below a path; changed files are read again."""

    def __init__(self, path: str):
        self._path = Path(path)
        self._folders: dict[str, _Folder] = {}

    def _names(self) -> list[str]:
        try:
            names = [p.name for p in self._path.iterdir() if _FOLDER.match(p.name) and (p / METERS_FILE).is_file()]
        except OSError as exp:
            logger.warning('no skins: %s', exp)
            return []
        return sorted(names, key=lambda n: (*map(int, _FOLDER.match(n).groups()), n))

    def _folder(self, name: str) -> _Folder | None:
        if name not in self._names():
            return None
        cached = self._folders.get(name)
        try:
            if cached is None or cached.mtime != (self._path / name / METERS_FILE).stat().st_mtime_ns:
                cached = self._folders[name] = _Folder(self._path / name)
        except (OSError, ConfigError, UnicodeDecodeError) as exp:
            logger.warning('%s: folder skipped: %s', name, exp)
            return None
        return cached

    def overview(self) -> list[dict]:
        folders = [(name, self._folder(name)) for name in self._names()]
        return [{'name': name, 'width': f.width, 'height': f.height, 'meters': list(f.meters)}
                for name, f in folders if f and f.meters]

    def folder(self, name: str) -> dict | None:
        folder = self._folder(name)
        return folder and {'name': name, 'width': folder.width, 'height': folder.height, 'meters': folder.meters}

    def image(self, folder_name: str, file_name: str) -> Path | None:
        """The path of an image, only when a meter of the folder uses it."""
        folder = self._folder(folder_name)
        return folder.path / file_name if folder and file_name in folder.images else None
