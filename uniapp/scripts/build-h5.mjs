/**
 * H5 子路径构建：按环境变量注入 h5.router.base 与 API 基址，构建后还原 manifest。
 *   VITE_BASE=/uni/ VITE_API_BASE_URL=https://<域名> npm run build:h5:base
 * 未提供 VITE_BASE 时用 manifest 默认值 "/"（本机 dev:h5 不受影响）。
 */
import { spawnSync } from 'node:child_process';
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const manifestPath = resolve(root, 'src/manifest.json');
const original = readFileSync(manifestPath, 'utf8');

const base = process.env.VITE_BASE || '/';
const apiBase = process.env.VITE_API_BASE_URL || '';

const BASE_RE = /("h5"\s*:\s*\{[\s\S]*?"router"\s*:\s*\{[\s\S]*?"base"\s*:\s*")([^"]*)(")/;
if (!BASE_RE.test(original)) {
  console.error('[build-h5] 未在 manifest.json 中定位到 h5.router.base');
  process.exit(1);
}
const patched = original.replace(BASE_RE, `$1${base}$3`);
console.log(`[build-h5] 注入 h5.router.base = ${base}`);
if (apiBase) console.log(`[build-h5] 注入 VITE_API_BASE_URL = ${apiBase}`);
writeFileSync(manifestPath, patched);

const env = { ...process.env, VITE_BASE: base };
if (apiBase) env.VITE_API_BASE_URL = apiBase;

const result = spawnSync('npm', ['run', 'build:h5'], { cwd: root, stdio: 'inherit', env });

writeFileSync(manifestPath, original);
console.log('[build-h5] manifest.json 已还原');
process.exit(result.status ?? 1);
