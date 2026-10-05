/**
 * 租户小程序构建：按环境变量注入 mp-weixin.appid 与 API 基址，构建后还原 manifest。
 *   WX_APPID=<租户小程序AppID> VITE_API_BASE_URL=https://<租户域名> npm run build:mp-weixin:tenant
 * 未提供 WX_APPID 时使用 manifest 中的默认测试 appid。
 */
import { spawnSync } from 'node:child_process';
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const manifestPath = resolve(root, 'src/manifest.json');
const original = readFileSync(manifestPath, 'utf8');

const appid = process.env.WX_APPID || 'touristappid';
const apiBase = process.env.VITE_API_BASE_URL || '';

const APPID_RE = /("mp-weixin"\s*:\s*\{[\s\S]*?"appid"\s*:\s*")([^"]*)(")/;
if (!APPID_RE.test(original)) {
  console.error('[build-mp-weixin] 未在 manifest.json 中定位到 mp-weixin.appid');
  process.exit(1);
}
let patched = original.replace(APPID_RE, `$1${appid}$3`);
console.log(`[build-mp-weixin] 注入 mp-weixin.appid = ${appid || '(空)'}`);
if (apiBase) console.log(`[build-mp-weixin] 注入 VITE_API_BASE_URL = ${apiBase}`);
writeFileSync(manifestPath, patched);

const env = { ...process.env };
if (apiBase) env.VITE_API_BASE_URL = apiBase;

const result = spawnSync('npm', ['run', 'build:mp-weixin'], {
  cwd: root,
  stdio: 'inherit',
  env,
});

writeFileSync(manifestPath, original);
console.log('[build-mp-weixin] manifest.json 已还原');
process.exit(result.status ?? 1);
