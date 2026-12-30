"""Compares with the code of the installed PeppyMeter, skipped without it."""
import sys
from pathlib import Path

import pytest

from levels import LevelProcessor
from settings import LevelSettings
from skins import SkinLibrary

NATIVE = Path('/opt/peppymeter')
RECORDING = Path(__file__).parent / 'data' / 'levels.txt'
if not (NATIVE / 'datasource.py').is_file():
    pytest.skip('PeppyMeter is not installed', allow_module_level=True)
sys.dont_write_bytecode = True
sys.path.append(str(NATIVE))
import configfileparser as native  # noqa: E402
import datasource  # noqa: E402


@pytest.mark.parametrize('changes', [
    {}, {'mono_algorithm': 'maximum', 'smooth_buffer_size': 0}, {'stereo_algorithm': 'average'},
    {'volume_gain_db': -6.0, 'volume_curve': 5.0},
])
def test_levels_equal(changes):
    cfg = LevelSettings(volume_gain_db_source='', **changes)
    source = datasource.DataSource({native.DATA_SOURCE: {
        native.TYPE: 'constant', native.POLLING_INTERVAL: 0.04, native.PIPE_NAME: '', native.VOLUME_CONSTANT: 80.0,
        native.VOLUME_MIN: 0.0, native.VOLUME_MAX: 100.0, native.VOLUME_MAX_IN_PIPE: 100.0, native.STEP: 6,
        native.MONO_ALGORITHM: cfg.mono_algorithm, native.STEREO_ALGORITHM: cfg.stereo_algorithm,
        native.SMOOTH_BUFFER_SIZE: cfg.smooth_buffer_size, native.VOLUME_GAIN_DB: cfg.volume_gain_db,
        native.VOLUME_CURVE: cfg.volume_curve}})
    source.pipe = 0
    processor = LevelProcessor(cfg)
    samples = [tuple(map(int, line.split()[1:])) for line in RECORDING.read_text().splitlines()]
    assert len(samples) > 100
    for left, right in samples + [(0, 0)] * 6:
        source.get_latest_pipe_data = lambda: [left & 255, left >> 8, right & 255, right >> 8]
        assert processor.process(left, right) == pytest.approx(source.get_pipe_value())


def test_skins_equal():
    library = SkinLibrary(str(NATIVE))
    parser = object.__new__(native.ConfigFileParser)
    count = 0
    for info in library.overview():
        raw = native.ConfigParser()
        raw.read(NATIVE / info['name'] / 'meters.txt')
        assert info['meters'] == raw.sections()
        for name, meter in library.folder(info['name'])['meters'].items():
            count += 1
            if meter['type'] == 'linear':
                expected = parser.get_linear_section(raw, name, 'linear')
                assert [i['flip'] for i in meter['indicators']] == [expected[native.FLIP_LEFT_X],
                                                                    expected[native.FLIP_RIGHT_X]]
                assert (meter['indicators'][1]['x'], meter['indicators'][1]['y']) == (expected[native.RIGHT_X],
                                                                                     expected[native.RIGHT_Y])
            else:
                expected = parser.get_circular_section(raw, name, 'circular')
                if expected[native.CHANNELS] == 2:
                    assert (meter['needles'][1]['start'], meter['needles'][1]['stop']) == (
                        expected[native.RIGHT_START_ANGLE], expected[native.RIGHT_STOP_ANGLE])
            assert (meter['x'], meter['y']) == (expected[native.METER_X], expected[native.METER_Y])
    assert count
