import { defineConfig, type Plugin } from 'vite';
import vue from '@vitejs/plugin-vue';
import tailwindcss from '@tailwindcss/vite';
import path from 'node:path';
import fs from 'node:fs';
import os from 'node:os';

// '환평준비' 탭의 개인 자료(scripts/build_eia_study.py 결과)를 개발 서버에서만 제공한다.
// 저장소가 공개라 자료는 저장소 밖에 있고, 빌드 결과에는 들어가지 않는다(apply: 'serve').
// 서버가 '::' 로 열려 같은 망의 다른 기기도 접속할 수 있으므로 이 경로는 본인 PC 에서만 응답한다.
function eiaStudyDev(): Plugin {
  const dir = process.env.EIA_STUDY_DIR ?? path.join(os.homedir(), '.asuradb-eia');
  const LOOPBACK = new Set(['127.0.0.1', '::1', '::ffff:127.0.0.1']);
  // 외부 사이트가 자기 도메인을 127.0.0.1 로 돌려 읽어 가는 것(DNS rebinding)을 막는다.
  // 이 미들웨어는 Vite 의 host 검사보다 먼저 실행되므로 여기서 직접 확인한다.
  const LOCAL_HOST = /^(localhost|127\.0\.0\.1|\[::1\])(:\d+)?$/i;
  return {
    name: 'eia-study-dev',
    apply: 'serve',
    configureServer(server) {
      server.middlewares.use('/asuraDB/__eia', (req, res) => {
        const name = (req.url ?? '').split('?')[0];
        const allowed = name === '/study.json' || /^\/((sum\/ep\d\d|doc\/\w+)\.html|audio\/ep\d\d\.mp3|pdf\/\w+\.pdf)$/.test(name);
        const file = path.join(dir, name);
        res.setHeader('Cache-Control', 'no-store');
        const site = req.headers['sec-fetch-site'];
        const local = LOOPBACK.has(req.socket.remoteAddress ?? '') && LOCAL_HOST.test(req.headers.host ?? '')
          && (site === undefined || site === 'same-origin' || site === 'none');
        if (!local) { res.statusCode = 403; res.end(); return; }
        if (!allowed || !fs.existsSync(file)) { res.statusCode = 404; res.end(); return; }
        res.setHeader('Content-Type', {
          '.json': 'application/json; charset=utf-8', '.html': 'text/html; charset=utf-8', '.mp3': 'audio/mpeg', '.pdf': 'application/pdf',
        }[path.extname(name)]!);
        // 음원은 중간부터 들을 수 있게 구간 요청을 받는다
        const size = fs.statSync(file).size;
        const range = /^bytes=(\d+)-(\d*)$/.exec(req.headers.range ?? '');
        const start = range ? Number(range[1]) : 0;
        const end = range?.[2] ? Math.min(Number(range[2]), size - 1) : size - 1;
        if (start > end) { res.statusCode = 416; res.end(); return; }
        res.setHeader('Accept-Ranges', 'bytes');
        res.setHeader('Content-Length', end - start + 1);
        if (range) { res.statusCode = 206; res.setHeader('Content-Range', `bytes ${start}-${end}/${size}`); }
        fs.createReadStream(file, { start, end }).pipe(res);
      });
    },
  };
}

export default defineConfig({
  base: '/asuraDB/',
  server: {
    host: '::',
    port: 5173,
  },
  plugins: [
    vue(),
    tailwindcss(),
    eiaStudyDev(),
  ],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
  build: {
    rollupOptions: {
      output: {
        chunkFileNames: 'assets/[name]-[hash].js',
        assetFileNames: 'assets/[name]-[hash][extname]',
      },
    },
  },
});
