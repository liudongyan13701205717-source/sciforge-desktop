/* ── OpenCode 风格桌面应用壳（oc-app.js）──
   结构按 packages/desktop features 复刻：
   - 左栏 sidebar：会话列表 / 课题 / 文献（窄，可折叠）
   - 中栏：titlebar + timeline（oc-timeline.js）+ composer（斜杠命令弹层、↑↓ 历史、拖拽文件）
   - 右栏 dock：工具 / 总览 / 截稿 / 实验（tab，可拖宽，持久化）
   - 空态：新会话引导（OpenCode 新 session 的 wordmark 空屏）
   - Ctrl+K switcher、Ctrl+, settings（opencode-shell.js）
   数据经 sidecar（app.js bootViaSidecar 已接）；本模块接管布局与渲染，不破坏既有 app.js 逻辑。 */
(function () {
  'use strict';
  const OC = (window.OC = window.OC || {});
  const $ = s => document.querySelector(s);
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  OC.cfg = OC.cfg || JSON.parse(localStorage.getItem('oc.cfg') || '{}');

  /* ── 布局：把旧三区 DOM 重组为 OpenCode 结构 ── */
  OC.mountLayout = function () {
    const app = $('#app');
    if (!app || app.dataset.ocMounted) return;
    app.dataset.ocMounted = '1';
    app.innerHTML =
      '<aside id="oc-side">' +
        '<div class="oc-side-top"><button id="oc-new-chat" class="oc-new">＋ 新对话</button></div>' +
        '<div class="oc-side-scroll">' +
          '<div class="oc-side-sec"><div class="oc-side-h">会话</div><div id="oc-sessions"></div></div>' +
          '<div class="oc-side-sec"><div class="oc-side-h">课题</div><div id="oc-projects"></div></div>' +
          '<div class="oc-side-sec"><div class="oc-side-h">文献</div><div id="oc-lit"></div></div>' +
        '</div>' +
        '<div class="oc-side-foot"><button id="oc-side-settings" class="oc-ic" title="设置 (Ctrl+,)">⚙</button>' +
        '<span id="oc-side-status" class="oc-dim">●</span></div>' +
      '</aside>' +
      '<main id="oc-main">' +
        '<header id="oc-titlebar"><span class="oc-product">sciforge</span><span class="oc-dim">·</span>' +
        '<span id="oc-mode" class="oc-dim">本地</span><span class="oc-dim">·</span>' +
        '<span id="oc-session-name" class="oc-dim">新对话</span></header>' +
        '<div id="oc-tl-wrap"><div id="oc-timeline"></div>' +
        '<div id="oc-empty" class="oc-empty">' +
          '<div class="oc-wordmark">sci<b>forge</b></div>' +
          '<div class="oc-empty-sub">科研工作台 · ' + (OC.cfg.toolCount || '') + ' 工具</div>' +
          '<div class="oc-suggest">' +
            '<button class="oc-chip" data-q="帮我调研模型剪枝近两年的进展并写开题包">📋 开题包</button>' +
            '<button class="oc-chip" data-q="导入我的 Zotero 库并分析研究缺口">📚 文献缺口</button>' +
            '<button class="oc-chip" data-q="体检这份数据 /data">🧪 数据体检</button>' +
            '<button class="oc-chip" data-q="/help">⌨ 查看全部命令</button>' +
          '</div>' +
        '</div>' +
        '<button id="oc-jump" class="oc-jump" style="display:none">↓ 跳到最新</button></div>' +
        '<div id="oc-composer-wrap">' +
          '<div id="oc-pills"></div>' +
          '<div id="oc-dropzone">松开以附加文件</div>' +
          '<div id="oc-composer-box">' +
            '<textarea id="oc-composer" rows="1" placeholder="给 sciforge 发消息…  / 命令  @ 工具  Ctrl+K 切换"></textarea>' +
            '<div id="oc-composer-bar">' +
              '<span class="oc-dim" id="oc-ctx">ctx —</span>' +
              '<span class="oc-spacer"></span>' +
              '<button id="oc-interrupt" class="oc-ic" title="中断 (Esc)" style="display:none">■</button>' +
              '<button id="oc-send" class="oc-send" title="发送 (⏎)">➤</button>' +
            '</div>' +
          '</div>' +
          '<div id="oc-slash" class="oc-slash" style="display:none"></div>' +
        '</div>' +
      '</main>' +
      '<aside id="oc-dock"><div id="oc-dock-tabs"></div><div id="oc-dock-body"></div><div id="oc-dock-resize"></div></aside>';
    // 旧 app.js 的关键 DOM 钩子重挂到新结构里（保持兼容，不报错）
    ['chat', 'composer', 'sessions', 'projects', 'tool-tree', 'statusbar', 'tool-filter', 'lit-list',
     'tool-form', 'approval-form', 'session-overlay', 'search-overlay', 'paper-panel', 'review-panel',
     'latex-panel', 'templates-panel', 'home-panel', 'lab-panel', 'help-overlay', 'tool-overlay'].forEach(id => {
      if (!document.getElementById(id)) {
        const d = document.createElement('div');
        d.id = id;
        d.style.display = 'none';
        document.body.appendChild(d);
      }
    });
    OC.tlInit($('#oc-timeline'));
    OC.wireComposer();
    OC.wireDock();
    OC.wireSidebar();
    OC.applyNarrow();
    window.addEventListener('resize', OC.applyNarrow);
    // 发送按钮
    $('#oc-send').onclick = () => OC.send();
    $('#oc-interrupt').onclick = () => { if (OC.interrupt) OC.interrupt(); };
  };

  /* ── 侧栏 ── */
  OC.wireSidebar = function () {
    $('#oc-new-chat').onclick = () => OC.newSession();
    $('#oc-side-settings').onclick = () => OC.openSettings && OC.openSettings();
  };
  OC.renderSessions = function (list) {
    const host = $('#oc-sessions');
    if (!host) return;
    host.innerHTML = '';
    (list || []).slice(0, 60).forEach(s => {
      const row = document.createElement('div');
      row.className = 'oc-side-item' + (OC.sid && s.session_id === OC.sid ? ' sel' : '');
      row.innerHTML = '<span class="oc-side-name">' + esc(s.name || s.session_id.slice(0, 8)) + '</span>';
      row.onclick = () => OC.openSession(s.session_id);
      host.appendChild(row);
    });
    if (!(list || []).length) host.innerHTML = '<div class="oc-dim oc-side-empty">尚无会话</div>';
  };
  OC.renderProjects = function (list) {
    const host = $('#oc-projects');
    if (!host) return;
    host.innerHTML = '';
    (list || []).slice(0, 30).forEach(p => {
      const row = document.createElement('div');
      row.className = 'oc-side-item';
      row.innerHTML = '<span class="oc-side-name">' + esc(p.name || p.project_id) + '</span>';
      host.appendChild(row);
    });
  };
  OC.setSideStatus = function (text, ok) {
    const el = $('#oc-side-status');
    if (el) { el.textContent = '● ' + text; el.className = ok ? 'oc-ok-text' : 'oc-dim'; }
  };

  /* ── 会话 ── */
  OC.newSession = function () {
    OC.sid = null;
    OC.tlClear();
    $('#oc-empty').style.display = 'flex';
    $('#oc-session-name').textContent = '新对话';
    OC.renderSessions(OC.sessions || []);
  };
  OC.openSession = async function (sid) {
    OC.sid = sid;
    OC.tlClear();
    $('#oc-empty').style.display = 'none';
    const r = await window.sciforgeAPI.get('/session/' + sid);
    const doc = typeof r === 'string' ? JSON.parse(r) : r;
    if (!doc || !doc.data) return;
    $('#oc-session-name').textContent = doc.name || sid.slice(0, 8);
    (doc.data.messages || []).forEach(m => {
      if (m.t === 'user') OC.tlPush('user', { text: m.text });
      else if (m.t === 'assistant') OC.tlPush('assistant', { text: m.text });
      else if (m.t === 'tool') OC.tlPush('tool', { name: m.name, args: m.args, ok: m.ok, result: m.result, error: m.result });
    });
    OC.tlScrollBottom();
    OC.renderSessions(OC.sessions || []);
  };

  /* ── Composer ── */
  OC.wireComposer = function () {
    const c = $('#oc-composer');
    let histIdx = -1;
    OC.history = JSON.parse(localStorage.getItem('oc.history') || '[]');
    c.addEventListener('input', () => {
      c.style.height = 'auto';
      c.style.height = Math.min(220, c.scrollHeight) + 'px';
      const v = c.value;
      // 斜杠命令弹层
      if (v.startsWith('/') && v.indexOf(' ') === -1) OC.showSlash(v.slice(1));
      else OC.hideSlash();
    });
    c.addEventListener('keydown', e => {
      const slashOpen = $('#oc-slash').style.display !== 'none';
      if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
        e.preventDefault();
        if (slashOpen) { OC.pickSlash(); return; }
        OC.send();
      } else if (e.key === 'ArrowUp' && c.value === '' && OC.history.length) {
        e.preventDefault();
        histIdx = Math.min(OC.history.length - 1, histIdx + 1);
        c.value = OC.history[histIdx] || '';
      } else if (e.key === 'ArrowDown' && histIdx >= 0) {
        e.preventDefault();
        histIdx--;
        c.value = histIdx < 0 ? '' : (OC.history[histIdx] || '');
      } else if (e.key === 'Escape') {
        if (slashOpen) OC.hideSlash();
        else if (OC.busy) OC.interrupt && OC.interrupt();
      } else if (slashOpen && (e.key === 'ArrowDown' || e.key === 'ArrowUp')) {
        e.preventDefault();
        OC.moveSlash(e.key === 'ArrowDown' ? 1 : -1);
      }
    });
    // 拖拽文件 → 附加路径
    const wrap = $('#oc-composer-wrap');
    wrap.addEventListener('dragover', e => { e.preventDefault(); $('#oc-dropzone').style.display = 'flex'; });
    wrap.addEventListener('dragleave', () => { $('#oc-dropzone').style.display = 'none'; });
    wrap.addEventListener('drop', e => {
      e.preventDefault();
      $('#oc-dropzone').style.display = 'none';
      const f = e.dataTransfer.files && e.dataTransfer.files[0];
      if (f && f.path) { OC.attach(f.path); }
    });
    // 空态 chips
    document.querySelectorAll('.oc-chip').forEach(b => b.onclick = () => {
      $('#oc-empty').style.display = 'none';
      c.value = b.dataset.q; c.focus(); OC.send();
    });
  };
  OC.attach = function (p) {
    OC.attachments = OC.attachments || [];
    OC.attachments.push(p);
    const pill = document.createElement('span');
    pill.className = 'oc-pill';
    pill.innerHTML = '📎 ' + esc(p.split(/[\\/]/).pop()) + ' <b>×</b>';
    pill.querySelector('b').onclick = () => { OC.attachments = OC.attachments.filter(x => x !== p); pill.remove(); };
    $('#oc-pills').appendChild(pill);
  };

  OC.SLASH = [
    ['/home', '工作台总览'], ['/sprint', '研究冲刺开题包'], ['/data', 'CSV 数据体检'], ['/plan', '研究排期甘特'],
    ['/exp', '实验台账'], ['/hypo', '假设看板'], ['/dead', '截稿日倒计时'], ['/papers', '论文库'],
    ['/net', '引用网络'], ['/gaps', '研究缺口'], ['/read', 'PDF 阅读'], ['/review', '审稿'], ['/latex', 'LaTeX 预览'],
    ['/templates', '模板开题'], ['/search', '跨会话搜索'], ['/tools', '工具库'], ['/settings', '设置'], ['/help', '帮助'],
  ];
  OC.slashIdx = 0;
  OC.showSlash = function (q) {
    const pop = $('#oc-slash');
    const hits = OC.SLASH.filter(([c, d]) => !q || c.slice(1).startsWith(q) || d.includes(q));
    if (!hits.length) { OC.hideSlash(); return; }
    OC.slashIdx = 0;
    pop.innerHTML = hits.map(([c, d], i) =>
      '<div class="oc-slash-item' + (i === 0 ? ' sel' : '') + '" data-c="' + c + '"><b>' + c + '</b><span>' + d + '</span></div>').join('');
    pop.style.display = 'block';
    pop.querySelectorAll('.oc-slash-item').forEach(el => el.onclick = () => { $('#oc-composer').value = el.dataset.c; OC.pickSlash(); });
  };
  OC.hideSlash = function () { const p = $('#oc-slash'); if (p) p.style.display = 'none'; };
  OC.moveSlash = function (d) {
    const items = document.querySelectorAll('.oc-slash-item');
    if (!items.length) return;
    OC.slashIdx = (OC.slashIdx + d + items.length) % items.length;
    items.forEach((el, i) => el.classList.toggle('sel', i === OC.slashIdx));
    items[OC.slashIdx].scrollIntoView({ block: 'nearest' });
  };
  OC.pickSlash = function () {
    const sel = document.querySelector('.oc-slash-item.sel');
    const cmd = sel ? sel.dataset.c : $('#oc-composer').value.trim();
    $('#oc-composer').value = '';
    OC.hideSlash();
    OC.runCommand(cmd);
  };
  OC.runCommand = function (cmd) {
    $('#oc-empty').style.display = 'none';
    const app = window.sciforge;
    if (app && app.runCommand) { app.runCommand(cmd); return; }
    // 回退：经 app.js 的 composer 回车路径
    const old = document.getElementById('composer');
    if (old) { old.value = cmd; old.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true })); }
  };

  OC.send = function () {
    const c = $('#oc-composer');
    let text = c.value.trim();
    if (!text && !(OC.attachments || []).length) return;
    if ((OC.attachments || []).length) text += '\n\n[附件] ' + OC.attachments.join('\n');
    OC.attachments = [];
    $('#oc-pills').innerHTML = '';
    c.value = ''; c.style.height = 'auto';
    $('#oc-empty').style.display = 'none';
    OC.history.unshift(text); OC.history = OC.history.slice(0, 50);
    localStorage.setItem('oc.history', JSON.stringify(OC.history));
    if (text.startsWith('/')) { OC.runCommand(text.split(' ')[0]); return; }
    OC.tlPush('user', { text });
    OC.busy = true;
    $('#oc-interrupt').style.display = 'inline-flex';
    $('#oc-send').classList.add('busy');
    OC.setSideStatus('运行中', false);
    if (window.sciforge && window.sciforge.state.backend) {
      // 经 app.js 的 sidecar 桥发（会触发 /chat + /events 轮询 + 会话保存）
      window.sciforge.onEvent({ kind: 'user_echo_suppress' });
      window.sciforge.state.backend.sendMessage(text);
    }
  };
  OC.onIdle = function () {
    OC.busy = false;
    $('#oc-interrupt').style.display = 'none';
    $('#oc-send').classList.remove('busy');
    OC.setSideStatus('就绪', true);
  };

  /* ── 事件接入：拦截 app.js onEvent 之外的 sidecar 事件流 ── */
  OC.hookEvents = function () {
    if (OC._hooked) return;
    OC._hooked = true;
    const orig = window.sciforge && window.sciforge.onEvent;
    if (!orig) return;
    // app.js 的 onEvent 在闭包内；这里通过轮询 /events 独立拉取并渲染到 timeline
    let since = 0;
    setInterval(async () => {
      try {
        const r = await window.sciforgeAPI.get('/events?since=' + since);
        const d = typeof r === 'string' ? JSON.parse(r) : r;
        if (!d || !d.events) return;
        since = d.next;
        let hadAssistant = false;
        d.events.forEach(ev => {
          if (ev.kind === 'assistant_text' || ev.kind === 'assistant_delta') {
            if (OC._asstId) { OC.timeline.items.find(x => x.id === OC._asstId).data.text += (ev.text || ''); OC.tlUpdate(OC._asstId, {}); }
            else OC._asstId = OC.tlPush('assistant', { text: ev.text || '', streaming: true });
            hadAssistant = true;
          } else if (ev.kind === 'tool_card') {
            OC._flushAssistant();
            OC.tlPush('tool', { name: ev.name, args: ev.args, ok: ev.ok === null ? null : !!ev.ok, result: ev.result, error: ev.error, ms: ev.ms });
          } else if (ev.kind === 'tool_call') {
            OC._flushAssistant();
            OC._toolIds = OC._toolIds || {};
            OC._toolIds[ev.id] = OC.tlPush('tool', { name: ev.name, args: ev.args, ok: null });
          } else if (ev.kind === 'error') {
            OC._flushAssistant();
            OC.tlPush('error', { text: ev.text });
          } else if (ev.kind === 'question') {
            OC._flushAssistant();
            OC.tlPush('question', { text: ev.text, callId: ev.call_id });
          } else if (ev.kind === 'tool_status' && /完成|拒绝|✓|✗/.test(ev.status || '')) {
            OC._flushAssistant();
          }
        });
        if (hadAssistant) OC.tlScrollBottom();
      } catch (e) { /* sidecar 未就绪 */ }
    }, 700);
  };
  OC._flushAssistant = function () {
    if (OC._asstId) { OC.tlUpdate(OC._asstId, { streaming: false }); OC._asstId = null; OC.onIdle(); }
  };

  /* ── Dock ── */
  OC.wireDock = function () {
    OC.panels = OC.panels || { width: OC.cfg.panelWidth || 340, open: OC.cfg.panelOpen !== false, tab: OC.cfg.panelTab || 'tools' };
    const tabs = [['tools', '工具'], ['home', '总览'], ['dead', '截稿'], ['exp', '实验']];
    const tb = $('#oc-dock-tabs');
    tb.innerHTML = '';
    tabs.forEach(([id, label]) => {
      const t = document.createElement('button');
      t.className = 'oc-dock-tab' + (OC.panels.tab === id ? ' sel' : '');
      t.textContent = label;
      t.onclick = () => { OC.panels.tab = id; OC.cfg.panelTab = id; OC.saveCfg(); OC.wireDock(); OC.renderDock(); };
      tb.appendChild(t);
    });
    const dock = $('#oc-dock');
    dock.style.width = OC.panels.open ? OC.panels.width + 'px' : '0';
    // 拖宽
    const rz = $('#oc-dock-resize');
    let sx = 0, sw = 0;
    rz.addEventListener('mousedown', e => { sx = e.clientX; sw = OC.panels.width; e.preventDefault(); });
    window.addEventListener('mousemove', e => {
      if (sx && e.buttons) { OC.panels.width = Math.max(240, Math.min(640, sw - (e.clientX - sx))); dock.style.width = OC.panels.width + 'px'; }
    });
    window.addEventListener('mouseup', () => { if (sx) { sx = 0; OC.cfg.panelWidth = OC.panels.width; OC.saveCfg(); } });
    OC.renderDock();
  };
  OC.renderDock = function () {
    const body = $('#oc-dock-body');
    if (!body) return;
    body.innerHTML = '';
    if (OC.panels.tab === 'tools') {
      const m = window.sciforge && window.sciforge.state && window.sciforge.state.manifest;
      if (!m) { body.innerHTML = '<div class="oc-dim" style="padding:10px">加载中…</div>'; return; }
      const inp = document.createElement('input');
      inp.className = 'oc-input'; inp.placeholder = '过滤工具…';
      const list = document.createElement('div'); list.className = 'oc-tool-list';
      const groups = {};
      m.tools.forEach(t => (groups[t.group] = groups[t.group] || []).push(t));
      const render = q => {
        list.innerHTML = '';
        Object.entries(groups).sort().forEach(([g, ts]) => {
          const hit = ts.filter(t => !q || t.name.includes(q) || (t.summary || '').includes(q));
          if (!hit.length) return;
          const det = document.createElement('details');
          det.className = 'oc-tool-group'; det.open = !q;
          det.innerHTML = '<summary>' + esc(g) + ' <span class="oc-dim">' + hit.length + '</span></summary>';
          hit.forEach(t => {
            const row = document.createElement('div');
            row.className = 'oc-tool-row';
            row.innerHTML = '<span class="oc-tool-n">' + esc(t.name) + '</span>' + (t.needs_approval ? '<span class="oc-badge">需审批</span>' : '');
            row.title = t.summary || '';
            row.onclick = () => { const c = $('#oc-composer'); c.value = '/tools ' + t.name; c.focus(); };
            list.appendChild(row);
          });
          list.appendChild(det);
        });
      };
      inp.addEventListener('input', () => render(inp.value.trim()));
      body.appendChild(inp); body.appendChild(list);
      render('');
    } else {
      body.innerHTML = '<div class="oc-dim" style="padding:10px">在对话里输入 <code>/' + OC.panels.tab + '</code> 打开此面板</div>';
    }
  };
  OC.saveCfg = function () {
    localStorage.setItem('oc.cfg', JSON.stringify(OC.cfg));
    if (window.sciforgeAPI) window.sciforgeAPI.post('/config', OC.cfg);
  };

  /* ── 窄窗 ── */
  OC.applyNarrow = function () {
    document.body.classList.toggle('oc-narrow', window.innerWidth < 900);
    if (window.innerWidth < 900) { const d = $('#oc-dock'); if (d) d.style.width = '0'; }
    else if (OC.panels && OC.panels.open) { const d = $('#oc-dock'); if (d) d.style.width = OC.panels.width + 'px'; }
  };

  /* ── 启动 ── */
  document.addEventListener('DOMContentLoaded', () => {
    OC.mountLayout();
    OC.hookEvents();
    OC.setSideStatus('连接中…', false);
    // 工具计数（空态展示）
    const wait = setInterval(() => {
      const m = window.sciforge && window.sciforge.state && window.sciforge.state.manifest;
      if (m) { OC.cfg.toolCount = m.count; clearInterval(wait); const s = document.querySelector('.oc-empty-sub'); if (s) s.textContent = '科研工作台 · ' + m.count + ' 工具'; OC.renderDock(); OC.setSideStatus('就绪 · ' + m.count + ' 工具', true); }
    }, 500);
    // 会话列表同步（app.js 拉到后渲染到旧 #sessions；这里镜像到新侧栏）
    setInterval(() => {
      const s = window.sciforge && window.sciforge.state.sessions;
      if (s && s !== OC._lastSessions) { OC._lastSessions = s; OC.sessions = s; OC.renderSessions(s); }
      const p = window.sciforge && window.sciforge.state.projectsList;
      if (p && p !== OC._lastProjects) { OC._lastProjects = p; OC.renderProjects(p); }
    }, 800);
  });
})();
