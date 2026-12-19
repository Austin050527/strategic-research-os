const path = require('path');
const fs = require('fs');
const { pathToFileURL } = require('url');
const { chromium } = require('../../strategic-research-os-demo/node_modules/playwright-core');

const CHROME_PATH = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const OFFLINE_HTML = path.resolve(__dirname, '../release/Strategic_Research_OS_v4_离线快照.html');
const OUT_DIR = path.join(__dirname, 'audit_v4');
fs.mkdirSync(OUT_DIR, { recursive: true });

const ARG = process.argv[2] || 'http://127.0.0.1:8808/';
const IS_OFFLINE = ARG === '--offline';
const BASE_URL = IS_OFFLINE ? pathToFileURL(OFFLINE_HTML).href : ARG;

async function main() {
  const browser = await chromium.launch({
    executablePath: CHROME_PATH,
    headless: true,
    args: ['--no-proxy-server', '--disable-gpu'],
  });
  const errors = [];
  const createdTrackIds = [];
  try {
    const ctx = await browser.newContext({ viewport: { width: 1440, height: 920 } });
    const page = await ctx.newPage();
    page.on('pageerror', (e) => errors.push('pageerror: ' + e.message));
    page.on('console', (m) => { if (m.type() === 'error') errors.push('console.error: ' + m.text()); });

    await page.goto(BASE_URL, { waitUntil: 'networkidle' });
    await page.waitForSelector('.overview-page .track-card', { timeout: 10000 });

    // =========================================================================
    // ENTRY 1A: Home "+ 创建新研究问题" -> Question Mode Deep Research + 5-Step Pipeline
    // =========================================================================
    await page.locator('[data-open-new-track]').first().click();
    await page.waitForSelector('form[data-submit-new-track]', { timeout: 5000 });
    await page.fill('form[data-submit-new-track] input[name="name"]', '低空物流商业化');
    await page.fill('form[data-submit-new-track] textarea[name="question"]', '低空无人机物流何时在城配与偏远地区算平单票 ROI？');
    await page.click('form[data-submit-new-track] button[type="submit"]');
    await page.waitForSelector('.dr-done-banner', { timeout: 90000 });

    const pipeAudit1 = await page.evaluate(() => ({
      doneSteps: document.querySelectorAll('.dr-pipeline-box .dr-step-item.is-done').length,
      bannerText: document.querySelector('.dr-done-banner')?.textContent || '',
      jumpAttr: document.querySelector('[data-jump-deep-track]')?.getAttribute('data-jump-deep-track') || '',
    }));
    if (pipeAudit1.doneSteps !== 5 || !pipeAudit1.jumpAttr) {
      throw new Error('Entry 1A pipeline audit failed: ' + JSON.stringify(pipeAudit1));
    }
    const tid1 = pipeAudit1.jumpAttr.split('|')[0];
    createdTrackIds.push(tid1);
    if (!IS_OFFLINE) await page.screenshot({ path: path.join(OUT_DIR, '27_v55_deep_research_5step_pipeline.png') });

    // Enter new track -> verify 3 stages, 4 blocks per topic, real HLG evidence chips, L2 nested child, conflicts & proposals
    await page.locator('[data-jump-deep-track]').first().click();
    await page.waitForSelector('.main-card .c-block', { timeout: 8000 });
    await page.waitForTimeout(250);

    const wsAudit = await page.evaluate(() => ({
      stages: document.querySelectorAll('.tree-stage-btn').length,
      blocks: document.querySelectorAll('.main-card .c-block').length,
      evChips: document.querySelectorAll('.main-card [data-open-block-ev]').length,
      subqCards: document.querySelectorAll('.subq-card').length,
      hasTraceTab: Boolean(document.querySelector('[data-switch-subtab="trace"]')),
    }));
    if (wsAudit.stages !== 3 || wsAudit.blocks < 4 || wsAudit.evChips < 4 || wsAudit.subqCards < 1 || !wsAudit.hasTraceTab) {
      throw new Error('Entry 1A workspace audit failed: ' + JSON.stringify(wsAudit));
    }

    // Verify Hypotheses & Conflicts tab has H_A/H_B & >=2 conflicts
    await page.locator('[data-switch-subtab="hypotheses"]').click();
    await page.waitForSelector('.conflict-card', { timeout: 5000 });
    const hypAudit = await page.evaluate(() => ({
      hyps: document.querySelectorAll('.hyp-card').length,
      conflicts: document.querySelectorAll('.conflict-card').length,
    }));
    if (hypAudit.hyps < 2 || hypAudit.conflicts < 2) {
      throw new Error('Entry 1A hyp/conflict audit failed: ' + JSON.stringify(hypAudit));
    }

    // Verify Graph & Proposals tab has SVG + >=2 proposals
    await page.locator('[data-switch-subtab="graph"]').click();
    await page.waitForSelector('.svg-box svg', { timeout: 5000 });
    const graphAudit = await page.evaluate(() => ({
      proposals: document.querySelectorAll('[data-open-decision*="|proposal|"]').length,
    }));
    if (graphAudit.proposals < 2) {
      throw new Error('Entry 1A proposals audit failed: ' + JSON.stringify(graphAudit));
    }

    // Open Permanent "论证过程与 HLG 溯源" tab & test "继续深化"
    await page.locator('[data-switch-subtab="trace"]').first().click();
    await page.waitForSelector('.dr-hlg-card', { timeout: 5000 });
    const traceAudit = await page.evaluate(() => ({
      hlgCards: document.querySelectorAll('.dr-hlg-card').length,
      steps: document.querySelectorAll('.dr-round-card .dr-step-item').length,
      hasDeepenForm: Boolean(document.querySelector('form[data-submit-deepen-track]')),
    }));
    if (traceAudit.hlgCards < 8 || traceAudit.hlgCards > 15 || traceAudit.steps !== 5 || !traceAudit.hasDeepenForm) {
      throw new Error('Trace tab audit failed: ' + JSON.stringify(traceAudit));
    }
    if (!IS_OFFLINE) await page.screenshot({ path: path.join(OUT_DIR, '28_v55_research_trace_and_deepen.png') });

    // Execute Continue Deepening!
    await page.fill('form[data-submit-deepen-track] input[name="focus_hint"]', '适航审定与空域审批壁垒');
    await page.fill('form[data-submit-deepen-track] textarea[name="paste_doc_text"]', '多地试点显示空域协调与起降场审批耗时占低空物流上线周期的 65% 以上，且单票保险与运维折旧决定了盈亏平衡点。');
    await page.click('form[data-submit-deepen-track] button[type="submit"]');
    await page.waitForFunction(() => document.querySelectorAll('.dr-round-card').length >= 2, null, { timeout: 90000 });
    const afterDeepen = await page.evaluate(() => ({
      rounds: document.querySelectorAll('.dr-round-card').length,
      stages: document.querySelectorAll('.tree-stage-btn').length,
    }));
    if (afterDeepen.rounds < 2 || afterDeepen.stages !== 4) {
      throw new Error('Continue deepening audit failed: ' + JSON.stringify(afterDeepen));
    }

    // =========================================================================
    // ENTRY 1B: Home "+ 创建新研究问题" -> Document-Only Auto-Question Mode
    // =========================================================================
    await page.locator('[data-go-overview]').first().click();
    await page.waitForSelector('.overview-page .track-card', { timeout: 8000 });
    await page.locator('[data-open-new-track]').first().click();
    await page.waitForSelector('[data-switch-nt-mode="document"]', { timeout: 5000 });
    await page.locator('[data-switch-nt-mode="document"]').click();
    await page.waitForSelector('[data-nt-load-sample="1"]', { timeout: 5000 });
    await page.locator('[data-nt-load-sample="1"]').click(); // Studio 三本账 sample with MOIC/DPI flag!
    await page.waitForSelector('.s2-queue-item', { timeout: 5000 });
    await page.click('form[data-submit-new-track] button[type="submit"]');
    await page.waitForSelector('.dr-done-banner', { timeout: 90000 });
    const tid2 = (await page.locator('[data-jump-deep-track]').first().getAttribute('data-jump-deep-track')).split('|')[0];
    createdTrackIds.push(tid2);
    await page.locator('[data-close-overlay]').first().click();

    // =========================================================================
    // ENTRY 2: HLG Stage 2 Studio -> One-Click Generate New Research Track
    // =========================================================================
    await page.locator('[data-open-stage2-studio]').click();
    await page.waitForSelector('[data-s2-subtab="builder"]', { timeout: 8000 });
    await page.locator('[data-s2-subtab="builder"]').click();
    await page.waitForSelector('[data-s2-load-and-run-demo]', { timeout: 5000 });
    await page.locator('[data-s2-load-and-run-demo]').click();
    await page.waitForSelector('[data-s2-to-deep-track]', { timeout: 90000 });
    await page.locator('[data-s2-to-deep-track]').first().click();
    await page.waitForSelector('.dr-done-banner', { timeout: 90000 });
    const tid3 = (await page.locator('[data-jump-deep-track]').first().getAttribute('data-jump-deep-track')).split('|')[0];
    createdTrackIds.push(tid3);
    await page.locator('[data-close-overlay]').first().click();

    // =========================================================================
    // ENTRY 3A & 3B: Topbar "+ 投入 / 问参谋" -> Direct Track + Post-Intake Result -> New Track
    // =========================================================================
    await page.locator('.topbar [data-open-intake]').click();
    await page.waitForSelector('[data-switch-intake-tab="text"]', { timeout: 5000 });
    await page.locator('[data-switch-intake-tab="text"]').click();
    await page.fill('form[data-submit-intake] input[name="title"]', '工业冷却液无PFAS替代政策窗口');
    await page.fill('form[data-submit-intake] textarea[name="text"]', '欧盟强制法规推进数据中心无 PFAS 浸没式冷却液替代，测试认证周期仅 9 个月，且毛利率维持在 52% 以上，倒逼算力集群加速切换新配方材料。');
    await page.locator('[data-intake-to-new-track]').click();
    await page.waitForSelector('.dr-done-banner', { timeout: 90000 });
    const tid4 = (await page.locator('[data-jump-deep-track]').first().getAttribute('data-jump-deep-track')).split('|')[0];
    createdTrackIds.push(tid4);
    await page.locator('[data-close-overlay]').first().click();

    // Entry 3B: Submit Intake first, THEN click data-intake-result-to-track
    await page.locator('.topbar [data-open-intake]').click();
    await page.waitForSelector('[data-switch-intake-tab="text"]', { timeout: 5000 });
    await page.locator('[data-switch-intake-tab="text"]').click();
    await page.fill('form[data-submit-intake] input[name="title"]', '钙钛矿叠层组件湿热衰减测试报告');
    await page.fill('form[data-submit-intake] textarea[name="text"]', '实测 N=24 组钙钛矿/晶硅叠层组件在 85°C/85%RH 湿热老化 1000 小时后功率衰减 9.4%，封装水氧阻隔膜成本占组件 BOM 的 14%，成为量产可靠性核心卡点。');
    await page.click('form[data-submit-intake] button[type="submit"]');
    await page.waitForSelector('[data-intake-result-to-track]', { timeout: 60000 });
    await page.locator('[data-intake-result-to-track]').click();
    await page.waitForSelector('.dr-done-banner', { timeout: 90000 });
    const tid5 = (await page.locator('[data-jump-deep-track]').first().getAttribute('data-jump-deep-track')).split('|')[0];
    createdTrackIds.push(tid5);
    await page.locator('[data-close-overlay]').first().click();

    // =========================================================================
    // BINARY .DOCX FILE UPLOAD CHECK (Live FastAPI parses cleanly; Offline rejects cleanly without garbage)
    // =========================================================================
    const sampleDocx = path.resolve(__dirname, '../release/Strategic_Research_OS_v4_战略研究简报.docx');
    if (fs.existsSync(sampleDocx)) {
      await page.locator('.topbar [data-go-overview]').first().click();
      await page.waitForSelector('[data-open-new-track]', { timeout: 8000 });
      await page.locator('[data-open-new-track]').first().click();
      await page.waitForSelector('#sros-nt-file-input', { state: 'attached', timeout: 5000 });
      await page.fill('form[data-submit-new-track] input[name="name"]', '保留草稿测试');
      await page.setInputFiles('#sros-nt-file-input', sampleDocx);
      await page.waitForTimeout(800);
      const upAudit = await page.evaluate(() => ({
        queueCount: document.querySelectorAll('.s2-queue-item').length,
        draftKept: document.querySelector('form[data-submit-new-track] input[name="name"]')?.value || '',
        toastText: document.getElementById('toast-root')?.textContent || '',
      }));
      if (upAudit.queueCount !== 1 || upAudit.draftKept !== '保留草稿测试') {
        throw new Error((IS_OFFLINE ? 'Offline' : 'Live') + ' DOCX upload + draft preservation failed: ' + JSON.stringify(upAudit));
      }
      await page.locator('[data-close-overlay]').first().click();
    }

    // =========================================================================
    // OFFLINE BYOK BROWSER-DIRECT DEEPSEEK VERIFICATION (Intercepted Mock Endpoint)
    // =========================================================================
    let byokCalled = 0;
    if (IS_OFFLINE) {
      await page.route('https://api.deepseek.com/v1/chat/completions', async (route) => {
        byokCalled++;
        const post = route.request().postData() || '';
        const isInf = post.includes('HLG') && post.includes('推理补全');
        const mockContent = isInf
          ? JSON.stringify({ edges: [
              { source_cn: 'BYOK固态界面阻抗', source_layer: 'T1', target_cn: 'BYOK量产良率', target_layer: 'T2', relation_type: 'Challenges', explanation_cn: '【模型推断·待补一手数据】固固界面阻抗制约快充循环寿命', rationale_tau: { mechanism: '界面接触退化', preconditions: '模型推断待补一手数据', invalidation_trigger: '等静压工艺突破' } },
              { source_cn: 'BYOK干法电极降本', source_layer: 'T1', target_cn: 'BYOK单位经济', target_layer: 'T2', relation_type: 'Validates', explanation_cn: '【模型推断·待补一手数据】干法工艺节省溶剂烘干能耗', rationale_tau: { mechanism: '省去涂布烘干线', preconditions: '模型推断待补一手数据', invalidation_trigger: '良率不足抵消能耗节省' } },
            ] })
          : JSON.stringify({
              short_verdict: 'BYOK真推演结论：固态电池需先过界面阻抗与干法良率双关',
              decision_line: '战略待决：优先卡位电解质材料还是干法设备？',
              stop_condition: '停止条件：12 个月内界面阻抗未降至 50 Ohm·cm2 以下则暂缓',
              stages: [
                { label: '物理界面瓶颈', question: '界面阻抗如何突破？', short_verdict: '固固接触退化是首要技术墙' },
                { label: '产线成本账本', question: '干法工艺能否算平毛利？', short_verdict: '良率超过 85% 才具经济性' },
                { label: '红军止损拍板', question: '最可能失败在哪一步？', short_verdict: '警惕长车规认证耗干现金流' },
              ],
              topics: [
                { code: '1.1', title: 'BYOK界面阻抗如何影响循环寿命？', short_verdict: '界面阻抗决定快充与衰减曲线', v_hl: 'BYOK核心结论：界面阻抗是核心瓶颈', m_hl: '固固接触应力机制', c_hl: '压力封装增加模组重量', b_hl: '仅限硫化物体系', gap_note: '待补车规级第三方盲测数据', ha: '正方：等静压可解', hb: '反方：产线良率难达标', rel_ids: [] },
                { code: '1.1.1', title: 'BYOK首客短验证切口在哪个细分场景？', short_verdict: '无人机与消费电子先行于动力电池', v_hl: '消费/低空短验证切口先起量', m_hl: '容忍较高单价且认证周期短', c_hl: '规模天花板小于乘用车', b_hl: '需控制电芯良品率', gap_note: '待补 2 家消费电子客户实测', ha: '正方：12 个月内出货', hb: '反方：大厂自研挤压', rel_ids: [] },
              ],
              conflicts: [{ title: 'BYOK分歧：硫化物 vs 氧化物路线之争', camp_a: '硫化物离子电导率高', camp_b: '氧化物空气稳定性强', root_cause: '工艺成熟度与性能上限权衡' }],
              proposals: [{ title: 'BYOK提案1：启动90天固态电解质盲测', verdict: '小步验证', summary: '先测第三方扣电循环', fatal_risk: '空气暴露失效' }],
            });
        await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ choices: [{ message: { content: mockContent } }] }) });
      });

      await page.evaluate(() => {
        localStorage.setItem('sros_v42_browser_llm', JSON.stringify({ api_base: 'https://api.deepseek.com/v1', api_key: 'sk-mock-byok-test', model_heavy: 'deepseek-chat', model_light: 'deepseek-chat' }));
      });
      await page.locator('[data-open-new-track]').first().click();
      await page.waitForSelector('form[data-submit-new-track]', { timeout: 5000 });
      await page.fill('form[data-submit-new-track] input[name="name"]', 'BYOK固态电池');
      await page.fill('form[data-submit-new-track] textarea[name="question"]', '全固态电池何时跨越量产良率拐点？');
      await page.click('form[data-submit-new-track] button[type="submit"]');
      await page.waitForSelector('.dr-done-banner', { timeout: 20000 });
      const byokTid = (await page.locator('[data-jump-deep-track]').first().getAttribute('data-jump-deep-track')).split('|')[0];
      createdTrackIds.push(byokTid);
      await page.locator('[data-jump-deep-track]').first().click();
      await page.waitForSelector('.main-card .c-block', { timeout: 8000 });
      const byokTxt = await page.locator('.main-card').textContent();
      if (byokCalled < 2 || !byokTxt.includes('BYOK核心结论')) {
        throw new Error(`Offline BYOK verification failed: calls=${byokCalled}, hasVerdict=${byokTxt.includes('BYOK核心结论')}`);
      }
      await page.evaluate(() => localStorage.removeItem('sros_v42_browser_llm'));
    }

    // Clean up all test-created custom tracks so DB & offline localStorage stay spotless!
    await page.locator('.topbar [data-go-overview]').first().click();
    await page.waitForSelector('.overview-page .track-card', { timeout: 8000 });
    page.on('dialog', (d) => d.accept());
    for (const ctid of createdTrackIds) {
      const btn = page.locator(`[data-delete-custom-track="${ctid}"]`);
      if (await btn.count()) {
        await btn.first().click();
        await page.waitForTimeout(300);
      }
    }

    if (IS_OFFLINE) {
      const cleanState = await page.evaluate(() => {
        const s = JSON.parse(localStorage.getItem('sros_v41_offline_state') || '{}');
        return {
          tracks: (s.custom_tracks || []).length,
          rels: (s.custom_rels || []).length,
          docs: Object.keys(s.custom_docs || {}).length,
          deepened: Object.keys(s.deepened_tracks || {}).length,
        };
      });
      if (cleanState.tracks !== 0 || cleanState.rels !== 0 || cleanState.docs !== 0 || cleanState.deepened !== 0) {
        throw new Error('Offline deleteCustomTrack left orphaned localStorage state: ' + JSON.stringify(cleanState));
      }
    }

    if (errors.length) {
      throw new Error('Console/page errors detected: ' + errors.join(' | '));
    }
    console.log(JSON.stringify({
      ok: true,
      mode: IS_OFFLINE ? 'offline_snapshot' : 'live_fastapi',
      entries_verified: ['entry1a_question', 'entry1b_doc_auto_question', 'entry2_stage2_bundle', 'entry3a_intake_to_track', 'entry3b_intake_result_to_track', 'continue_deepen', IS_OFFLINE ? 'offline_docx_guard_and_byok_and_clean_storage' : 'live_docx_upload_and_draft_keep'],
      byok_calls: byokCalled,
      created_and_cleaned: createdTrackIds.length,
    }));
  } finally {
    await browser.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
