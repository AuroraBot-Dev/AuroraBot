import type { Plugin } from 'vite';

import { execFile } from 'node:child_process';
import { fileURLToPath } from 'node:url';

import tailwindcss from '@tailwindcss/vite';
import Vue from '@vitejs/plugin-vue';
import { defineConfig } from 'vite';

const root = fileURLToPath(new URL('../../', import.meta.url));
const port = 5174;

function inspections(): Plugin {
  return {
    name: 'aurora-editor-inspection',
    configureServer(server) {
      server.middlewares.use((request, response, next) => {
        const route = request.url?.match(/^\/__editor\/(catalog|default|simple|onboarding|custom)(\/preview)?$/u);
        if (!route?.[1]) return next();
        const host = request.headers.host;
        if (
          request.socket.remoteAddress !== '127.0.0.1' ||
          (host !== `127.0.0.1:${port}` && host !== `localhost:${port}`) ||
          request.headers.origin !== `http://${host}` ||
          request.method !== 'POST' ||
          request.headers['x-aurora-editor'] !== '1'
        ) {
          response.writeHead(403).end();
          return;
        }
        response.setHeader('Cache-Control', 'no-store');
        response.setHeader('Content-Type', 'application/json');
        const args = [
          'run',
          '--no-sync',
          '--no-env-file',
          'python',
          '-I',
          '-B',
          '-X',
          'utf8',
          'apps/aurora_editor/dev/query.py',
          route[1],
        ];
        if (route[2]) {
          const size = Number(request.headers['content-length']);
          if (!Number.isSafeInteger(size) || size <= 0 || size > 512 * 1024) {
            response.writeHead(413).end();
            return;
          }
          args.push('--preview');
        }
        const child = execFile(
          'uv',
          args,
          { cwd: root, timeout: 15_000, maxBuffer: 16 * 1024 * 1024, windowsHide: true },
          (error, stdout, stderr) => {
            if (error) {
              response.statusCode = 500;
              response.end(JSON.stringify({ error: stderr || error.message }));
            } else response.end(stdout);
          },
        );
        if (route[2] && child.stdin) request.pipe(child.stdin);
      });
    },
  };
}

export default defineConfig({
  plugins: [Vue(), tailwindcss(), inspections()],
  server: {
    host: '127.0.0.1',
    port,
    strictPort: true,
    cors: false,
    fs: { allow: ['.', '../../node_modules'] },
  },
});
