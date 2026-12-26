// Electron 打包（Windows 便携版 zip）：Electron 运行时 + app（main/preload/gui）+ sidecar exe
// 用法：node build_portable.js   （需先 python scripts/build_sidecar.py 产出 dist/sidecar/）
const fs = require('fs');
const path = require('path');

const E = __dirname;
const ROOT = path.resolve(E, '..');
const VERSION = JSON.parse(fs.readFileSync(path.join(E, 'package.json'), 'utf8')).version;
const OUT = path.join(E, 'release');
const UNPACKED = path.join(OUT, 'sciforge-desktop');

function copy(src, dest, ignore = []) {
  const st = fs.statSync(src);
  if (st.isDirectory()) {
    fs.mkdirSync(dest, { recursive: true });
    for (const f of fs.readdirSync(src)) {
      if (ignore.includes(f) || f.startsWith('.')) continue;
      copy(path.join(src, f), path.join(dest, f), ignore);
    }
  } else {
    fs.mkdirSync(path.dirname(dest), { recursive: true });
    fs.copyFileSync(src, dest);
  }
}

fs.rmSync(UNPACKED, { recursive: true, force: true });
fs.mkdirSync(UNPACKED, { recursive: true });

// 1) Electron 运行时
copy(path.join(E, 'node_modules', 'electron', 'dist'), UNPACKED, ['resources']);
fs.renameSync(path.join(UNPACKED, 'electron.exe'), path.join(UNPACKED, 'sciforge-desktop.exe'));

// 2) resources/app：main/preload/package.json + gui/web
const app = path.join(UNPACKED, 'resources', 'app');
fs.mkdirSync(app, { recursive: true });
for (const f of ['main.js', 'preload.js']) fs.copyFileSync(path.join(E, f), path.join(app, f));
copy(path.join(ROOT, 'gui', 'web'), path.join(app, 'gui', 'web'));
fs.writeFileSync(path.join(app, 'package.json'),
  JSON.stringify({ name: 'sciforge-desktop', version: VERSION, main: 'main.js' }, null, 2));

// 3) resources/sidecar：冻结态 sidecar exe
const sidecarSrc = path.join(ROOT, 'dist', 'sidecar', 'sciforge-sidecar.exe');
if (!fs.existsSync(sidecarSrc)) {
  console.error('sidecar exe missing:', sidecarSrc, '— run scripts/build_sidecar.py first');
  process.exit(1);
}
copy(sidecarSrc, path.join(UNPACKED, 'resources', 'sidecar', 'sciforge-sidecar.exe'));

// 4) 统计
let n = 0, size = 0;
(function walk(d) {
  for (const f of fs.readdirSync(d)) {
    const p = path.join(d, f);
    const st = fs.statSync(p);
    if (st.isDirectory()) walk(p); else { n++; size += st.size; }
  }
})(UNPACKED);
console.log(`portable: ${UNPACKED}`);
console.log(`files=${n} size=${(size / 1048576).toFixed(0)}MB`);
console.log('exe:', fs.existsSync(path.join(UNPACKED, 'sciforge-desktop.exe')));
console.log('sidecar:', fs.existsSync(path.join(UNPACKED, 'resources', 'sidecar', 'sciforge-sidecar.exe')));
