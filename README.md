# peppy-http

Shows [PeppyMeter](https://github.com/project-owner/PeppyMeter) skins in a web browser, live and without X. Use it at a URL
or in an iframe of another web application. Existing skin folders work unmodified.

```
peppy-alsa FIFO -> Python server (aiohttp, Socket.IO) -> browser
```

## Requirements

- A Linux system that plays audio through ALSA with the [peppy-alsa](https://github.com/project-owner/peppyalsa) plugin.
  peppy-http only needs the named pipe (FIFO) that the plugin writes its levels to, and must be allowed to read it.
- PeppyMeter skin folders, by default in `/opt/peppymeter`. They are only read; PeppyMeter itself doesn't have to run.
- No other reader of the same pipe: PeppyMeter and peppy-http can't use it at the same time.

## Install

Build the package from [the repository](https://github.com/bitkeeper/peppy-http) and install it:

```sh
git clone https://github.com/bitkeeper/peppy-http.git
cd peppy-http
sudo apt build-dep .
dpkg-buildpackage -us -uc -b
sudo apt install ../peppy-http_*_all.deb
```

It runs as the service `peppy-http`. Report problems at [github.com/bitkeeper/peppy-http/issues](https://github.com/bitkeeper/peppy-http/issues).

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
`postMessage({ type: 'peppy-http:tap' })`.

## Configuration

The configuration file is `/etc/peppy-http/peppy-http.conf`. Values that are left out use the defaults below. Restart the
service after a change:

```sh
sudo systemctl restart peppy-http
```

**`[server]`**

| Setting | Meaning | Default |
|---|---|---|
| `host` | address to listen on; `127.0.0.1` allows only this machine | `0.0.0.0` (all) |
| `port` | port of the web page | `8002` |

**`[skins]`**

| Setting | Meaning | Default |
|---|---|---|
| `path` | folder with the PeppyMeter skin folders | `/opt/peppymeter` |
| `folder` | skin folder to use when the URL names none | `800x480` |
| `meter` | meter to use when the URL names none: a name, a list (`blue,bar`) or `random` | `random` |
| `random.interval` | seconds per meter for a list or `random` | `20` |

**`[levels]`**

| Setting | Meaning | Default |
|---|---|---|
| `pipe` | the pipe peppy-alsa writes to: `meter` in its ALSA configuration | `/tmp/peppymeter` |
| `sample.interval` | seconds between samples, at least 0.01 | `0.05` |
| `volume.max.in.pipe` | highest value in the pipe: `meter_max` in the ALSA configuration | `100` |
| `smooth.buffer.size` | number of samples to average; `0` or `1` for none | `4` |
| `mono.algorithm` | level of a single-needle meter: `average` or `maximum` of left and right | `average` |
| `stereo.algorithm` | `new` (the level as it is), `average` (with the previous one) or `logarithm` | `new` |
| `volume.gain.db` | gain in dB applied to the levels | `0` |
| `volume.gain.db.source` | file with an extra gain in dB, read continuously; ignored when missing, empty for none | `/tmp/peppy_gain_db` |
| `volume.curve` | strength of a logarithmic curve that lifts low levels; `0` for linear | `0` |

The names and rules in `[levels]` follow PeppyMeter. The service can't read files in home folders, so keep the skins and
the pipe elsewhere.

## Development

```sh
cd ui && npm ci && npm test && npm run build
cd backend && python3 -m pytest tests
python3 backend/peppyhttp/main.py --config config/peppy-http.conf
```

- `tools/compare.py`: compares skins with PeppyMeter's own drawing (needs a running server and Chromium)
- `tools/live_check.py`: measures movement and CPU use in headless Chromium
- `tools/record_fifo.py`: records the FIFO
- `tools/cdsp_to_fifo.py`: feeds CamillaDSP's levels into a private FIFO, to try things without peppy-alsa

## Licence

GPL-3.0-only. The level, position and configuration rules follow PeppyMeter, Copyright PeppyMeter
peppy.player@gmail.com.
