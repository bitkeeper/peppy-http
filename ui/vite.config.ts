import { defineConfig } from 'vite';

const target = process.env.PEPPY_HTTP_BACKEND ?? 'http://localhost:8002';

export default defineConfig({
  base: './', // relative, so the page also works below a proxy path
  server: { proxy: { '/api': target, '/skins': target, '/socket.io': { target, ws: true } } },
});
