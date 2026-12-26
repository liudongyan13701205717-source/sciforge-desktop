/* ── OpenCode 风格 timeline（按 packages/desktop/crates/session-view 结构重写）──
   元素：用户气泡（hover 复制/编辑）/ 助手回合（Markdown/推理/折叠工具组/子代理卡/question 行/
   错误重试）/ 底部线性渐隐 / "跳到最新" / 虚拟化（只渲染视口±buffer 的行）。
   纯 DOM，零依赖；由 oc-app.js 驱动。 */
(function () {
  'use strict';
  const OC = (window.OC = window.OC || {});

  OC.timeline = {
    items: [],          // [{id, kind, data}]
    el: null,           // 容器
    rendered: new Set(),
    follow: true,       // 底部跟随
    ROW_H: 72,          // 估算行高（虚拟化用）
    BUFFER: 6,
  };

  OC.tlInit = function (container) {
    const tl = OC.timeline;
    tl.el = container;
    tl.el.innerHTML = '';
    tl.el.addEventListener('scroll', () => {
      const atBottom = tl.el.scrollHeight - tl.el.scrollTop - tl.el.clientHeight < 40;
      tl.follow = atBottom;
      const jump = document.getElementById('oc-jump');
      if (jump) jump.style.display = atBottom ? 'none' : 'flex';
      OC.tlRender();
    });
    // 跳到最新
    const jump = document.createElement('button');
    jump.id = 'oc-jump';
    jump.className = 'oc-jump';
    jump.innerHTML = '↓ 跳到最新';
    jump.onclick = () => { tl.follow = true; OC.tlScrollBottom(true); };
    container.parentElement.appendChild(jump);
  };

  OC.tlClear = function () {
    const tl = OC.timeline;
    tl.items = [];
    tl.rendered.clear();
    if (tl.el) tl.el.innerHTML = '';
  };

  OC.tlPush = function (kind, data) {
    const tl = OC.timeline;
    const id = 'tl-' + (tl.items.length) + '-' + Date.now();
    tl.items.push({ id, kind, data });
    OC.tlRender();
    if (tl.follow) OC.tlScrollBottom();
    return id;
  };

  OC.tlUpdate = function (id, patch) {
    const tl = OC.timeline;
    const it = tl.items.find(x => x.id === id);
    if (!it) return;
    Object.assign(it.data, patch);
    const row = tl.el && tl.el.querySelector('[data-id="' + id + '"]');
    if (row) {
      const fresh = OC.tlBuildRow(it);
      row.replaceWith(fresh);
    }
  };

  OC.tlScrollBottom = function (smooth) {
    const tl = OC.timeline;
    if (!tl.el) return;
    tl.el.scrollTo({ top: tl.el.scrollHeight, behavior: smooth ? 'smooth' : 'auto' });
    tl.follow = true;
    const jump = document.getElementById('oc-jump');
    if (jump) jump.style.display = 'none';
  };

  /* 虚拟化：只挂载视口 ±BUFFER 行，其余用占位撑高度 */
  OC.tlRender = function () {
    const tl = OC.timeline;
    if (!tl.el) return;
    const scrollTop = tl.el.scrollTop;
    const vh = tl.el.clientHeight || 600;
    const first = Math.max(0, Math.floor(scrollTop / tl.ROW_H) - tl.BUFFER);
    const last = Math.min(tl.items.length, Math.ceil((scrollTop + vh) / tl.ROW_H) + tl.BUFFER);
    const visible = new Set(tl.items.slice(first, last).map(x => x.id));
    // 卸载不在窗口的
    for (const id of Array.from(tl.rendered)) {
      if (!visible.has(id)) {
        const row = tl.el.querySelector('[data-id="' + id + '"]');
        if (row) row.remove();
        tl.rendered.delete(id);
      }
    }
    // 顶部/底部占位
    let topPad = tl.el.querySelector('.oc-tl-pad-top');
    if (!topPad) { topPad = document.createElement('div'); topPad.className = 'oc-tl-pad-top'; tl.el.prepend(topPad); }
    topPad.style.height = (first * tl.ROW_H) + 'px';
    let botPad = tl.el.querySelector('.oc-tl-pad-bot');
    if (!botPad) { botPad = document.createElement('div'); botPad.className = 'oc-tl-pad-bot'; tl.el.appendChild(botPad); }
    botPad.style.height = ((tl.items.length - last) * tl.ROW_H) + 'px';
    // 挂载窗口内的（按顺序插入到 botPad 前）
    for (const it of tl.items.slice(first, last)) {
      if (tl.rendered.has(it.id)) continue;
      const row = OC.tlBuildRow(it);
      tl.el.insertBefore(row, botPad);
      tl.rendered.add(it.id);
    }
  };

  /* ── 行构建 ── */
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  }
  OC.esc = esc;

  OC.tlBuildRow = function (it) {
    const row = document.createElement('div');
    row.dataset.id = it.id;
    row.className = 'oc-row oc-row-' + it.kind;
    const d = it.data || {};
    if (it.kind === 'user') {
      row.innerHTML =
        '<div class="oc-user-bubble">' +
          '<div class="oc-user-text">' + esc(d.text) + '</div>' +
          '<div class="oc-user-actions"><button class="oc-ic" title="复制" data-act="copy">⧉</button>' +
          '<button class="oc-ic" title="编辑重发" data-act="edit">✎</button></div>' +
        '</div>';
      row.querySelector('[data-act=copy]').onclick = () => navigator.clipboard.writeText(d.text || '');
      row.querySelector('[data-act=edit]').onclick = () => { const c = document.getElementById('oc-composer'); if (c) { c.value = d.text || ''; c.focus(); } };
    } else if (it.kind === 'assistant') {
      row.innerHTML =
        '<div class="oc-avatar">sciforge</div>' +
        '<div class="oc-assistant-body"><div class="oc-md">' + OC.renderMd(d.text || '') + '</div>' +
        (d.streaming ? '<span class="oc-cursor"></span>' : '') +
        '<div class="oc-turn-tail"><button class="oc-ic" data-act="copy" title="复制">⧉ 复制</button></div></div>';
      row.querySelector('[data-act=copy]').onclick = () => navigator.clipboard.writeText(d.text || '');
    } else if (it.kind === 'thinking') {
      row.innerHTML =
        '<details class="oc-think"><summary>推理过程</summary><div class="oc-think-body">' + esc(d.text) + '</div></details>';
    } else if (it.kind === 'tool') {
      // 工具组：标题行（名称+参数摘要+状态）+ 可展开输出
      const status = d.ok === null ? 'running' : d.ok ? 'ok' : 'err';
      const icon = status === 'running' ? '<span class="oc-spin">●</span>' : status === 'ok' ? '<span class="oc-ok">✓</span>' : '<span class="oc-err">✗</span>';
      const out = d.ok === null ? '' : (d.ok ? OC.formatJson(d.result) : '<span class="oc-err-text">' + esc(d.error) + '</span>');
      row.innerHTML =
        '<details class="oc-tool" data-status="' + status + '">' +
          '<summary>' + icon + '<span class="oc-tool-name">' + esc(d.name) + '</span>' +
          '<span class="oc-tool-args">' + esc(OC.argsSummary(d.args)) + '</span>' +
          (d.ms != null ? '<span class="oc-tool-ms">' + d.ms + 'ms</span>' : '') + '</summary>' +
          '<pre class="oc-tool-out">' + out + '</pre>' +
        '</details>';
    } else if (it.kind === 'question') {
      row.innerHTML =
        '<div class="oc-question"><div class="oc-q-text">？ ' + esc(d.text) + '</div>' +
        '<input class="oc-q-input" placeholder="回答…"><button class="oc-btn">回答</button></div>';
      const inp = row.querySelector('.oc-q-input'), btn = row.querySelector('.oc-btn');
      const submit = () => {
        const v = inp.value.trim();
        if (window.sciforgeAPI && d.callId) window.sciforgeAPI.post('/answer', { call_id: d.callId, text: v });
        row.querySelector('.oc-question').outerHTML = '<div class="oc-question done"><div class="oc-q-text">？ ' + esc(d.text) + '</div><div class="oc-q-answer">→ ' + esc(v || '（跳过）') + '</div></div>';
      };
      btn.onclick = submit;
      inp.addEventListener('keydown', e => { if (e.key === 'Enter') submit(); });
    } else if (it.kind === 'error') {
      row.innerHTML =
        '<div class="oc-turn-error"><span>✗ ' + esc(d.text) + '</span><button class="oc-btn oc-retry">重试</button></div>';
      row.querySelector('.oc-retry').onclick = () => OC.retryLast && OC.retryLast();
    } else if (it.kind === 'notice') {
      row.innerHTML = '<div class="oc-notice">' + esc(d.text) + '</div>';
    } else if (it.kind === 'subagent') {
      row.innerHTML =
        '<div class="oc-subagent"><div class="oc-sa-head">◆ 子任务' + (d.name ? ' · ' + esc(d.name) : '') + '</div>' +
        '<div class="oc-sa-body">' + OC.renderMd(d.text || '') + '</div></div>';
    }
    return row;
  };

  OC.argsSummary = function (args) {
    if (!args || typeof args !== 'object') return '';
    const parts = Object.entries(args).slice(0, 3).map(([k, v]) => {
      const s = typeof v === 'string' ? v : JSON.stringify(v);
      return k + '=' + (s.length > 40 ? s.slice(0, 40) + '…' : s);
    });
    return parts.join('  ');
  };
  OC.formatJson = function (r) {
    if (r == null) return '';
    try { return typeof r === 'string' ? r : JSON.stringify(r, null, 2); } catch (e) { return String(r); }
  };

  /* ── 极简 Markdown（复用 md.js 若存在）── */
  OC.renderMd = function (text) {
    if (window.sciforgeMd && window.sciforgeMd.looksLikeMarkdown && window.sciforgeMd.looksLikeMarkdown(text)) {
      return window.sciforgeMd.render(text);
    }
    return '<p>' + esc(text).replace(/\n/g, '<br>') + '</p>';
  };
})();
