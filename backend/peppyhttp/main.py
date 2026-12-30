# SPDX-License-Identifier: GPL-3.0-only
"""peppy-http: PeppyMeter skins in the browser. Serves the page, the skins and the levels on one port."""
import argparse
import logging
from pathlib import Path

import socketio
from aiohttp import web

import settings as config
from levels import LevelSource
from skins import SkinLibrary

logger = logging.getLogger(__name__)
NO_CACHE = {'Cache-Control': 'no-cache'}


def create_app(settings: config.Settings, ui_dir: Path = config.UI_DIR) -> web.Application:
    # '*': the levels are public and read-only, and a proxy may change the host name
    sio = socketio.AsyncServer(async_mode='aiohttp', transports=['websocket'], cors_allowed_origins='*')
    app = web.Application()
    sio.attach(app, socketio_path='/socket.io')
    library = SkinLibrary(settings.skins.path)
    clients: set[str] = set()
    source = LevelSource(settings.levels, lambda levels: sio.emit('levels', levels))

    @sio.event
    async def connect(sid, _environ):
        clients.add(sid)
        source.start()
        await sio.emit('levels', source.current, to=sid)

    @sio.event
    async def disconnect(sid, *_reason):
        clients.discard(sid)
        if not clients:
            await source.stop()
            if clients:  # one connected during the stop
                source.start()

    async def skins(_request: web.Request) -> web.Response:
        defaults = settings.skins
        return web.json_response({
            'folders': library.overview(),
            'defaults': {'folder': defaults.folder, 'meter': defaults.meter, 'interval': defaults.random_interval},
        }, headers=NO_CACHE)

    async def skin_folder(request: web.Request) -> web.Response:
        folder = library.folder(request.match_info['folder'])
        if folder is None:
            raise web.HTTPNotFound(text='unknown skin folder')
        return web.json_response(folder, headers=NO_CACHE)

    async def skin_image(request: web.Request) -> web.StreamResponse:
        path = library.image(request.match_info['folder'], request.match_info['file'])
        if path is None or not path.is_file():
            raise web.HTTPNotFound(text='unknown image')
        # no-cache: the browser asks whether the file changed, an edited skin shows up at once
        return web.FileResponse(path, headers=NO_CACHE)

    def page(name: str):
        async def handler(_request: web.Request) -> web.StreamResponse:
            if not (ui_dir / name).is_file():
                raise web.HTTPNotFound(text='The web page is not built, run npm run build in ui/')
            return web.FileResponse(ui_dir / name, headers=NO_CACHE)
        return handler

    async def stop_source(_app: web.Application):
        await source.stop()

    app.router.add_get('/', page('index.html'))
    app.router.add_get('/demo.html', page('demo.html'))
    app.router.add_get('/api/skins', skins)
    app.router.add_get('/api/skins/{folder}', skin_folder)
    app.router.add_get('/skins/{folder}/{file}', skin_image)
    if (ui_dir / 'assets').is_dir():
        app.router.add_static('/assets', ui_dir / 'assets')
    app.on_shutdown.append(stop_source)
    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', help=f'configuration file, default {config.CONFIG_FILE}')
    parser.add_argument('--port', type=int, help='overrides the port of the configuration')
    parser.add_argument('--pipe', help='overrides the FIFO of the configuration')
    parser.add_argument('--version', action='version', version=f'peppy-http {config.VERSION}')
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format='%(levelname)s %(name)s: %(message)s')
    settings = config.load(args.config)
    if args.pipe:
        settings.levels.pipe = args.pipe
    logger.info('peppy-http %s', config.VERSION)
    web.run_app(create_app(settings), host=settings.server.host, port=args.port or settings.server.port,
                access_log=None, shutdown_timeout=1.0)


if __name__ == '__main__':
    main()
