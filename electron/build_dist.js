// T46：electron-builder 打包 Windows nsis（electron + gui/web + sidecar 全打包）
// 用法：node build_dist.js（electron/ 目录下运行）
const fs = require('fs');
const path = require('path');
const { execSync } = require('child_process');

const ROOT = path.resolve(__dirname, '..');
const E = __dirname;

// 1) 准备 app 资源：把 gui/web、sidecar.py、cli、sessions、core 拷进 electron/app/
const appDir = path.join(E, 'app');
fs.rmSync(appDir, { recursive: true, force: true });
fs.mkdirSync(appDir, { recursive: true });
function copy(src, dest) {
  if (!fs.existsSync(src)) return;
  const st = fs.statSync(src);
  if (st.isDirectory()) {
    fs.mkdirSync(dest, { recursive: true });
    for (const f of fs.readdirSync(src)) {
      if (f === '__pycache__' || f === 'node_modules' || f.startsWith('.')) continue;
      copy(path.join(src, f), path.join(dest, f));
    }
  } else {
    fs.copyFileSync(src, dest);
  }
}
copy(path.join(ROOT, 'gui', 'web'), path.join(appDir, 'gui', 'web'));
copy(path.join(ROOT, 'sessions'), path.join(appDir, 'sessions'));
copy(path.join(ROOT, 'sidecar.py'), path.join(appDir, 'sidecar.py'));
console.log('app resources copied');

// 2) main.js 路径适配：打包后 sidecar.py 在 resources/app 内，python 需要打包便携版或系统 python。
//    简化方案：main.js 已有 sidecar 失败回退（UI 走演示模式），打包版优先找 resources/sidecar-python。
// 3) electron-builder 已在 package.json build 段配置，直接调 CLI
const cfg = JSON.parse(fs.readFileSync(path.join(E, 'package.json'), 'utf8'));
cfg.build = cfg.build || {};
cfg.build.files = ['main.js', 'preload.js', 'app/**/*'];
cfg.build.extraResources = [
  { from: path.join(ROOT, '.venv', 'Scripts', 'python.exe'), to: 'sidecar/python.exe' },
  { from: path.join(ROOT, '.venv', 'Lib'), to: 'sidecar/Lib' },
  { from: path.join(ROOT, 'gui', 'web'), to: 'gui/web' },
  { from: path.join(ROOT, 'sidecar.py'), to: 'sidecar/sidecar.py' },
  { from: path.join(appDir, 'sessions'), to: 'sessions' },
  { from: path.join(ROOT, 'core'), to: 'core' },
];
cfg.build.win = { target: 'nsis', icon: undefined };
cfg.build.nsis = { oneClick: false, allowToChangeInstallationDirectory: true, perMachine: false };
cfg.build.directories = { output: 'release' };
fs.writeFileSync(path.join(E, 'package.json'), JSON.stringify(cfg, null, 2));
console.log('package.json build config updated');

// 4) 执行 electron-builder（跳过原生依赖重建——纯 JS 应用）
try {
  execSync('npx electron-builder --win nsis --x64', {
    cwd: E,
    stdio: 'inherit',
    env: {
      ...process.env,
      ELECTRON_BUILDER_BINARIES_MIRROR: 'https://npmmirror.com/mirrors/electron-builder-binaries/',
      CSC_IDENTITY_AUTO_DISCOVERY: 'false',
    },
    timeout: 15 * 60 * 1000,
  });
  console.log('BUILD OK');
} catch (e) {
  console.error('BUILD FAILED:', e.message?.slice(0, 300));
  process.exit(1);
}
