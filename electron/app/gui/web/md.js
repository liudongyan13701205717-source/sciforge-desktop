/* 轻量 Markdown 渲染器（T16 Task 1）：零依赖、安全转义优先。
 *
 * 流程：整段 HTML 转义 → 再施加格式标记。因此任何 <script>/<img onerror>
 * 都只会成为转义后的文本节点，不可能注入节点。
 * 支持：```围栏代码块```、`行内码`、**粗体**、*斜体*、#/##/### 标题、
 * - / * 列表、[文本](http(s)://链接)。
 */
(function () {
  'use strict';

  function escapeHtml(s) {
    return String(s)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  /* 行内格式（输入已转义）。 */
  function inline(text) {
    var out = text;
    out = out.replace(/`([^`]+)`/g, function (_, c) { return '<code>' + c + '</code>'; });
    out = out.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
    out = out.replace(/(^|[^*])\*([^*\n]+)\*/g, '$1<em>$2</em>');
    out = out.replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g,
      '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');
    return out;
  }

  /* 块级：按行扫描，围栏代码块优先。 */
  function render(src) {
    var lines = String(src).replace(/\r\n/g, '\n').split('\n');
    var html = [];
    var i = 0;
    var inCode = false;
    var codeBuf = [];
    var listOpen = false;

    function closeList() {
      if (listOpen) { html.push('</ul>'); listOpen = false; }
    }

    while (i < lines.length) {
      var line = lines[i];
      var fence = line.match(/^\s*```(\w*)\s*$/);
      if (fence) {
        if (!inCode) {
          closeList();
          inCode = true;
          codeBuf = [];
          html.push('<pre><code>');
        } else {
          inCode = false;
          html.push(escapeHtml(codeBuf.join('\n')) + '</code></pre>');
        }
        i += 1;
        continue;
      }
      if (inCode) {
        codeBuf.push(line);
        i += 1;
        continue;
      }
      var heading = line.match(/^(#{1,3})\s+(.*)$/);
      if (heading) {
        closeList();
        var level = heading[1].length;
        html.push('<h' + (level + 2) + '>' + inline(escapeHtml(heading[2])) + '</h' + (level + 2) + '>');
        i += 1;
        continue;
      }
      var item = line.match(/^\s*[-*]\s+(.*)$/);
      if (item) {
        if (!listOpen) { html.push('<ul>'); listOpen = true; }
        html.push('<li>' + inline(escapeHtml(item[1])) + '</li>');
        i += 1;
        continue;
      }
      closeList();
      if (line.trim() === '') {
        i += 1;
        continue;
      }
      html.push('<p>' + inline(escapeHtml(line)) + '</p>');
      i += 1;
    }
    if (inCode) html.push(escapeHtml(codeBuf.join('\n')) + '</code></pre>');
    closeList();
    return html.join('');
  }

  /* 判定：文本是否值得走 Markdown 渲染（含任一标记）。 */
  function looksLikeMarkdown(s) {
    return /```|^#{1,3}\s|\*\*|\n\s*[-*]\s|\[[^\]]+\]\(https?:\/\//m.test(String(s || ''));
  }

  window.sciforgeMd = { render: render, escapeHtml: escapeHtml, looksLikeMarkdown: looksLikeMarkdown };
})();
