// 渲染进程桥：window.sciforgeAPI（sidecar HTTP 转发 + 状态事件）
const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('sciforgeAPI', {
  get: apiPath => ipcRenderer.invoke('sciforge-get', apiPath),
  post: (apiPath, body) => ipcRenderer.invoke('sciforge-post', apiPath, body),
  onSidecarStatus: cb => ipcRenderer.on('sidecar-status', (_e, status) => cb(status)),
  platform: process.platform,
});
