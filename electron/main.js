// sciforge-desktop Electron 壳
// 架构：Electron 主进程 spawn Python sidecar（本地 HTTP API，复用 gui.tool_registry 内核），
// 渲染进程加载 gui/web/index.html（OpenCode 风格 UI），通过 window.sciforgeAPI 桥调用。
const { app, BrowserWindow, ipcMain } = require('electron');
const { spawn } = require('child_process');
const path = require('path');
const http = require('http');
const fs = require('fs');

let win = null;
let sidecar = null;
const SIDECAR_PORT = 8791;

function sidecarUrl() {
  return `http://127.0.0.1:${SIDECAR_PORT}`;
}

function get(path, cb) {
  http.get(`${sidecarUrl()}${path}`, res => {
    let d = '';
    res.on('data', c => (d += c));
    res.on('end', () => cb(d));
  }).on('error', () => cb(null));
}

function startSidecar() {
  // 优先级：打包版 sciforge-sidecar.exe（resources/sidecar/）> 开发态 .venv python -m cli serve
  const isPackaged = !!app.isPackaged || __dirname.includes(path.sep + 'resources' + path.sep + 'app');
  const bundled = path.join(process.resourcesPath || path.join(__dirname, '..'), 'sidecar',
                            process.platform === 'win32' ? 'sciforge-sidecar.exe' : 'sciforge-sidecar');
  if (isPackaged && fs.existsSync(bundled)) {
    sidecar = spawn(bundled, ['--port', String(SIDECAR_PORT)], { stdio: 'ignore' });
  } else {
    const repoRoot = path.join(__dirname, '..');
    const py = process.platform === 'win32'
      ? path.join(repoRoot, '.venv', 'Scripts', 'python.exe')
      : path.join(repoRoot, '.venv', 'bin', 'python');
    sidecar = spawn(py, ['-m', 'cli', 'serve', '--port', String(SIDECAR_PORT)], {
      cwd: repoRoot, stdio: 'ignore',
    });
  }
  sidecar.on('error', () => { /* sidecar 缺失时 UI 走离线演示模式 */ });
}

function waitForSidecar(tries, cb) {
  get('/health', d => {
    if (d) cb(true);
    else if (tries > 0) setTimeout(() => waitForSidecar(tries - 1, cb), 500);
    else cb(false);
  });
}

function createWindow() {
  win = new BrowserWindow({
    width: 1280,
    height: 860,
    minWidth: 760,
    backgroundColor: '#0f1115',
    autoHideMenuBar: true,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
    },
  });
  // 打包版 gui 在 resources/app/gui；开发态在仓库根 gui/
  const guiIndex = fs.existsSync(path.join(__dirname, 'gui', 'web', 'index.html'))
    ? path.join(__dirname, 'gui', 'web', 'index.html')
    : path.join(__dirname, '..', 'gui', 'web', 'index.html');
  win.loadFile(guiIndex);
}

app.whenReady().then(() => {
  startSidecar();
  waitForSidecar(20, ok => {
    if (win) win.webContents.send('sidecar-status', ok ? 'online' : 'offline');
  });
  createWindow();
  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow();
  });
});

app.on('window-all-closed', () => {
  if (sidecar) sidecar.kill();
  app.quit();
});

// IPC：渲染进程 → sidecar HTTP 转发（绕开 CORS，统一入口）
ipcMain.handle('sciforge-get', (_e, apiPath) =>
  new Promise(resolve => get(apiPath, d => resolve(d))));

ipcMain.handle('sciforge-post', (_e, apiPath, body) =>
  new Promise(resolve => {
    const data = JSON.stringify(body || {});
    const req = http.request(`${sidecarUrl()}${apiPath}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(data) },
    }, res => {
      let d = '';
      res.on('data', c => (d += c));
      res.on('end', () => resolve(d));
    });
    req.on('error', () => resolve(null));
    req.write(data);
    req.end();
  }));
