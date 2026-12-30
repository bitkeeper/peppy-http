# peppy-http

Shows [PeppyMeter](https://github.com/project-owner/PeppyMeter) skins in a web browser, live and without X. Made for
moOde, for use at a URL or in an iframe of another web application. Existing skin folders work unmodified.

```
peppy-alsa FIFO -> Python server (aiohttp, Socket.IO) -> browser
```

## Requirements

- moOde with `enable_peppyalsa` on. With CamillaDSP, its playback device must be moOde's `peppy` device.
- Skins in `/opt/peppymeter` (package `peppy-meter`). PeppyMeter itself must not run at the same time: both would read
  the same FIFO.

## Use

`http://<address>:8002/` shows the configured meter, `/demo.html` lets you try all skins.

| Option | Meaning | Default |
|---|---|---|
| `folder` | skin folder, such as `1280x400` | configuration |
| `meter` | a name, a list (`blue,bar`) or `random` | configuration |
| `interval` | seconds per meter for a list or `random` | configuration |
| `fps` | highest number of draws per second | 30 |
| `bg` | colour around the meter, or `transparent` | black |
| `delay` | milliseconds to wait before showing a level | 0 |

```html
<iframe src="http://<address>:8002/?folder=800x480&meter=blue&bg=transparent"></iframe>
```

The meter scales to the iframe and keeps its aspect ratio. A tap is reported to the surrounding page with
`postMessage({ type: 'peppy-http:tap' })`. The settings are in `/etc/peppy-http/peppy-http.conf`.

## Development

```sh
cd ui && npm ci && npm test && npm run build
cd backend && python3 -m pytest tests
python3 backend/peppyhttp/main.py --config config/peppy-http.conf
```

- `tools/compare.py`: compares skins with PeppyMeter's own drawing (needs a running server and Chromium)
- `tools/live_check.py`: measures movement and CPU use in headless Chromium
- `tools/record_fifo.py`: records the FIFO
- `tools/cdsp_to_fifo.py`: feeds CamillaDSP's levels into a private FIFO, to try things without changing moOde

Build the Debian package with `dpkg-buildpackage -us -uc -b`.

## Licence

GPL-3.0-only. The level, position and configuration rules follow PeppyMeter, Copyright PeppyMeter
peppy.player@gmail.com.
