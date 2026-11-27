#!/usr/bin/env node
/**
 * Compare a running frontend replica with an existing captured website baseline.
 * Screenshots are taken under the same default viewport/context configuration
 * as capture_reference.mjs. It does not claim fidelity based only on a metric.
 *
 * Usage: node compare_replica.mjs http://localhost:5173 ./reference ./comparison
 * Requires Node playwright. Optional: CHROMIUM_PATH=/usr/bin/chromium.
 * For overlays/heatmaps: Python Pillow installed, optional.
 */
import { chromium } from 'playwright';
import { readdir, mkdir, readFile, access, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';

const [rawUrl, rawRef, rawOut = './comparison'] = process.argv.slice(2);
if (!rawUrl || !rawRef) {
  console.error('Usage: node compare_replica.mjs <replica-url> <reference-directory> [output-directory]');
  process.exit(2);
}
let replicaUrl;
try {
  replicaUrl = new URL(rawUrl);
  if (!['http:', 'https:'].includes(replicaUrl.protocol)) throw new Error('Expected HTTP(S)');
} catch (err) {
  console.error(`Invalid replica URL: ${err.message}`);
  process.exit(2);
}
const refDir = path.resolve(rawRef);
const outDir = path.resolve(rawOut);
if ((await readdir(outDir).catch(e=>{if(e.code==='ENOENT')return []; throw e;})).length) { console.error('Use a fresh output directory; stale evidence is not comparable.'); process.exit(2); }
const originFile = path.join(refDir, 'page-info.json');
let referenceInfo;
try {
  referenceInfo = JSON.parse(await readFile(originFile, 'utf8'));
  if (!Array.isArray(referenceInfo) || !referenceInfo.length) throw new Error('Missing viewport entries');
} catch (err) {
  console.error(`Reference baseline missing or invalid: ${err.message}`);
  process.exit(2);
}
const visualDiff = path.join(path.dirname(fileURLToPath(import.meta.url)), 'visual_diff.py');
const exists = async file => { try { await access(file); return true; } catch { return false; } };
const report = [];
let referenceUsage = [];
try { referenceUsage = JSON.parse(await readFile(path.join(refDir, 'asset-usage.json'), 'utf8')); }
catch { console.warn('No asset-usage.json: content completeness must be checked manually.'); }
const normalizeText = text => String(text || '').replace(/\s+/g, ' ').trim();

await mkdir(outDir, { recursive: true });
const browser = await chromium.launch({ headless: true,
  ...(process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {}) });
try {
  for (const baseline of referenceInfo) {
    const vp = baseline.viewport;
    if (!vp?.name || !vp.width || !vp.height || baseline.error) {
      report.push({ viewport: vp?.name || '(unknown)', comparable: false, reason: 'Missing valid reference capture' });
      continue;
    }
    const context = await browser.newContext({
      viewport: { width: vp.width, height: vp.height }, deviceScaleFactor: 1,
      locale: 'pt-BR', colorScheme: 'light', reducedMotion: 'reduce',
    });
    const page = await context.newPage();
    const vpOut = path.join(outDir, vp.name);
    await mkdir(vpOut, { recursive: true });
    try {
      const nav = await page.goto(replicaUrl.href, { waitUntil: 'domcontentloaded', timeout: 30000 });
      if (!nav || nav.status() >= 400) throw new Error(`Replica navigation HTTP ${nav?.status() ?? 'unknown'}`);
      await page.waitForLoadState('networkidle', { timeout: 12000 }).catch(() => {});
      await page.evaluate(async () => {
        const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
        const step = Math.max(400, Math.floor(innerHeight * 0.75));
        for (let i = 0; i < 75; i++) {
          const bottom = Math.max(0, document.documentElement.scrollHeight - innerHeight);
          if (scrollY >= bottom) break;
          scrollTo(0, Math.min(bottom, scrollY + step));
          await delay(90);
        }
        scrollTo(0, 0);
        await document.fonts.ready;
        await Promise.all(Array.from(document.images).map(img => img.decode().catch(() => {})));
      });
      await page.waitForTimeout(550);
      const viewReport = { viewport: vp.name, captured: [], comparisons: [] };
      const original = referenceUsage.find(x => x.viewport?.name === vp.name);
      if (original?.controls_and_links?.length) {
        const texts = await page.evaluate(() => {
          const visible = el => {
            const s = getComputedStyle(el);
            return s.display !== 'none' && s.visibility !== 'hidden' && Number(s.opacity) !== 0 && el.getClientRects().length > 0;
          };
          return Array.from(document.querySelectorAll('a,button,input,select,textarea,h1,h2,h3'))
            .filter(visible).slice(0, 600).map(el =>
              String(el.innerText || el.value || el.getAttribute('aria-label') || '').replace(/\s+/g, ' ').trim().slice(0, 240)
            ).filter(Boolean);
        });
        const counts = values => {
          const map = new Map();
          for (const t of values) {
            const key = normalizeText(t);
            if (key) map.set(key, (map.get(key) || 0) + 1);
          }
          return map;
        };
        const expected = counts(original.controls_and_links.map(c => c.text));
        const observed = counts(texts);
        const missing = [];
        for (const [label, number] of expected.entries()) {
          const absent = Math.max(0, number - (observed.get(label) || 0));
          if (absent) missing.push({ text: label, missing_count: absent });
        }
        viewReport.content_coverage = {
          reference_visible_control_and_heading_count: [...expected.values()].reduce((a, b) => a + b, 0),
          replica_visible_control_and_heading_count: texts.length,
          missing_labels: missing.slice(0, 100),
          note: 'A heuristic inventory of visible links, controls and headings; inspect text, ordering, images and all states manually.',
        };
      } else {
        viewReport.content_coverage = { checked: false, reason: 'No reference text inventory available' };
      }
      for (const kind of ['fold', 'full']) {
        const referenceImage = path.join(refDir, vp.name, `${kind}.png`);
        if (!await exists(referenceImage)) {
          viewReport.comparisons.push({ kind, comparable: false, reason: 'Reference screenshot not found' });
          continue;
        }
        const replicaImage = path.join(vpOut, `${kind}.png`);
        try {
          await page.screenshot({ path: replicaImage, animations: 'disabled', fullPage: kind === 'full', timeout: 45000 });
          viewReport.captured.push(replicaImage);
        } catch (error) {
          viewReport.comparisons.push({ kind, comparable: false, reason: `Replica screenshot failed: ${error.message}` });
          continue;
        }
        const metricDir = path.join(vpOut, `${kind}-diff`);
        const result = spawnSync('python3', [visualDiff, referenceImage, replicaImage, '--out', metricDir], { encoding: 'utf8' });
        if (result.error || result.status === null) {
          viewReport.comparisons.push({ kind, comparable: false, reason: `Diff utility unavailable: ${result.error?.message || 'unknown error'}` });
          continue;
        }
        try {
          const details = JSON.parse(await readFile(path.join(metricDir, 'report.json'), 'utf8'));
          viewReport.comparisons.push({ kind, ...details });
        } catch {
          viewReport.comparisons.push({ kind, comparable: false, reason: (result.stderr || 'Diff failed').trim() });
        }
      }
      report.push(viewReport);
      console.log(`Compared ${vp.name} viewport`);
    } catch (error) {
      report.push({ viewport: vp.name, comparable: false, reason: error.message });
    } finally {
      await context.close();
    }
  }
} finally {
  await browser.close();
}
await writeFile(path.join(outDir, 'comparison-summary.json'), JSON.stringify({
  reference: refDir, replica: `${replicaUrl.origin}${replicaUrl.pathname}`,
  note: 'Image metrics are diagnostics, not a fidelity verdict. Inspect regions, routes, states and interactions.',
  viewports: report,
}, null, 2));
console.log(`Evidence saved to ${outDir}`);
const successful = report.flatMap(v => v.comparisons || []).filter(c => c.comparable).length;
if (!successful) {
  console.error('FAILED: no reference/replica screenshot pair was comparable. Do not claim visually verified fidelity.');
  process.exitCode = 1;
} else if (report.some(v => !v.comparisons || v.comparisons.length !== 2 || v.comparisons.some(c => !c.comparable))) {
  console.warn('PARTIAL: some screenshot pairs could not be compared; report their limitations.');
  process.exitCode = 1;
}
