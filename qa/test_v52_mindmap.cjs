const path = require('path');
const fs = require('fs');
const { pathToFileURL } = require('url');
const { chromium } = require('../../strategic-research-os-demo/node_modules/playwright-core');

const CHROME_PATH = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const OFFLINE_HTML = path.resolve(__dirname, '../release/Strategic_Research_OS_v4_离线快照.html');
const OUT_DIR = path.join(__dirname, 'audit_v4');
fs.mkdirSync(OUT_DIR, { recursive: true });

const ARG = process.argv[2] || 'http://127.0.0.1:8807/';
const IS_OFFLINE = ARG === '--offline';
const BASE_URL = IS_OFFLINE ? pathToFileURL(OFFLINE_HTML).href : ARG;

async function main() {
  const browser = await chromium.launch({
    executablePath: CHROME_PATH,
    headless: true,
    args: ['--no-proxy-server', '--disable-gpu'],
  });
  const errors = [];
  try {
    const ctx = await browser.newContext({ viewport: { width: 1440, height: 920 } });
    const page = await ctx.newPage();
    page.on('pageerror', (e) => errors.push('pageerror: ' + e.message));
    page.on('console', (m) => { if (m.type() === 'error') errors.push('console.error: ' + m.text()); });

    await page.goto(BASE_URL, { waitUntil: 'networkidle' });
    await page.waitForSelector('.overview-page .track-card', { timeout: 10000 });

    // 1. Direct jump from Overview card -> Mind Map View on AI4M
    await page.locator('[data-enter-track-mindmap="ai4m"]').click();
    await page.waitForSelector('#sros-mm-svg path', { timeout: 8000 });
    await page.waitForTimeout(350);

    // 2. Verify Mind Map geometry: root + 5 stages + 14 topics, 19 Bézier paths, ZERO card overlap, EVERY topic has 问 + 结 + ends with ？
    const mmAudit = await page.evaluate(() => {
      const rootCards = document.querySelectorAll('.mm-root-card').length;
      const stageCards = document.querySelectorAll('.mm-stage-card').length;
      const topicCards = [...document.querySelectorAll('.mm-topic-card')];
      const svgPaths = document.querySelectorAll('#sros-mm-svg path').length;

      // Pairwise overlap check across all visible .mm-card elements
      const cards = [...document.querySelectorAll('.mm-card')];
      const rects = cards.map((el) => {
        const r = el.getBoundingClientRect();
        return { id: el.getAttribute('data-mm-node-id'), l: r.left, r: r.right, t: r.top, b: r.bottom };
      });
      let overlaps = 0;
      for (let i = 0; i < rects.length; i++) {
        for (let j = i + 1; j < rects.length; j++) {
          const a = rects[i], b = rects[j];
          if (a.l < b.r - 2 && a.r > b.l + 2 && a.t < b.b - 2 && a.b > b.t + 2) overlaps++;
        }
      }

      const nonQuestionTitles = [];
      let missingQA = 0;
      for (const tc of topicCards) {
        const qEl = tc.querySelector('.mm-q-text');
        const aEl = tc.querySelector('.mm-a-text');
        const hasQBadge = Boolean(tc.querySelector('.qa-badge.q'));
        const hasABadge = Boolean(tc.querySelector('.qa-badge.a'));
        const qTxt = (qEl?.textContent || '').trim();
        const aTxt = (aEl?.textContent || '').trim();
        if (!hasQBadge || !hasABadge || !aTxt) missingQA++;
        if (!qTxt.endsWith('？')) nonQuestionTitles.push(qTxt);
      }

      return {
        rootCards,
        stageCards,
        topicCount: topicCards.length,
        svgPaths,
        overlaps,
        missingQA,
        nonQuestionTitles,
        stopBtnCount: document.querySelectorAll('.mm-topic-card [data-open-stop-drill]').length,
        pageOverflowX: document.documentElement.scrollWidth - window.innerWidth,
      };
    });

    if (
      mmAudit.rootCards !== 1 ||
      mmAudit.stageCards !== 5 ||
      mmAudit.topicCount < 14 ||
      mmAudit.svgPaths !== mmAudit.stageCards + mmAudit.topicCount ||
      mmAudit.overlaps > 0 ||
      mmAudit.missingQA > 0 ||
      mmAudit.nonQuestionTitles.length > 0 ||
      mmAudit.stopBtnCount < mmAudit.topicCount - 1 ||
      mmAudit.pageOverflowX > 2
    ) {
      throw new Error('MindMap audit failed: ' + JSON.stringify(mmAudit));
    }

    // Fit to viewport and screenshot Mind Map!
    await page.locator('[data-mm-zoom="fit"]').click();
    await page.waitForTimeout(250);
    if (!IS_OFFLINE) await page.screenshot({ path: path.join(OUT_DIR, '23_v52_mindmap_ai4m_full.png') });

    // 3. Toggle "怎么拆解子问题？" guide + collapse/expand test + outline toggle
    await page.locator('[data-mm-toggle-guide]').click();
    await page.waitForSelector('.mm-guide-panel .mm-guide-item', { timeout: 4000 });
    await page.waitForTimeout(200);
    if (!IS_OFFLINE) await page.screenshot({ path: path.join(OUT_DIR, '24_v52_mindmap_guide_and_zoom.png') });

    // Collapse first stage & verify path count shrinks cleanly, then expand back
    await page.locator('[data-mm-toggle="AI4M-S1"]').click();
    await page.waitForTimeout(200);
    const afterCollapse = await page.evaluate(() => ({
      topics: document.querySelectorAll('.mm-topic-card').length,
      paths: document.querySelectorAll('#sros-mm-svg path').length,
    }));
    if (afterCollapse.topics !== mmAudit.topicCount - 4) {
      throw new Error('Stage collapse failed: ' + JSON.stringify(afterCollapse));
    }
    await page.locator('[data-mm-expand="all"]').click();
    await page.waitForTimeout(200);

    // Switch to Outline mode, verify status filter dims non-stopped nodes, and switch back
    await page.locator('[data-mm-display="outline"]').click();
    await page.waitForSelector('.treemap-stage .treemap-node', { timeout: 4000 });
    await page.locator('[data-mm-filter="stopped"]').click();
    await page.waitForTimeout(150);
    const outlineFilterAudit = await page.evaluate(() => ({
      total: document.querySelectorAll('.treemap-node').length,
      active: document.querySelectorAll('.treemap-node:not(.is-dimmed)').length,
      stopBtns: document.querySelectorAll('.treemap-node [data-open-stop-drill]').length,
    }));
    if (outlineFilterAudit.active !== 1 || outlineFilterAudit.stopBtns < 1) {
      throw new Error('Outline filter/stop-btn audit failed: ' + JSON.stringify(outlineFilterAudit));
    }
    await page.locator('[data-mm-filter="all"]').click();
    await page.locator('[data-mm-display="mindmap"]').click();
    await page.waitForSelector('#sros-mm-svg path', { timeout: 4000 });

    // 4. Open "+ 拆解" directly from a Mind Map node -> select Causal lens -> run AI decompose -> inspect candidates
    await page.locator('.mm-topic-card [data-open-subtopic]').first().click();
    await page.waitForSelector('.lens-grid .lens-card', { timeout: 4000 });
    await page.locator('[data-pick-decomp-lens="causal"]').click();
    await page.fill('#sros-decomp-hint', '按中美产业对比');
    await page.locator('[data-run-ai-decompose]').click();
    await page.waitForSelector('[data-adopt-all-subtopics]', { timeout: 45000 });
    await page.waitForTimeout(200);

    const decompAudit = await page.evaluate(() => {
      const cands = [...document.querySelectorAll('.drawer [data-adopt-subtopic]')].length;
      const txt = document.querySelector('.drawer')?.textContent || '';
      return { cands, hasLogic: txt.includes('本次拆解逻辑'), hasQ: txt.includes('？') };
    });
    if (decompAudit.cands < 2 || !decompAudit.hasLogic || !decompAudit.hasQ) {
      throw new Error('Decomposer drawer audit failed: ' + JSON.stringify(decompAudit));
    }
    if (!IS_OFFLINE) await page.screenshot({ path: path.join(OUT_DIR, '26_v52_mece_6lens_decomposer.png') });
    await page.locator('[data-close-overlay]').first().click();

    // 5. Click into Single-Topic Focused View from Mind Map -> verify Question+Conclusion Hero Card & clean left rail
    await page.locator('.mm-topic-card [data-select-topic="ai4m-1-1"]').first().click();
    await page.waitForSelector('.qa-hero-card .qa-hero-q', { timeout: 5000 });
    await page.waitForTimeout(250);
    const focusAudit = await page.evaluate(() => ({
      hasQHero: Boolean(document.querySelector('.qa-hero-q .qa-badge.q')),
      hasAHero: Boolean(document.querySelector('.qa-hero-a .qa-badge.a')),
      railAnswers: document.querySelectorAll('.rail-a-txt').length,
      titleEndsQ: (document.querySelector('.qa-hero-q h1')?.textContent || '').trim().endsWith('？'),
    }));
    if (!focusAudit.hasQHero || !focusAudit.hasAHero || !focusAudit.titleEndsQ || focusAudit.railAnswers < 2) {
      throw new Error('Focused view Q+A clarity audit failed: ' + JSON.stringify(focusAudit));
    }
    if (!IS_OFFLINE) await page.screenshot({ path: path.join(OUT_DIR, '25_v52_qa_clarity_workspace.png') });

    // 6. Test stage-level "+ 加一级子题" (with pipe '|' in title), "+ 全部采纳并看思维导图", Mind Map "⏹ 收口", and all 3 tracks!
    if (IS_OFFLINE) {
      await page.locator('[data-switch-subtab="treemap"]').first().click();
      await page.waitForSelector('[data-open-new-topic-stage]', { timeout: 4000 });
      await page.locator('[data-open-new-topic-stage]').first().click();
      await page.waitForSelector('[data-submit-new-topic]', { timeout: 4000 });
      await page.fill('[data-submit-new-topic] input[name="title"]', '离线演练：毛利 | 现金流哪个先验证？');
      await page.fill('[data-submit-new-topic] textarea[name="headline"]', '先验扣非现金流安全垫，再看规模化后的净毛利');
      await page.click('[data-submit-new-topic] button[type="submit"]');
      await page.waitForTimeout(300);
      const afterAdd = await page.evaluate(() => document.querySelectorAll('.mm-topic-card').length);
      if (afterAdd !== mmAudit.topicCount + 1) {
        throw new Error(`Offline stage add topic failed: expected ${mmAudit.topicCount + 1}, got ${afterAdd}`);
      }
      // Open "+ 拆解" on the pipe-titled node -> MUST show L2 (never LNaN), then batch adopt all 3!
      await page.locator('.mm-topic-card', { hasText: '毛利 | 现金流' }).locator('[data-open-subtopic]').click();
      await page.waitForSelector('.drawer h3', { timeout: 4000 });
      const pipeDrawerH3 = await page.locator('.drawer h3').textContent();
      if (!pipeDrawerH3.includes('L2') || pipeDrawerH3.includes('NaN')) {
        throw new Error('Pipe title corrupted drawer depth: ' + pipeDrawerH3);
      }
      await page.locator('[data-run-ai-decompose]').click();
      await page.waitForSelector('[data-adopt-all-subtopics]', { timeout: 8000 });
      await page.locator('[data-adopt-all-subtopics]').click();
      await page.waitForSelector('#sros-mm-svg path', { timeout: 5000 });
      await page.waitForTimeout(300);
      const afterBatch = await page.evaluate(() => {
        const cards = [...document.querySelectorAll('.mm-card')];
        let overlaps = 0;
        const rects = cards.map((c) => c.getBoundingClientRect());
        for (let i = 0; i < rects.length; i++) {
          for (let j = i + 1; j < rects.length; j++) {
            const a = rects[i], b = rects[j];
            if (a.left < b.right - 2 && a.right > b.left + 2 && a.top < b.bottom - 2 && a.bottom > b.top + 2) overlaps++;
          }
        }
        return { topics: document.querySelectorAll('.mm-topic-card').length, paths: document.querySelectorAll('#sros-mm-svg path').length, overlaps };
      });
      if (afterBatch.topics !== mmAudit.topicCount + 4 || afterBatch.overlaps > 0) {
        throw new Error('Batch adopt MindMap check failed: ' + JSON.stringify(afterBatch));
      }
      // Test Mind Map inline "⏹ 收口" on the newly added pipe-titled node
      await page.locator('.mm-topic-card', { hasText: '离线演练：毛利 | 现金流哪个先验证？' }).first().locator('[data-open-stop-drill]').click();
      await page.waitForSelector('[data-submit-stop-drill]', { timeout: 4000 });
      await page.click('[data-submit-stop-drill] button[type="submit"]');
      await page.waitForTimeout(250);
      const stoppedNow = await page.locator('.mm-topic-card.stopped', { hasText: '离线演练：毛利 | 现金流哪个先验证？' }).count();
      if (stoppedNow !== 1) throw new Error('Inline MindMap stop-drill failed');
    }

    // 7. Verify AI & Venture Studio Mind Maps also render cleanly with 0 overlaps & consistent codes
    for (const tid of ['ai', 'studio']) {
      await page.locator('[data-go-overview]').first().click();
      await page.waitForSelector('.overview-page .track-card', { timeout: 6000 });
      await page.locator(`[data-enter-track-mindmap="${tid}"]`).click();
      await page.waitForSelector('#sros-mm-svg path', { timeout: 6000 });
      await page.waitForTimeout(200);
      const tAudit = await page.evaluate(() => {
        const cards = [...document.querySelectorAll('.mm-card')];
        let overlaps = 0;
        const rects = cards.map((c) => c.getBoundingClientRect());
        for (let i = 0; i < rects.length; i++) {
          for (let j = i + 1; j < rects.length; j++) {
            const a = rects[i], b = rects[j];
            if (a.left < b.right - 2 && a.right > b.left + 2 && a.top < b.bottom - 2 && a.bottom > b.top + 2) overlaps++;
          }
        }
        return {
          cards: cards.length,
          paths: document.querySelectorAll('#sros-mm-svg path').length,
          overlaps,
          pageOverflowX: document.documentElement.scrollWidth - window.innerWidth,
        };
      });
      if (tAudit.cards < 5 || tAudit.paths !== tAudit.cards - 1 || tAudit.overlaps > 0 || tAudit.pageOverflowX > 2) {
        throw new Error(`Track ${tid} MindMap audit failed: ` + JSON.stringify(tAudit));
      }
    }

    if (errors.length) throw new Error('Runtime JS errors: ' + errors.join('; '));
    console.log(`PASS v5.2 MINDMAP (${IS_OFFLINE ? 'OFFLINE' : 'LIVE'}):`, JSON.stringify({ mmAudit, outlineFilterAudit, afterCollapse, decompAudit, focusAudit }));
  } finally {
    await browser.close();
  }
}

main().catch((e) => {
  console.error('FAIL:', e.message);
  process.exit(1);
});
