import type { Plugin } from 'vite';

import { execFile } from 'node:child_process';
import { fileURLToPath } from 'node:url';

import tailwindcss from '@tailwindcss/vite';
import Vue from '@vitejs/plugin-vue';
import { defineConfig } from 'vite';

const root = fileURLToPath(new URL('../../', import.meta.url));
const port = 5174;

function inspections(): Plugin {
  let editing = false;
  return {
    name: 'aurora-editor-inspection',
    configureServer(server) {
      server.middlewares.use((request, response, next) => {
        if (!request.url?.startsWith('/__editor/')) return next();
        response.setHeader('Cache-Control', 'no-store');
        response.setHeader('Content-Type', 'application/json');
        const route = request.url.match(
          /^\/__editor\/(bots|bot\/[0-9a-f]{16}|catalog|default|simple|onboarding|custom|project)(?:\/(create|preview|asset|save))?$/u,
        );
        const host = request.headers.host;
        if (
          request.socket.remoteAddress !== '127.0.0.1' ||
          (host !== `127.0.0.1:${port}` && host !== `localhost:${port}`) ||
          request.headers.origin !== `http://${host}` ||
          request.method !== 'POST' ||
          request.headers['x-aurora-editor'] !== '1'
        ) {
          response.writeHead(403).end(JSON.stringify({ error: '不允许访问编辑服务' }));
          return;
        }
        if (!route?.[1]) {
          response.writeHead(404).end(JSON.stringify({ error: '未知的编辑入口' }));
          return;
        }
        const [, selection, action] = route;
        if (
          action &&
          (selection === 'catalog' ||
            (selection === 'bots') !== (action === 'create') ||
            (action === 'save' && !selection.startsWith('bot/')))
        ) {
          response.writeHead(400).end(JSON.stringify({ error: '当前入口不支持该操作' }));
          return;
        }
        const args = [
          'run',
          '--no-sync',
          '--no-env-file',
          'python',
          '-I',
          '-B',
          '-X',
          'utf8',
          'apps/aurora_editor/dev',
          selection,
        ];
        const exclusive = action === 'asset' || action === 'save' || action === 'create';
        if (action) {
          const size = Number(request.headers['content-length']);
          if (!Number.isSafeInteger(size) || size <= 0 || size > 512 * 1024) {
            response.writeHead(413).end(JSON.stringify({ error: '请求大小无效或超过 512 KiB' }));
            return;
          }
          if (exclusive) {
            if (editing) {
              response.writeHead(409).end(JSON.stringify({ error: '正在处理另一个编辑请求，请稍后重试' }));
              return;
            }
            editing = true;
          }
          args.push(`--${action}`);
        }
        const child = execFile(
          'uv',
          args,
          { cwd: root, timeout: 15_000, maxBuffer: 16 * 1024 * 1024, windowsHide: true },
          (error, stdout, stderr) => {
            if (exclusive) editing = false;
            if (error) {
              response.statusCode = 500;
              response.end(JSON.stringify({ error: stderr || error.message }));
            } else response.end(stdout);
          },
        );
        if (action && child.stdin) request.pipe(child.stdin);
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
