/* sciforge 桌面端前端。零外链、零构建：原生 JS + 已 vendored 的 qwebchannel.js。
 *
 * 两种运行形态，共用同一套渲染链（手动/演示不分叉）：
 *   1) demo 模式 —— QWebChannel 不可用（浏览器直开/截图）时按 URL hash
 *      `#demo=empty|chat|running|error|approval|popup|form|done|longout`
 *      渲染假数据；DEMO_MANIFEST 提供与真实 manifest 同形的工具子集，
 *      因此侧栏树 / @弹层 / schema 表单 / 工具卡片在 demo 下同样可交互。
 *   2) 桥模式 —— QWebEngine 内：QWebChannel 连 Backend，bootstrap() 后按
 *      信号事件驱动同一套渲染链。
 */
(function () {
  'use strict';

  /* ── 主题 ───────────────────────────────────────── */

  var THEME_KEY = 'sciforge.theme';

  function hashParams() {
    var out = {};
    var h = location.hash.replace(/^#/, '');
    if (!h) return out;
    h.split('&').forEach(function (pair) {
      var kv = pair.split('=');
      if (kv[0]) out[decodeURIComponent(kv[0])] = decodeURIComponent(kv[1] || '');
    });
    return out;
  }

  function applyTheme(theme) {
    document.documentElement.setAttribute('data-theme', theme);
    try {
      localStorage.setItem(THEME_KEY, theme);
    } catch (e) {
      /* file:// 或隐私模式下 localStorage 可能不可写，忽略 */
    }
  }

  function initTheme() {
    var params = hashParams();
    var theme = params.theme;
    if (theme !== 'light' && theme !== 'dark') {
      try {
        theme = localStorage.getItem(THEME_KEY);
      } catch (e) {
        theme = null;
      }
    }
    if (theme !== 'light') theme = 'dark';
    applyTheme(theme);
  }

  function toggleTheme() {
    var cur = document.documentElement.getAttribute('data-theme');
    applyTheme(cur === 'dark' ? 'light' : 'dark');
  }

  /* ── DOM ────────────────────────────────────────── */

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function clear(node) {
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  var chat = document.getElementById('chat');
  var statusbar = document.getElementById('statusbar');
  var composer = document.getElementById('composer');
  var composerSlot = document.getElementById('composer-slot');

  function scrollBottom() {
    chat.scrollTop = chat.scrollHeight;
  }

  function _firstLine(text) {
    var lines = String(text).split('\n');
    for (var i = 0; i < lines.length; i++) {
      if (lines[i].trim()) return lines[i].trim();
    }
    return '失败';
  }

  /* ── 渲染 API（桥与 demo 共用）───────────────────── */

  function addUser(text) {
    flushDelta();
    closeTurn();
    var line = el('div', 'chat-line user', text);
    chat.appendChild(line);
    scrollBottom();
    return line;
  }

  function addAgentId(name) {
    var line = el('div', 'chat-line agent-id', name || 'codex');
    chat.appendChild(line);
    scrollBottom();
    return line;
  }

  function addThinking(text) {
    var line = el('div', 'chat-line thinking', '│ ' + (text || 'thinking…'));
    ensureTurn().appendChild(line);
    scrollBottom();
    return line;
  }

  /* T25-5 parts 消息模型：一个回合（助手发言→工具卡→…→下次用户输入）里的
   * 各 part 收进同一 .chat-turn 容器（OpenCode session/parts 语义的轻量版）。 */
  var _turnGroup = null;

  function ensureTurn() {
    if (!_turnGroup) {
      _turnGroup = el('div', 'chat-turn');
      chat.appendChild(_turnGroup);
    }
    return _turnGroup;
  }

  function closeTurn() { _turnGroup = null; }

  function addAssistant(text) {
    flushDelta();
    var line = el('div', 'chat-line assistant');
    var body = el('span', 'chat-text');
    if (window.sciforgeMd && window.sciforgeMd.looksLikeMarkdown(text)) {
      body.classList.add('md');
      body.innerHTML = window.sciforgeMd.render(text);
    } else {
      body.textContent = text;
    }
    line.appendChild(body);
    ensureTurn().appendChild(line);
    scrollBottom();
    return line;
  }

  function addNotice(text) {
    flushDelta();
    var line = el('div', 'chat-line notice', text);
    chat.appendChild(line);
    scrollBottom();
    return line;
  }

  function addError(text) {
    flushDelta();
    var line = el('div', 'chat-line error', text);
    chat.appendChild(line);
    scrollBottom();
    return line;
  }

  function formatResult(result) {
    if (result === undefined || result === null) return '';
    if (typeof result === 'string') return result;
    try {
      return JSON.stringify(result, null, 2);
    } catch (e) {
      return String(result);
    }
  }

  function lineCount(text) {
    return String(text).split('\n').length;
  }

  /* 超长输出安全闸：最多显示 400 行，其余只报数（复制仍给全文）。 */
  var MAX_OUTPUT_LINES = 400;

  function capOutput(text) {
    var lines = String(text).split('\n');
    if (lines.length <= MAX_OUTPUT_LINES) {
      return { text: String(text), hidden: 0 };
    }
    return {
      text: lines.slice(0, MAX_OUTPUT_LINES).join('\n'),
      hidden: lines.length - MAX_OUTPUT_LINES
    };
  }

  function argsSummary(args) {
    if (!args) return '';
    var keys = Object.keys(args);
    if (!keys.length) return '';
    return keys.map(function (k) {
      var v = args[k];
      var s;
      if (v === null || v === undefined) s = 'null';
      else if (typeof v === 'object') s = Array.isArray(v) ? '[' + v.length + ' 项]' : '{…}';
      else s = String(v);
      if (s.length > 24) s = s.slice(0, 24) + '…';
      return k + '=' + s;
    }).join('  ');
  }

  function copyText(text, done) {
    function fallback() {
      var ta = el('textarea');
      ta.value = text;
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      var ok = false;
      try {
        ok = document.execCommand('copy');
      } catch (e) {
        ok = false;
      }
      document.body.removeChild(ta);
      done(ok);
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { done(true); }, fallback);
    } else {
      fallback();
    }
  }

  function showStatus(text, kind) {
    clear(statusbar);
    var cls = 'status-text';
    if (kind === 'working') cls += ' working';
    else if (kind === 'ok') cls += ' ok';
    else if (kind === 'err') cls += ' err';
    statusbar.appendChild(el('span', cls, text));
  }

  function hideStatus() {
    clear(statusbar);
  }

  /* ── 工具执行链 ─────────────────────────────────── */

  var state = {
    backend: null,          // QWebChannel 的 backend（桥模式）
    demo: false,            // 是否 demo 模式
    manifest: null,         // {generated_at, tools:[...]}
    running: false,
    currentCard: null,      // 正在跑的工具卡片
    overlay: null,          // {items, index}
    form: null,             // {tool, row, feedback}
    approval: null,         // {name, args, feedback}
    sessionOverlay: null,   // {items, index} ⌃K 会话切换
    sessions: [],           // 会话列表（onSessions 回填）
    usage: null,            // {input, output} 最近 usage
    helpOpen: false,        // 帮助弹层开着
    reviewOpen: false,      // 审稿面板开着
    latexOpen: false,       // LaTeX 面板开着
    templatesOpen: false,   // 模板面板开着
    templates: null,        // 模板缓存
    searchOpen: false,      // 搜索弹层开着
    pinned: [],             // 收藏工具名（localStorage）
    projectsList: [],       // 课题列表缓存
    paper: null,            // 论文工作台当前学科
    reviewQueue: [],        // 审稿流待跑工具队列
    reviewText: '',         // 审稿原文
    reviewResults: {},      // {claim_strength: {...}, detect_style: {...}}
    reviewInjected: false,  // 当前结果是否已注入对话
    litCards: [],           // 文献卡片（localStorage）
    currentProject: null,   // 当前课题 id
    recent: [],             // 最近使用工具名（上限 8）
    settingsOpen: false,    // 设置面板开着
    currentSession: null,   // 当前会话 id（onSessionLoaded 赋值）
    collapsedGroups: {}     // 侧栏分组收起态
  };

  /* ── 收藏与最近使用（T16-2；localStorage 不可用降级内存） ── */

  function _lsGet(key) {
    try { return window.localStorage.getItem(key); } catch (e) { return null; }
  }

  function _lsSet(key, val) {
    try { window.localStorage.setItem(key, val); } catch (e) { /* 内存即可 */ }
  }

  function loadUiPrefs() {
    try {
      var pinned = JSON.parse(_lsGet('sciforge.pinned') || '[]');
      if (Array.isArray(pinned)) state.pinned = pinned;
      var recent = JSON.parse(_lsGet('sciforge.recent') || '[]');
      if (Array.isArray(recent)) state.recent = recent;
      var lit = JSON.parse(_lsGet('sciforge.lit') || '[]');
      if (Array.isArray(lit)) state.litCards = lit;
    } catch (e) { /* 损坏数据当空处理 */ }
  }

  function togglePin(name) {
    var i = state.pinned.indexOf(name);
    if (i >= 0) state.pinned.splice(i, 1);
    else state.pinned.push(name);
    _lsSet('sciforge.pinned', JSON.stringify(state.pinned));
    renderToolTree(document.getElementById('tool-filter').value);
  }

  function recordRecent(name) {
    var i = state.recent.indexOf(name);
    if (i >= 0) state.recent.splice(i, 1);
    state.recent.unshift(name);
    if (state.recent.length > 8) state.recent.length = 8;
    _lsSet('sciforge.recent', JSON.stringify(state.recent));
    renderRecent();
  }

  function renderRecent() {
    var host = document.getElementById('recent-list');
    if (!host) return;
    clear(host);
    if (!state.recent.length) {
      host.appendChild(el('div', 'tool-tree-empty', '暂无最近使用'));
      return;
    }
    state.recent.forEach(function (name) {
      var tool = getToolByName(name);
      var row = el('div', 'tool-item');
      row.setAttribute('data-tool', name);
      row.appendChild(el('span', 'tool-item-name', name));
      row.title = tool ? (tool.summary || '') : '';
      row.addEventListener('click', function () {
        if (tool) openToolForm(tool);
      });
      host.appendChild(row);
    });
  }

  function normalizeManifest(manifest) {
    if (!manifest || !Array.isArray(manifest.tools)) return { tools: [] };
    var tools = manifest.tools.filter(function (t) { return t && t.name; });
    tools.sort(function (a, b) {
      var ga = a.group || '其他';
      var gb = b.group || '其他';
      if (ga !== gb) return ga < gb ? -1 : 1;
      return a.name < b.name ? -1 : a.name > b.name ? 1 : 0;
    });
    return { generated_at: manifest.generated_at, tools: tools };
  }

  /* 桥信号 payload 统一解析（QWebChannel 传来的是 JSON 字符串；测试可直接传对象）。 */
  function _parse(json) {
    if (typeof json === 'string') {
      try { return JSON.parse(json); } catch (e) { return null; }
    }
    return json;
  }

  function onManifest(json) {
    try {
      var _md = JSON.parse(json);
      var st = document.querySelector('.statusbar .status-text');
      if (st && _md.count) st.setAttribute('data-tools', _md.count);
    } catch (e) { /* 徽章非关键 */ }
    var manifest = _parse(json);
    if (!manifest) return;
    state.manifest = normalizeManifest(manifest);
    renderToolTree(document.getElementById('tool-filter') ? document.getElementById('tool-filter').value : '');
    renderRecent();
    var pending = document.getElementById('manifest-pending');
    if (pending) pending.remove();
  }

  function getToolByName(name) {
    if (!state.manifest) return null;
    for (var i = 0; i < state.manifest.tools.length; i++) {
      if (state.manifest.tools[i].name === name) return state.manifest.tools[i];
    }
    return null;
  }

  function fakeToolResult(name, args) {
    if (name === 'list_disciplines') {
      return {
        count: 1538,
        categories: 11,
        sample: ['人工智能', '机器学习', '计算机视觉', '自然语言处理', '强化学习', '机器人学']
      };
    }
    if (name === 'get_discipline') {
      return { discipline: args && args.discipline, exists: true, category: '计算机科学' };
    }
    if (name === 'check_novelty') {
      return { idea: args && args.idea, novelty: 'medium', max_similarity: 0.41, similar: [] };
    }
    return { tool: name, args: args || {}, ok: true, note: '演示结果：demo 模式下不调用真实后端' };
  }

  /* 唯一的工具运行入口：审批门 → dispatchTool。 */
  function runToolNow(name, args) {
    var tool = getToolByName(name);
    if (tool && tool.needs_approval) {
      openApprovalForm(tool, args);
      return;
    }
    dispatchTool(name, args);
  }

  function dispatchTool(name, args) {
    closeOverlays();
    recordRecent(name);
    if (state.running) {
      showStatus('● 已有工具运行中 · ' + (state.currentCard ? state.currentCard._name : ''), 'working');
      return;
    }
    state.running = true;
    var card = addToolCard({ t: 'tool', name: name, args: args, ok: null, result: null });
    state.currentCard = card;
    showStatus('● Running · ' + name, 'working');
    if (state.backend) {
      try {
        state.backend.runTool(name, JSON.stringify(args || {}));
      } catch (e) {
        finishToolCard(card, false, '调用失败：' + (e && e.message ? e.message : String(e)));
      }
    } else {
      /* demo 假跑：与真实后端同样的「卡片 → 状态行」节奏。 */
      setTimeout(function () {
        finishToolCard(card, true, formatResult(fakeToolResult(name, args)));
      }, 500);
    }
  }

  /* 统一的输出渲染：截断 + 折叠注记 + 元数据（addToolCard 与 finishToolCard 共用）。 */
  function renderOutputInto(out, text, card) {
    var capped = capOutput(text);
    if (card) {
      card._fullText = text;
      card._capped = capped.hidden;
    }
    clear(out);
    out.appendChild(el('div', 'tool-output-text', capped.text));
    if (capped.hidden > 0) {
      out.appendChild(el('div', 'tool-folded-note', '…（另有 ' + capped.hidden + ' 行已折叠，仅显示前 ' + MAX_OUTPUT_LINES + ' 行）'));
    }
    return capped;
  }

  function finishToolCard(card, ok, output) {
    var text = formatResult(output);
    var capped = renderOutputInto(card.querySelector('.tool-output'), text, card);
    card._ok = ok;
    var status = card.querySelector('.tool-status');
    clear(status);
    status.appendChild(el('span', ok ? 'tool-ok' : 'tool-err', ok ? '✓' : '✗'));
    var folded = lineCount(capped.text) > 4;
    card.classList.toggle('folded', folded);
    if (folded) {
      var st = card.querySelector('.tool-status-text');
      if (st) st.textContent = '点击展开';
    }
    state.running = false;
    state.currentCard = null;
    showStatus(ok ? '✓ 完成 · ' + card._name : '✗ ' + _firstLine(text), ok ? 'ok' : 'err');
    scrollBottom();
  }

  function handleQuestion(ev) {
    if (ev.kind !== 'question') return;
    closeOverlays();
    composer.hidden = true;
    var form = document.getElementById('lab-panel');
    form.hidden = false;
    state.labOpen = true;
    document.getElementById('lab-title').textContent = 'Agent 提问';
    var body = document.getElementById('lab-body');
    var result = document.getElementById('lab-result');
    var actions = document.getElementById('lab-actions');
    clear(body); clear(result); clear(actions);
    body.appendChild(el('div', 'form-label', ev.text || ''));
    var inp = el('input', 'tool-filter');
    inp.placeholder = '你的回答…';
    body.appendChild(inp);
    var send = el('button', 'form-run', '⏎ 回答');
    send.type = 'button';
    send.addEventListener('click', function () {
      var v = inp.value.trim();
      closeOverlays();
      if (state.backend && state.backend.answerQuestion) {
        state.backend.answerQuestion(ev.call_id || '', v);
      }
      showStatus(v ? '● 已回答' : '● 已跳过', v ? 'ok' : 'working');
    });
    actions.appendChild(send);
    inp.focus();
    inp.addEventListener('keydown', function (e) {
      if (e.key === 'Enter') { e.preventDefault(); send.click(); }
    });
  }

  var cardById = {};  // T25-2：id → 卡片元素（原地更新 running→done）
  var skillCacheFetched = false;

  function handleSkillCache(ev) {
    /* T27-B2：skill_list 结果 → 面板/命令面板缓存（重复结果幂等覆盖）。 */
    if (ev.name !== 'skill_list') return;
    if (ev.ok && ev.result && ev.result.skills) {
      state.skillCache = ev.result.skills;
      skillCacheFetched = true;
    }
  }

  function fetchSkillCache() {
    if (skillCacheFetched) return;
    skillCacheFetched = true;
    if (state.backend && state.backend.runTool) {
      state.backend.runTool('skill_list', JSON.stringify({}));
    }
  }

  function upsertToolCard(ev) {
    if (ev.id && cardById[ev.id]) return updateToolCard(cardById[ev.id], ev);
    var card = addToolCard(ev);
    if (ev.id) {
      cardById[ev.id] = card;
      var keys = Object.keys(cardById);
      if (keys.length > 400) delete cardById[keys[0]];
    }
    return card;
  }

  function updateToolCard(card, ev) {
    var statusText = card.querySelector('.tool-status-text');
    var status = card.querySelector('.tool-status');
    if (statusText) statusText.textContent = ev.ok === null ? '运行中' : (ev.ok ? '完成' : '失败');
    if (status) {
      clear(status);
      if (ev.ok === null) status.appendChild(el('span', 'tool-running', '●'));
      else status.appendChild(el('span', ev.ok ? 'tool-ok' : 'tool-err', ev.ok ? '✓' : '✗'));
    }
    var out = card.querySelector('.tool-output');
    if (out && ev.ok !== null) {
      clear(out);
      if (ev.ok === false && ev.error) out.appendChild(el('div', 'tool-output-text', '✗ ' + ev.error));
      else renderOutputInto(out, formatResult(ev.result), card);
    }
    if (ev.ok !== null && ev.ms !== undefined && statusText) {
      statusText.textContent = (ev.ok ? '完成 · ' + ev.ms + 'ms' : '失败 · ' + ev.ms + 'ms');
    }
    return card;
  }

  function addToolCard(ev) {
    flushDelta();
    var card = el('div', 'tool-card');
    card._name = ev.name || '';
    card._args = ev.args || {};

    var head = el('div', 'tool-head');
    var tree = el('span', 'tool-tree', '├');
    var name = el('span', 'tool-name', ev.name || '(unknown)');
    var statusText = el('span', 'tool-status-text', ev.ok === null ? '运行中' : (ev.ok ? '完成' : '失败'));
    var status = el('span', 'tool-status');
    if (ev.ok === null) status.appendChild(el('span', 'tool-running', '●'));
    else status.appendChild(el('span', ev.ok ? 'tool-ok' : 'tool-err', ev.ok ? '✓' : '✗'));
    head.appendChild(tree);
    head.appendChild(name);
    head.appendChild(statusText);
    head.appendChild(status);
    card.appendChild(head);

    var args = argsSummary(ev.args);
    if (args) card.appendChild(el('div', 'tool-args', args));

    var out = el('div', 'tool-output');
    if (ev.ok === null) out.appendChild(el('div', 'tool-output-text', ''));
    else if (ev.ok === false && ev.error) out.appendChild(el('div', 'tool-output-text', '✗ ' + ev.error));
    else renderOutputInto(out, formatResult(ev.result), card);
    card.appendChild(out);

    var actions = el('div', 'tool-actions');
    var copyBtn = el('button', 'tool-action', '复制');
    copyBtn.type = 'button';
    copyBtn.addEventListener('click', function () {
      copyText(card._fullText !== undefined ? card._fullText : formatResult(ev.result), function (ok) {
        copyBtn.textContent = ok ? '已复制' : '复制失败';
        setTimeout(function () { copyBtn.textContent = '复制'; }, 1200);
      });
    });
    var rerunBtn = el('button', 'tool-action', '重跑');
    rerunBtn.type = 'button';
    rerunBtn.addEventListener('click', function () {
      runToolNow(ev.name, card._args || {});
    });
    actions.appendChild(copyBtn);
    actions.appendChild(rerunBtn);
    card.appendChild(actions);

    card.addEventListener('click', function (e) {
      if (e.target.closest && e.target.closest('.tool-actions')) return;
      if (!card._fullText) return;
      card.classList.toggle('folded');
      var st = card.querySelector('.tool-status-text');
      if (st) st.textContent = card.classList.contains('folded') ? '点击展开' : '点击折叠';
    });

    ensureTurn().appendChild(card);
    scrollBottom();
    return card;
  }

  /* ── 侧栏工具树 ─────────────────────────────────── */

  function fuzzyScore(query, text) {
    var q = query.toLowerCase();
    var t = String(text).toLowerCase();
    var idx = t.indexOf(q);
    if (idx === 0) return 100;
    if (idx > 0) return 60;
    var qi = 0;
    for (var i = 0; i < t.length && qi < q.length; i++) {
      if (t[i] === q[qi]) qi++;
    }
    return qi === q.length ? 20 : 0;
  }

  function scoreTool(tool, q) {
    if (!q) return 1;
    return Math.max(
      fuzzyScore(q, tool.name),
      fuzzyScore(q, tool.summary || ''),
      fuzzyScore(q, tool.group || ''),
      fuzzyScore(q, (tool.params || []).map(function (p) { return p.name; }).join(' '))
    );
  }

  function appendToolRow(host, t, q) {
    var row = el('div', 'tool-item');
    row.setAttribute('data-tool', t.name);
    row.appendChild(el('span', 'tool-item-name', t.name));
    if (t.needs_approval) row.appendChild(el('span', 'tool-item-badge', '需审批'));
    row.title = (t.group || '') + ' / ' + t.name + (t.summary ? '\n' + t.summary : '');
    var star = el('span', 'tool-pin', (state.pinned || []).indexOf(t.name) >= 0 ? '★' : '☆');
    star.title = (state.pinned || []).indexOf(t.name) >= 0 ? '取消收藏' : '收藏';
    star.addEventListener('click', function (e) {
      e.stopPropagation();
      togglePin(t.name);
    });
    row.appendChild(star);
    row.addEventListener('click', function () { openToolForm(t); });
    host.appendChild(row);
  }

  /* ── 文献卡片库（T18-1）── */

  function saveLit() {
    _lsSet('sciforge.lit', JSON.stringify(state.litCards));
  }

  function renderLit() {
    var host = document.getElementById('lit-list');
    if (!host) return;
    clear(host);
    if (!state.litCards.length) {
      host.appendChild(el('div', 'tool-tree-empty', '暂无文献卡片'));
      return;
    }
    var cards = state.litCards;
    if (state.litFilter) {
      var q = state.litFilter.toLowerCase();
      cards = cards.filter(function (c) {
        return ((c.title || '') + ' ' + (c.authors || '') + ' ' + (c.venue || ''))
          .toLowerCase().includes(q);
      });
    }
    if (state.litSortYear) {
      cards = cards.slice().sort(function (a, b) {
        return parseInt(b.year || '0', 10) - parseInt(a.year || '0', 10);
      });
    }
    if (!cards.length) {
      host.appendChild(el('div', 'tool-tree-empty', '无匹配文献'));
      return;
    }
    cards.forEach(function (card, i) {
      var row = el('div', 'tool-item');
      row.appendChild(el('span', 'tool-item-name', card.title));
      if (card.doi) row.appendChild(el('span', 'tool-item-badge', card.doi));
      row.appendChild(el('span', 'tool-item-badge' + (card.verified ? ' ok' : ' warn'),
        card.verified ? '已验证' : '未验证'));
      row.title = card.title;
      var bibtex = el('span', 'tool-pin', 'BibTeX');
      bibtex.title = '复制 BibTeX';
      bibtex.addEventListener('click', function (e) {
        e.stopPropagation();
        copyText(litCardToBibtex(card), function (ok2) {
          bibtex.textContent = ok2 ? '已复制' : '失败';
          setTimeout(function () { bibtex.textContent = 'BibTeX'; }, 1200);
        });
      });
      row.appendChild(bibtex);
      var del = el('span', 'tool-pin', '✕');
      del.title = '删除卡片';
      del.addEventListener('click', function (e) {
        e.stopPropagation();
        state.litCards.splice(i, 1);
        saveLit();
        renderLit();
      });
      row.appendChild(del);
      host.appendChild(row);
    });
  }

  function litCardToBibtex(card) {
    /* 最小合法条目：title + doi/howpublished 兜底；缺字段不空缺 */
    var key = 'sciforge' + (card.doi || String(card.ts || '')).replace(/[^a-zA-Z0-9]/g, '');
    var lines = ['@misc{' + key + ','];
    lines.push('  title = {' + (card.title || '未命名') + '},');
    if (card.doi) lines.push('  doi = {' + card.doi + '},');
    lines.push('  howpublished = {sciforge 文献卡片库（' + (card.verified ? '已验证' : '未验证') + '）},');
    lines.push('  year = {' + new Date(card.ts || Date.now()).getFullYear() + '}');
    lines.push('}');
    return lines.join('\n');
  }

  function addLitCard(meta) {
    /* 去重：同 DOI（或同名无 DOI）不重复入库 */
    var dup = state.litCards.some(function (c) {
      if (meta.doi && c.doi) return c.doi === meta.doi;
      return !meta.doi && !c.doi && c.title === meta.title;
    });
    if (dup) {
      showStatus('● 文献已在卡片库', 'working');
      return false;
    }
    state.litCards.unshift({
      title: meta.title || meta.query || '未命名',
      doi: meta.doi || '',
      verified: !!meta.verified,
      ts: Date.now(),
    });
    if (state.litCards.length > 100) state.litCards.length = 100;
    saveLit();
    renderLit();
    return true;
  }

  function addLitFromInput() {
    var input = document.getElementById('lit-input');
    var query = (input.value || '').trim();
    if (!query) { showStatus('● 输入 DOI 或标题', 'working'); return; }
    input.value = '';
    var isDoi = /^10\./.test(query) || query.indexOf('doi:') === 0;
    var toolName = isDoi ? 'paper_metadata' : 'verify_claim';
    var args = isDoi ? { doi: query.replace(/^doi:/, '') } : { claim: query };
    recordRecent(toolName);
    if (state.backend && state.backend.runTool) {
      /* 桥模式：dispatch 走桥，卡片在 tool 事件后由这里补——简化：直接走前端 dispatch 不可用，
         改为经桥 runTool 并在 tool_card 事件里挑 paper_metadata 结果入库。 */
      state.backend.runTool(toolName, JSON.stringify(args));
      showStatus('● 文献检索中 · ' + toolName, 'working');
      state.litPending = { query: query, isDoi: isDoi };
      return;
    }
    /* 演示模式：降级「未验证」卡片 */
    addLitCard({ title: query, doi: isDoi ? query : '', verified: false });
  }

  function importBibFile(file) {
    if (!file) return;
    var reader = new FileReader();
    reader.onload = function () {
      var text = String(reader.result || '');
      if (!text.trim()) { showStatus('✗ .bib 文件为空', 'err'); return; }
      if (!(state.backend && state.backend.runTool)) {
        showStatus('● 演示模式无法导入 · 请连接后端', 'working');
        return;
      }
      state.bibImportPending = true;
      state.backend.runTool('bibtex_import', JSON.stringify({ bibtex_text: text }));
    };
    reader.readAsText(file, 'utf-8');
  }

  function handleToolCardForLit(ev) {
    if (state.bibImportPending && ev.name === 'bibtex_import') {
      state.bibImportPending = false;
      if (ev.ok && ev.result && ev.result.cards) {
        var n = 0;
        ev.result.cards.forEach(function (c) {
          if (state.litCards.some(function (x) { return x.title === c.title; })) return;
          state.litCards.unshift({
            title: c.title, authors: c.authors, year: c.year, venue: c.venue,
            doi: c.doi, verified: true, key: c.key,
          });
          n += 1;
        });
        if (state.litCards.length > 100) state.litCards.length = 100;
        saveLit();
        _lsSet('sciforge.lit', JSON.stringify(state.litCards));
        renderLit();
        showStatus('● 导入 ' + n + ' 条文献（' + (ev.result.count - n) + ' 条重复跳过）', 'ok');
      } else {
        showStatus('✗ 导入失败 · ' + (ev.error || '解析失败'), 'err');
      }
      return;
    }
    if (!state.litPending) return;
    if (ev.kind !== 'tool_card') return;
    var pending = state.litPending;
    state.litPending = null;
    var meta = { title: pending.query, doi: pending.isDoi ? pending.query : '',
                 verified: !!ev.ok };
    if (ev.ok && ev.result && typeof ev.result === 'object') {
      meta.title = ev.result.title || meta.title;
      meta.doi = ev.result.doi || meta.doi;
      meta.verified = true;
    }
    addLitCard(meta);
  }

  function renderToolTree(filter) {
    var host = document.getElementById('tool-tree');
    if (!host) return;
    clear(host);
    if (!state.manifest) {
      host.appendChild(el('div', 'tool-tree-empty', 'manifest 未就绪'));
      return;
    }
    var q = (filter || '').trim();
    var groups = {};
    state.manifest.tools.forEach(function (tool) {
      var s = scoreTool(tool, q);
      if (s <= 0) return;
      var g = tool.group || '其他';
      (groups[g] = groups[g] || []).push({ tool: tool, score: s });
    });
    var names = Object.keys(groups).sort();
    if (!names.length) {
      host.appendChild(el('div', 'tool-tree-empty', '无匹配工具'));
      return;
    }
    /* 收藏分组置顶 */
    var pinnedTools = (state.pinned || [])
      .map(function (name) { return getToolByName(name); })
      .filter(Boolean)
      .filter(function (t) { return !q || scoreTool(t, q) > 0; });
    if (pinnedTools.length) {
      var pg = el('div', 'tool-group');
      var phead = el('div', 'tool-group-head');
      phead.appendChild(el('span', 'tool-group-arrow', '▾'));
      phead.appendChild(el('span', 'tool-group-name', '★ 收藏'));
      phead.appendChild(el('span', 'tool-group-count', String(pinnedTools.length)));
      pg.appendChild(phead);
      pinnedTools.forEach(function (t) { appendToolRow(pg, t, q); });
      host.appendChild(pg);
    }
    names.forEach(function (g) {
      var items = groups[g].sort(function (a, b) {
        if (b.score !== a.score) return b.score - a.score;
        return a.tool.name < b.tool.name ? -1 : 1;
      });
      var group = el('div', 'tool-group');
      var head = el('div', 'tool-group-head');
      var arrow = el('span', 'tool-group-arrow', state.collapsedGroups[g] ? '▸' : '▾');
      var label = el('span', 'tool-group-name', g);
      var hash = 0;
      for (var ci = 0; ci < g.length; ci++) hash = (hash * 31 + g.charCodeAt(ci)) >>> 0;
      group.style.setProperty('--dot', 'var(--g' + (hash % 8 + 1) + ')');
      var count = el('span', 'tool-group-count', String(items.length));
      head.appendChild(arrow);
      head.appendChild(label);
      head.appendChild(count);
      head.addEventListener('click', function () {
        state.collapsedGroups[g] = !state.collapsedGroups[g];
        renderToolTree(document.getElementById('tool-filter').value);
      });
      group.appendChild(head);
      if (!state.collapsedGroups[g]) {
        items.forEach(function (item) { appendToolRow(group, item.tool, q); });
      }
      host.appendChild(group);
    });
  }

  /* ── @ 工具弹层（替换 composer 原位）──────────────── */

  function getOverlayItems() {
    var q = document.getElementById('overlay-filter').value.trim();
    if (!state.manifest) return [];
    var scored = state.manifest.tools.map(function (tool) {
      return { tool: tool, score: scoreTool(tool, q) };
    }).filter(function (x) { return x.score > 0; });
    scored.sort(function (a, b) {
      if (b.score !== a.score) return b.score - a.score;
      return a.tool.name < b.tool.name ? -1 : 1;
    });
    return scored.map(function (x) { return x.tool; });
  }

  function renderOverlay() {
    var list = document.getElementById('overlay-list');
    var hint = document.getElementById('overlay-hint');
    clear(list);
    state.overlay.items.forEach(function (tool, i) {
      var row = el('div', 'overlay-item' + (i === state.overlay.index ? ' sel' : ''));
      var key = el('span', 'overlay-key', i < 9 ? String(i + 1) : '0');
      var name = el('span', 'overlay-name', tool.name);
      row.appendChild(key);
      row.appendChild(name);
      if (tool.needs_approval) row.appendChild(el('span', 'tool-item-badge', '需审批'));
      row.title = (tool.group || '') + ' / ' + tool.name;
      row.addEventListener('click', function () { selectOverlayItem(i); });
      list.appendChild(row);
    });
    if (!state.overlay.items.length) list.appendChild(el('div', 'overlay-empty', '无匹配工具'));
    if (hint) hint.textContent = '↑↓/jk 移动 · 0-9 快选 · Tab 进表单 · Enter 选中 · Esc 取消';
  }

  function selectOverlayItem(i) {
    var tool = state.overlay.items[i];
    if (!tool) return;
    closeOverlays();
    openToolForm(tool);
  }

  function openToolOverlay() {
    closeOverlays();
    composer.hidden = true;
    var ov = document.getElementById('tool-overlay');
    ov.hidden = false;
    state.overlay = { items: getOverlayItems(), index: 0 };
    renderOverlay();
    var f = document.getElementById('overlay-filter');
    f.value = '';
    f.focus();
  }

  function moveOverlay(delta) {
    var n = state.overlay.items.length;
    if (!n) return;
    state.overlay.index = (state.overlay.index + delta + n) % n;
    renderOverlay();
  }

  /* ── ⌃K 会话切换弹层 ────────────────────────────── */

  function fuzzyScoreSession(q, session) {
    if (!q) return 1;
    var name = (session.name || '').toLowerCase();
    var id = (session.session_id || '').toLowerCase();
    q = q.toLowerCase();
    if (name.indexOf(q) >= 0) return 10 - name.indexOf(q) / 10;
    if (id.indexOf(q) >= 0) return 2;
    /* 子序列匹配（fuzzy） */
    var i = 0;
    for (var c = 0; c < name.length && i < q.length; c++) {
      if (name.charAt(c) === q.charAt(i)) i++;
    }
    return i === q.length ? 1 : 0;
  }

  function getSessionOverlayItems() {
    /* T27-B2：混合条目——会话 + 课题 + Skill + 快捷动作（kind 区分）。 */
    var q = document.getElementById('session-filter').value.trim().toLowerCase();
    var items = [];
    (state.sessions || []).forEach(function (x) {
      items.push({ kind: 'session', name: x.name || x.session_id, ref: x });
    });
    (state.projectsList || []).forEach(function (x) {
      items.push({ kind: 'project', name: '课题 · ' + (x.name || x.project_id), ref: x });
    });
    (state.skillCache || []).forEach(function (x) {
      items.push({ kind: 'skill', name: 'Skill · ' + x.name, ref: x });
    });
    [['action', '动作 · 模板开题', '/templates'], ['action', '动作 · 审稿', '/review'],
     ['action', '动作 · 工作台总览', '/home'], ['action', '动作 · 工具树', '/tools']]
      .forEach(function (a) { items.push({ kind: a[0], name: a[1], ref: a[2] }); });
    if (!q) return items;
    return items.filter(function (x) { return x.name.toLowerCase().includes(q); });
  }

  function renderSessionOverlay() {
    var list = document.getElementById('session-list');
    clear(list);
    state.sessionOverlay.items.forEach(function (s, i) {
      var row = el('div', 'overlay-item' + (i === state.sessionOverlay.index ? ' sel' : ''));
      var key = el('span', 'overlay-key', i < 9 ? String(i + 1) : '0');
      row.appendChild(key);
      row.appendChild(el('span', 'overlay-name',
        (s.kind && s.kind !== 'session' ? '' : '') + s.name));
      if (s.session_id === state.currentSession) {
        row.appendChild(el('span', 'tool-item-badge', '当前'));
      }
      row.title = s.session_id;
      row.addEventListener('click', function () { pickSession(i); });
      list.appendChild(row);
    });
    if (!state.sessionOverlay.items.length) {
      list.appendChild(el('div', 'overlay-empty', '无匹配会话'));
    }
  }

  function openSessionOverlay() {
    closeOverlays();
    if (!(state.sessions || []).length) {
      showStatus('● 暂无会话 · 发送首条消息后自动创建', 'working');
      return;
    }
    composer.hidden = true;
    var ov = document.getElementById('session-overlay');
    ov.hidden = false;
    state.sessionOverlay = { items: getSessionOverlayItems(), index: 0 };
    renderSessionOverlay();
    var f = document.getElementById('session-filter');
    f.value = '';
    f.focus();
  }

  function moveSessionOverlay(delta) {
    var n = state.sessionOverlay.items.length;
    if (!n) return;
    state.sessionOverlay.index = (state.sessionOverlay.index + delta + n) % n;
    renderSessionOverlay();
  }

  function pickSession(i) {
    var s = state.sessionOverlay.items[i];
    if (!s) return;
    closeOverlays();
    if (s.kind === 'session') {
      if (state.backend && state.backend.loadSession) state.backend.loadSession(s.ref.session_id);
      else showStatus('● 演示模式 · 无法加载会话', 'working');
    } else if (s.kind === 'project') {
      if (state.backend && state.backend.openProject) state.backend.openProject(s.ref.project_id);
      else showStatus('● 演示模式 · 无法打开课题', 'working');
    } else if (s.kind === 'skill') {
      composer.value = '读取 Skill "' + s.ref.name + '" 并按其内容执行。';
      composer.focus();
    } else if (s.kind === 'action') {
      runCommand(s.ref);
    }
  }

  function onSessionOverlayKey(e) {
    var key = e.key;
    if (key === 'Escape') { closeOverlays(); e.preventDefault(); return; }
    if (key === 'ArrowDown' || key === 'j') { moveSessionOverlay(1); e.preventDefault(); return; }
    if (key === 'ArrowUp' || key === 'k') { moveSessionOverlay(-1); e.preventDefault(); return; }
    if (key === 'Enter') { pickSession(state.sessionOverlay.index); e.preventDefault(); return; }
    if (key.length === 1 && key >= '0' && key <= '9') {
      var i = key === '0' ? 9 : (key.charCodeAt(0) - 49);
      if (i >= 0 && i < state.sessionOverlay.items.length) { pickSession(i); e.preventDefault(); }
    }
  }

  /* ── schema 表单 ────────────────────────────────── */

  function paramControl(param) {
    var row = el('div', 'form-row');
    var label = el('label', 'form-label', param.name + (param.required ? ' *' : ''));
    label.title = param.desc || '';
    row.appendChild(label);
    var type = String(param.type || 'str');
    var input;
    if (type === 'int' || type === 'float' || type === 'number') {
      input = el('input', 'form-input');
      input.type = 'number';
      if (type === 'float' || type === 'number') input.step = 'any';
    } else if (type === 'bool' || type === 'boolean') {
      input = el('input', 'form-checkbox');
      input.type = 'checkbox';
    } else if (type === 'str' || type === 'string') {
      input = el('textarea', 'form-textarea');
      input.rows = 1;
    } else {
      /* list / dict / Any —— 回落为 JSON 文本域（与 manifest 同源）。 */
      input = el('textarea', 'form-json');
      input.rows = 2;
      input.value = JSON.stringify(param.default !== undefined ? param.default : (type === 'list' ? [] : {}));
      input.setAttribute('data-type', type);
    }
    input.id = 'param-' + param.name;
    row.appendChild(input);
    if (param.default !== undefined && param.default !== null && input.type !== 'checkbox') {
      var hintText = el('div', 'form-hint', '默认：' + JSON.stringify(param.default));
      row.appendChild(hintText);
    }
    if (param.desc) {
      var desc = el('div', 'form-desc', param.desc);
      row.appendChild(desc);
    }
    return { row: row, input: input, type: type };
  }

  function collectForm() {
    var f = state.form;
    var args = {};
    f.controls.forEach(function (c) {
      var param = c.param;
      var raw;
      if (c.input.type === 'checkbox') {
        args[param.name] = c.input.checked;
        return;
      }
      raw = c.input.value;
      if (raw === '' && !param.required) {
        if (param.default !== undefined) args[param.name] = param.default;
        return;
      }
      if (c.type === 'int' || c.type === 'float' || c.type === 'number') {
        if (raw === '') {
          if (param.required) throw new Error(param.name + '：必填');
          return;
        }
        var n = Number(raw);
        if (!isFinite(n)) throw new Error(param.name + '：不是合法数值');
        args[param.name] = n;
        return;
      }
      if (c.type === 'str' || c.type === 'string') {
        if (raw === '' && param.required) throw new Error(param.name + '：必填');
        args[param.name] = raw;
        return;
      }
      args[param.name] = raw;
    });
    f.controls.forEach(function (c) {
      if (c.type === 'list' || c.type === 'dict' || c.type === 'Any') {
        if (c.input.value.trim() === '') {
          delete args[c.param.name];
          return;
        }
        try {
          args[c.param.name] = JSON.parse(c.input.value);
        } catch (e) {
          throw new Error(c.param.name + '：JSON 解析失败（' + e.message + '）');
        }
      }
    });
    f.controls.forEach(function (c) {
      if (c.param.required && args[c.param.name] === undefined) {
        throw new Error(c.param.name + '：必填');
      }
    });
    return args;
  }


  function openToolForm(tool) {
    closeOverlays();
    composer.hidden = true;
    var form = document.getElementById('tool-form');
    form.hidden = false;
    var title = document.getElementById('tool-form-title');
    clear(title);
    title.appendChild(el('span', 'tool-form-name', tool.name));
    if (tool.needs_approval) title.appendChild(el('span', 'tool-item-badge', '需审批'));

    var body = document.getElementById('tool-form-body');
    clear(body);
    var controls = (tool.params || []).map(function (param) {
      var c = paramControl(param);
      c.param = param;
      body.appendChild(c.row);
      return c;
    });
    var feedback = document.getElementById('tool-form-feedback');
    clear(feedback);
    var actions = document.getElementById('tool-form-actions');
    clear(actions);
    var runBtn = el('button', 'form-run', '⏎ 运行');
    runBtn.type = 'button';
    runBtn.addEventListener('click', submitToolForm);
    var cancelBtn = el('button', 'form-cancel', 'Esc 取消');
    cancelBtn.type = 'button';
    cancelBtn.addEventListener('click', closeOverlays);
    actions.appendChild(runBtn);
    actions.appendChild(cancelBtn);
    state.form = { tool: tool, controls: controls, feedback: feedback };
    form.dataset.tool = tool.name;
    var first = body.querySelector('input, textarea');
    if (first) first.focus();
  }

  function submitToolForm() {
    var f = state.form;
    if (!f) return;
    var args;
    try {
      args = collectForm();
    } catch (e) {
      clear(f.feedback);
      f.feedback.appendChild(el('div', 'form-error', '✗ ' + e.message));
      return;
    }
    runToolNow(f.tool.name, args);
  }

  /* ── 审批表单（y/n；本地直调与 LLM 触发共用同一道门）── */

  function openApprovalForm(tool, args, callId) {
    closeOverlays();
    composer.hidden = true;
    var form = document.getElementById('approval-form');
    form.hidden = false;
    var title = document.getElementById('approval-title');
    clear(title);
    title.appendChild(el('span', null, '确认运行 ' + tool.name + '？'));
    var summary = document.getElementById('approval-summary');
    clear(summary);
    summary.appendChild(el('div', 'tool-args', argsSummary(args)));
    var feedback = document.getElementById('approval-feedback');
    clear(feedback);
    var actions = document.getElementById('approval-actions');
    clear(actions);
    var yes = el('button', 'form-run', 'y 允许');
    yes.type = 'button';
    yes.addEventListener('click', approveYes);
    var always = el('button', 'form-run', 'a 本会话都允许');
    always.type = 'button';
    always.addEventListener('click', approveAlways);
    var no = el('button', 'form-cancel', 'n 拒绝');
    no.type = 'button';
    no.addEventListener('click', approveNo);
    actions.appendChild(yes);
    actions.appendChild(always);
    actions.appendChild(no);
    state.approval = { name: tool.name, args: args, feedback: feedback, callId: callId || '' };
    yes.focus();
  }

  function approveYes() {
    var a = state.approval;
    if (!a) return;
    closeOverlays();
    if (a.callId && state.backend && state.backend.approve) {
      state.backend.approve(a.callId, true);
      return;
    }
    dispatchTool(a.name, a.args);
  }

  function approveAlways() {
    var a = state.approval;
    if (!a) return;
    closeOverlays();
    if (a.callId && state.backend && state.backend.approve) {
      state.backend.approve(a.callId, true, true);
      showStatus('● 本会话内 ' + a.name + ' 不再询问', 'ok');
      return;
    }
    dispatchTool(a.name, a.args);
  }

  function approveNo() {
    var a = state.approval;
    if (!a) return;
    var name = a.name;
    var args = a.args;
    closeOverlays();
    if (a.callId && state.backend && state.backend.approve) {
      state.backend.approve(a.callId, false);
      return;
    }
    addToolCard({ t: 'tool', name: name, args: args, ok: false, result: '已取消' });
    showStatus('✗ 已取消 · ' + name, 'err');
  }

  /* ── 设置面板（⌃,）：provider/base_url/api_key/model ── */

  function openSettingsForm() {
    closeOverlays();
    composer.hidden = true;
    var form = document.getElementById('settings-form');
    form.hidden = false;
    var body = document.getElementById('settings-body');
    clear(body);
    var current = {};
    if (state.backend && state.backend.getSettings) {
      try { current = JSON.parse(state.backend.getSettings()); } catch (e) { current = {}; }
    }
    var fields = [
      ['provider', '服务商', 'select', ['openai', 'anthropic']],
      ['base_url', 'Base URL', 'text', null],
      ['api_key', 'API Key', 'password', null],
      ['model', '模型名', 'text', null],
    ];
    fields.forEach(function (f) {
      var row = el('div', 'form-row');
      row.appendChild(el('label', 'form-label', f[1]));
      var input;
      if (f[2] === 'select') {
        input = document.createElement('select');
        input.className = 'form-input';
        f[3].forEach(function (opt) {
          var o = document.createElement('option');
          o.value = opt; o.textContent = opt;
          if ((current[f[0]] || 'openai') === opt) o.selected = true;
          input.appendChild(o);
        });
      } else {
        input = document.createElement('input');
        input.type = f[2];
        input.className = 'form-input';
        input.value = current[f[0]] || '';
      }
      input.id = 'settings-' + f[0];
      row.appendChild(input);
      body.appendChild(row);
    });
    var feedback = document.getElementById('settings-feedback');
    clear(feedback);
    var actions = document.getElementById('settings-actions');
    clear(actions);
    var saveBtn = el('button', 'form-run', '保存（⌘⏎）');
    saveBtn.type = 'button';
    saveBtn.addEventListener('click', saveSettingsForm);
    var cancelBtn = el('button', 'form-cancel', 'Esc 取消');
    cancelBtn.type = 'button';
    cancelBtn.addEventListener('click', closeOverlays);
    actions.appendChild(saveBtn);
    actions.appendChild(cancelBtn);
    state.settingsOpen = true;
    var first = body.querySelector('select, input');
    if (first) first.focus();
  }

  function saveSettingsForm() {
    if (!state.backend || !state.backend.saveSettings) {
      showStatus('● 演示模式 · 无后端可写设置', 'working');
      return;
    }
    var cfg = {
      provider: document.getElementById('settings-provider').value,
      base_url: document.getElementById('settings-base_url').value.trim(),
      api_key: document.getElementById('settings-api_key').value.trim(),
      model: document.getElementById('settings-model').value.trim(),
    };
    state.backend.saveSettings(JSON.stringify(cfg));
    closeOverlays();
    showStatus('● LLM · ' + (cfg.model || '未设模型'), 'working');
  }

  function updateCtxStatus() {
    var pct = ctxPct();
    if (pct === null) return;
    showStatus('● ctx ' + pct + '%', pct > 80 ? 'err' : 'working');
  }

  function ctxPct() {
    var u = state.usage;
    if (!u) return null;
    var tokens = (u.input || 0) + (u.output || 0);
    return Math.min(Math.round(tokens * 100 / (128 * 1024)), 100);
  }

  function updateCtxRing() {
    var pct = ctxPct();
    if (pct === null) return;
    var ring = document.getElementById('ctx-ring');
    if (!ring) return;
    ring.hidden = false;
    var arc = document.getElementById('ctx-arc');
    if (arc) {
      var len = 2 * Math.PI * 6;
      arc.setAttribute('stroke-dashoffset', String(len * (1 - pct / 100)));
      arc.setAttribute('stroke', pct > 80 ? 'var(--red)' : 'var(--accent)');
    }
  }

  /* ── 项目模板市场（T22-2）── */

  function loadTemplates(cb) {
    if (state.templates) { cb(state.templates); return; }
    var x = new XMLHttpRequest();
    x.open('GET', 'templates.json', true);
    x.onload = function () {
      try {
        state.templates = JSON.parse(x.responseText).templates || [];
      } catch (e) { state.templates = []; }
      cb(state.templates);
    };
    x.onerror = function () { state.templates = []; cb([]); };
    x.send();
  }

  /* ── T28：lab-panel 通用科研面板（/data /plan /exp /hypo /dead /help）── */
  function openLabPanel(title, build) {
    closeOverlays();
    composer.hidden = true;
    var form = document.getElementById('lab-panel');
    form.hidden = false;
    state.labOpen = true;
    document.getElementById('lab-title').textContent = title;
    var body = document.getElementById('lab-body');
    var result = document.getElementById('lab-result');
    var actions = document.getElementById('lab-actions');
    clear(body); clear(result); clear(actions);
    build(body, result, actions);
    var closeBtn = el('button', 'form-cancel', 'Esc 关闭');
    closeBtn.type = 'button';
    closeBtn.addEventListener('click', closeOverlays);
    actions.appendChild(closeBtn);
  }

  function labRun(tool, args, runBtn) {
    if (!(state.backend && state.backend.runTool)) {
      showStatus('● 演示模式无法调用 ' + tool, 'working');
      return;
    }
    if (runBtn) { runBtn.disabled = true; runBtn.textContent = '计算中…'; }
    state.labPendingTool = tool;
    state.backend.runTool(tool, JSON.stringify(args));
  }

  function handleLabTool(ev) {
    if (ev.name === 'experiment_list' && state.expForHome) {
      state.expForHome = false;
      state.expRecent = (ev.ok && ev.result && ev.result.experiments || []).slice(0, 3);
      return;
    }
    if (ev.name === 'perf_stats' && state.perfForHome) {
      state.perfForHome = false;
      state.perfTop = (ev.ok && ev.result && ev.result.tools || []).slice(0, 3);
      return;
    }
    if (ev.name === 'deadline_list' && state.deadlineNotify) {
      state.deadlineNotify = false;
      state.deadlines = (ev.ok && ev.result && ev.result.deadlines) || [];
      var soon = state.deadlines.filter(function (d) {
        return d.days_left !== null && d.days_left <= 7;
      });
      if (soon.length) {
        showStatus('⚠ ' + soon.length + ' 个截稿日临近：' +
          soon.map(function (d) { return d.venue + ' 剩 ' + d.days_left + ' 天'; }).join('、'), 'working');
      }
      return;
    }
    if (ev.name === 'hypothesis_list' && state.homeFetchHypo) {
      state.hypoCache = (ev.ok && ev.result && ev.result.hypotheses) || [];
      state.homeFetchHypo = false;
      return;
    }
    if (ev.name !== state.labPendingTool) {
      if (ev.name === 'deadline_list' && ev.ok) state.deadlines = ev.result.deadlines || [];
      return;
    }
    state.labPendingTool = null;
    var result = document.getElementById('lab-result');
    var runBtn = document.querySelector('#lab-actions .form-run');
    if (runBtn) { runBtn.disabled = false; runBtn.textContent = '运行'; }
    if (!result) return;
    clear(result);
    if (!ev.ok) {
      result.appendChild(el('div', 'sb-empty', '✗ ' + (ev.error || '失败')));
      return;
    }
    var r = ev.result || {};
    if (ev.name === 'data_profile') {
      var tbl = el('table', 'lab-table');
      var hr = el('tr');
      ['列', '类型', '缺失', '缺失%', 'min', 'max', 'mean', '备注'].forEach(function (h) {
        hr.appendChild(el('th', null, h));
      });
      tbl.appendChild(hr);
      (r.profile || []).forEach(function (c) {
        var tr = el('tr');
        [c.column, c.type, c.missing, c.missing_pct,
         c.min !== undefined ? c.min : '', c.max !== undefined ? c.max : '',
         c.mean !== undefined ? c.mean : '', c.warning || ''].forEach(function (v) {
          tr.appendChild(el('td', null, String(v)));
        });
        tbl.appendChild(tr);
      });
      result.appendChild(el('div', 'form-label', r.rows + ' 行 × ' + r.columns + ' 列'));
      result.appendChild(tbl);
    } else if (ev.name === 'gantt_plan') {
      var total = r.total_weeks || 1;
      (r.tasks || []).forEach(function (t) {
        var row = el('div', 'lane-row');
        row.appendChild(el('span', 'lane-label', (t.milestone ? '◆ ' : '') + t.name));
        var pad = el('span', 'lane-cell');
        var bar = el('span', 'lane-bar');
        bar.style.marginLeft = (t.start_week / total * 100) + '%';
        bar.style.width = Math.max(6, t.weeks / total * 100) + '%';
        bar.style.height = '12px';
        pad.appendChild(bar);
        row.appendChild(pad);
        row.appendChild(el('span', 'overlay-key', t.start + '→' + t.end));
        result.appendChild(row);
      });
      result.appendChild(el('div', 'sb-empty', '共 ' + total + ' 周（自 ' + r.start + '）'));
    } else if (ev.name === 'experiment_list') {
      (r.experiments || []).forEach(function (e) {
        result.appendChild(el('div', 'overlay-item',
          (e.name || '') + ' · ' + JSON.stringify(e.metrics || {}) + ' · ' + (e.at || '')));
      });
      if (!(r.experiments || []).length) result.appendChild(el('div', 'sb-empty', '台账为空'));
    } else if (ev.name === 'hypothesis_list') {
      var lanes = { proposed: [], testing: [], supported: [], refuted: [] };
      (r.hypotheses || []).forEach(function (h) {
        (lanes[h.status] || lanes.proposed).push(h);
      });
      Object.keys(lanes).forEach(function (st) {
        var col = el('div', 'hypo-lane hypo-' + st);
        col.appendChild(el('div', 'form-label', st + '（' + lanes[st].length + '）'));
        lanes[st].forEach(function (h) {
          var card = el('div', 'hypo-card');
          card.appendChild(el('div', null, h.id + ' ' + (h.statement || '')));
          (h.evidence || []).slice(-3).forEach(function (e2) {
            card.appendChild(el('div', 'align-score', '· ' + (e2.text || '').slice(0, 60)));
          });
          col.appendChild(card);
        });
        result.appendChild(col);
      });
      if (!(r.hypotheses || []).length) result.appendChild(el('div', 'sb-empty', '尚无假设 · 上方登记'));
    } else if (ev.name === 'hypothesis_list') {
      state.hypoCache = r.hypotheses || [];
      if (state.homeFetchHypo) { state.homeFetchHypo = false; if (state.labPendingTool === 'hypothesis_list') state.labPendingTool = null; }
    } else if (ev.name === 'experiment_compare') {
      var pre2 = el('pre', 'review-result');
      pre2.textContent = r.markdown || '';
      result.appendChild(pre2);
    } else if (ev.name === 'experiment_report') {
      result.appendChild(el('div', 'form-label', '对比表'));
      var pre3 = el('pre', 'review-result');
      pre3.textContent = r.compare || '';
      result.appendChild(pre3);
      // 趋势折线：每个 (metric,name) 序列一条线（零依赖 SVG）
      var series = r.series || {};
      var maxV = 0;
      Object.keys(series).forEach(function (k) {
        Object.keys(series[k]).forEach(function (n) {
          series[k][n].forEach(function (p) { maxV = Math.max(maxV, Number(p.value) || 0); });
        });
      });
      Object.keys(series).forEach(function (k) {
        Object.keys(series[k]).forEach(function (n) {
          var pts = series[k][n];
          if (pts.length < 2) return;
          var w = 240, h = 60;
          var poly = pts.map(function (p, i) {
            var x = i / (pts.length - 1) * w;
            var y = h - (Number(p.value) || 0) / (maxV || 1) * h;
            return x.toFixed(1) + ',' + y.toFixed(1);
          }).join(' ');
          result.appendChild(el('div', 'form-label', k + ' · ' + n + '（' + pts.length + ' runs）'));
          var svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
          svg.setAttribute('width', w); svg.setAttribute('height', h);
          var pl = document.createElementNS('http://www.w3.org/2000/svg', 'polyline');
          pl.setAttribute('points', poly);
          pl.setAttribute('fill', 'none');
          pl.setAttribute('stroke', 'var(--accent, #7aa2f7)');
          pl.setAttribute('stroke-width', '2');
          svg.appendChild(pl);
          result.appendChild(svg);
        });
      });
    } else if (ev.name === 'research_sprint') {
      result.appendChild(el('div', 'form-label',
        '开题包 · ' + (r.brief ? r.brief.topic : '') + ' · ' + (r.total_weeks || '') + ' 周'));
      var pre4 = el('pre', 'review-result');
      pre4.textContent = (r.markdown || '').slice(0, 2000);
      result.appendChild(pre4);
      var expBtn = el('button', 'tool-action', '导出 HTML 报告');
      expBtn.type = 'button';
      expBtn.addEventListener('click', function () {
        labRun('report_export', { markdown: r.markdown, filename: 'sprint' }, expBtn);
      });
      result.appendChild(expBtn);
      var runBtn2 = el('button', 'tool-action', '发给 agent 按清单执行');
      runBtn2.type = 'button';
      runBtn2.addEventListener('click', function () {
        closeOverlays();
        if (state.backend && state.backend.sendMessage) {
          state.backend.sendMessage(
            '请按以下研究冲刺开题包逐条执行行动清单（调用对应工具并把结果汇总给我）：\n\n' + (r.markdown || ''));
          showStatus('● 已发入对话 · agent 开始执行', 'ok');
        } else {
          showStatus('● 演示模式无法执行', 'working');
        }
      });
      result.appendChild(runBtn2);
    } else if (ev.name === 'report_export') {
      result.appendChild(el('div', 'form-label', '已导出：' + (r.path || '')));
      if (r.md_path) result.appendChild(el('div', 'sb-empty', 'md：' + r.md_path));
    } else if (ev.name === 'perf_stats') {
      result.appendChild(el('div', 'form-label', '工具性能档案'));
      var tbl2 = el('table', 'lab-table');
      var hr2 = el('tr');
      ['工具', '次数', '均耗 ms', '峰值 ms', '错误'].forEach(function (h) {
        hr2.appendChild(el('th', null, h));
      });
      tbl2.appendChild(hr2);
      (r.tools || []).forEach(function (t2) {
        var tr2 = el('tr');
        [t2.name, t2.count, t2.avg_ms, t2.max_ms, t2.errors].forEach(function (v) {
          tr2.appendChild(el('td', null, String(v)));
        });
        tbl2.appendChild(tr2);
      });
      result.appendChild(tbl2);
    } else if (ev.name === 'papers_list') {
      (ev.result.papers || []).forEach(function (pf) {
        var row = el('div', 'overlay-item');
        row.appendChild(el('span', 'overlay-name', pf.name));
        row.appendChild(el('span', 'overlay-key', Math.round(pf.bytes / 1024) + 'KB'));
        row.addEventListener('click', function () {
          closeOverlays();
          if (state.backend && state.backend.sendMessage) {
            state.backend.sendMessage('请 parse 这篇论文并给出结构摘要：' + pf.path);
          }
        });
        result.appendChild(row);
      });
      if (!(ev.result.papers || []).length) {
        result.appendChild(el('div', 'sb-empty', '暂无下载 · arxiv_download 后刷新'));
      }
    } else if (ev.name === 'citation_network') {
      var nodes = r.nodes || 0;
      var core = r.core_papers || [];
      var svgSize = Math.min(360, 120 + nodes * 12);
      var cx = svgSize / 2, cy = svgSize / 2, radius = svgSize / 2 - 30;
      var svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
      svg.setAttribute('width', svgSize); svg.setAttribute('height', svgSize);
      (r.edges_list || []).forEach(function (e) {
        var ang1 = e.a / Math.max(1, nodes) * 2 * Math.PI;
        var ang2 = e.b / Math.max(1, nodes) * 2 * Math.PI;
        var l = document.createElementNS('http://www.w3.org/2000/svg', 'line');
        l.setAttribute('x1', cx + radius * Math.cos(ang1)); l.setAttribute('y1', cy + radius * Math.sin(ang1));
        l.setAttribute('x2', cx + radius * Math.cos(ang2)); l.setAttribute('y2', cy + radius * Math.sin(ang2));
        l.setAttribute('stroke', 'var(--border, #666)'); l.setAttribute('stroke-width', Math.max(1, e.weight * 3));
        svg.appendChild(l);
      });
      core.forEach(function (cp, i) {
        var ang = i / Math.max(1, core.length) * 2 * Math.PI;
        var c = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
        c.setAttribute('cx', cx + radius * Math.cos(ang)); c.setAttribute('cy', cy + radius * Math.sin(ang));
        c.setAttribute('r', 8 + Math.min(10, cp.links * 2));
        c.setAttribute('fill', 'var(--accent, #7aa2f7)');
        c.appendChild(document.createElementNS('http://www.w3.org/2000/svg', 'title')).textContent = cp.title;
        svg.appendChild(c);
      });
      result.appendChild(svg);
      result.appendChild(el('div', 'form-label',
        nodes + ' 节点 · ' + (r.edges_list || []).length + ' 边 · 孤立 ' + (r.isolated || 0)));
      core.forEach(function (cp) {
        result.appendChild(el('div', 'overlay-item', '★ ' + cp.title + '（' + cp.links + ' 关联）'));
      });
    } else if (ev.name === 'research_gaps') {
      state._lastGaps = r.gaps || [];
      (r.gaps || []).forEach(function (g) {
        var card = el('div', 'align-row');
        card.appendChild(el('div', 'align-comment', '⚠ ' + g));
        result.appendChild(card);
      });
      if (!r.gaps || !r.gaps.length) result.appendChild(el('div', 'sb-empty', '未检出缺口'));
    } else if (ev.name === 'pdf_sections') {
      result.appendChild(el('div', 'form-label',
        (r.title || '') + ' · ' + r.n_sections + ' 节' + (r.authors || []).length ?
        ' · ' + (r.authors || []).slice(0, 3).join(', ') : ''));
      (r.sections || []).forEach(function (sec) {
        var row = el('div', 'align-row');
        row.appendChild(el('div', 'align-comment', sec.heading + '（' + sec.words + ' 词）'));
        row.appendChild(el('div', 'align-sentence', (sec.text || '').slice(0, 300)));
        result.appendChild(row);
      });
    } else if (ev.name === 'zotero_status') {
      state.zoteroSynced = (r.cards || []).filter(function (c) { return c.in_zotero; })
        .map(function (c) { return c.title; });
      result.appendChild(el('div', 'form-label',
        'Zotero 同步状态：' + r.synced + ' / ' + r.count + ' 已在库'));
      (r.cards || []).forEach(function (c) {
        result.appendChild(el('div', 'overlay-item',
          (c.in_zotero ? '✅ ' : '⬜ ') + c.title));
      });
    } else if (ev.name === 'deadline_list') {
      state.deadlines = r.deadlines || [];
      (r.deadlines || []).forEach(function (d) {
        result.appendChild(el('div', 'overlay-item',
          d.venue + ' · ' + d.deadline + ' · 剩 ' + d.days_left + ' 天' + (d.note ? ' · ' + d.note : '')));
      });
      if (!(r.deadlines || []).length) result.appendChild(el('div', 'sb-empty', '无截稿日'));
    } else if (ev.name === 'project_report') {
      result.appendChild(el('div', 'form-label', '报告已生成' + (r.path ? '：' + r.path : '')));
      var pre = el('pre', 'review-result');
      pre.textContent = (r.markdown || '').slice(0, 1500);
      result.appendChild(pre);
      var cp = el('button', 'tool-action', '复制报告 Markdown');
      cp.type = 'button';
      cp.addEventListener('click', function () {
        copyText(r.markdown || '', function (ok) {
          cp.textContent = ok ? '已复制' : '复制失败';
          setTimeout(function () { cp.textContent = '复制报告 Markdown'; }, 1200);
        });
      });
      result.appendChild(cp);
    }
  }

  function openDataPanel() {
    openLabPanel('数据体检（CSV）', function (body, result, actions) {
      var ta = document.createElement('textarea');
      ta.className = 'form-json';
      ta.rows = 6;
      ta.placeholder = '粘贴 CSV（首行表头）…';
      body.appendChild(ta);
      var run = el('button', 'form-run', '运行');
      run.type = 'button';
      run.addEventListener('click', function () {
        labRun('data_profile', { csv_text: ta.value }, run);
      });
      actions.appendChild(run);
    });
  }

  function openPlanPanel() {
    openLabPanel('研究排期（每行：名称|周数|milestone）', function (body, result, actions) {
      var ta = document.createElement('textarea');
      ta.className = 'form-json';
      ta.rows = 5;
      ta.placeholder = '文献综述|3\n方法实现|6|milestone\n写作|2';
      ta.value = (state._planDraft || '');
      body.appendChild(ta);
      var run = el('button', 'form-run', '运行');
      run.type = 'button';
      run.addEventListener('click', function () {
        var tasks = ta.value.split('\n').map(function (ln) {
          var p = ln.split('|').map(function (x) { return x.trim(); });
          if (!p[0]) return null;
          return { name: p[0], weeks: parseInt(p[1] || '1', 10) || 1,
                   milestone: /mile/i.test(p[2] || '') };
        }).filter(Boolean);
        state._planDraft = ta.value;
        labRun('gantt_plan', { tasks: tasks }, run);
      });
      actions.appendChild(run);
    });
  }

  function openExpPanel() {
    openLabPanel('实验台账', function (body, result, actions) {
      var nameIn = el('input', 'tool-filter');
      nameIn.placeholder = '实验名…';
      var resIn = el('input', 'tool-filter');
      resIn.placeholder = '结论一句话…';
      var logBtn = el('button', 'form-run', '登记');
      logBtn.type = 'button';
      logBtn.addEventListener('click', function () {
        labRun('experiment_log', { name: nameIn.value, result: resIn.value }, logBtn);
      });
      var listBtn = el('button', 'form-run', '刷新列表');
      listBtn.type = 'button';
      listBtn.addEventListener('click', function () {
        labRun('experiment_list', {}, listBtn);
      });
      var trendBtn = el('button', 'form-run', '趋势曲线');
      trendBtn.type = 'button';
      trendBtn.addEventListener('click', function () {
        labRun('experiment_report', {}, trendBtn);
      });
      body.appendChild(nameIn); body.appendChild(resIn);
      actions.appendChild(logBtn); actions.appendChild(listBtn); actions.appendChild(trendBtn);
    });
    if (state.backend && state.backend.runTool) {
      state.labPendingTool = 'experiment_list';
      state.backend.runTool('experiment_list', JSON.stringify({}));
    }
  }

  function openHypoPanel() {
    openLabPanel('假设追踪', function (body, result, actions) {
      var hid = el('input', 'tool-filter');
      hid.placeholder = 'ID（如 H1）';
      hid.style.maxWidth = '80px';
      var st = el('input', 'tool-filter');
      st.placeholder = '陈述…';
      var addBtn = el('button', 'form-run', '登记/更新');
      addBtn.type = 'button';
      addBtn.addEventListener('click', function () {
        labRun('hypothesis_update', { hid: hid.value, statement: st.value }, addBtn);
      });
      var listBtn = el('button', 'form-run', '刷新');
      listBtn.type = 'button';
      listBtn.addEventListener('click', function () {
        labRun('hypothesis_list', {}, listBtn);
      });
      body.appendChild(hid); body.appendChild(st);
      actions.appendChild(addBtn); actions.appendChild(listBtn);
    });
    if (state.backend && state.backend.runTool) {
      state.labPendingTool = 'hypothesis_list';
      state.backend.runTool('hypothesis_list', JSON.stringify({}));
    }
  }

  function openDeadPanel() {
    openLabPanel('截稿日倒计时', function (body, result, actions) {
      var venue = el('input', 'tool-filter');
      venue.placeholder = '期刊/会议…';
      var dl = el('input', 'tool-filter');
      dl.placeholder = 'YYYY-MM-DD';
      var addBtn = el('button', 'form-run', '登记');
      addBtn.type = 'button';
      addBtn.addEventListener('click', function () {
        labRun('deadline_add', { venue: venue.value, deadline: dl.value }, addBtn);
      });
      var listBtn = el('button', 'form-run', '刷新');
      listBtn.type = 'button';
      listBtn.addEventListener('click', function () {
        labRun('deadline_list', {}, listBtn);
      });
      body.appendChild(venue); body.appendChild(dl);
      actions.appendChild(addBtn); actions.appendChild(listBtn);
    });
    if (state.backend && state.backend.runTool) {
      state.labPendingTool = 'deadline_list';
      state.backend.runTool('deadline_list', JSON.stringify({}));
    }
  }

  function openHelpPanel() {
    openLabPanel('快捷键与命令', function (body) {
      [['⌃K', '会话/课题/Skill/动作 快速切换'], ['⌃⇧F', '跨会话搜索'],
       ['@', '工具树'], ['⌃J', '主题切换'], ['⌃T', '主题'], ['⌘⏎', '表单运行'],
       ['Esc', '关闭/取消'], ['审批弹窗 y/a/n', '允许 / 本会话都允许 / 拒绝'],
       ['/home', '工作台总览'], ['/data /plan /exp /hypo /dead', '科研面板'],
       ['/net /gaps /read /sprint', '内核面板'],
       ['/review /latex /templates /paper', '论文工具'],
       ['/theme /settings /tools /resume /new /search', '系统命令']]
        .forEach(function (kv) {
          var row = el('div', 'overlay-item');
          row.appendChild(el('span', 'overlay-key', kv[0]));
          row.appendChild(el('span', 'overlay-name', kv[1]));
          body.appendChild(row);
        });
    });
  }

  function openHomePanel() {
    closeOverlays();
    composer.hidden = true;
    var form = document.getElementById('home-panel');
    form.hidden = false;
    var body = document.getElementById('home-body');
    clear(body);
    var mkSection = function (title) {
      var sec = el('div', 'paper-sections');
      sec.appendChild(el('label', 'form-label', title));
      return sec;
    };
    // 最近会话
    var sessSec = mkSection('最近会话');
    var sessions = (state.sessions || []).slice(0, 5);
    if (!sessions.length) sessSec.appendChild(el('div', 'sb-empty', '暂无会话'));
    sessions.forEach(function (x) {
      var row = el('div', 'overlay-item');
      row.appendChild(el('span', 'overlay-name', x.name || x.session_id));
      row.addEventListener('click', function () {
        if (state.backend && state.backend.loadSession) state.backend.loadSession(x.session_id);
      });
      sessSec.appendChild(row);
    });
    body.appendChild(sessSec);
    // 课题统计
    var prjSec = mkSection('课题');
    var prjs = state.projectsList || [];
    prjSec.appendChild(el('div', 'sb-empty',
      '共 ' + prjs.length + ' 个课题' + (state.currentProject ? ' · 当前已打开' : '')));
    prjs.slice(0, 5).forEach(function (x) {
      var row = el('div', 'overlay-item');
      row.appendChild(el('span', 'overlay-name', x.name || x.project_id));
      row.addEventListener('click', function () {
        if (state.backend && state.backend.openProject) state.backend.openProject(x.project_id);
      });
      prjSec.appendChild(row);
    });
    body.appendChild(prjSec);
    // 工具热度（当前会话）
    var heat = {};
    document.querySelectorAll('.tool-card .tool-name').forEach(function (n) {
      heat[n.textContent] = (heat[n.textContent] || 0) + 1;
    });
    var top = Object.keys(heat).sort(function (a, b) { return heat[b] - heat[a]; }).slice(0, 6);
    var toolSec = mkSection('本会话工具热度');
    if (!top.length) toolSec.appendChild(el('div', 'sb-empty', '暂无工具调用'));
    top.forEach(function (n) {
      var row = el('div', 'overlay-item');
      row.appendChild(el('span', 'overlay-name', n));
      row.appendChild(el('span', 'overlay-key', '× ' + heat[n]));
      toolSec.appendChild(row);
    });
    body.appendChild(toolSec);
    // 本地档案快搜（文献 + Skill）
    var archSec = mkSection('档案快搜（文献/Skill）');
    var inp = el('input', 'tool-filter');
    inp.type = 'text';
    inp.placeholder = '关键词…（本地即时过滤）';
    var out = el('div', 'paper-sections');
    inp.addEventListener('input', function () {
      clear(out);
      var q = inp.value.trim().toLowerCase();
      if (!q) return;
      (state.litCards || []).forEach(function (c) {
        if ((c.title || '').toLowerCase().includes(q)) {
          out.appendChild(el('div', 'overlay-item', '📄 ' + c.title));
        }
      });
      (state.skillCache || []).forEach(function (k) {
        if ((k.name + ' ' + (k.description || '')).toLowerCase().includes(q)) {
          out.appendChild(el('div', 'overlay-item', '🧩 ' + k.name));
        }
      });
      if (!out.children.length) out.appendChild(el('div', 'sb-empty', '无命中'));
    });
    archSec.appendChild(inp);
    archSec.appendChild(out);
    body.appendChild(archSec);
    // 实验台账（最近 3 条）
    if (state.backend && state.backend.runTool) {
      state.expForHome = true;
      state.backend.runTool('experiment_list', JSON.stringify({}));
    }
    // 性能档案（慢工具 Top）
    if (state.backend && state.backend.runTool) {
      state.perfForHome = true;
      state.backend.runTool('perf_stats', JSON.stringify({}));
    }
    // 实时仪表：验证率 + 假设进度（T29）
    var okN = 0, failN = 0;
    document.querySelectorAll('.tool-card .tool-status-text').forEach(function (t) {
      if (t.textContent.indexOf('✓') === 0 || t.textContent.indexOf('完成') === 0) okN += 1;
      else if (t.textContent.indexOf('✗') === 0 || t.textContent.indexOf('失败') === 0) failN += 1;
    });
    var runs = okN + failN;
    var meterSec = mkSection('实时仪表');
    meterSec.appendChild(el('div', 'sb-empty',
      '验证率 ' + (runs ? Math.round(okN / runs * 100) + '%' : '—') +
      '（' + okN + '✓ / ' + failN + '✗）'));
    (state.hypoCache || []).forEach(function (h) {
      meterSec.appendChild(el('div', 'overlay-item',
        '[' + h.status + '] ' + h.id + ' ' + (h.statement || '').slice(0, 30)));
    });
    if (!(state.hypoCache || []).length) {
      meterSec.appendChild(el('div', 'sb-empty', '假设 · /hypo 登记'));
    }
    body.appendChild(meterSec);
    var expSec = mkSection('最近实验');
    (state.expRecent || []).forEach(function (e2) {
      expSec.appendChild(el('div', 'overlay-item',
        (e2.name || '') + ' · ' + JSON.stringify(e2.metrics || {}).slice(0, 50)));
    });
    if (!(state.expRecent || []).length) expSec.appendChild(el('div', 'sb-empty', '暂无 · /exp 登记'));
    body.appendChild(expSec);
    var perfSec = mkSection('性能档案（最慢 3）');
    (state.perfTop || []).forEach(function (t3) {
      perfSec.appendChild(el('div', 'overlay-item',
        t3.name + ' · 均 ' + t3.avg_ms + 'ms × ' + t3.count +
        (t3.errors ? ' · 错 ' + t3.errors : '')));
    });
    if (!(state.perfTop || []).length) {
      perfSec.appendChild(el('div', 'sb-empty', '暂无性能记录'));
    }
    body.appendChild(perfSec);
    // 截稿倒计时（最近 3 条）
    var dlSec = mkSection('截稿倒计时');
    var dls = (state.deadlines || []).slice(0, 3);
    if (!dls.length) dlSec.appendChild(el('div', 'sb-empty', '暂无 · /dead 登记'));
    dls.forEach(function (d) {
      dlSec.appendChild(el('div', 'overlay-item',
        d.venue + ' · 剩 ' + d.days_left + ' 天'));
    });
    body.appendChild(dlSec);
    // 结题报告（需当前课题文档）
    if (state.currentProjectDoc && state.backend && state.backend.runTool) {
      var repBtn = el('button', 'form-run', '生成结题报告（project_report）');
      repBtn.type = 'button';
      repBtn.addEventListener('click', function () {
        labRun('project_report', { project: state.currentProjectDoc }, repBtn);
      });
      body.appendChild(repBtn);
    }
    // 快捷入口
    var actions = document.getElementById('home-actions');
    clear(actions);
    [['/templates 模板开题', '/templates'], ['/review 审稿', '/review'],
     ['/latex 预览', '/latex'], ['/tools 工具树', '/tools']].forEach(function (pair) {
      var b = el('button', 'form-run', pair[0]);
      b.type = 'button';
      b.addEventListener('click', function () {
        closeOverlays();
        composer.value = pair[1];
        runCommand(pair[1]);
      });
      actions.appendChild(b);
    });
    var closeBtn = el('button', 'form-cancel', 'Esc 关闭');
    closeBtn.type = 'button';
    closeBtn.addEventListener('click', closeOverlays);
    actions.appendChild(closeBtn);
    if (state.backend && state.backend.runTool) {
      state.backend.runTool('deadline_list', JSON.stringify({}));
      state.homeFetchHypo = true;
      state.backend.runTool('hypothesis_list', JSON.stringify({}));
    }
    showStatus('● 工作台总览', 'ok');
  }

  function openTemplatesPanel() {
    closeOverlays();
    composer.hidden = true;
    var form = document.getElementById('templates-panel');
    form.hidden = false;
    state.templatesOpen = true;
    var body = document.getElementById('templates-body');
    clear(body);
    body.appendChild(el('div', 'tool-tree-empty', '加载模板…'));
    var feedback = document.getElementById('templates-feedback');
    clear(feedback);
    var actions = document.getElementById('templates-actions');
    clear(actions);
    var cancelBtn = el('button', 'form-cancel', 'Esc 关闭');
    cancelBtn.type = 'button';
    cancelBtn.addEventListener('click', closeOverlays);
    actions.appendChild(cancelBtn);
    loadTemplates(function (list) {
      if (!state.templatesOpen) return;
      clear(body);
      if (!list.length) {
        body.appendChild(el('div', 'tool-tree-empty', '模板加载失败（file:// 限制时可手动创建）'));
        return;
      }
      list.forEach(function (tpl) {
        var card = el('div', 'tpl-card');
        var head = el('div', 'tpl-head');
        head.appendChild(el('span', 'tpl-name', tpl.name));
        head.appendChild(el('span', 'tool-item-badge', tpl.tag));
        card.appendChild(head);
        card.appendChild(el('div', 'form-desc', tpl.desc));
        var secs = el('div', 'tpl-sections', tpl.sections.join(' · '));
        card.appendChild(secs);
        var use = el('button', 'form-run', '用此模板开题');
        use.type = 'button';
        use.addEventListener('click', function () { createProjectFromTemplate(tpl); });
        card.appendChild(use);
        body.appendChild(card);
      });
    });
  }

  function createProjectFromTemplate(tpl) {
    var name = tpl.name;
    /* 幂等：同名课题已在列表 → 直接打开不重复建 */
    var existing = (state.projectsList || []).filter(function (p) { return p.name === name; })[0];
    if (existing) {
      if (state.backend && state.backend.openProject) state.backend.openProject(existing.project_id);
      showStatus('● 课题已存在，已打开', 'working');
      closeOverlays();
      return;
    }
    if (state.backend && state.backend.newProject) {
      state.backend.newProject(name, tpl.desc);
      /* 预填引导消息到 composer（用户补主题后发送） */
      closeOverlays();
      composer.value = tpl.kickoff;
      composer.focus();
      showStatus('● 已创建课题「' + name + '」· 补全主题后回车', 'ok');
    } else {
      closeOverlays();
      composer.value = tpl.kickoff;
      composer.focus();
      showStatus('● 演示模式 · 已填引导消息', 'working');
    }
  }

  /* ── LaTeX 预览（T22-1）：textContent 基底 + span 三色高亮 + 结构大纲 ── */

  function latexHighlight(src) {
    /* 返回 DOM 节点（非 innerHTML 字符串）：逐行扫描，命令/注释分色。
       所有文本经 textContent 写入——<script> 等不可能执行。 */
    var pre = el('pre', 'review-result');
    var CMD = /\\[a-zA-Z]+\*?/g;
    String(src || '').split('\n').forEach(function (line) {
      var ln = el('span', 'latex-line');
      var c = line.indexOf('%');
      var code = c >= 0 ? line.slice(0, c) : line;
      var last = 0;
      code.replace(CMD, function (m, _g, off) {
        if (off > last) ln.appendChild(document.createTextNode(code.slice(last, off)));
        ln.appendChild(el('span', 'lx-cmd', m));
        last = off + m.length;
        return m;
      });
      if (last < code.length) ln.appendChild(document.createTextNode(code.slice(last)));
      if (c >= 0) ln.appendChild(el('span', 'lx-comment', line.slice(c)));
      pre.appendChild(ln);
    });
    return pre;
  }

  function latexOutline(src) {
    /* 提取 \section/\subsection/\subsubsection → [{level, title, line}] */
    var out = [];
    String(src || '').split('\n').forEach(function (line, i) {
      var m = line.match(/^\s*\\(section|subsection|subsubsection)\*?\{(.+?)\}/);
      if (m) out.push({ level: m[1], title: m[2], line: i });
    });
    return out;
  }

  function openLatexPanel(prefill) {
    closeOverlays();
    composer.hidden = true;
    var form = document.getElementById('latex-panel');
    form.hidden = false;
    state.latexOpen = true;
    var ta = document.getElementById('latex-src');
    ta.value = prefill || '';
    renderLatex();
    var feedback = document.getElementById('latex-feedback');
    clear(feedback);
    var actions = document.getElementById('latex-actions');
    clear(actions);
    var exportBtn = el('button', 'form-run', '导出 .tex');
    exportBtn.type = 'button';
    exportBtn.addEventListener('click', exportLatex);
    var cancelBtn = el('button', 'form-cancel', 'Esc 取消');
    cancelBtn.type = 'button';
    cancelBtn.addEventListener('click', closeOverlays);
    actions.appendChild(exportBtn);
    actions.appendChild(cancelBtn);
    ta.focus();
  }

  function renderLatex() {
    var src = (document.getElementById('latex-src') || {}).value || '';
    var preview = document.getElementById('latex-preview');
    if (!preview) return;
    clear(preview);
    preview.appendChild(latexHighlight(src));
    var outline = document.getElementById('latex-outline');
    clear(outline);
    var items = latexOutline(src);
    if (!items.length) {
      outline.appendChild(el('div', 'tool-tree-empty', '无 section 结构'));
    } else {
      items.forEach(function (it) {
        var row = el('div', 'paper-section' + (it.level === 'subsection' ? ' sub' : it.level === 'subsubsection' ? ' subsub' : ''),
          it.title);
        row.addEventListener('click', function () {
          var ta = document.getElementById('latex-src');
          var lines = ta.value.split('\n');
          var pos = 0;
          for (var i = 0; i < it.line; i++) pos += lines[i].length + 1;
          ta.focus();
          ta.setSelectionRange(pos, pos);
        });
        outline.appendChild(row);
      });
    }
  }

  function exportLatex() {
    var src = (document.getElementById('latex-src') || {}).value || '';
    if (!src.trim()) { showStatus('● 无内容可导出', 'working'); return; }
    var blob = new Blob([src], { type: 'application/x-tex' });
    var a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'sciforge-paper.tex';
    document.body.appendChild(a);
    a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
    showStatus('✓ 已导出 sciforge-paper.tex', 'ok');
  }

  /* ── 导师模式审稿流（T18-2）：claim_strength + detect_style 双视角 ── */

  function openReviewPanel() {
    closeOverlays();
    composer.hidden = true;
    var form = document.getElementById('review-panel');
    form.hidden = false;
    var body = document.getElementById('review-body');
    clear(body);
    var row = el('div', 'form-row');
    row.appendChild(el('label', 'form-label', '待审段落'));
    var ta = document.createElement('textarea');
    ta.id = 'review-text';
    ta.className = 'form-textarea';
    ta.rows = 6;
    ta.placeholder = '粘贴论文段落…';
    row.appendChild(ta);
    body.appendChild(row);
    var crow = el('div', 'form-row');
    crow.appendChild(el('label', 'form-label', '审稿意见（每行一条，供逐句对照）'));
    var cta = document.createElement('textarea');
    cta.id = 'review-comments';
    cta.className = 'form-textarea';
    cta.rows = 3;
    cta.placeholder = '例如：\n实验规模太小\n缺少与 SOTA 的对比';
    crow.appendChild(cta);
    body.appendChild(crow);
    var results = el('div', 'paper-sections');
    results.id = 'review-results';
    body.appendChild(results);
    var feedback = document.getElementById('review-feedback');
    clear(feedback);
    var actions = document.getElementById('review-actions');
    clear(actions);
    var goBtn = el('button', 'form-run', '双视角审稿');
    goBtn.type = 'button';
    goBtn.addEventListener('click', runReviewFlow);
    var cancelBtn = el('button', 'form-cancel', 'Esc 取消');
    cancelBtn.type = 'button';
    cancelBtn.addEventListener('click', closeOverlays);
    actions.appendChild(goBtn);
    actions.appendChild(cancelBtn);
    state.reviewOpen = true;
    ta.focus();
  }

  function runReviewFlow() {
    var text = (document.getElementById('review-text') || {}).value || '';
    if (!text.trim()) { showStatus('● 粘贴待审段落后再分析', 'working'); return; }
    state.reviewText = text;
    state.reviewQueue = ['claim_strength', 'detect_style'];
    state.reviewResults = {};
    state.reviewInjected = false;
    var results = document.getElementById('review-results');
    clear(results);
    results.appendChild(el('div', 'tool-tree-empty', '分析中…'));
    nextReviewTool();
  }

  function nextReviewTool() {
    var name = state.reviewQueue.shift();
    if (!name) return;
    recordRecent(name);
    if (state.backend && state.backend.runTool) {
      state.reviewPendingTool = name;
      state.backend.runTool(name, JSON.stringify({ text: state.reviewText }));
    } else {
      /* 演示模式：假结构化结果 */
      var demo = name === 'claim_strength'
        ? { claims: 2, strong: 1, weak: 1, note: '演示：主张强度中等，1 条主张缺数据支撑。' }
        : { style: '学术', confidence: 0.72, note: '演示：文体学术但偶有口语化表达。' };
      renderReviewResult(name, demo);
      nextReviewTool();
    }
  }

  function renderReviewResult(name, result) {
    state.reviewResults[name] = result;
    var results = document.getElementById('review-results');
    if (!results) return;
    var block = el('div', 'form-row');
    block.appendChild(el('label', 'form-label', name === 'claim_strength' ? '主张强度' : '文体检测'));
    var pre = el('pre', 'review-result');
    pre.textContent = JSON.stringify(result, null, 2);
    block.appendChild(pre);
    results.appendChild(block);
    if (Object.keys(state.reviewResults).length === 2 && !state.reviewInjected) {
      var injectBtn = el('button', 'form-run', '发入对话（接续分析）');
      injectBtn.type = 'button';
      injectBtn.id = 'review-inject-btn';
      injectBtn.addEventListener('click', injectReviewToChat);
      results.appendChild(injectBtn);
      state.reviewComments = String((document.getElementById('review-comments') || {}).value || '')
        .split('\n').map(function (x) { return x.trim(); }).filter(Boolean);
      var deepBtn = el('button', 'form-run', '深度审稿（LLM 全文）');
      deepBtn.type = 'button';
      deepBtn.id = 'review-deep-btn';
      deepBtn.addEventListener('click', deepReviewLlm);
      results.appendChild(deepBtn);
    }
    if (state.reviewText && state.reviewText.trim() && !document.getElementById('review-align-btn')) {
      var alignBtn = el('button', 'form-run', '意见逐句对照原文');
      alignBtn.type = 'button';
      alignBtn.id = 'review-align-btn';
      alignBtn.addEventListener('click', alignReviewSentences);
      results.appendChild(alignBtn);
      var alignHost = el('div', 'review-align-host');
      alignHost.id = 'review-align-host';
      results.appendChild(alignHost);
    }
  }

  function injectReviewToChat() {
    var btn = document.getElementById('review-inject-btn');
    if (state.reviewInjected) return;
    state.reviewInjected = true;
    if (btn) { btn.disabled = true; btn.textContent = '已注入 ✓'; }
    var r = state.reviewResults;
    var cs = r.claim_strength || {};
    var ds = r.detect_style || {};
    var md = '**导师模式 · 双视角审稿结果**\n\n'
      + '**主张强度**\n\n```json\n' + JSON.stringify(cs, null, 2) + '\n```\n\n'
      + '**文体检测**\n\n```json\n' + JSON.stringify(ds, null, 2) + '\n```\n\n'
      + '原文（节选）：' + (state.reviewText || '').slice(0, 200);
    if (state.backend && state.backend.sendMessage) {
      state.backend.sendMessage('请基于以下审稿结果给出修改建议：\n\n' + md);
      showStatus('● 审稿结果已发入对话', 'ok');
    } else {
      addAssistant(md);
      showStatus('● 已注入（演示模式）', 'ok');
    }
  }

  function deepReviewLlm() {
    var btn = document.getElementById('review-deep-btn');
    var text = state.reviewText || '';
    if (!text.trim()) { showStatus('● 无原文可深度审稿', 'working'); return; }
    if (!(state.backend && state.backend.sendMessage)) {
      showStatus('● 演示模式无 LLM · 本地双视角结果已可用', 'working');
      return;
    }
    var LIMIT = 32000;
    var full = text.length > LIMIT ? text.slice(0, LIMIT) : text;
    var truncated = text.length > LIMIT;
    var r = state.reviewResults;
    var prompt = '请作为审稿人对下述全文做深度审稿：先给出 3 个最关键的问题（含定位），再给结构性与'
      + '可复现性评价，最后给出可执行的修改清单。\n\n'
      + '【本地双视角预分析】\n- 主张强度：' + JSON.stringify(r.claim_strength || {})
      + '\n- 文体检测：' + JSON.stringify(r.detect_style || {}) + '\n\n'
      + '【全文' + (truncated ? '（已截断至 32k 字符）' : '') + '】\n' + full;
    if (btn) { btn.disabled = true; btn.textContent = '已发送 ✓'; }
    state.backend.sendMessage(prompt);
    showStatus('● 深度审稿已发入对话', 'ok');
  }

  function alignReviewSentences() {
    var host = document.getElementById('review-align-host');
    if (!host) return;
    clear(host);
    var comments = (state.reviewComments || []).filter(function (c) { return (c || '').trim(); });
    if (!comments.length) {
      host.appendChild(el('div', 'sb-empty',
        '无可对照意见 · 在下方意见框每行一条，或先跑本地双视角'));
      return;
    }
    var btn = document.getElementById('review-align-btn');
    if (!(state.backend && state.backend.runTool)) {
      host.appendChild(el('div', 'sb-empty', '● 演示模式无法对照（需后端跑 review_align）'));
      return;
    }
    if (btn) { btn.disabled = true; btn.textContent = '对照中…'; }
    state.reviewAlignPending = true;
    state.backend.runTool('review_align', JSON.stringify({
      text: state.reviewText, comments: comments,
    }));
  }

  function handleToolCardForAlign(ev) {
    if (!state.reviewAlignPending || ev.name !== 'review_align') return;
    state.reviewAlignPending = false;
    var btn = document.getElementById('review-align-btn');
    if (btn) { btn.disabled = false; btn.textContent = '意见逐句对照原文'; }
    var host = document.getElementById('review-align-host');
    if (!host) return;
    clear(host);
    if (!ev.ok) {
      host.appendChild(el('div', 'sb-empty', '✗ 对照失败 · ' + (ev.error || '')));
      return;
    }
    (ev.result.alignments || []).forEach(function (a) {
      var row = el('div', 'align-row');
      row.appendChild(el('div', 'align-comment', '#' + (a.index + 1) + ' ' + a.comment));
      var sent = el('div', 'align-sentence' + (a.weak ? ' weak' : ''));
      sent.appendChild(el('span', 'align-line', 'L' + (a.line + 1)));
      sent.appendChild(el('span', null, a.sentence));
      row.appendChild(sent);
      row.appendChild(el('div', 'align-score',
        '重合度 ' + a.score + (a.weak ? ' · 低分请人工确认' : '')));
      host.appendChild(row);
    });
  }

  /* tool_card 事件里接管审稿队列工具的结果 */
  function handleToolCardForReview(ev) {
    if (!state.reviewPendingTool || ev.kind !== 'tool_card') return;
    if (ev.name !== state.reviewPendingTool) return;
    state.reviewPendingTool = null;
    var result = ev.ok ? ev.result : { error: ev.error || '失败' };
    renderReviewResult(ev.name, result);
    nextReviewTool();
  }

  /* ── 论文工作台（T17-1）── */

  function openPaperPanelView(ev) {
    closeOverlays();
    composer.hidden = true;
    var d = ev.discipline || {};
    state.paper = d;
    var form = document.getElementById('paper-panel');
    form.hidden = false;
    var title = document.getElementById('paper-title');
    clear(title);
    title.appendChild(el('span', 'tool-form-name', '论文工作台 · ' + (d.name || '')));
    if (d.formal_lean) title.appendChild(el('span', 'tool-item-badge', '可形式化'));
    var body = document.getElementById('paper-body');
    clear(body);
    var types = Object.keys(d.paper_types || {});
    var row = el('div', 'form-row');
    row.appendChild(el('label', 'form-label', '体裁'));
    var sel = document.createElement('select');
    sel.className = 'form-input';
    sel.id = 'paper-genre';
    types.forEach(function (t) {
      var o = document.createElement('option');
      o.value = t; o.textContent = t;
      sel.appendChild(o);
    });
    row.appendChild(sel);
    body.appendChild(row);
    var secRow = el('div', 'form-row');
    secRow.appendChild(el('label', 'form-label', '章节结构'));
    var secList = el('div', 'paper-sections');
    secList.id = 'paper-sections';
    secRow.appendChild(secList);
    body.appendChild(secRow);
    var venueRow = el('div', 'form-row');
    venueRow.appendChild(el('label', 'form-label', '代表期刊'));
    venueRow.appendChild(el('div', 'form-desc', (d.key_venues || []).join(' · ') || '—'));
    body.appendChild(venueRow);
    function showSections() {
      clear(secList);
      var genre = sel.value;
      (d.paper_types[genre] || []).forEach(function (sec, i) {
        secList.appendChild(el('div', 'paper-section', (i + 1) + '. ' + sec));
      });
      if (!(d.paper_types[genre] || []).length) {
        secList.appendChild(el('div', 'tool-tree-empty', '该体裁无章节定义'));
      }
    }
    sel.addEventListener('change', showSections);
    showSections();
    var feedback = document.getElementById('paper-feedback');
    clear(feedback);
    var actions = document.getElementById('paper-actions');
    clear(actions);
    var runBtn = el('button', 'form-run', '生成章节骨架');
    runBtn.type = 'button';
    runBtn.addEventListener('click', function () {
      var genre = document.getElementById('paper-genre').value;
      var sections = (d.paper_types[genre] || []).join(', ');
      openToolForm(getToolByName('write_section') || { name: 'write_section', params: [], summary: '' });
      var sectionInput = document.getElementById('param-section');
      if (sectionInput) sectionInput.value = sections;
    });
    var cancelBtn = el('button', 'form-cancel', 'Esc 取消');
    cancelBtn.type = 'button';
    cancelBtn.addEventListener('click', closeOverlays);
    actions.appendChild(runBtn);
    actions.appendChild(cancelBtn);
  }

  /* ── 跨会话搜索（T19-1）── */

  function openSearchOverlay() {
    closeOverlays();
    composer.hidden = true;
    var ov = document.getElementById('search-overlay');
    ov.hidden = false;
    var list = document.getElementById('search-list');
    clear(list);
    list.appendChild(el('div', 'tool-tree-empty', '输入关键词后回车搜索'));
    state.searchOpen = true;
    var f = document.getElementById('search-input');
    f.value = '';
    f.focus();
  }

  function runSearch() {
    var q = (document.getElementById('search-input') || {}).value || '';
    if (!q.trim() || !state.backend || !state.backend.searchAll) {
      showStatus('● 演示模式 · 无后端可搜索', 'working');
      return;
    }
    var list = document.getElementById('search-list');
    clear(list);
    list.appendChild(el('div', 'tool-tree-empty', '搜索中…'));
    state.backend.searchAll(q.trim());
  }

  function onSearchResults(payload) {
    var res = _parse(payload);
    if (!res) return;
    var list = document.getElementById('search-list');
    if (!list || !state.searchOpen) return;
    clear(list);
    list.appendChild(el('div', 'overlay-key', '命中 ' + (res.hits || []).length + ' / 共 ' + (res.total || 0) + ' 条'));
    (res.hits || []).forEach(function (h) {
      var row = el('div', 'overlay-item');
      row.appendChild(el('span', 'tool-item-badge', h.t));
      row.appendChild(el('span', 'overlay-name', h.snippet));
      row.title = h.session_name || h.session_id;
      row.addEventListener('click', function () {
        closeOverlays();
        if (state.backend && state.backend.loadSession) state.backend.loadSession(h.session_id);
      });
      list.appendChild(row);
    });
    if (!(res.hits || []).length) {
      list.appendChild(el('div', 'overlay-empty', '无匹配结果'));
    }
  }

  function openHelpOverlay() {
    closeOverlays();
    composer.hidden = true;
    var ov = document.getElementById('help-overlay');
    ov.hidden = false;
    var list = document.getElementById('help-list');
    clear(list);
    [
      '⏎ 发送 · Shift+⏎ 换行',
      'Esc 中断 / 清空 / 关弹层',
      '@ 打开工具弹层',
      '/ 命令（/home /theme /settings /tools /resume /new /paper /review /search /latex /templates）',
      '⌃K 会话切换 · ⌃J 新建课题 · ? 帮助 · ⌃, 设置 · ⌃T 主题',
      '弹层内：0–9 快选 · ↑↓/jk 移动 · Tab 进表单 · Enter 选中',
    ].forEach(function (line) {
      list.appendChild(el('div', 'overlay-item', line));
    });
    state.helpOpen = true;
  }

  function closeOverlays() {
    state.overlay = null;
    state.form = null;
    state.approval = null;
    state.sessionOverlay = null;
    state.helpOpen = false;
    state.reviewOpen = false;
    state.searchOpen = false;
    state.latexOpen = false;
    state.labOpen = false;
    state.templatesOpen = false;
    ['tool-overlay', 'tool-form', 'approval-form', 'session-overlay', 'help-overlay', 'paper-panel', 'review-panel', 'search-overlay', 'latex-panel', 'templates-panel', 'home-panel', 'lab-panel'].forEach(function (id) {
      var node = document.getElementById(id);
      if (node) node.hidden = true;
    });
    composer.hidden = false;
    composer.focus();
  }

  /* ── 会话侧栏 ───────────────────────────────────── */

  function renderSessions(sessions) {
    var host = document.getElementById('sessions');
    if (!host) return;
    clear(host);
    if (!sessions || !sessions.length) {
      host.appendChild(el('div', 'sb-empty', '暂无会话'));
      return;
    }
    sessions.forEach(function (s) {
      var row = el('div', 'sb-item' + (s.id === state.currentSession ? ' sel' : ''));
      row.setAttribute('data-session', s.id);
      row.appendChild(el('span', 'sb-item-name', s.name || s.id));
      row.addEventListener('click', function () {
        if (state.backend && state.backend.loadSession) state.backend.loadSession(s.id);
        else showStatus('● 演示模式 · 无法加载会话', 'working');
      });
      host.appendChild(row);
    });
  }

  function onSessions(json) {
    var sessions = _parse(json);
    state.sessions = sessions || [];
    renderSessions(state.sessions);
  }

  function notifyDeadlines() {
    if (!(state.backend && state.backend.runTool)) return;
    state.deadlineNotify = true;
    state.backend.runTool('deadline_list', JSON.stringify({}));
  }

  function onSessionLoaded(json) {
    cardById = {};  // T25-2：换会话丢弃卡片映射
    fetchSkillCache();
    notifyDeadlines();
    var session = _parse(json);
    state.currentSession = session && session.session_id ? session.session_id : null;
    clear(chat); closeTurn();
    var msgs = (session && session.messages) || [];
    msgs.forEach(function (m) {
      if (m.t === 'user') addUser(m.text || '');
      else if (m.t === 'assistant') addAssistant(m.text || '');
      else if (m.t === 'tool') addToolCard({ t: 'tool', name: m.name, args: m.args, ok: m.ok, result: m.result });
    });
    renderSessions(state.sessions || []);
  }
  /* ── 课题工作区（T16-3）── */

  function onProjects(json) {
    var projects = _parse(json);
    if (!projects) return;
    state.projectsList = projects;
    var host = document.getElementById('projects');
    if (!host) return;
    clear(host);
    if (!projects || !projects.length) {
      host.appendChild(el('div', 'sb-empty', '暂无课题'));
      return;
    }
    projects.forEach(function (pr) {
      var row = el('div', 'sb-item' + (pr.project_id === state.currentProject ? ' sel' : ''));
      row.setAttribute('data-project', pr.project_id);
      row.appendChild(el('span', 'sb-item-name', pr.name || pr.project_id));
      if (pr.topic) row.title = pr.topic;
      row.addEventListener('click', function () {
        if (state.backend && state.backend.openProject) state.backend.openProject(pr.project_id);
        else showStatus('● 演示模式 · 无法打开课题', 'working');
      });
      host.appendChild(row);
    });
  }

  function onProjectLoaded(json) {
    var doc = _parse(json);
    state.currentProject = doc && doc.project_id ? doc.project_id : null;
    state.currentProjectDoc = doc || null;  // T28：home 结题报告数据源
    clear(chat); closeTurn();
    var timeline = (doc && doc.data && doc.data.timeline) || [];
    timeline.forEach(function (m) {
      if (m.t === 'user') addUser(m.text || '');
      else if (m.t === 'assistant') addAssistant(m.text || '');
      else if (m.t === 'tool') addToolCard({ t: 'tool', name: m.name, args: m.args, ok: m.ok, result: m.result });
    });
    if (!timeline.length) addNotice('课题暂无动态 · 发消息或跑工具后自动进入时间线');
    showStatus('● 课题 · ' + (doc.name || ''), 'ok');
    onProjects(state.projectsList || []);  // 重渲染列表以刷新高亮
    renderDashboard(doc);                  // 统计看板（T19-2）
  }

  function renderTrendLine(timeline) {
    /* 按日聚合消息数 → SVG 折线（零依赖手绘）。乱序/缺 ts 容错。 */
    var host = document.getElementById('dash-trend');
    if (!host) return;
    clear(host);
    var byDay = {};
    timeline.forEach(function (m) {
      var day = (m.ts || '').slice(0, 10);
      if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) return;
      byDay[day] = (byDay[day] || 0) + 1;
    });
    var days = Object.keys(byDay).sort();
    if (days.length < 2) {
      host.appendChild(el('div', 'tool-tree-empty', '活动跨度不足一天，暂无趋势'));
      return;
    }
    var w = 240, h = 48, pad = 4;
    var max = 1;
    days.forEach(function (d) { if (byDay[d] > max) max = byDay[d]; });
    var pts = days.map(function (d, i) {
      var x = pad + (i * (w - pad * 2)) / (days.length - 1);
      var y = h - pad - (byDay[d] * (h - pad * 2)) / max;
      return x.toFixed(1) + ',' + y.toFixed(1);
    }).join(' ');
    var svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('width', w); svg.setAttribute('height', h);
    svg.setAttribute('viewBox', '0 0 ' + w + ' ' + h);
    var poly = document.createElementNS('http://www.w3.org/2000/svg', 'polyline');
    poly.setAttribute('points', pts);
    poly.setAttribute('fill', 'none');
    poly.setAttribute('stroke', 'var(--accent)');
    poly.setAttribute('stroke-width', '1.5');
    svg.appendChild(poly);
    host.appendChild(svg);
    host.appendChild(el('div', 'form-desc', days[0] + ' → ' + days[days.length - 1] + ' · 峰值 ' + max + ' 条/日'));
  }

  function renderSwimlanes(timeline) {
    /* T26-2：工具按 manifest 分组 → 泳道（每行一组，按日块）。零依赖。 */
    var host = document.getElementById('dash-lanes') ||
      (function () {
        var d = el('div', null);
        d.id = 'dash-lanes';
        var bars = document.getElementById('dash-bars');
        if (bars && bars.parentNode) bars.parentNode.insertBefore(d, bars.nextSibling);
        else return null;
        return d;
      })();
    if (!host) return;
    clear(host);
    var groupOf = {};
    (state.manifest && state.manifest.tools || []).forEach(function (t) {
      groupOf[t.name] = t.group || '其他';
    });
    var byGroupDay = {};
    timeline.forEach(function (m) {
      if (m.t !== 'tool') return;
      var g = groupOf[m.name] || '其他';
      var day = (m.ts || '').slice(0, 10) || '—';
      if (!byGroupDay[g]) byGroupDay[g] = {};
      byGroupDay[g][day] = (byGroupDay[g][day] || 0) + 1;
    });
    var groups = Object.keys(byGroupDay);
    if (!groups.length) return;
    var days = {};
    timeline.forEach(function (m) { var d = (m.ts || '').slice(0, 10); if (d) days[d] = 1; });
    var dayList = Object.keys(days).sort();
    if (!dayList.length) return;
    var max = 1;
    groups.forEach(function (g) {
      dayList.forEach(function (d) { max = Math.max(max, byGroupDay[g][d] || 0); });
    });
    var table = el('div', 'lane-table');
    var head = el('div', 'lane-row lane-head');
    head.appendChild(el('span', 'lane-label', '工具族 × 日'));
    dayList.forEach(function (d) {
      head.appendChild(el('span', 'lane-day', d.slice(5)));
    });
    table.appendChild(head);
    // B4：点击行下钻——显示该组时间线明细
    var detail = el('div', 'lane-detail');
    table.addEventListener('click', function (e) {
      var row = e.target.closest('.lane-row');
      if (!row || row.classList.contains('lane-head')) return;
      var g = row.querySelector('.lane-label');
      if (!g) return;
      var groupName = g.textContent;
      clear(detail);
      detail.appendChild(el('div', 'form-label', groupName + ' · 时间线明细'));
      var count = 0;
      timeline.forEach(function (m) {
        if (m.t !== 'tool' || (groupOf[m.name] || '其他') !== groupName) return;
        count += 1;
        var r = el('div', 'overlay-item');
        r.appendChild(el('span', 'overlay-name',
          (m.name || '') + (m.ok === false ? ' ✗' : '')));
        r.appendChild(el('span', 'overlay-key', (m.ts || '').slice(5, 16)));
        detail.appendChild(r);
      });
      if (!count) detail.appendChild(el('div', 'sb-empty', '（无明细）'));
    });
    host.appendChild(detail);
    groups.sort(function (a, b) {
      var ta = 0, tb = 0;
      dayList.forEach(function (d) { ta += byGroupDay[a][d] || 0; tb += byGroupDay[b][d] || 0; });
      return tb - ta;
    }).forEach(function (g) {
      var row = el('div', 'lane-row');
      row.appendChild(el('span', 'lane-label', g));
      dayList.forEach(function (d) {
        var v = byGroupDay[g][d] || 0;
        var cell = el('span', 'lane-cell');
        if (v) {
          var bar = el('span', 'lane-bar');
          bar.style.opacity = String(0.25 + 0.75 * (v / max));
          bar.style.height = Math.max(6, 18 * v / max) + 'px';
          bar.title = g + ' · ' + d + ' · ' + v + ' 次';
          cell.appendChild(bar);
        }
        row.appendChild(cell);
      });
      table.appendChild(row);
    });
    host.appendChild(table);
  }

  function renderDashboard(doc) {
    var host = document.getElementById('project-dashboard');
    if (!host) return;
    var timeline = (doc && doc.data && doc.data.timeline) || [];
    if (!timeline.length) { host.hidden = true; return; }
    host.hidden = false;
    var userCount = timeline.filter(function (m) { return m.t === 'user'; }).length;
    var toolCount = timeline.filter(function (m) { return m.t === 'tool'; }).length;
    var asstCount = timeline.filter(function (m) { return m.t === 'assistant'; }).length;
    var stats = document.getElementById('dash-stats');
    clear(stats);
    stats.appendChild(el('span', 'tool-item-badge', '消息 ' + timeline.length));
    stats.appendChild(el('span', 'tool-item-badge', '用户 ' + userCount));
    stats.appendChild(el('span', 'tool-item-badge', '助手 ' + asstCount));
    stats.appendChild(el('span', 'tool-item-badge', '工具 ' + toolCount));
    var toolBy = {};
    timeline.forEach(function (m) {
      if (m.t === 'tool') toolBy[m.name || '(unknown)'] = (toolBy[m.name || '(unknown)'] || 0) + 1;
    });
    renderTrendLine(timeline);
    renderSwimlanes(timeline);
    var verified = timeline.filter(function (m) {
      return m.t === 'tool' && m.ok === true;
    }).length;
    var failed = timeline.filter(function (m) {
      return m.t === 'tool' && m.ok === false;
    }).length;
    stats.appendChild(el('span', 'tool-item-badge ok', '验证 ' + verified + '✓'));
    if (failed) stats.appendChild(el('span', 'tool-item-badge warn', '失败 ' + failed + '✗'));
    var names = Object.keys(toolBy).sort(function (a, b) { return toolBy[b] - toolBy[a]; }).slice(0, 8);
    var max = names.length ? toolBy[names[0]] : 1;
    var bars = document.getElementById('dash-bars');
    clear(bars);
    names.forEach(function (name) {
      var row = el('div', 'dash-bar-row');
      var label = el('span', 'dash-bar-label', name);
      var track = el('span', 'dash-bar-track');
      var bar = el('span', 'dash-bar-fill');
      bar.style.width = Math.round(toolBy[name] * 100 / Math.max(max, 1)) + '%';
      track.appendChild(bar);
      row.appendChild(label);
      row.appendChild(track);
      row.appendChild(el('span', 'dash-bar-count', String(toolBy[name])));
      bars.appendChild(row);
    });
  }

  function newProjectFromUi() {
    var name = composer.value.trim();
    composer.value = '';
    if (!name) { showStatus('● 输入课题名后按 ⌃J', 'working'); return; }
    if (state.backend && state.backend.newProject) state.backend.newProject(name);
    else showStatus('● 演示模式 · 无法新建课题', 'working');
  }

  /* ── 桥事件 → 同一套渲染链 ───────────────────────── */

  function onEvent(json) {
    var ev;
    try {
      ev = typeof json === 'string' ? JSON.parse(json) : json;
    } catch (e) {
      addError('事件解析失败：' + e.message);
      return;
    }
    if (!ev || !ev.kind) return;
    switch (ev.kind) {
      case 'user':
        addUser(ev.text);
        break;
      case 'assistant_delta':
        appendDelta(ev.text);
        break;
      case 'assistant_text':
        if (_deltaLine) { flushDelta(); break; }  // 流式行已定型为富文本，不重复
        addAssistant(ev.text);
        break;
      case 'tool_status':
        onToolStatus(ev);
        break;
      case 'tool_card':
        state.currentCard = upsertToolCard(ev);
        state.running = true;
        handleToolCardForLit(ev);
        handleToolCardForAlign(ev);
        handleSkillCache(ev);
        handleLabTool(ev);
        handleQuestion(ev);
        handleToolCardForReview(ev);
        break;
      case 'approval':
        openApprovalForm({ name: ev.name || '', needs_approval: true }, {}, ev.call_id || '');
        break;
      case 'question':
        handleQuestion(ev);
        break;
      case 'paper_panel':
        openPaperPanelView(ev);
        break;
      case 'usage':
        state.usage = { input: ev.input || 0, output: ev.output || 0 };
        updateCtxStatus();
        updateCtxRing();
        break;
      case 'notice':
        addNotice(ev.text || '');
        break;
      case 'error':
        addError(ev.text || ev.error || '未知错误');
        break;
      default:
        break;
    }
  }

  var _deltaLine = null;

  function appendDelta(text) {
    if (!_deltaLine) {
      _deltaLine = el('div', 'chat-line assistant');
      var body = el('span', 'chat-text');
      _deltaLine.appendChild(body);
      ensureTurn().appendChild(_deltaLine);
    }
    _deltaLine._text = (_deltaLine._text || '') + (text || '');
    _deltaLine.querySelector('.chat-text').textContent = _deltaLine._text;
    scrollBottom();
  }

  function flushDelta() {
    /* 流式行定型：有 Markdown 标记则替换为富渲染（与 addAssistant 同一渲染器）。 */
    if (_deltaLine && window.sciforgeMd && window.sciforgeMd.looksLikeMarkdown(_deltaLine._text)) {
      var body = _deltaLine.querySelector('.chat-text');
      body.classList.add('md');
      body.innerHTML = window.sciforgeMd.render(_deltaLine._text);
    }
    _deltaLine = null;
  }

  /* bridge 的 tool_status 串形如 "Running · <name>" / "✓ 完成 · Nms" / "✗ <错误>"，
   * 必须按前缀分派，不能整串相等比较。 */
  function onToolStatus(ev) {
    var status = String(ev.status || '');
    if (status.indexOf('Running') === 0) {
      state.running = true;
      showStatus('● ' + status, 'working');
      return;
    }
    if (status.indexOf('✓') === 0) {
      state.running = false;
      showStatus(status, 'ok');
      return;
    }
    if (status.indexOf('✗') === 0) {
      state.running = false;
      if (state.currentCard) finishToolCard(state.currentCard, false, status.replace(/^✗\s*/, ''));
      else showStatus(status, 'err');
      return;
    }
    showStatus(status, 'working');
  }

  function onStateChanged(json) {
    var st;
    try {
      st = typeof json === 'string' ? JSON.parse(json) : json;
    } catch (e) {
      return;
    }
    if (!st) return;
    if (st.busy === false && state.running && !state.currentCard) {
      state.running = false;
      hideStatus();
    }
    if (st.busy === true) flushDelta();
  }

  /* ── demo 数据（与真实 manifest 同形，保证同一渲染链可跑）── */

  var DEMO_MANIFEST = normalizeManifest({
    generated_at: 'demo',
    tools: [
      {
        name: 'list_disciplines', group: '发现', needs_approval: false,
        summary: '列出全部 1538 个学科及其分类',
        params: []
      },
      {
        name: 'get_discipline', group: '发现', needs_approval: false,
        summary: '查询单个学科的分类与上级路径',
        params: [
          { name: 'discipline', type: 'str', required: true, desc: '学科名，需存在于 list_disciplines 结果中' }
        ]
      },
      {
        name: 'science_venue_search', group: '检索', needs_approval: false,
        summary: '按关键词检索会议/期刊并返回结构化条目',
        params: [
          { name: 'query', type: 'str', required: true, desc: '检索关键词' },
          { name: 'limit', type: 'int', required: false, default: 10, desc: '返回条数上限' }
        ]
      },
      {
        name: 'compare_metrics', group: '分析', needs_approval: false,
        summary: '对多篇论文的指标做对比并给出一致性结论',
        params: [
          { name: 'papers', type: 'list', required: true, desc: '论文标识数组，JSON 数组' },
          { name: 'metrics', type: 'list', required: false, default: [], desc: '指标名数组' }
        ]
      },
      {
        name: 'check_novelty', group: '分析', needs_approval: false,
        summary: '对研究想法做新颖性检查，返回最高相似度',
        params: [
          { name: 'idea', type: 'str', required: true, desc: '研究想法描述' },
          { name: 'strict', type: 'bool', required: false, default: false, desc: '是否启用严格阈值' }
        ]
      },
      {
        name: 'run_panel', group: '绘图', needs_approval: false,
        summary: '按版式描述生成多子图面板',
        params: [
          { name: 'layout', type: 'Any', required: true, desc: '版式对象（源仓函数无类型注解，manifest 记为 Any）' }
        ]
      },
      {
        name: 'reproduce_paper', group: '产出', needs_approval: true,
        summary: '复现论文：拉取代码、跑实验、归档结果（写操作）',
        params: [
          { name: 'paper_id', type: 'str', required: true, desc: '论文标识' }
        ]
      },
      {
        name: 'export_document', group: '产出', needs_approval: true,
        summary: '导出文档到磁盘（写操作）',
        params: [
          { name: 'doc_id', type: 'str', required: true, desc: '文档标识' },
          { name: 'fmt', type: 'str', required: false, default: 'markdown', desc: '导出格式' }
        ]
      }
    ]
  });

  var DEMO_LONG_OUTPUT = (function () {
    var lines = [];
    for (var i = 1; i <= 3000; i++) {
      lines.push('第 ' + i + ' 行 · list_disciplines 演示输出：学科 ' + i + ' / 1538');
    }
    return lines.join('\n');
  })();

  function enterDemo() {
    var params = hashParams();
    var mode = params.demo;
    if (!mode) return;
    state.demo = true;
    state.manifest = DEMO_MANIFEST;
    renderToolTree('');
    clear(chat); closeTurn();
    var pending = document.getElementById('manifest-pending');
    if (pending) pending.remove();
    var ml = document.getElementById('mode-label');
    if (ml) ml.textContent = '演示';

    if (mode === 'empty') return;
    if (mode === 'chat') {
      addAgentId('codex');
      addUser('帮我查一下「强化学习」这个学科属于哪个大类？');
      addAssistant('我来查一下 list_disciplines 与 get_discipline。');
      addToolCard({
        t: 'tool', name: 'get_discipline',
        args: { discipline: '强化学习' }, ok: true,
        result: '{\n  "discipline": "强化学习",\n  "category": "计算机科学",\n  "parents": ["计算机科学", "人工智能"]\n}'
      });
      addAssistant('「强化学习」属于「计算机科学 / 人工智能」大类，共 1538 个学科中的一员。');
      return;
    }
    if (mode === 'running') {
      addUser('跑一下 run_panel');
      addToolCard({ t: 'tool', name: 'run_panel', args: { layout: { rows: 2, cols: 2 } }, ok: null, result: null });
      showStatus('● Running · run_panel', 'working');
      return;
    }
    if (mode === 'error') {
      addUser('跑一下 get_discipline（错参演示）');
      addToolCard({
        t: 'tool', name: 'get_discipline', args: { discipline: '不存在的学科' }, ok: false,
        result: "✗ 未知学科「不存在的学科」：不在 1538 个学科清单内"
      });
      showStatus('✗ 未知学科「不存在的学科」：不在 1538 个学科清单内', 'err');
      return;
    }
    if (mode === 'approval') {
      addUser('复现这篇论文');
      openApprovalForm(getToolByName('reproduce_paper'), { paper_id: 'arxiv:2301.00001' });
      return;
    }
    if (mode === 'popup') {
      openToolOverlay();
      return;
    }
    if (mode === 'form') {
      openToolForm(getToolByName('science_venue_search'));
      return;
    }
    if (mode === 'done') {
      addUser('对比这两篇的指标');
      addToolCard({
        t: 'tool', name: 'compare_metrics',
        args: { papers: ['arxiv:2301.00001', 'arxiv:2302.00002'], metrics: ['accuracy'] },
        ok: true,
        result: '{\n  "compared": 2,\n  "consistent": true,\n  "verdict": "指标口径一致，可直接对比"\n}'
      });
      showStatus('✓ 完成 · 128ms', 'ok');
      return;
    }
    if (mode === 'longout') {
      addUser('列出全部学科');
      addToolCard({
        t: 'tool', name: 'list_disciplines', args: {}, ok: true,
        result: DEMO_LONG_OUTPUT
      });
      showStatus('✓ 完成 · 24ms', 'ok');
      return;
    }
  }

  /* ── 键盘 ───────────────────────────────────────── */

  function onOverlayKey(e) {
    var key = e.key;
    if (key === 'Escape') { closeOverlays(); e.preventDefault(); return; }
    if (key === 'ArrowDown' || key === 'j') { moveOverlay(1); e.preventDefault(); return; }
    if (key === 'ArrowUp' || key === 'k') { moveOverlay(-1); e.preventDefault(); return; }
    if (key === 'Tab') {
      var cur = state.overlay.items[state.overlay.index];
      if (cur) { e.preventDefault(); closeOverlays(); openToolForm(cur); }
      return;
    }
    if (key === 'Enter') { selectOverlayItem(state.overlay.index); e.preventDefault(); return; }
    if (key.length === 1 && key >= '0' && key <= '9') {
      var i = key === '0' ? 9 : (key.charCodeAt(0) - 49);
      if (i >= 0 && i < state.overlay.items.length) { selectOverlayItem(i); e.preventDefault(); }
    }
  }

  function onFormKey(e) {
    if (e.key === 'Escape') { closeOverlays(); e.preventDefault(); return; }
    if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { submitToolForm(); e.preventDefault(); }
  }

  function onApprovalKey(e) {
    if (e.key === 'Escape' || e.key === 'n' || e.key === 'N') { approveNo(); e.preventDefault(); return; }
    if (e.key === 'a' || e.key === 'A') { approveAlways(); e.preventDefault(); return; }
    if (e.key === 'Enter' || e.key === 'y' || e.key === 'Y') { approveYes(); e.preventDefault(); }
  }

  function onGlobalKey(e) {
    if (state.labOpen) { if (e.key === 'Escape') { closeOverlays(); e.preventDefault(); } return; }
    if (state.overlay) { onOverlayKey(e); return; }
    if (state.sessionOverlay) { onSessionOverlayKey(e); return; }
    if (state.form) { onFormKey(e); return; }
    if (state.approval) { onApprovalKey(e); return; }
    if ((e.ctrlKey || e.metaKey) && (e.key === 't' || e.key === 'T')) {
      e.preventDefault();
      toggleTheme();
      return;
    }
    if (e.key === '?' && !state.helpOpen) {
      e.preventDefault();
      openHelpOverlay();
      return;
    }
    if (e.key === 'Escape' && (state.helpOpen || state.reviewOpen || state.searchOpen || state.latexOpen || state.templatesOpen)) {
      closeOverlays();
      return;
    }
    if ((e.ctrlKey || e.metaKey) && (e.key === 'k' || e.key === 'K')) {
      e.preventDefault();
      openSessionOverlay();
      return;
    }
    if ((e.ctrlKey || e.metaKey) && e.shiftKey && (e.key === 'f' || e.key === 'F')) {
      // composer 有输入时不抢焦点（避免与输入法/文本编辑冲突）
      if (document.activeElement === composer && composer.value) return;
      e.preventDefault();
      openSearchOverlay();
      return;
    }
    if (e.key === ',') {
      e.preventDefault();
      openSettingsForm();
      return;
    }
    if ((e.ctrlKey || e.metaKey) && (e.key === 'j' || e.key === 'J')) {
      e.preventDefault();
      newProjectFromUi();
      return;
    }
    if (e.key === 'Escape' && state.running) {
      if (state.backend && state.backend.interrupt) state.backend.interrupt();
      else showStatus('● 演示模式 · 无法中断', 'working');
      return;
    }
    if (e.key === 'Escape' && composer.value) {
      composer.value = '';
      showStatus('● 已清空输入', 'ok');
    }
  }

  function onComposerKey(e) {
    if (e.key === 'Enter' && !e.shiftKey && !e.ctrlKey && !e.metaKey) {
      e.preventDefault();
      sendComposer();
      return;
    }
    if (e.key === '@') {
      var v = composer.value;
      var at = composer.selectionStart;
      if (at === 0 || /[\s\n]/.test(v.charAt(at - 1))) {
        e.preventDefault();
        openToolOverlay();
      }
    }
  }

  function runCommand(text) {
    var cmd = text.slice(1).trim().toLowerCase();
    if (cmd === 'theme') { toggleTheme(); return; }
    if (cmd === 'settings') { openSettingsForm(); return; }
    if (cmd === 'tools') { openToolOverlay(); return; }
    if (cmd === 'resume') { openSessionOverlay(); return; }
    if (cmd === 'review') { openReviewPanel(); return; }
    if (cmd === 'latex' || cmd === 'tex') { openLatexPanel(); return; }
    if (cmd === 'templates' || cmd === 'tpl') { openTemplatesPanel(); return; }
    if (cmd === 'home' || cmd === 'dashboard') { openHomePanel(); return; }
    if (cmd === 'data') { openDataPanel(); return; }
    if (cmd === 'papers') {
      openLabPanel('论文库（arXiv 下载）', function (body, result, actions) {
        var hint = el('div', 'sb-empty', '选中路径可发入对话：请 parse 此论文 / 用 reproduce_paper 复现');
        result.appendChild(hint);
        var run = el('button', 'form-run', '刷新');
        run.type = 'button';
        run.addEventListener('click', function () {
          labRun('papers_list', {}, run);
        });
        actions.appendChild(run);
      });
      if (state.backend && state.backend.runTool) {
        state.labPendingTool = 'papers_list';
        state.backend.runTool('papers_list', JSON.stringify({}));
      }
      return;
    }
    if (cmd === 'net') {
      openLabPanel('引用网络（环形布局，节点=文献，连线=关联）', function (body, result, actions) {
        var run = el('button', 'form-run', '刷新（基于当前文献库）');
        run.type = 'button';
        run.addEventListener('click', function () {
          labRun('citation_network', { cards: state.litCards || [] }, run);
        });
        actions.appendChild(run);
      });
      if (state.backend && state.backend.runTool) {
        state.labPendingTool = 'citation_network';
        state.backend.runTool('citation_network', JSON.stringify({ cards: state.litCards || [] }));
      }
      return;
    }
    if (cmd === 'gaps') {
      openLabPanel('研究缺口看板', function (body, result, actions) {
        var inp = el('input', 'tool-filter');
        inp.placeholder = '研究主题…';
        body.appendChild(inp);
        var run = el('button', 'form-run', '分析');
        run.type = 'button';
        run.addEventListener('click', function () {
          labRun('research_gaps', { topic: inp.value, cards: state.litCards || [] }, run);
        });
        var ask = el('button', 'form-run', '发进对话讨论');
        ask.type = 'button';
        ask.addEventListener('click', function () {
          if (state._lastGaps && state.backend && state.backend.sendMessage) {
            state.backend.sendMessage('针对以下研究缺口给出补充检索与攻关建议：\n' +
              state._lastGaps.join('\n'));
            showStatus('● 已发入对话', 'ok');
          }
        });
        actions.appendChild(run); actions.appendChild(ask);
      });
      return;
    }
    if (cmd === 'read') {
      openLabPanel('论文阅读（PDF 分节全文）', function (body, result, actions) {
        var inp = el('input', 'tool-filter');
        inp.placeholder = 'PDF 路径（/papers 里点击可得）…';
        body.appendChild(inp);
        var run = el('button', 'form-run', '解析阅读');
        run.type = 'button';
        run.addEventListener('click', function () {
          labRun('pdf_sections', { pdf_path: inp.value }, run);
        });
        actions.appendChild(run);
      });
      return;
    }
    if (cmd === 'sprint') {
      openLabPanel('研究冲刺（输入主题，一键开题包）', function (body, result, actions) {
        var inp = el('input', 'tool-filter');
        inp.placeholder = '研究主题…';
        var wks = el('input', 'tool-filter');
        wks.placeholder = '周数（默认 12）';
        wks.style.maxWidth = '110px';
        body.appendChild(inp); body.appendChild(wks);
        var run = el('button', 'form-run', '生成开题包');
        run.type = 'button';
        run.addEventListener('click', function () {
          labRun('research_sprint',
                 { topic: inp.value, weeks: parseInt(wks.value || '12', 10) || 12 }, run);
        });
        actions.appendChild(run);
      });
      return;
    }
    if (cmd === 'plan' || cmd === 'gantt') { openPlanPanel(); return; }
    if (cmd === 'exp' || cmd === 'experiments') { openExpPanel(); return; }
    if (cmd === 'hypo' || cmd === 'hypotheses') { openHypoPanel(); return; }
    if (cmd === 'dead' || cmd === 'deadlines') { openDeadPanel(); return; }
    if (cmd === 'help' || cmd === '?') { openHelpPanel(); return; }
    if (cmd === 'search' || cmd === 'find') { openSearchOverlay(); return; }
    if (cmd.indexOf('paper') === 0) {
      var disc = cmd.slice(5).trim();
      if (!disc) { addNotice('/paper 需要学科名，如 /paper mathematics'); return; }
      if (state.backend && state.backend.openPaperPanel) state.backend.openPaperPanel(disc);
      else addNotice('演示模式 · 无法打开论文工作台');
      return;
    }
    if (cmd === 'new') {
      if (state.backend && state.backend.newSession) state.backend.newSession('新对话');
      else { clear(chat); closeTurn(); showStatus('● 演示模式 · 已清空视图', 'working'); }
      return;
    }
    addNotice('未知命令 /' + cmd + ' · 可用：/theme /settings /tools /resume /new');
  }

  function sendComposer() {
    var text = composer.value.trim();
    if (!text) return;
    composer.value = '';
    flushDelta();
    if (text.charAt(0) === '/') {
      addNotice(text);
      runCommand(text);
      return;
    }
    if (state.backend && state.backend.sendMessage) {
      /* 桥模式：由桥的 user 事件统一渲染（单一渲染路径），此处不重复 addUser。 */
      state.backend.sendMessage(text);
    } else {
      addUser(text);
      addAgentId('codex');
      addAssistant('演示模式：未连接后端，无法发送消息。可用 @ 打开工具弹层直接调用工具。');
    }
  }

  /* ── 启动 ───────────────────────────────────────── */

  function wireUi() {
    var themeBtn = document.getElementById('theme-toggle');
    if (themeBtn) themeBtn.addEventListener('click', toggleTheme);
    var newChat = document.getElementById('new-chat');
    if (newChat) newChat.addEventListener('click', function () {
      var name = '新对话 ' + new Date().toLocaleTimeString();
      if (state.backend && state.backend.newSession) state.backend.newSession(name);
      else { clear(chat); closeTurn(); showStatus('● 演示模式 · 已清空视图', 'working'); }
    });
    var settingsBtn = document.getElementById('settings-btn');
    if (settingsBtn) settingsBtn.addEventListener('click', openSettingsForm);
    var litBtn = document.getElementById('lit-add-btn');
    if (litBtn) litBtn.addEventListener('click', addLitFromInput);
    var bibBtn = document.getElementById('lit-bib-btn');
    if (bibBtn) bibBtn.addEventListener('click', function () {
      document.getElementById('lit-bib-file').click();
    });
    var bibFile = document.getElementById('lit-bib-file');
    if (bibFile) bibFile.addEventListener('change', function () {
      importBibFile(bibFile.files && bibFile.files[0]);
      bibFile.value = '';
    });
    var litSearch = document.getElementById('lit-search');
    if (litSearch) litSearch.addEventListener('input', function () {
      state.litFilter = litSearch.value.trim();
      renderLit();
    });
    var litSort = document.getElementById('lit-sort-btn');
    if (litSort) litSort.addEventListener('click', function () {
      state.litSortYear = !state.litSortYear;
      litSort.classList.toggle('sel', state.litSortYear);
      renderLit();
    });
    var litCopyAll = document.getElementById('lit-copyall-btn');
    if (litCopyAll) litCopyAll.addEventListener('click', function () {
      var bibs = (state.litCards || []).map(function (c) { return c.bibtex || ''; })
        .filter(Boolean);
      if (!bibs.length) { showStatus('● 无可复制 BibTeX', 'working'); return; }
      copyText(bibs.join('\n\n'), function (ok) {
        showStatus(ok ? '● 已复制 ' + bibs.length + ' 条 BibTeX' : '✗ 复制失败',
                   ok ? 'ok' : 'err');
      });
    });
    var litInput = document.getElementById('lit-input');
    if (litInput) litInput.addEventListener('keydown', function (e) {
      if (e.key === 'Enter') { e.preventDefault(); addLitFromInput(); }
    });
    var exportBtn = document.getElementById('export-btn');
    if (exportBtn) exportBtn.addEventListener('click', function () {
      var sid = state.currentSession;
      if (!sid || !state.backend || !state.backend.exportSession) {
        showStatus('● 演示模式 · 无会话可导出', 'working');
        return;
      }
      var out = state.backend.exportSession(sid);
      if (out && out.indexOf('ERR:') === 0) showStatus('✗ ' + out.slice(4), 'err');
      else showStatus('✓ 已导出 · ' + out, 'ok');
    });
    var exportProjBtn = document.getElementById('export-project-btn');
    if (exportProjBtn) exportProjBtn.addEventListener('click', function () {
      var pid = state.currentProject;
      if (!pid || !state.backend || !state.backend.exportProject) {
        showStatus('● 演示模式 · 无课题可导出', 'working');
        return;
      }
      var out = state.backend.exportProject(pid);
      if (out && out.indexOf('ERR:') === 0) showStatus('✗ ' + out.slice(4), 'err');
      else showStatus('✓ 课题已导出 · ' + out, 'ok');
    });
    var filter = document.getElementById('tool-filter');
    if (filter) filter.addEventListener('input', function () { renderToolTree(filter.value); });
    var ovFilter = document.getElementById('overlay-filter');
    if (ovFilter) ovFilter.addEventListener('input', function () {
      if (!state.overlay) return;
      state.overlay.items = getOverlayItems();
      state.overlay.index = 0;
      renderOverlay();
    });
    var latexSrc = document.getElementById('latex-src');
    if (latexSrc) latexSrc.addEventListener('input', renderLatex);
    var searchInput = document.getElementById('search-input');
    if (searchInput) searchInput.addEventListener('keydown', function (e) {
      if (e.key === 'Enter') { e.preventDefault(); runSearch(); }
    });
    var sessFilter = document.getElementById('session-filter');
    if (sessFilter) sessFilter.addEventListener('input', function () {
      if (!state.sessionOverlay) return;
      state.sessionOverlay.items = getSessionOverlayItems();
      state.sessionOverlay.index = 0;
      renderSessionOverlay();
    });
    composer.addEventListener('keydown', onComposerKey);
    document.addEventListener('keydown', onGlobalKey);
  }

  function connectBridge() {
    tryWebChannel();
  }

  /* T41：Electron sidecar 桥——HTTP 拉数据 + 事件轮询，映射到与 QWebChannel 相同的 handlers */
  function bootViaSidecar() {
    function request(path, body, cb) {
      // IPC invoke 已 JSON 解析——统一序列化回字符串，让所有 handler 的 JSON.parse 路径一致
      (body === undefined ? window.sciforgeAPI.get(path) : window.sciforgeAPI.post(path, body))
        .then(function (r) { cb(typeof r === 'string' ? r : JSON.stringify(r === undefined ? null : r)); });
    }
    state.backend = {
      sendMessage: function (t) {
        addChatLineSafely('user', t);
        // T43：POST /chat → 后台 LLM 循环 → 轮询 /events 增量事件
        request('/chat', { message: t }, function () { /* 已受理 */ });
        startEventPolling();
        // T44：会话持久化——POST /sessions 落盘（当前会话消息）
        saveSessionViaSidecar();
      },
      runTool: function (name, argsJson) {
        // 经 sciforgeAPI.get 的 POST 重载（main.js ipc 'sciforge-post'）
        var args = {};
        try { args = JSON.parse(argsJson || '{}'); } catch (e2) { /* ignore */ }
        request('/dispatch', { name: name, args: args }, function (r) {
          var d = null;
          try { d = JSON.parse(r); } catch (e3) { /* ignore */ }
          onEvent({ kind: 'tool_card', id: 'sc-' + name + '-' + Date.now(), name: name,
                    args: args, ok: !!(d && d.ok), ms: 0,
                    result: d && d.result, error: d && d.error });
        });
      },
      loadSession: function (id) {
        request('/session/' + id, undefined, function (r) {
          var d = null; try { d = JSON.parse(r); } catch (e4) { /* ignore */ }
          if (d) onSessionLoaded(JSON.stringify(d));
        });
      },
      openProject: function (id) {
        request('/project/' + id, undefined, function (r) {
          var d = null; try { d = JSON.parse(r); } catch (e5) { /* ignore */ }
          if (d) onProjectLoaded(JSON.stringify(d));
        });
      },
      newSession: function () {}, newProject: function () {}, openPaperPanel: function () {},
      approve: function () {}, answerQuestion: function () {}, interrupt: function () {},
      exportSession: function () { return 'ERR'; }, exportProject: function () { return 'ERR'; },
      searchAll: function (q) {
        request('/dispatch', { name: 'archive_search', args: { query: q } }, function (r) {
          var d = null; try { d = JSON.parse(r); } catch (e6) { /* ignore */ }
          onSearchResults(JSON.stringify((d && d.result && d.result.hits) || []));
        });
      },
      saveSettings: function () {}, getSettings: function () { return '{}'; },
      bindCurrentSession: function () {}, updateProject: function () {},
    };
    // T43：事件轮询（增量 /events → onEvent）
    var pollSince = 0;
    var pollTimer = null;
    function startEventPolling() {
      if (pollTimer) return;
      pollTimer = setInterval(function () {
        request('/events?since=' + pollSince, undefined, function (r) {
          var d = null; try { d = r ? JSON.parse(r) : null; } catch (pe) { /* ignore */ }
          if (!d || !d.events) return;
          pollSince = d.next || pollSince;
          d.events.forEach(function (ev) { onEvent(ev); });
        });
      }, 800);
    }

    // T42：sidecar 启动竞态——manifest 失败重试（最多 20 次 × 1s）
    var manifestRetries = 0;
    function fetchManifest() {
      request('/manifest', undefined, function (r) {
        var d = null;
        try { d = r ? JSON.parse(r) : null; } catch (e7) { /* ignore */ }
        if (d && d.count) {
          onManifest(JSON.stringify(d));
        } else if (manifestRetries < 20) {
          manifestRetries += 1;
          setTimeout(fetchManifest, 1000);
        }
      });
    }
    fetchManifest();
    fetchSessions();
  }

  function fetchSessions() {
    request('/sessions', undefined, function (r) {
      var d = r;
      if (typeof r === 'string') { try { d = JSON.parse(r); } catch (e8) { /* ignore */ } }
      if (d && d.sessions) {
        onSessions(JSON.stringify(d.sessions));
      } else if ((fetchSessions.retries = (fetchSessions.retries || 0) + 1) <= 20) {
        setTimeout(fetchSessions, 1000);  // sidecar 启动竞态：重试
      }
    });
  }

  function addChatLineSafely(kind, text) {
    try {
      if (kind === 'user') addUser(text);
    } catch (e9) { /* ignore */ }
  }

  /* T44：会话持久化——当前会话消息经 POST /sessions 落盘 */
  var _sidecarSessionId = null;
  function saveSessionViaSidecar() {
    try {
      var msgs = [];
      var chat = document.getElementById('chat');
      if (!chat) return;
      [...chat.querySelectorAll('.chat-line')].forEach(function (ln) {
        if (ln.classList.contains('user')) {
          msgs.push({ t: 'user', text: ln.textContent.slice(0, 2000) });
        } else if (ln.classList.contains('assistant')) {
          msgs.push({ t: 'assistant', text: ln.textContent.slice(0, 2000) });
        }
      });
      var body = {
        session_id: _sidecarSessionId || (OC.sid || ''),
        name: 'Electron 会话 ' + new Date().toISOString().slice(0, 16),
        messages: msgs,
      };
      window.sciforgeAPI.post('/sessions', body).then(function (r) {
        var d = r;
        if (typeof r === 'string') { try { d = JSON.parse(r); } catch (e10) { /* ignore */ } }
        if (d && d.session_id) { _sidecarSessionId = d.session_id; OC.sid = d.session_id; }
      });
    } catch (e11) { /* ignore */ }
  }

  function tryWebChannel() {
    if (typeof QWebChannel === 'undefined' || !window.qt || !qt.webChannelTransport) {
      // T41：Electron sidecar 桥——QWebChannel 缺失但 sciforgeAPI 存在时走真数据
      if (window.sciforgeAPI) return bootViaSidecar();
      return;
    }
    try {
      new QWebChannel(qt.webChannelTransport, function (channel) {
        var backend = channel.objects.backend;
        if (!backend) return;
        state.backend = backend;
        backend.manifestReady.connect(onManifest);
        backend.sessionsReady.connect(onSessions);
        backend.sessionLoaded.connect(onSessionLoaded);
        backend.projectsReady.connect(onProjects);
        backend.projectLoaded.connect(onProjectLoaded);
        backend.searchResults.connect(onSearchResults);
        backend.appendEvent.connect(onEvent);
        backend.stateChanged.connect(onStateChanged);
        backend.bootstrap();
      });
    } catch (e) {
      if (window.sciforgeAPI) bootViaSidecar();  // T41：Electron sidecar 桥
      addError('QWebChannel 连接失败：' + (e && e.message ? e.message : String(e)));
    }
  }

  function start() {
    initTheme();
    loadUiPrefs();
    wireUi();
    onProjects([]);  // 空态（桥 bootstrap 后被真实列表替换）
    renderLit();
    enterDemo();
    if (!state.demo) connectBridge();
    if (!state.manifest) {
      var host = document.getElementById('tool-tree');
      if (host) host.appendChild(el('div', 'tool-tree-empty', 'manifest 加载中…'));
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', start);
  } else {
    start();
  }

  /* 供 Playwright / 后续任务做 DOM 断言。 */
  // T39：Electron 环境——sidecar HTTP 桥（demo fallback 之前生效）
  if (window.sciforgeAPI && !window.qt) {
    window.__sidecarOnline = false;
    window.sciforgeAPI.onSidecarStatus(function (st) {
      window.__sidecarOnline = st === 'online';
      var st2 = document.querySelector('.statusbar .status-text');
      if (st2) st2.textContent = st === 'online' ? '● sidecar 已连接' : '● sidecar 离线（演示模式）';
    });
  }
  window.sciforge = {
    state: state,
    addUser: addUser,
    addAssistant: addAssistant,
    addNotice: addNotice,
    addError: addError,
    addToolCard: addToolCard,
    showStatus: showStatus,
    hideStatus: hideStatus,
    openToolOverlay: openToolOverlay,
    openToolForm: openToolForm,
    closeOverlays: closeOverlays,
    onManifest: onManifest,
    onSessions: onSessions,
    onEvent: onEvent,
    getManifest: function () { return state.manifest; },
    getToolNames: function () {
      return state.manifest ? state.manifest.tools.map(function (t) { return t.name; }) : [];
    },
    runTool: runToolNow,
    dispatchTool: dispatchTool,
    renderToolTree: renderToolTree,
    togglePin: togglePin,
    recordRecent: recordRecent,
    loadUiPrefs: loadUiPrefs,
    onProjects: onProjects,
    onProjectLoaded: onProjectLoaded,
    onSessionLoaded: onSessionLoaded,
    addLitCard: addLitCard,
    renderLit: renderLit
  };
})();
