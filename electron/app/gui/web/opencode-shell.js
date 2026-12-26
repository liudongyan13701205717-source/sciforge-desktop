/* ── OpenCode Shell（T39 逻辑复刻）──
   复刻 anomalyco/opencode desktop 的五大逻辑块：
   1. Settings 两栏页（导航+搜索+持久化）  2. Automations（调度任务 CRUD/启停）
   3. Panels（可拖拽右侧/底部 dock+tab 持久化）  4. Switcher（Ctrl+K 命令/会话/工具/文件）
   5. 调用逻辑（sidecar /config /automations API） */
(function () {
  'use strict';

  /* ── 存储：经 sidecar /config，fallback localStorage ── */
  const OC = (window.OC = window.OC || {});
  OC.cfg = JSON.parse(localStorage.getItem('oc.cfg') || '{}');
  OC.saveCfg = function () {
    localStorage.setItem('oc.cfg', JSON.stringify(OC.cfg));
    if (window.sciforgeAPI) {
      window.sciforgeAPI.get('/config?set=' + encodeURIComponent(JSON.stringify(OC.cfg)));
    }
  };

  /* ── 1) Panels：右侧 dock（可拖宽度、tab、持久化）── */
  OC.panels = {
    width: OC.cfg.panelWidth || 320,
    open: OC.cfg.panelOpen || false,
    tab: OC.cfg.panelTab || 'tools',
  };
  OC.togglePanel = function (open, tab) {
    OC.panels.open = open === undefined ? !OC.panels.open : open;
    if (tab) OC.panels.tab = tab;
    OC.applyPanel();
    OC.cfg.panelOpen = OC.panels.open;
    OC.cfg.panelTab = OC.panels.tab;
    OC.saveCfg();
  };
  OC.applyPanel = function () {
    let dock = document.getElementById('oc-dock');
    if (!dock) {
      dock = document.createElement('div');
      dock.id = 'oc-dock';
      dock.innerHTML = '<div id="oc-dock-tabs"></div><div id="oc-dock-body"></div><div id="oc-dock-resize"></div>';
      document.body.appendChild(dock);
      // 拖拽宽度
      const rz = dock.querySelector('#oc-dock-resize');
      let sx = 0, sw = 0;
      rz.addEventListener('mousedown', e => { sx = e.clientX; sw = OC.panels.width; e.preventDefault(); });
      window.addEventListener('mousemove', e => {
        if (sx && e.buttons) {
          OC.panels.width = Math.max(220, Math.min(560, sw - (e.clientX - sx)));
          OC.applyPanelWidth();
        }
      });
      window.addEventListener('mouseup', () => {
        if (sx) { sx = 0; OC.cfg.panelWidth = OC.panels.width; OC.saveCfg(); }
      });
    }
    OC.applyPanelWidth();
    dock.classList.toggle('open', OC.panels.open);
    // tabs
    const tabs = [['tools', '工具'], ['home', '总览'], ['dead', '截稿'], ['exp', '实验']];
    const tb = dock.querySelector('#oc-dock-tabs');
    tb.innerHTML = '';
    tabs.forEach(([id, label]) => {
      const t = document.createElement('button');
      t.className = 'oc-dock-tab' + (OC.panels.tab === id ? ' sel' : '');
      t.textContent = label;
      t.onclick = () => { OC.panels.tab = id; OC.applyPanel(); OC.cfg.panelTab = id; OC.saveCfg(); OC.renderDock(); };
      tb.appendChild(t);
    });
    OC.renderDock();
  };
  OC.applyPanelWidth = function () {
    const dock = document.getElementById('oc-dock');
    if (dock) dock.style.width = OC.panels.open ? OC.panels.width + 'px' : '0';
  };
  OC.renderDock = function () {
    const body = document.getElementById('oc-dock-body');
    if (!body) return;
    const app = window.sciforge || {};
    if (OC.panels.tab === 'tools' && app.renderToolTree) {
      const host = document.createElement('div');
      host.id = 'oc-dock-tools';
      body.innerHTML = '';
      body.appendChild(host);
      const tree = document.getElementById('tool-tree');
      if (tree) { host.appendChild(tree.cloneNode(true)); }
    } else {
      body.innerHTML = '<div class="oc-empty">' + (OC.panels.tab === 'home' ? '按 /home 打开总览' :
        OC.panels.tab === 'dead' ? '按 /dead 管理截稿日' : '按 /exp 管理实验台账') + '</div>';
    }
  };

  /* ── 2) Switcher：Ctrl+K 四合一（命令/会话/工具/课题）── */
  OC.switcher = { items: [], index: 0, query: '' };
  OC.buildSwitcherItems = function () {
    const items = [];
    const app = window.sciforge || { state: {} };
    const st = app.state || {};
    [['命令', '/home', '工作台总览'], ['命令', '/data', '数据体检'], ['命令', '/plan', '研究排期'],
     ['命令', '/exp', '实验台账'], ['命令', '/hypo', '假设看板'], ['命令', '/dead', '截稿日'],
     ['命令', '/net', '引用网络'], ['命令', '/gaps', '缺口看板'], ['命令', '/read', '论文阅读'],
     ['命令', '/review', '审稿'], ['命令', '/latex', 'LaTeX'], ['命令', '/templates', '模板'],
     ['命令', '/settings', '设置'], ['命令', '/help', '帮助']]
      .forEach(([kind, cmd, label]) => items.push({ kind, label: label + '（' + cmd + '）', run: () => OC.runCmd(cmd) }));
    (st.sessions || []).forEach(x =>
      items.push({ kind: '会话', label: x.name || x.session_id, run: () => app.state.backend && app.state.backend.loadSession(x.session_id) }));
    (st.projectsList || []).forEach(x =>
      items.push({ kind: '课题', label: x.name || x.project_id, run: () => app.state.backend && app.state.backend.openProject(x.project_id) }));
    ((window.sciforgeAPI ? OC.cfg.skillNames : []) || []).forEach(n =>
      items.push({ kind: 'Skill', label: n, run: () => { const c = document.getElementById('composer'); if (c) { c.value = '读取 Skill "' + n + '" 并执行'; c.focus(); } } }));
    ((st.manifest && st.manifest.tools) || []).forEach(t =>
      items.push({ kind: '工具', label: t.name + '（' + t.group + '）', run: () => OC.runCmd('/tools') }));
    return items;
  };
  OC.runCmd = function (cmd) {
    const app = window.sciforge;
    if (app && app.state && app.runCommandLike) app.runCommandLike(cmd);
    else { const c = document.getElementById('composer'); if (c) { c.value = cmd; c.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true })); } }
  };
  OC.openSwitcher = function () {
    let ov = document.getElementById('oc-switcher');
    if (!ov) {
      ov = document.createElement('div');
      ov.id = 'oc-switcher';
      ov.innerHTML = '<input id="oc-switcher-input" placeholder="搜索命令 / 会话 / 课题 / 工具…" autocomplete="off"><div id="oc-switcher-list"></div>';
      document.body.appendChild(ov);
      ov.querySelector('#oc-switcher-input').addEventListener('input', e => OC.renderSwitcher(e.target.value));
      ov.addEventListener('keydown', e => {
        if (e.key === 'ArrowDown') { OC.switcher.index = (OC.switcher.index + 1) % Math.max(1, OC.switcher.items.length); OC.renderSwitcherList(); e.preventDefault(); }
        else if (e.key === 'ArrowUp') { OC.switcher.index = (OC.switcher.index - 1 + Math.max(1, OC.switcher.items.length)) % Math.max(1, OC.switcher.items.length); OC.renderSwitcherList(); e.preventDefault(); }
        else if (e.key === 'Enter') { const it = OC.switcher.items[OC.switcher.index]; if (it) { OC.closeSwitcher(); it.run(); } e.preventDefault(); }
        else if (e.key === 'Escape') OC.closeSwitcher();
      });
    }
    ov.style.display = 'flex';
    OC.switcher.items = OC.buildSwitcherItems();
    OC.switcher.index = 0;
    OC.renderSwitcherList();
    ov.querySelector('#oc-switcher-input').value = '';
    ov.querySelector('#oc-switcher-input').focus();
  };
  OC.closeSwitcher = function () { const ov = document.getElementById('oc-switcher'); if (ov) ov.style.display = 'none'; };
  OC.renderSwitcher = function (q) {
    q = (q || '').toLowerCase();
    OC.switcher.items = OC.buildSwitcherItems().filter(x => x.label.toLowerCase().includes(q));
    OC.switcher.index = 0;
    OC.renderSwitcherList();
  };
  OC.renderSwitcherList = function () {
    const list = document.getElementById('oc-switcher-list');
    if (!list) return;
    list.innerHTML = '';
    OC.switcher.items.slice(0, 30).forEach((x, i) => {
      const row = document.createElement('div');
      row.className = 'oc-sw-item' + (i === OC.switcher.index ? ' sel' : '');
      row.innerHTML = '<span class="oc-sw-kind">' + x.kind + '</span>' + x.label;
      row.onclick = () => { OC.closeSwitcher(); x.run(); };
      list.appendChild(row);
    });
  };

  /* ── 3) Settings 两栏页（导航 + 搜索 + 持久化）── */
  OC.settingsPages = {
    appearance: { title: '外观', render: host => {
      host.innerHTML = '<div class="oc-set-row"><span>主题</span><button id="oc-theme-toggle">切换深/浅</button></div>' +
        '<div class="oc-set-row"><span>面板宽度</span><input id="oc-set-panelw" type="number" value="' + (OC.cfg.panelWidth || 320) + '"></div>';
      host.querySelector('#oc-theme-toggle').onclick = OC.runCmd('/theme');
      host.querySelector('#oc-set-panelw').onchange = e => { OC.panels.width = Math.max(220, Math.min(560, +e.target.value || 320)); OC.applyPanelWidth(); OC.cfg.panelWidth = OC.panels.width; OC.saveCfg(); };
    } },
    font: { title: '字体', render: host => {
      host.innerHTML = '<div class="oc-set-row"><span>字号</span><input id="oc-set-fontsize" type="number" value="' + (OC.cfg.fontSize || 13) + '" min="11" max="20"></div>';
      host.querySelector('#oc-set-fontsize').onchange = e => {
        OC.cfg.fontSize = Math.max(11, Math.min(20, +e.target.value || 13));
        document.body.style.fontSize = OC.cfg.fontSize + 'px';
        OC.saveCfg();
      };
    } },
    agent: { title: 'Agent', render: host => {
      host.innerHTML = '<div class="oc-set-row"><span>运行时工具总数</span><span>' + ((window.sciforge || {}).state && window.sciforge.state.manifest ? window.sciforge.state.manifest.count : '?') + '</span></div>' +
        '<div class="oc-set-row"><span>工具白名单</span><span>/focus_set（对话内）</span></div>' +
        '<div class="oc-set-row"><span>性能档案</span><span>/home · perf 区块</span></div>';
    } },
    permissions: { title: '权限', render: host => {
      host.innerHTML = '<div class="oc-set-row"><span>审批门</span><span>y 允许 / a 本会话都允许 / n 拒绝</span></div>' +
        '<div class="oc-set-row"><span>免审批路径</span><span>~/.sciforge-desktop/**（工作台自身数据）</span></div>' +
        '<div class="oc-set-row"><span>需审批工具</span><span>write / edit / shell / reproduce 等</span></div>';
    } },
    automations: { title: '自动化', render: host => OC.renderAutomations(host) },
    about: { title: '关于', render: host => {
      host.innerHTML = '<div class="oc-set-row"><span>sciforge-desktop</span><span>v0.4.0-electron</span></div>' +
        '<div class="oc-set-row"><span>内核</span><span>sciforge core（共享）</span></div>' +
        '<div class="oc-set-row"><span>UI 风格</span><span>OpenCode（严格参考 anomalyco/opencode desktop）</span></div>';
    } },
  };
  OC.openSettings = function () {
    let ov = document.getElementById('oc-settings');
    if (!ov) {
      ov = document.createElement('div');
      ov.id = 'oc-settings';
      ov.innerHTML = '<div id="oc-set-nav"></div><div id="oc-set-page"></div><button id="oc-set-close">Esc</button>';
      document.body.appendChild(ov);
    }
    ov.style.display = 'flex';
    const nav = ov.querySelector('#oc-set-nav');
    nav.innerHTML = '';
    const q = (OC._setQ || '').toLowerCase();
    Object.entries(OC.settingsPages).forEach(([id, pg]) => {
      if (q && !pg.title.toLowerCase().includes(q)) return;
      const b = document.createElement('button');
      b.className = 'oc-set-nav-item' + (OC._setPage === id ? ' sel' : '');
      b.textContent = pg.title;
      b.onclick = () => { OC._setPage = id; OC.openSettings(); };
      nav.appendChild(b);
    });
    const page = OC.settingsPages[OC._setPage] || OC.settingsPages.appearance;
    ov.querySelector('#oc-set-page').innerHTML = '<h3>' + page.title + '</h3>';
    page.render(ov.querySelector('#oc-set-page'));
  };
  OC.closeSettings = function () { const ov = document.getElementById('oc-settings'); if (ov) ov.style.display = 'none'; };

  /* ── 4) Automations：调度任务（间隔分钟 → 工具调用，启停/删除/下次运行）── */
  OC.automations = OC.cfg.automations || [];
  OC.renderAutomations = function (host) {
    host.innerHTML = '';
    const list = document.createElement('div');
    OC.automations.forEach((a, i) => {
      const row = document.createElement('div');
      row.className = 'oc-set-row';
      row.innerHTML = '<span>' + (a.enabled ? '▶' : '⏸') + ' ' + a.name +
        '（每 ' + a.intervalMin + ' 分钟 → ' + a.tool + '，剩 ' + Math.max(0, Math.ceil((a.next - Date.now()) / 60000)) + ' 分）</span>';
      const toggle = document.createElement('button');
      toggle.textContent = a.enabled ? '暂停' : '启用';
      toggle.onclick = () => { a.enabled = !a.enabled; OC.saveAutomations(); OC.openSettings(); };
      const del = document.createElement('button');
      del.textContent = '删';
      del.onclick = () => { OC.automations.splice(i, 1); OC.saveAutomations(); OC.openSettings(); };
      row.appendChild(toggle); row.appendChild(del);
      list.appendChild(row);
    });
    if (!OC.automations.length) list.innerHTML = '<div class="oc-empty">暂无自动化 · 下方添加</div>';
    host.appendChild(list);
    const form = document.createElement('div');
    form.className = 'oc-auto-form';
    form.innerHTML =
      '<input id="oc-auto-name" placeholder="任务名">' +
      '<input id="oc-auto-tool" placeholder="工具名（如 experiment_list）">' +
      '<input id="oc-auto-min" type="number" placeholder="间隔分钟" value="30">' +
      '<button id="oc-auto-add">添加</button>';
    host.appendChild(form);
    form.querySelector('#oc-auto-add').onclick = () => {
      const name = form.querySelector('#oc-auto-name').value.trim();
      const tool = form.querySelector('#oc-auto-tool').value.trim();
      const min = Math.max(1, +form.querySelector('#oc-auto-min').value || 30);
      if (!name || !tool) return;
      OC.automations.push({ name, tool, intervalMin: min, enabled: true,
        next: Date.now() + min * 60000, args: {} });
      OC.saveAutomations();
      OC.openSettings();
    };
    OC.startTicker();
  };
  OC.saveAutomations = function () { OC.cfg.automations = OC.automations; OC.saveCfg(); };
  OC.startTicker = function () {
    if (OC._ticker) return;
    OC._ticker = setInterval(() => {
      const now = Date.now();
      OC.automations.forEach(a => {
        if (a.enabled && now >= (a.next || 0)) {
          a.next = now + a.intervalMin * 60000;
          if (window.sciforgeAPI) {
            window.sciforgeAPI.get('/dispatch?name=' + encodeURIComponent(a.tool));
          }
        }
      });
    }, 30000);
  };

  /* ── 5) 快捷键：Ctrl+K switcher、Ctrl+, settings ── */
  document.addEventListener('keydown', e => {
    if ((e.ctrlKey || e.metaKey) && (e.key === 'k' || e.key === 'K') && !e.shiftKey) {
      if (document.getElementById('oc-switcher') && document.getElementById('oc-switcher').style.display !== 'none') return;
      e.preventDefault(); e.stopPropagation();
      OC.openSwitcher();
    } else if ((e.ctrlKey || e.metaKey) && e.key === ',') {
      e.preventDefault(); e.stopPropagation();
      OC.openSettings();
    } else if (e.key === 'Escape') {
      if (document.getElementById('oc-settings') && document.getElementById('oc-settings').style.display !== 'none') { OC.closeSettings(); }
      if (document.getElementById('oc-switcher') && document.getElementById('oc-switcher').style.display !== 'none') OC.closeSwitcher();
    }
  }, true);

  /* ── 启动：字号/面板恢复 ── */
  document.addEventListener('DOMContentLoaded', () => {
    if (OC.cfg.fontSize) document.body.style.fontSize = OC.cfg.fontSize + 'px';
    OC.applyPanel();
    OC.startTicker();
    // T44：窄窗模式（<768px，OpenCode features/narrow 复刻）
    function applyNarrow() {
      var narrow = window.innerWidth < 768;
      document.body.classList.toggle('oc-narrow', narrow);
      if (narrow && OC.panels.open) { OC.panels.open = false; OC.applyPanel(); }
    }
    applyNarrow();
    window.addEventListener('resize', applyNarrow);
  });
})();
