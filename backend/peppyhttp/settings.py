# SPDX-License-Identifier: GPL-3.0-only
"""The configuration file and its defaults."""
import os
from configparser import ConfigParser
from dataclasses import dataclass, fields
from pathlib import Path

VERSION = '0.1.1'
_ROOT = Path(__file__).resolve().parents[2]
UI_DIR = Path(os.environ.get('PEPPY_HTTP_UI_DIR', _ROOT / 'ui' / 'dist'))
CONFIG_FILE = os.environ.get('PEPPY_HTTP_CONFIG', '/etc/peppy-http/peppy-http.conf')


@dataclass
class LevelSettings:
    pipe: str = '/tmp/peppymeter'
    sample_interval: float = 0.05
    volume_max_in_pipe: float = 100.0
    smooth_buffer_size: int = 4
    mono_algorithm: str = 'average'
    stereo_algorithm: str = 'new'
    volume_gain_db: float = 0.0
    volume_gain_db_source: str = '/tmp/peppy_gain_db'
    volume_curve: float = 0.0


@dataclass
class SkinSettings:
    path: str = '/opt/peppymeter'
    folder: str = '800x480'
    meter: str = 'random'
    random_interval: float = 20.0


@dataclass
class ServerSettings:
    host: str = '0.0.0.0'
    port: int = 8002


@dataclass
class Settings:
    server: ServerSettings
    skins: SkinSettings
    levels: LevelSettings


def _section(parser: ConfigParser, name: str, cls):
    values = {}
    for field in fields(cls):
        raw = parser.get(name, field.name.replace('_', '.'), fallback=None)
        if raw is not None:
            values[field.name] = type(field.default)(raw)
    return cls(**values)


def load(path: str | os.PathLike | None = None) -> Settings:
    """Read the settings; a missing file gives the defaults, an invalid value a ValueError."""
    parser = ConfigParser(interpolation=None)
    parser.read(path or CONFIG_FILE)
    settings = Settings(_section(parser, 'server', ServerSettings), _section(parser, 'skins', SkinSettings),
                        _section(parser, 'levels', LevelSettings))
    if settings.levels.sample_interval < 0.01:
        raise ValueError('sample.interval must be at least 0.01')
    return settings
