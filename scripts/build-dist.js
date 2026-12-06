#!/usr/bin/env node
/**
 * scripts/build-dist.js
 * Làm rối mã nguồn JS (public/js/*.js và public/app.js) khi build trên Cloudflare Pages.
 * - Trên Cloudflare Pages (CF_PAGES === '1'): ghi đè trực tiếp trong container build (giữ nguyên sw.js).
 * - Khi chạy local: copy public/ sang dist/ và làm rối trong dist/ để test an toàn.
 */

const fs = require('fs');
const path = require('path');
const { execFileSync } = require('child_process');

const ROOT = path.resolve(__dirname, '..');
const PUBLIC_DIR = path.join(ROOT, 'public');
const DIST_DIR = path.join(ROOT, 'dist');
const IS_CF_PAGES = process.env.CF_PAGES === '1';

const TARGET_DIR = IS_CF_PAGES ? PUBLIC_DIR : DIST_DIR;

if (!IS_CF_PAGES) {
  fs.rmSync(DIST_DIR, { recursive: true, force: true });
  fs.cpSync(PUBLIC_DIR, DIST_DIR, { recursive: true });
  console.log('[build-dist] Copied public/ -> dist/');
} else {
  console.log('[build-dist] CF_PAGES=1 detected, obfuscating in-place inside public/');
}

const jsTargets = [
  path.join(TARGET_DIR, 'js'),
  path.join(TARGET_DIR, 'app.js'),
];

const commonFlags = [
  '--yes',
  'javascript-obfuscator',
  '--compact', 'true',
  '--control-flow-flattening', 'false',
  '--dead-code-injection', 'false',
  '--disable-console-output', 'true',
  '--identifier-names-generator', 'hexadecimal',
  '--rename-globals', 'false',
  '--self-defending', 'false',
  '--source-map', 'false',
  '--string-array', 'true',
  '--string-array-encoding', 'base64',
];

for (const target of jsTargets) {
  if (!fs.existsSync(target)) continue;
  console.log(`[build-dist] Obfuscating ${path.relative(ROOT, target)}...`);
  execFileSync('npx', [...commonFlags, target, '--output', target], {
    stdio: 'inherit',
  });
}

console.log('[build-dist] Done.');
