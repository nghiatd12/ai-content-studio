#!/usr/bin/env node
/**
 * Real Remotion headless MP4 render runner for AI Content Studio (M10).
 *
 * Usage:
 *   node scripts/render-video.mjs --props <props.json> --output <out.mp4> [--media-map <map.json>]
 *
 * - Starts an ephemeral localhost HTTP server (127.0.0.1) to serve local media assets cleanly
 *   (avoiding Windows file:// CORS restrictions in headless Chromium).
 * - Auto-detects local Chrome/Edge on Windows or falls back to Remotion Chrome Headless Shell.
 * - Caches webpack bundle in remotion/.remotion/bundle and invalidates when src/ changes.
 */

import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { bundle } from '@remotion/bundler';
import { renderMedia, selectComposition } from '@remotion/renderer';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const REMOTION_ROOT = path.resolve(__dirname, '..');

function parseArgs(argv) {
  const args = {};
  for (let i = 2; i < argv.length; i++) {
    const key = argv[i];
    if (key.startsWith('--')) {
      args[key.slice(2)] = argv[i + 1];
      i++;
    }
  }
  return args;
}

function detectBrowserExecutable() {
  if (process.env.REMOTION_BROWSER_EXECUTABLE && fs.existsSync(process.env.REMOTION_BROWSER_EXECUTABLE)) {
    return process.env.REMOTION_BROWSER_EXECUTABLE;
  }
  const candidates = [
    path.join(process.env.ProgramFiles || 'C:\\Program Files', 'Google', 'Chrome', 'Application', 'chrome.exe'),
    path.join(process.env['ProgramFiles(x86)'] || 'C:\\Program Files (x86)', 'Google', 'Chrome', 'Application', 'chrome.exe'),
    path.join(process.env.LOCALAPPDATA || '', 'Google', 'Chrome', 'Application', 'chrome.exe'),
    path.join(process.env['ProgramFiles(x86)'] || 'C:\\Program Files (x86)', 'Microsoft', 'Edge', 'Application', 'msedge.exe'),
    path.join(process.env.ProgramFiles || 'C:\\Program Files', 'Microsoft', 'Edge', 'Application', 'msedge.exe'),
  ];
  for (const c of candidates) {
    if (c && fs.existsSync(c)) {
      return c;
    }
  }
  return null;
}

function mimeForExt(filePath) {
  const ext = path.extname(filePath).toLowerCase();
  const map = {
    '.mp4': 'video/mp4',
    '.mov': 'video/quicktime',
    '.webm': 'video/webm',
    '.wav': 'audio/wav',
    '.mp3': 'audio/mpeg',
    '.m4a': 'audio/mp4',
    '.aac': 'audio/aac',
    '.ogg': 'audio/ogg',
    '.png': 'image/png',
    '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg',
    '.webp': 'image/webp',
  };
  return map[ext] || 'application/octet-stream';
}

function startLocalMediaServer(mediaMap) {
  return new Promise((resolve, reject) => {
    const server = http.createServer((req, res) => {
      const urlPath = (req.url || '').split('?')[0];
      const match = /^\/media\/([a-zA-Z0-9_\-]+)$/.exec(urlPath);
      if (!match || !mediaMap[match[1]]) {
        res.statusCode = 404;
        res.end('Not Found');
        return;
      }
      const targetPath = mediaMap[match[1]];
      if (!fs.existsSync(targetPath)) {
        res.statusCode = 404;
        res.end('File Missing');
        return;
      }
      const stat = fs.statSync(targetPath);
      const mime = mimeForExt(targetPath);
      const range = req.headers.range;

      res.setHeader('Accept-Ranges', 'bytes');
      res.setHeader('Access-Control-Allow-Origin', '*');

      if (range) {
        const parts = range.replace(/bytes=/, '').split('-');
        const start = parseInt(parts[0], 10);
        const end = parts[1] ? parseInt(parts[1], 10) : stat.size - 1;
        const chunkSize = end - start + 1;
        res.writeHead(206, {
          'Content-Range': `bytes ${start}-${end}/${stat.size}`,
          'Content-Length': chunkSize,
          'Content-Type': mime,
        });
        fs.createReadStream(targetPath, { start, end }).pipe(res);
      } else {
        res.writeHead(200, {
          'Content-Length': stat.size,
          'Content-Type': mime,
        });
        fs.createReadStream(targetPath).pipe(res);
      }
    });

    server.on('error', reject);
    server.listen(0, '127.0.0.1', () => {
      const addr = server.address();
      resolve({ server, port: addr.port });
    });
  });
}

function latestMtimeMs(dirPath) {
  let maxMtime = 0;
  for (const entry of fs.readdirSync(dirPath, { withFileTypes: true })) {
    const full = path.join(dirPath, entry.name);
    if (entry.isDirectory()) {
      maxMtime = Math.max(maxMtime, latestMtimeMs(full));
    } else {
      maxMtime = Math.max(maxMtime, fs.statSync(full).mtimeMs);
    }
  }
  return maxMtime;
}

async function ensureBundle() {
  const srcDir = path.join(REMOTION_ROOT, 'src');
  const outDir = path.join(REMOTION_ROOT, '.remotion', 'bundle');
  const stampFile = path.join(outDir, '.bundle-mtime');
  const srcMtime = latestMtimeMs(srcDir);

  if (fs.existsSync(stampFile)) {
    const saved = Number(fs.readFileSync(stampFile, 'utf-8').trim());
    if (saved >= srcMtime && fs.existsSync(path.join(outDir, 'index.html'))) {
      return outDir;
    }
  }

  fs.mkdirSync(outDir, { recursive: true });
  const serveUrl = await bundle({
    entryPoint: path.join(srcDir, 'index.ts'),
    outDir,
    onProgress: (p) => {
      if (p % 25 === 0) {
        console.log(`[remotion:bundle] ${p}%`);
      }
    },
  });
  fs.writeFileSync(stampFile, String(srcMtime), 'utf-8');
  return serveUrl;
}

function rewritePropsUrls(props, urlRewriteMap) {
  const cloned = JSON.parse(JSON.stringify(props));
  if (cloned.audio) {
    if (cloned.audio.voiceover_url && urlRewriteMap[cloned.audio.voiceover_url]) {
      cloned.audio.voiceover_url = urlRewriteMap[cloned.audio.voiceover_url];
    }
    if (cloned.audio.song_url && urlRewriteMap[cloned.audio.song_url]) {
      cloned.audio.song_url = urlRewriteMap[cloned.audio.song_url];
    }
    if (cloned.audio.music_url && urlRewriteMap[cloned.audio.music_url]) {
      cloned.audio.music_url = urlRewriteMap[cloned.audio.music_url];
    }
    if (cloned.audio.sfx_url && urlRewriteMap[cloned.audio.sfx_url]) {
      cloned.audio.sfx_url = urlRewriteMap[cloned.audio.sfx_url];
    }
  }
  if (Array.isArray(cloned.scenes)) {
    for (const sc of cloned.scenes) {
      if (sc.media_layer && sc.media_layer.asset_url && urlRewriteMap[sc.media_layer.asset_url]) {
        sc.media_layer.asset_url = urlRewriteMap[sc.media_layer.asset_url];
      }
      if (sc.layered_25d_scene && sc.layered_25d_scene.approvedKeyframeUrl && urlRewriteMap[sc.layered_25d_scene.approvedKeyframeUrl]) {
        sc.layered_25d_scene.approvedKeyframeUrl = urlRewriteMap[sc.layered_25d_scene.approvedKeyframeUrl];
      }
      if (sc.cartoon_3d_scene && sc.cartoon_3d_scene.approvedKeyframeUrl && urlRewriteMap[sc.cartoon_3d_scene.approvedKeyframeUrl]) {
        sc.cartoon_3d_scene.approvedKeyframeUrl = urlRewriteMap[sc.cartoon_3d_scene.approvedKeyframeUrl];
      }
    }
  }
  return cloned;
}

async function main() {
  const args = parseArgs(process.argv);
  if (!args.props || !args.output) {
    console.error('Usage: node scripts/render-video.mjs --props <props.json> --output <out.mp4> [--media-map <map.json>]');
    process.exit(2);
  }

  const rawProps = JSON.parse(fs.readFileSync(args.props, 'utf-8'));
  const rawMediaMap = args['media-map'] && fs.existsSync(args['media-map'])
    ? JSON.parse(fs.readFileSync(args['media-map'], 'utf-8'))
    : {};

  // Build local HTTP map: key -> absolute path, and originalUrl -> http://127.0.0.1:port/media/key
  const keyToFile = {};
  const urlRewriteMap = {};
  let idx = 0;
  for (const [origUrl, filePath] of Object.entries(rawMediaMap)) {
    idx += 1;
    const key = `asset_${idx}`;
    keyToFile[key] = filePath;
    urlRewriteMap[origUrl] = key;
  }

  const { server, port } = await startLocalMediaServer(keyToFile);
  for (const [origUrl, key] of Object.entries(urlRewriteMap)) {
    urlRewriteMap[origUrl] = `http://127.0.0.1:${port}/media/${key}`;
  }

  try {
    const inputProps = rewritePropsUrls(rawProps, urlRewriteMap);
    const serveUrl = await ensureBundle();
    const browserExecutable = detectBrowserExecutable();
    console.log(`[remotion:init] browser=${browserExecutable || 'managed-headless-shell'}`);

    const has3DScenes = Array.isArray(inputProps.scenes)
      && inputProps.scenes.some((s) => s && (s.renderer === 'THREE_2D_IN_3D' || s.renderer === 'PREMIUM_3D_CARTOON'));
    const glBackend = process.env.REMOTION_GL || (has3DScenes ? 'angle' : undefined);
    const defaultConcurrency = has3DScenes ? 1 : 4;
    const concurrency = Math.max(
      1,
      Math.min(has3DScenes ? 2 : 4, Number(process.env.REMOTION_CONCURRENCY || defaultConcurrency)),
    );

    const runWithGl = async (glOpt) => {
      const chromiumOptions = glOpt ? { gl: glOpt } : undefined;
      const composition = await selectComposition({
        serveUrl,
        id: 'AIContentStudioVideo',
        inputProps,
        browserExecutable,
        chromiumOptions,
      });

      console.log(
        `[remotion:composition] ${composition.width}x${composition.height} @ ${composition.fps}fps (${composition.durationInFrames} frames, 3d=${has3DScenes}, concurrency=${concurrency}, gl=${glOpt || 'default'})`,
      );

      fs.mkdirSync(path.dirname(path.resolve(args.output)), { recursive: true });

      let lastPrinted = -10;
      await renderMedia({
        composition,
        serveUrl,
        codec: 'h264',
        audioCodec: 'aac',
        pixelFormat: 'yuv420p',
        outputLocation: path.resolve(args.output),
        inputProps,
        browserExecutable,
        chromiumOptions,
        concurrency,
        onProgress: ({ progress }) => {
          const pct = Math.round(progress * 100);
          if (pct >= lastPrinted + 10 || pct === 100) {
            lastPrinted = pct;
            console.log(`[remotion:render] ${pct}%`);
          }
        },
      });
      return composition;
    };

    let composition;
    try {
      composition = await runWithGl(glBackend);
    } catch (firstErr) {
      if (has3DScenes && glBackend !== 'swiftshader') {
        console.warn(`[remotion:webgl-fallback] ANGLE failed (${firstErr?.message || firstErr}), retrying with swiftshader...`);
        composition = await runWithGl('swiftshader');
      } else {
        throw firstErr;
      }
    }

    const stat = fs.statSync(path.resolve(args.output));
    console.log(
      'REMOTION_RENDER_RESULT=' +
        JSON.stringify({
          output: path.resolve(args.output),
          width: composition.width,
          height: composition.height,
          fps: composition.fps,
          durationInFrames: composition.durationInFrames,
          sizeBytes: stat.size,
        }),
    );
  } finally {
    server.close();
  }
}

main().catch((err) => {
  console.error('[remotion:error]', err?.stack || err?.message || String(err));
  process.exit(1);
});
