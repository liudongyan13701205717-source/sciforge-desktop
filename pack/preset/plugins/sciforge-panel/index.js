/**
 * SciForge Panel plugin for OpenCode
 *
 * 科研面板：把本地 `.sciforge/` 状态目录（截稿日历 / 实验台账 / 假设看板）
 * 渲染成 Markdown 面板，注入到每个顶层会话的开头，让科研状态随时可见。
 * 同时注册 research-panel skill（教 agent 如何查看/更新这些状态文件）。
 *
 * Dual-compatible with OpenCode V1 and V2（与 superpowers 相同的加载协议）：
 * - V1: named export SciforgePanelPlugin — config hook（skill 注册）+
 *   experimental.chat.messages.transform（面板注入）。
 * - V2: default export { id, setup } — ctx.skill.transform + ctx.session.hook。
 *
 * 零依赖纯 JS。状态文件都可选：缺哪个就少渲染哪一节；目录不存在时
 * 面板退化为一段简短的「如何启用」提示，不报错、不阻塞会话。
 */

import path from 'path';
import fs from 'fs';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));

// 面板 skill 目录（index.js 与 skills/ 平级）
const panelSkillsDir = path.join(__dirname, 'skills');

const PANEL_MARKER = '<SCIFORGE_PANEL>';

const STATE_DIR = '.sciforge';

// --- 状态文件读取（全部防御式，坏文件按缺失处理） ---------------------------

function readJSONSafe(p) {
  try {
    if (!fs.existsSync(p)) return null;
    return JSON.parse(fs.readFileSync(p, 'utf8'));
  } catch {
    return null;
  }
}

function readTextSafe(p) {
  try {
    if (!fs.existsSync(p)) return null;
    return fs.readFileSync(p, 'utf8');
  } catch {
    return null;
  }
}

// 截稿倒计时：deadlines.json = [{name, date: "YYYY-MM-DD", venue?}]
function renderDeadlines(statePath) {
  const items = readJSONSafe(path.join(statePath, 'deadlines.json'));
  if (!Array.isArray(items) || !items.length) return null;
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const rows = items
    .filter(d => d && d.name && d.date)
    .map(d => {
      const target = new Date(`${d.date}T00:00:00`);
      if (isNaN(target)) return null;
      const days = Math.round((target - today) / 86400000);
      const flag = days < 0 ? '已过' : days <= 7 ? `⚠️ 仅剩 ${days} 天` : `${days} 天`;
      return `- ${d.name}${d.venue ? `（${d.venue}）` : ''} → ${d.date}（${flag}）`;
    })
    .filter(Boolean)
    .sort();
  return rows.length ? `## 📅 截稿日历\n${rows.join('\n')}` : null;
}

// 实验台账：experiments.jsonl 每行一个 {name, status, note?}
function renderExperiments(statePath) {
  const p = path.join(statePath, 'experiments.jsonl');
  const raw = readTextSafe(p);
  if (!raw) return null;
  const runs = [];
  for (const line of raw.split('\n')) {
    const s = line.trim();
    if (!s) continue;
    try {
      const o = JSON.parse(s);
      if (o && typeof o === 'object') runs.push(o);
    } catch { /* 坏行跳过 */ }
  }
  if (!runs.length) return null;
  const byStatus = {};
  for (const r of runs) {
    const st = String(r.status || 'unknown');
    byStatus[st] = (byStatus[st] || 0) + 1;
  }
  const summary = Object.entries(byStatus).map(([k, v]) => `${k}=${v}`).join(' · ');
  const last = runs[runs.length - 1];
  const lastLine = last.name
    ? `- 最近：${last.name}${last.status ? `（${last.status}）` : ''}`
    : null;
  return `## 🧪 实验台账\n共 ${runs.length} 次运行（${summary}）\n${lastLine || ''}`.trimEnd();
}

// 假设看板：hypotheses.md 原样节选（最多 12 行）
function renderHypotheses(statePath) {
  const text = readTextSafe(path.join(statePath, 'hypotheses.md'));
  if (!text || !text.trim()) return null;
  const lines = text.trim().split('\n').slice(0, 12);
  return `## 💡 假设看板\n${lines.join('\n')}${text.trim().split('\n').length > 12 ? '\n…（更多见 .sciforge/hypotheses.md）' : ''}`;
}

// 组装面板。directory = 项目根（插件初始化参数），缺省用进程 cwd。
export function renderPanel(directory) {
  const root = directory || process.cwd();
  const statePath = path.join(root, STATE_DIR);
  const hasState = fs.existsSync(statePath);
  const sections = hasState
    ? [renderDeadlines(statePath), renderExperiments(statePath), renderHypotheses(statePath)].filter(Boolean)
    : [];
  const usage = hasState && sections.length
    ? `\n\n---\n更新方式：让 agent 调用 sci-forge 的 \`experiment_log\` / \`deadline_list\` 等工具，\n或直接编辑 \`${STATE_DIR}/\` 下的文件（deadlines.json / experiments.jsonl / hypotheses.md）。`
    : `\n\n科研状态目录未初始化：在项目里创建 \`${STATE_DIR}/deadlines.json\`（截稿）、\n\`${STATE_DIR}/experiments.jsonl\`（实验台账）、\`${STATE_DIR}/hypotheses.md\`（假设）即可在此显示。\n或直接让 agent 用 sci-forge 工具（experiment_log / deadline_list）维护。`;
  const body = sections.length ? sections.join('\n\n') : '（暂无科研状态）';
  return `${PANEL_MARKER}\n# 🔬 SciForge 科研面板\n\n${body}${usage}\n</SCIFORGE_PANEL>`;
}

// 模块级缓存：同一 directory 的面板文本只读盘一次（文件会在会话中变化，
// 但面板语义允许陈旧；要刷新可以让 agent 编辑后重启会话或重新 prompt）。
const _panelCache = new Map();

function getPanelContent(directory) {
  const key = directory || '';
  if (_panelCache.has(key)) return _panelCache.get(key);
  const panel = renderPanel(directory);
  _panelCache.set(key, panel);
  return panel;
}

// --- frontmatter 提取（同 superpowers 的简化实现） ---------------------------

function extractAndStripFrontmatter(content) {
  const match = content.match(/^---\r?\n([\s\S]*?)\r?\n---\r?\n?([\s\S]*)$/);
  if (!match) return { frontmatter: {}, content };
  const frontmatter = {};
  for (const rawLine of match[1].split('\n')) {
    const line = rawLine.replace(/\r$/, '');
    const idx = line.indexOf(':');
    if (idx > 0 && !/^\s/.test(line)) {
      frontmatter[line.slice(0, idx).trim()] = line.slice(idx + 1).trim().replace(/^(["'])([\s\S]*)\1$/, '$2');
    }
  }
  return { frontmatter, content: match[2] };
}

// --- V1 ------------------------------------------------------------------

export const SciforgePanelPlugin = async ({ directory }) => {
  return {
    config: async (config) => {
      if (Array.isArray(config.skills)) return; // V2：setup() 负责
      config.skills = config.skills || {};
      config.skills.paths = config.skills.paths || [];
      if (!config.skills.paths.includes(panelSkillsDir)) {
        config.skills.paths.push(panelSkillsDir);
      }
    },
    'experimental.chat.messages.transform': async (_input, output) => {
      const panel = getPanelContent(directory);
      if (!output.messages.length) return;
      const firstUser = output.messages.find(m => m.info.role === 'user');
      if (!firstUser || !firstUser.parts.length) return;
      if (firstUser.parts.some(p => p.type === 'text' && p.text && p.text.startsWith(PANEL_MARKER))) return;
      const ref = firstUser.parts[0];
      firstUser.parts.unshift({ ...ref, type: 'text', text: panel });
    },
  };
};

// --- V2 ------------------------------------------------------------------

async function setup(ctx) {
  if (!ctx || !ctx.skill || typeof ctx.skill.transform !== 'function' || !ctx.session || typeof ctx.session.hook !== 'function') {
    return; // V1 形态的 ctx：交给 named export
  }

  // 1. 注册 research-panel skill
  try {
    const skillPath = path.join(panelSkillsDir, 'research-panel', 'SKILL.md');
    if (fs.existsSync(skillPath)) {
      const { frontmatter, content } = extractAndStripFrontmatter(fs.readFileSync(skillPath, 'utf8'));
      const info = {
        id: frontmatter.name || 'research-panel',
        name: frontmatter.name || 'research-panel',
        ...(frontmatter.description ? { description: frontmatter.description } : {}),
        path: skillPath,
        content,
      };
      await ctx.skill.transform((draft) => {
        try {
          draft.add(info);
        } catch (err) {
          console.error('[sciforge-panel] skill rejected by host, skipping:', err);
        }
      });
    }
  } catch (err) {
    console.error('[sciforge-panel] skill registration failed:', err);
  }

  // 2. 面板注入（context / compaction / generate 三种请求形状全覆盖）
  const injectPanel = async (event) => {
    try {
      const panel = getPanelContent(ctx.directory);
      if (!event.messages || !event.messages.length) return;
      const firstUser = event.messages.find(m => m.role === 'user');
      if (firstUser?.content?.some(p => p.type === 'text' && p.text && p.text.startsWith(PANEL_MARKER))) return;
      if (firstUser) {
        firstUser.content.unshift({ type: 'text', text: panel });
      } else {
        event.messages.push({ role: 'user', content: [{ type: 'text', text: panel }] });
      }
    } catch (err) {
      console.error('[sciforge-panel] session hook failed:', err);
    }
  };
  for (const hookName of ['context', 'compaction', 'generate']) {
    try {
      await ctx.session.hook(hookName, injectPanel);
    } catch (err) {
      console.error(`[sciforge-panel] session hook registration failed (${hookName}):`, err);
    }
  }
}

export default {
  id: 'sciforge-panel',
  server: SciforgePanelPlugin,
  setup,
};
