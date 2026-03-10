/**
 * Browser DOM Scraping Template
 * ==============================
 * 在 Chrome execute_javascript 中运行的通用抓取模板
 *
 * 使用步骤:
 * 1. 修改 SELECTORS 和 extractRecord() 适配目标网站
 * 2. 通过 Chrome MCP navigate() 打开目标页面
 * 3. 通过 Chrome MCP execute_javascript() 运行此脚本
 * 4. 数据自动存储到 localStorage
 */

// ============================================================
// 配置区 — 根据目标网站修改
// ============================================================
const CONFIG = {
  STORAGE_KEY: 'scrape_data',       // localStorage 键名
  CATEGORY: 'default',              // 当前分类标识
  WAIT_MS: 2000,                    // 等待页面加载的时间
};

// CSS 选择器 — 根据目标 DOM 结构修改
const SELECTORS = {
  container: '[data-testid="stream-grid"]',  // 数据容器
  items: '[data-testid="stream-card"]',       // 单条数据项
  username: '.seller-name',                    // 用户名
  title: '.stream-title',                      // 标题
  viewers: '.viewer-count',                    // 观众数
  tags: '.tag-badge',                          // 标签
};

// ============================================================
// 数据提取函数 — 根据目标网站修改
// ============================================================
function extractRecord(el) {
  const getText = (selector) => el.querySelector(selector)?.textContent?.trim() || '';
  const getNum = (selector) => parseInt(getText(selector).replace(/[,\s]/g, '')) || 0;

  return {
    username: getText(SELECTORS.username),
    title: getText(SELECTORS.title),
    viewers: getNum(SELECTORS.viewers),
    category: CONFIG.CATEGORY,
    tags: Array.from(el.querySelectorAll(SELECTORS.tags)).map(t => t.textContent.trim()).join(', '),
    status: 'live',
    scrapedAt: new Date().toISOString(),
  };
}

// ============================================================
// 核心逻辑 — 通常不需要修改
// ============================================================
function scrapeAndStore() {
  // 提取当前页面数据
  const items = document.querySelectorAll(SELECTORS.items);
  const newRecords = Array.from(items)
    .map(extractRecord)
    .filter(r => r.username);  // 过滤无效记录

  // 读取已有数据
  const existing = JSON.parse(localStorage.getItem(CONFIG.STORAGE_KEY) || '[]');

  // 合并 (去重: 同 username 保留 viewers 最高的)
  const map = {};
  for (const r of existing) {
    const key = r.username;
    if (!map[key] || r.viewers > map[key].viewers) map[key] = r;
  }
  for (const r of newRecords) {
    const key = r.username;
    if (!map[key] || r.viewers > map[key].viewers) map[key] = r;
  }

  const merged = Object.values(map);
  localStorage.setItem(CONFIG.STORAGE_KEY, JSON.stringify(merged));

  return {
    newFound: newRecords.length,
    totalStored: merged.length,
    newRecords: newRecords.map(r => `${r.username} (${r.viewers})`).slice(0, 5),
  };
}

// 执行并返回结果
scrapeAndStore();


// ============================================================
// 数据传输到文件系统 (在最后一个分类抓完后运行)
// ============================================================
/*
// 通过 HTTP Bridge 传输:
const data = localStorage.getItem('scrape_data');
fetch('http://localhost:18234/save', {
  method: 'POST',
  headers: {'Content-Type': 'application/json'},
  body: data
}).then(r => r.json()).then(d => {
  console.log('Transfer complete:', d);
});
*/
