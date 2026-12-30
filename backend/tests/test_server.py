import asyncio
import os
import struct
from contextlib import asynccontextmanager

import pytest
import socketio
from aiohttp.test_utils import TestClient, TestServer

from main import create_app
from settings import LevelSettings, ServerSettings, Settings, SkinSettings, load

PNG = b'\x89PNG\r\n\x1a\n\0\0\0\rIHDR' + struct.pack('>II', 40, 20)
METER = """
[good]
meter.type = linear
channels = 2
bgr.filename = a.png
indicator.filename = a.png
left.x = 1
left.y = 2
right.x = 3
right.y = 4
position.regular = 2
step.width.regular = 10
[no-image]
meter.type = linear
bgr.filename = missing.png
[outside]
meter.type = linear
bgr.filename = ../secret.png
[no-type]
channels = 2
"""


@asynccontextmanager
async def running(tmp_path):
    skins = tmp_path / 'skins'
    (skins / '40x20-test').mkdir(parents=True)
    (skins / '40x20-test' / 'meters.txt').write_text(METER)
    (skins / '40x20-test' / 'a.png').write_bytes(PNG)
    (skins / '10x10-broken').mkdir()
    (skins / '10x10-broken' / 'meters.txt').write_text('no section = 1')
    (skins / 'secret.png').write_bytes(PNG)
    levels = LevelSettings(pipe=str(tmp_path / 'fifo'), sample_interval=0.02, volume_gain_db_source='')
    app = create_app(Settings(ServerSettings(), SkinSettings(path=str(skins)), levels), tmp_path)
    async with TestClient(TestServer(app)) as client:
        yield client


def test_skins(tmp_path):
    async def run():
        async with running(tmp_path) as client:
            overview = await (await client.get('/api/skins')).json()
            assert [(f['name'], f['meters']) for f in overview['folders']] == [('40x20-test', ['good'])]
            meter = (await (await client.get('/api/skins/40x20-test')).json())['meters']['good']
            assert meter['lengths'] == [1, 10, 20]
            assert (await client.get('/skins/40x20-test/a.png')).status == 200
            for path in ('/skins/40x20-test/meters.txt', '/skins/40x20-test/..%2Fsecret.png',
                         '/skins/..%2Fskins/secret.png', '/skins/40x20-test/%2Fetc%2Fpasswd', '/api/skins/unknown'):
                assert (await client.get(path)).status == 404, path
    asyncio.run(run())


def test_levels(tmp_path):
    async def run():
        async with running(tmp_path) as client:
            received = []
            sio = socketio.AsyncClient()
            sio.on('levels', received.append)
            await sio.connect(str(client.make_url('/')), transports=['websocket'])
            await asyncio.sleep(0.1)
            assert received == [[0, 0, 0]]  # the current value, and nothing more without a FIFO
            os.mkfifo(tmp_path / 'fifo')
            await asyncio.sleep(0.1)
            fd = os.open(tmp_path / 'fifo', os.O_WRONLY | os.O_NONBLOCK)  # fails when the server isn't reading
            for _ in range(40):
                os.write(fd, struct.pack('<HH', 80, 40))
                await asyncio.sleep(0.01)
            assert [80, 40, 60] in received
            await asyncio.sleep(0.2)
            assert received[-1] == [0, 0, 0]
            count = len(received)
            await asyncio.sleep(0.1)
            assert len(received) == count  # silence is not sent
            await sio.disconnect()
            await asyncio.sleep(0.1)
            with pytest.raises(BrokenPipeError):  # closed without clients
                os.write(fd, b'\0\0\0\0')
            os.close(fd)
    asyncio.run(run())


def test_shipped_config_has_the_defaults():
    from pathlib import Path
    defaults = Settings(ServerSettings(), SkinSettings(), LevelSettings())
    assert load(Path(__file__).resolve().parents[2] / 'config' / 'peppy-http.conf') == defaults
