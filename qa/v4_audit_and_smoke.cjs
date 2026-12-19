const path = require('path');
const fs = require('fs');
const { pathToFileURL } = require('url');
const { chromium } = require('../../strategic-research-os-demo/node_modules/playwright-core');

const CHROME_PATH = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const OFFLINE_HTML = path.resolve(__dirname, '../release/Strategic_Research_OS_v4_离线快照.html');
const OUT_DIR = path.join(__dirname, 'audit_v4');
fs.mkdirSync(OUT_DIR, { recursive: true });

const ARG = process.argv[2] || 'http://127.0.0.1:8799/';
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
    page.on('console', (m) => { if (m.type() === 'error') console.error('[browser console.error]', m.text()); });
    page.on('response', (res) => { if (res.status() >= 400) console.error('[browser HTTP]', res.status(), res.url()); });

    await page.goto(BASE_URL, { waitUntil: 'networkidle' });
    await page.waitForSelector('.overview-page .track-card', { timeout: 10000 });
    await page.waitForTimeout(300);

    // 1. Default Global Overview: 3 tracks + 6 cross-links + ZERO engineering jargon
    const ovCheck = await page.evaluate(() => {
      const txt = document.getElementById('app').textContent || '';
      const forbidden = ['SQLite', 'pgvector', 'Prompt', 'RRF', 'HLG v2.2', 'SRW-04', '当前 Demo', '533'];
      return {
        tracks: document.querySelectorAll('.track-card').length,
        xvals: document.querySelectorAll('.xval-card').length,
        noiseHits: forbidden.filter((w) => txt.includes(w)),
        overflowX: document.documentElement.scrollWidth - window.innerWidth,
      };
    });
    if (ovCheck.tracks < 3 || ovCheck.xvals !== 6 || ovCheck.noiseHits.length > 0 || ovCheck.overflowX > 2) {
      throw new Error('Overview audit failed: ' + JSON.stringify(ovCheck));
    }
    if (!IS_OFFLINE) await page.screenshot({ path: path.join(OUT_DIR, '01_global_overview.png') });

    // 2. Open Cross-Validation Drawer (xl-4 AI <-> AI4M) & check SVG zero CJK overflow
    await page.locator('[data-open-xval="xl-4"]').click();
    await page.waitForSelector('.drawer .svg-box svg', { timeout: 6000 });
    await page.waitForTimeout(250);
    const svgCheck = await page.evaluate(() => {
      const svg = document.querySelector('.drawer .svg-box svg');
      const rects = [...svg.querySelectorAll('g[data-pick-svg-node] rect')];
      let overflow = 0;
      for (const r of rects) {
        const t = r.parentElement.querySelector('text');
        if (t && t.getBBox().width > r.getBBox().width + 3) overflow++;
      }
      return { nodes: rects.length, edges: svg.querySelectorAll('g[data-pick-svg-rel]').length, overflow };
    });
    if (svgCheck.overflow > 0 || svgCheck.edges < 2) {
      throw new Error('Cross-val SVG check failed: ' + JSON.stringify(svgCheck));
    }
    if (!IS_OFFLINE) await page.screenshot({ path: path.join(OUT_DIR, '02_cross_val_xl4_ai4m.png') });
    await page.locator('[data-close-overlay]').first().click();

    // 3. Enter AI4M Track -> verify Accordion Focus + Conflicts + 5D Companies
    await page.locator('.track-card [data-enter-track="ai4m"]').click();
    await page.waitForSelector('.main-card .c-block', { timeout: 6000 });
    await page.waitForTimeout(250);
    const ai4mRail = await page.evaluate(() => ({
      stages: document.querySelectorAll('.tree-stage-btn').length,
      expandedChildren: document.querySelectorAll('.tree-child-btn').length,
      blocks: document.querySelectorAll('.main-card .c-block').length,
    }));
    if (ai4mRail.stages !== 5 || ai4mRail.expandedChildren < 2 || ai4mRail.blocks < 4) {
      throw new Error('AI4M accordion check failed: ' + JSON.stringify(ai4mRail));
    }
    if (!IS_OFFLINE) await page.screenshot({ path: path.join(OUT_DIR, '03_ai4m_workspace.png') });

    // 3b. Verify Infinite Nesting Sub-Page Jump (L1 -> L2 -> L3 Stopped Leaf) & Decision Button
    await page.locator('.subq-card [data-select-topic]').first().click();
    await page.waitForSelector('.nested-crumb-bar', { timeout: 4000 });
    await page.waitForTimeout(200);
    if (!IS_OFFLINE) await page.screenshot({ path: path.join(OUT_DIR, '18_v50_nested_subpage_l2.png') });
    await page.locator('.subq-card [data-select-topic]').first().click();
    await page.waitForSelector('.subq-stopped-box', { timeout: 4000 });
    await page.waitForTimeout(200);
    if (!IS_OFFLINE) await page.screenshot({ path: path.join(OUT_DIR, '19_v50_nested_l3_human_stopped.png') });
    // Open Decision Drawer & confirm a dynamic decision on L3 leaf!
    await page.locator('.decision-card [data-open-decision]').first().click();
    await page.waitForSelector('[data-submit-decision]', { timeout: 4000 });
    await page.waitForTimeout(150);
    if (!IS_OFFLINE) await page.screenshot({ path: path.join(OUT_DIR, '20_v50_decision_drawer.png') });
    await page.locator('[data-close-overlay]').first().click();
    // Jump back to L1 ai4m-1-1 via breadcrumb
    await page.locator('.nested-crumb-bar [data-select-topic="ai4m-1-1"]').click();
    await page.waitForTimeout(200);

    // 3c. Verify Panorama Question Tree Map (v5.1)
    await page.locator('[data-switch-subtab="treemap"]').first().click();
    await page.waitForSelector('.treemap-stage .treemap-node', { timeout: 4000 });
    await page.waitForTimeout(180);
    if (!IS_OFFLINE) await page.screenshot({ path: path.join(OUT_DIR, '21_v51_question_treemap.png') });

    // Switch to Conflicts & Hypotheses tab
    await page.locator('[data-switch-subtab="hypotheses"]').click();
    await page.waitForSelector('.conflict-card', { timeout: 4000 });
    if (!IS_OFFLINE) await page.screenshot({ path: path.join(OUT_DIR, '04_ai4m_conflicts.png') });

    // Switch to 5D Companies tab (v5.1 Four Niches + 5 Commercial Paths Filter) & open first company drawer
    await page.locator('[data-switch-subtab="companies"]').click();
    await page.waitForSelector('.niche-grid .niche-card', { timeout: 4000 });
    await page.waitForSelector('.company-card', { timeout: 4000 });
    if (!IS_OFFLINE) await page.screenshot({ path: path.join(OUT_DIR, '22_v51_ai4m_5paths_niches.png') });
    await page.locator('.company-card').first().click();
    await page.waitForSelector('.drawer .diff-grid', { timeout: 5000 });
    if (!IS_OFFLINE) await page.screenshot({ path: path.join(OUT_DIR, '05_ai4m_company_5d.png') });
    await page.locator('[data-close-overlay]').first().click();

    // 4. Open Conclusion Evidence Drawer -> Verify 3-tier swimlane + Cross-Org Matrix + "+1 Hop" expansion
    await page.locator('[data-switch-subtab="conclusions"]').click();
    await page.locator('[data-open-block-ev]').first().click();
    await page.waitForSelector('.drawer .org-matrix', { timeout: 6000 });
    await page.locator('[data-expand-ev-onehop]').click();
    await page.waitForTimeout(300);
    if (!IS_OFFLINE) await page.screenshot({ path: path.join(OUT_DIR, '10_v41_evidence_swimlane_matrix.png') });
    await page.locator('[data-close-overlay]').first().click();

    // 5. Open Full Corpus Explorer -> Verify 9,290 edges KPI + 26-Domain Heatmap + 3-tier backbone + Dual-Org Compare
    await page.locator('.topbar [data-open-corpus]').click();
    await page.waitForSelector('.drawer .domain-heatmap .dom-card', { timeout: 8000 });
    const corpusAudit = await page.evaluate(() => ({
      kpis: [...document.querySelectorAll('.kpi-box strong')].map((x) => x.textContent.trim()),
      domainCards: document.querySelectorAll('.domain-heatmap .dom-card').length,
      clusters: document.querySelectorAll('.cluster-card').length,
    }));
    if (corpusAudit.domainCards < 21 || !corpusAudit.kpis.some((k) => Number(k.replace(/[^\d]/g, '')) >= 17000)) {
      throw new Error('Full corpus HLG audit failed: ' + JSON.stringify(corpusAudit));
    }
    if (!IS_OFFLINE) await page.screenshot({ path: path.join(OUT_DIR, '11_v41_corpus_26domains_swimlane.png') });

    // Switch to Dual-Org Comparison tab
    await page.locator('[data-switch-corpus-tab="compare"]').click();
    await page.waitForSelector('[data-compare-orgs]', { timeout: 4000 });
    await page.click('[data-compare-orgs] button[type="submit"]');
    await page.waitForSelector('.drawer .diff-grid', { timeout: 6000 });
    if (!IS_OFFLINE) await page.screenshot({ path: path.join(OUT_DIR, '12_v41_dual_org_compare.png') });
    await page.locator('[data-close-overlay]').first().click();

    // 6. Open Agent Config Center Drawer
    await page.locator('.topbar [data-open-agent-config]').click();
    await page.waitForSelector('.drawer', { timeout: 4000 });
    await page.waitForTimeout(200);
    if (!IS_OFFLINE) await page.screenshot({ path: path.join(OUT_DIR, '13_v41_agent_config_center.png') });
    await page.locator('[data-close-overlay]').first().click();

    // 7. Open Change Alerts Inbox Drawer (Diff Approval + Silent Filter Logs)
    await page.locator('.topbar [data-open-inbox]').click();
    await page.waitForSelector('.drawer .diff-grid', { timeout: 5000 });
    if (!IS_OFFLINE) await page.screenshot({ path: path.join(OUT_DIR, '06_inbox_diff_approval.png') });
    await page.locator('[data-close-overlay]').first().click();

    // 5. Live-only interactive tests: Strategic Copilot, Intake Latent Connection & Rebuttal Drawer
    if (!IS_OFFLINE) {
      // 5a. Strategic Copilot Q&A (Real DeepSeek!)
      await page.locator('[data-go-overview]').first().click();
      await page.waitForSelector('[data-open-copilot]', { timeout: 6000 });
      await page.locator('[data-open-copilot]').click();
      await page.waitForSelector('[data-submit-copilot]', { timeout: 4000 });
      await page.locator('[data-quick-ask="0"]').click();
      await page.waitForSelector('.drawer .latent-box', { timeout: 60000 });
      await page.waitForTimeout(250);
      await page.screenshot({ path: path.join(OUT_DIR, '14_v42_strategic_copilot.png') });
      await page.locator('[data-close-overlay]').first().click();

      // Re-enter AI4M for Intake & Rebuttal tests
      await page.locator('.track-card [data-enter-track="ai4m"]').click();
      await page.waitForSelector('.main-card .c-block', { timeout: 6000 });

      await page.locator('[data-open-intake]').click();
      await page.locator('[data-switch-intake-tab="text"]').click();
      await page.waitForSelector('[data-submit-intake]', { timeout: 4000 });
      await page.fill('[data-submit-intake] input[name="title"]', '某传统精密制造通过中试平台绑定大客户案例');
      await page.fill('[data-submit-intake] textarea[name="text"]', '该企业通过共担中试成本与产线认证良率爬坡绑定下游 OEM 客户，解决从小试到量产鸿沟。');
      await page.click('[data-submit-intake] button[type="submit"]');
      await page.waitForSelector('.latent-box', { timeout: 60000 });
      await page.screenshot({ path: path.join(OUT_DIR, '07_intake_latent_connection.png') });
      await page.locator('[data-close-overlay]').first().click();

      // Switch back to conclusions tab and open Rebuttal drawer
      await page.locator('[data-switch-subtab="conclusions"]').click();
      await page.locator('[data-open-rebuttal]').first().click();
      await page.waitForSelector('[data-submit-rebuttal]', { timeout: 4000 });
      await page.fill('[data-submit-rebuttal] textarea[name="user_argument"]', '我认为这个判断肯定完全错了，一定没问题。');
      await page.click('[data-submit-rebuttal] button[type="submit"]');
      await page.waitForSelector('.drawer .diff-grid', { timeout: 60000 });
      await page.screenshot({ path: path.join(OUT_DIR, '08_rebuttal_reanalysis.png') });
      await page.locator('[data-close-overlay]').first().click();
    }

    // 6. Mobile 390px zero horizontal overflow audit
    const mobCtx = await browser.newContext({ viewport: { width: 390, height: 844 } });
    const mobPage = await mobCtx.newPage();
    mobPage.on('pageerror', (e) => errors.push('mob pageerror: ' + e.message));
    await mobPage.goto(BASE_URL, { waitUntil: 'networkidle' });
    await mobPage.waitForSelector('.overview-page .track-card', { timeout: 8000 });
    await mobPage.waitForTimeout(250);
    const mobOv = await mobPage.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    if (mobOv > 2) throw new Error('Mobile horizontal overflow: ' + mobOv);
    if (!IS_OFFLINE) await mobPage.screenshot({ path: path.join(OUT_DIR, '09_mobile_390_overview.png') });

    if (errors.length) throw new Error('Runtime JS errors: ' + errors.join('; '));
    console.log(`PASS (${IS_OFFLINE ? 'OFFLINE' : 'LIVE'}):`, JSON.stringify({ ovCheck, svgCheck, ai4mRail, mobOv }));
  } finally {
    await browser.close();
  }
}

main().catch((e) => {
  console.error('FAIL:', e.message);
  process.exit(1);
});
