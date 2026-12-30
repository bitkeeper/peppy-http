// SPDX-License-Identifier: GPL-3.0-only
/**
 * The meter page. URL options:
 *   folder, meter (name, list or random), interval (s), fps (limit), bg (CSS colour or transparent), delay (ms),
 *   levels (left,right,mono: fixed levels, no connection)
 */
import { io } from 'socket.io-client';
import { Renderer } from './renderer';
import { meterNames } from './rotation';
import type { Levels, Overview, SkinFolder } from './types';

const options = new URLSearchParams(location.search);
const stage = document.querySelector<HTMLElement>('#stage')!;
const message = document.querySelector<HTMLElement>('#message')!;
const renderer = new Renderer(stage);

function positive(name: string, fallback: number): number {
  const value = Number(options.get(name));
  return value > 0 ? value : fallback;
}

let latest: Levels = [0, 0, 0];
let pending = false;
let lastDraw = 0;
const minFrame = 1000 / positive('fps', 30);

/** Only the newest levels are drawn: older ones are overwritten when drawing is too slow. */
function receive(levels: Levels) {
  latest = levels;
  if (pending || !renderer.moves(levels)) return;
  pending = true;
  const wait = lastDraw + minFrame - performance.now() - 4; // the frame itself comes a little later
  if (wait > 0) setTimeout(() => requestAnimationFrame(draw), wait);
  else requestAnimationFrame(draw);
}

function draw(now: number) {
  pending = false;
  lastDraw = now;
  renderer.setLevels(latest);
}

/**
 * Calls back when the page comes into view or goes out of it: another tab, or an iframe that is scrolled away or has
 * `display: none`. A page can't see that something covers it, or `visibility: hidden` and `opacity: 0` on its iframe.
 */
function watchVisible(changed: (visible: boolean) => void) {
  let inView = false;
  let visible = false;
  const update = () => {
    const now = inView && !document.hidden;
    if (now === visible) return;
    visible = now;
    changed(visible);
  };
  document.addEventListener('visibilitychange', update);
  new IntersectionObserver((entries) => {
    inView = entries[entries.length - 1].isIntersecting;
    update();
  }).observe(document.documentElement);
}

/** The connection, not opened yet. */
function levelSocket() {
  const delay = positive('delay', 0);
  const socket = io({ path: new URL('socket.io', document.baseURI).pathname, transports: ['websocket'],
                      autoConnect: false });
  socket.on('levels', (levels: Levels) => {
    if (delay) setTimeout(receive, delay, levels);
    else receive(levels);
  });
  socket.on('connect', () => { message.textContent = ''; });
  const lost = () => {
    message.textContent = 'No connection, retrying…';
    receive([0, 0, 0]);
  };
  socket.on('disconnect', (reason) => { if (reason !== 'io client disconnect') lost(); });
  socket.on('connect_error', lost);
  return socket;
}

async function json<T>(url: string): Promise<T> {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${await response.text()} (${response.status})`);
  return response.json();
}

function fit(width: number, height: number) {
  stage.style.width = `${width}px`;
  stage.style.height = `${height}px`;
  const resize = () => {
    const scale = Math.min(innerWidth / width, innerHeight / height);
    const x = (innerWidth - width * scale) / 2;
    const y = (innerHeight - height * scale) / 2;
    stage.style.transform = `translate(${x}px, ${y}px) scale(${scale})`;
  };
  addEventListener('resize', resize);
  resize();
}

async function start() {
  document.body.style.background = options.get('bg') ?? 'black';
  const overview = await json<Overview>('api/skins');
  if (!overview.folders.length) throw new Error('No PeppyMeter skins found');
  const { defaults } = overview;
  const name = options.get('folder') ?? defaults.folder;
  const folder = await json<SkinFolder>(`api/skins/${encodeURIComponent(name)}`);
  fit(folder.width, folder.height);
  // the configured meter belongs to the configured folder
  const choice = options.get('meter') ?? (name === defaults.folder ? defaults.meter : 'random');
  const names = meterNames(choice, Object.keys(folder.meters));
  const url = (file: string) => `skins/${encodeURIComponent(name)}/${encodeURIComponent(file)}`;

  let shown = '';
  let visible = false;
  const next = async () => {
    const meter = names.next().value;
    if (meter === shown) return;
    await renderer.show(folder.meters[meter], url);
    shown = meter;
    document.title = `${meter} - peppy-http`;
    receive(latest);
  };
  const fixed = options.get('levels')?.split(',').map(Number);
  if (fixed?.length === 3) latest = fixed as Levels;
  await next();
  if (choice === 'random' || choice.includes(',')) {
    const interval = positive('interval', defaults.interval) * 1000;
    setInterval(() => { if (visible) next().catch(console.warn); }, interval);
  }
  // a page nobody sees doesn't need levels; without pages the server doesn't read the FIFO either
  const socket = fixed ? undefined : levelSocket();
  watchVisible((now) => {
    visible = now;
    if (visible) socket?.connect();
    else socket?.disconnect();
  });
}

// lets the application around an iframe react to a tap
addEventListener('click', () => {
  if (parent !== window) parent.postMessage({ type: 'peppy-http:tap' }, '*');
});

start().catch((error: Error) => { message.textContent = error.message; });
