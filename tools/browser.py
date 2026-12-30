# SPDX-License-Identifier: GPL-3.0-only
"""A headless Chromium controlled over its DevTools protocol, for the tools in this folder."""
import asyncio
import base64
import itertools
import shutil
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path

import aiohttp


class Page:
    def __init__(self, ws):
        self._ws, self._ids = ws, itertools.count(1)

    async def call(self, method: str, **params) -> dict:
        number = next(self._ids)
        await self._ws.send_json({'id': number, 'method': method, 'params': params})
        while True:
            reply = await self._ws.receive_json(timeout=60)
            if reply.get('id') == number:
                if 'error' in reply:
                    raise RuntimeError(f'{method}: {reply["error"]}')
                return reply['result']

    async def run(self, script: str):
        """The value of a script; a promise is awaited."""
        result = await self.call('Runtime.evaluate', expression=script, awaitPromise=True, returnByValue=True)
        if 'exceptionDetails' in result:
            raise RuntimeError(result['exceptionDetails'])
        return result['result'].get('value')

    async def open(self, url: str, width: int, height: int):
        await self.call('Emulation.setDeviceMetricsOverride', width=width, height=height, deviceScaleFactor=1,
                        mobile=False)
        await self.call('Page.navigate', url=url)

    async def wait_for(self, condition: str):
        for _ in range(200):
            if await self.run(condition):
                return
            await asyncio.sleep(0.05)
        raise TimeoutError(condition)

    async def screenshot(self, path: Path):
        path.write_bytes(base64.b64decode((await self.call('Page.captureScreenshot'))['data']))


@asynccontextmanager
async def browser():
    """Gives a function that opens a new page, and the process id of Chromium."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        process = await asyncio.create_subprocess_exec(
            shutil.which('chromium') or 'chromium', '--headless=new', '--hide-scrollbars', '--remote-debugging-port=0',
            f'--user-data-dir={profile}', 'about:blank', stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL)
        try:
            port_file = Path(profile) / 'DevToolsActivePort'
            for _ in range(200):
                if port_file.exists() and port_file.read_text().count('\n'):
                    break
                await asyncio.sleep(0.05)
            root = f'http://127.0.0.1:{port_file.read_text().split()[0]}'
            async with aiohttp.ClientSession() as session:
                async def new_page() -> Page:
                    async with session.put(f'{root}/json/new?about:blank') as reply:
                        address = (await reply.json())['webSocketDebuggerUrl']
                    return Page(await session.ws_connect(address, max_msg_size=0))
                yield new_page, process.pid
        finally:
            process.terminate()
            await process.wait()
