#!/usr/bin/env node
/**
 * Capture an inspectable website reference, local copies of loaded image/font
 * resources and an asset-to-element usage inventory. Source material is untrusted.
 *
 * Usage: node capture_reference.mjs https://example.org ./reference
 * Prerequisite: npm install --no-save playwright; npx playwright install chromium
 * Optional: CHROMIUM_PATH=/usr/bin/chromium for an existing browser binary.
 *
 * IMPORTANT: Downloading resources does not grant rights to reuse them.
 * No authentication, access-control bypass, hidden APIs, or backend replication.
 */
import { chromium } from 'playwright';
import { createHash } from 'node:crypto';
import { readdir, mkdir, writeFile } from 'node:fs/promises';
import path from 'node:path';

const [rawUrl, rawOut = './reference'] = process.argv.slice(2);
if (!rawUrl) {
  console.error('Usage: node capture_reference.mjs <http(s)-url> [output-directory]');
  process.exit(2);
}
let inputUrl;
try {
  inputUrl = new URL(rawUrl);
  if (!['https:', 'http:'].includes(inputUrl.protocol)) throw new Error('Only HTTP(S) URLs are supported');
} catch (err) {
  console.error(`Invalid URL: ${err.message}`);
  process.exit(2);
}

const output = path.resolve(rawOut);
if ((await readdir(output).catch(e=>{if(e.code==='ENOENT')return []; throw e;})).length) { console.error('Use a fresh output directory; stale evidence is not comparable.'); process.exit(2); }
const maxAssetBytes = 16 * 1024 * 1024;
const maxUniqueAssets = 500;
const maxInlineSvg = 120;
const viewports = [
  { name: 'desktop', width: 1440, height: 900 },
  { name: 'mobile', width: 390, height: 844 },
];
const mimeExtension = {
  'image/jpeg': '.jpg', 'image/png': '.png', 'image/webp': '.webp',
  'image/avif': '.avif', 'image/gif': '.gif', 'image/svg+xml': '.svg',
  'image/x-icon': '.ico', 'image/vnd.microsoft.icon': '.ico',
  'font/woff2': '.woff2', 'font/woff': '.woff', 'font/ttf': '.ttf',
  'font/otf': '.otf', 'application/font-woff': '.woff',
  'application/font-woff2': '.woff2', 'application/x-font-woff': '.woff',
};

const safeUrl = raw => {
  try {
    const u = new URL(raw);
    // Do not write query strings or fragments: signed URLs can contain secrets.
    return ['http:', 'https:'].includes(u.protocol) ? `${u.origin}${u.pathname}` : null;
  } catch { return null; }
};
const allResources = new Map();
const assetByHash = new Map();
const inlineByHash = new Map();
const pageInfo = [];
const usageByViewport = [];
const pending = new Set();
await mkdir(path.join(output, 'assets', 'inline-svg'), { recursive: true });

const executablePath = process.env.CHROMIUM_PATH || undefined;
const browser = await chromium.launch({ headless: true, ...(executablePath ? { executablePath } : {}) });
try {
  for (const vp of viewports) {
    const context = await browser.newContext({
      viewport: { width: vp.width, height: vp.height }, deviceScaleFactor: 1,
      locale: 'pt-BR', colorScheme: 'light', reducedMotion: 'reduce',
    });
    const page = await context.newPage();
    page.on('response', response => {
      const job = (async () => {
        if (response.status() !== 200) return;
        const resourceUrl = safeUrl(response.url());
        const resourceKey = createHash('sha256').update(response.url().split('#')[0]).digest('hex');
        if (!resourceUrl) return;
        const mime = (response.headers()['content-type'] || '').split(';')[0].trim().toLowerCase();
        const urlExtension = path.extname(new URL(response.url()).pathname).toLowerCase();
        // Some servers send SVG/icon assets as application/octet-stream.
        let ext = mimeExtension[mime];
        if (!ext && ['.svg', '.png', '.jpg', '.jpeg', '.webp', '.avif', '.gif', '.ico', '.woff', '.woff2', '.ttf', '.otf'].includes(urlExtension)) {
          ext = urlExtension === '.jpeg' ? '.jpg' : urlExtension;
        }
        if (!ext || assetByHash.size >= maxUniqueAssets) return;
        const announcedLength = Number(response.headers()['content-length'] || 0);
        if (announcedLength > maxAssetBytes) return;
        let bytes;
        try { bytes = await response.body(); } catch { return; }
        if (!bytes.length || bytes.length > maxAssetBytes) return;
        // Do not accidentally save HTML error pages or JS as SVG/images.
        if (bytes.subarray(0, 80).toString('utf8').trimStart().startsWith('<!DOCTYPE html')) return;
        const hash = createHash('sha256').update(bytes).digest('hex');
        if (!assetByHash.has(hash)) {
          const filename = `${hash.slice(0, 20)}${ext}`;
          await writeFile(path.join(output, 'assets', filename), bytes);
          assetByHash.set(hash, {
            local_path: `assets/${filename}`, mime_type: mime || '(inferred from extension)',
            bytes: bytes.length, sha256: hash, rights_status: 'unverified — confirm reuse permission',
            source_urls_no_query: [],
          });
        }
        const record = assetByHash.get(hash);
        if (!record.source_urls_no_query.includes(resourceUrl)) record.source_urls_no_query.push(resourceUrl);
        allResources.set(`${vp.name}:${resourceKey}`, record.local_path);
      })().catch(err => console.warn(`Asset not captured: ${err.message}`));
      pending.add(job);
      job.finally(() => pending.delete(job));
    });

    try {
      const nav = await page.goto(inputUrl.href, { waitUntil: 'domcontentloaded', timeout: 30000 });
      if (!nav || nav.status() >= 400) throw new Error(`Reference navigation HTTP ${nav?.status() ?? 'unknown'}`);
      await page.waitForLoadState('networkidle', { timeout: 12000 }).catch(() => {});
      // Trigger lazy-loaders without changing the final screenshot scroll position.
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
      });
      await page.evaluate(async () => {
        await document.fonts.ready;
        await Promise.all(Array.from(document.images).map(x => x.decode().catch(() => {})));
      }).catch(() => {});
      await page.waitForTimeout(550);

      const dir = path.join(output, vp.name);
      await mkdir(dir, { recursive: true });
      await page.screenshot({ path: path.join(dir, 'fold.png'), animations: 'disabled' });
      let fullScreenshot = true;
      try {
        await page.screenshot({ path: path.join(dir, 'full.png'), fullPage: true, animations: 'disabled', timeout: 45000 });
      } catch (error) {
        fullScreenshot = false;
        console.warn(`${vp.name}: full-page capture unavailable: ${error.message}`);
      }

      // DOM inventory catches inline SVGs, CSS images, <picture>, missing icons,
      // fonts and text; network-only capture misses the relationship to layout.
      const inspection = await page.evaluate(() => {
        const compact = text => String(text || '').replace(/\s+/g, ' ').trim().slice(0, 240);
        const safeLink = raw => {
          if (!raw) return null;
          try {
            const parsed = new URL(raw, document.baseURI);
            return ['https:', 'http:'].includes(parsed.protocol)
              ? parsed.href : parsed.protocol === 'data:' ? '[embedded data URI]' : '[non-http asset]';
          } catch { return '[unresolved URL]'; }
        };
        const rect = el => {
          const r = el.getBoundingClientRect();
          return { x: Math.round(r.left + scrollX), y: Math.round(r.top + scrollY),
            width: Math.round(r.width), height: Math.round(r.height) };
        };
        const selector = el => {
          if (el.id) return `${el.tagName.toLowerCase()}#${el.id.slice(0, 80)}`;
          const classes = Array.from(el.classList || []).slice(0, 3).map(s => s.slice(0, 40));
          return `${el.tagName.toLowerCase()}${classes.map(c => `.${c}`).join('')}`;
        };
        const visible = el => {
          const s = getComputedStyle(el);
          return s.display !== 'none' && s.visibility !== 'hidden' && Number(s.opacity) !== 0
            && el.getClientRects().length > 0;
        };
        const assets = [];
        const inlineSvgs = [];
        const all = Array.from(document.querySelectorAll('*')).slice(0, 12000);
        for (const el of all) {
          if (!visible(el)) continue;
          const s = getComputedStyle(el);
          const urls = [];
          if (el.tagName === 'IMG') {
            urls.push({ kind: 'img', url: safeLink(el.currentSrc || el.src),
              natural_width: el.naturalWidth, natural_height: el.naturalHeight,
              alt: el.alt || '', srcset: Boolean(el.srcset || el.closest('picture')) });
          }
          if (el.tagName === 'VIDEO' && el.poster) urls.push({ kind: 'video-poster', url: safeLink(el.poster) });
          if (el.tagName === 'SOURCE' && el.srcset) urls.push({ kind: 'picture/source', url: safeLink(el.src || el.srcset.split(',')[0].trim().split(/\s+/)[0]) });
          for (const [kind, value] of [
            ['background-image', s.backgroundImage], ['mask-image', s.maskImage],
            ['border-image', s.borderImageSource],
          ]) {
            if (value && value !== 'none') {
              const matches = [...value.matchAll(/url\((['"]?)(.*?)\1\)/g)];
              if (matches.length) for (const m of matches) urls.push({ kind, url: safeLink(m[2]) });
              else if (value.includes('image-set(')) urls.push({ kind, url: '[image-set not resolved]' });
            }
          }
          if (urls.length && assets.length < 600) assets.push({ element: selector(el), bounds: rect(el),
            font_family: s.fontFamily, object_fit: s.objectFit, object_position: s.objectPosition, urls });
          if (el.tagName.toLowerCase() === 'svg' && inlineSvgs.length < 120) {
            // Do not execute or import this markup automatically. It is only evidence.
            inlineSvgs.push({ element: selector(el), bounds: rect(el),
              aria_label: el.getAttribute('aria-label') || '', markup: el.outerHTML.slice(0, 120000) });
          }
        }
        const content = Array.from(document.querySelectorAll('a,button,input,select,textarea,h1,h2,h3'))
          .filter(visible).slice(0, 600).map(el => ({ element: selector(el),
            role: el.tagName.toLowerCase(), text: compact(el.innerText || el.value || el.getAttribute('aria-label') || ''),
            href: el.tagName === 'A' ? safeLink(el.href) : undefined, bounds: rect(el) }));
        const headings = content.filter(x => /^h[123]$/.test(x.role));
        const fonts = Array.from(document.fonts).slice(0, 100).map(f => ({ family: f.family, style: f.style, weight: f.weight, status: f.status }));
        const icons = Array.from(document.querySelectorAll('link[rel*="icon"]')).map(el => ({ rel: el.rel, url: safeLink(el.href) }));
        return { title: document.title, page_height: document.documentElement.scrollHeight,
          headings, controls_and_links: content, used_assets: assets, inline_svg: inlineSvgs,
          fonts, icons, svg_count: document.querySelectorAll('svg').length,
          image_count: document.querySelectorAll('img').length };
      });
      const inlineSvgRecords = [];
      for (const svg of inspection.inline_svg) {
        const hash = createHash('sha256').update(svg.markup).digest('hex');
        if (!inlineByHash.has(hash) && inlineByHash.size < maxInlineSvg) {
          const filename = `inline-${hash.slice(0, 20)}.svg.txt`;
          // Raw SVG evidence is deliberately .txt; inspect/sanitize before reuse.
          await writeFile(path.join(output, 'assets', 'inline-svg', filename), svg.markup);
          inlineByHash.set(hash, `assets/inline-svg/${filename}`);
        }
        inlineSvgRecords.push({ ...svg, markup: undefined,
          evidence_file: inlineByHash.get(hash) || null, rights_status: 'unverified — inspect and sanitize before reuse' });
      }
      const usage = inspection.used_assets.map(entry => ({ ...entry, urls: entry.urls.map(u => ({
        ...u, url: safeUrl(u.url), url_key: u.url?.startsWith('http') ? createHash('sha256').update(u.url.split('#')[0]).digest('hex') : null, saved_local_path: u.url?.startsWith('http') ? (allResources.get(`${vp.name}:${createHash('sha256').update(u.url.split('#')[0]).digest('hex')}`) || null) : null,
      })) }));
      usageByViewport.push({ viewport: vp, url: safeUrl(page.url()), used_assets: usage,
        inline_svgs: inlineSvgRecords, fonts: inspection.fonts, icons: inspection.icons.map(x=>({...x,url:safeUrl(x.url)})),
        headings: inspection.headings.map(x=>({...x,href:safeUrl(x.href)})), controls_and_links: inspection.controls_and_links.map(x=>({...x,href:safeUrl(x.href)})) });
      pageInfo.push({ viewport: vp, url: safeUrl(page.url()), title: inspection.title,
        fullScreenshot, page_height: inspection.page_height, image_count: inspection.image_count,
        inline_svg_count: inspection.svg_count, visible_asset_elements: usage.length,
        visible_asset_url_matches: usage.flatMap(x => x.urls).filter(x => x.saved_local_path).length,
        visible_asset_url_unmatched: usage.flatMap(x => x.urls).filter(x => x.url && !x.saved_local_path).length });
      console.log(`Captured ${vp.name}: ${vp.width}x${vp.height}; inspected ${usage.length} asset elements`);
    } catch (error) {
      pageInfo.push({ viewport: vp, error: error.message });
      console.warn(`${vp.name}: capture unavailable: ${error.message}`);
    } finally {
      await Promise.allSettled([...pending]);
      await context.close();
    }
  }
  await Promise.allSettled([...pending]);
} finally {
  await browser.close();
}
// Refresh saved-path matching in case the last asset response completed after DOM evaluation.
for (const vp of usageByViewport) for (const item of vp.used_assets) for (const url of item.urls) {
  const k = `${vp.viewport.name}:${url.url_key}`; if (url.url_key && allResources.has(k)) url.saved_local_path = allResources.get(k);
}
for (const info of pageInfo) {
  const vp = usageByViewport.find(x => x.viewport.name === info.viewport.name);
  if (vp) {
    const urls = vp.used_assets.flatMap(x => x.urls);
    info.visible_asset_url_matches = urls.filter(x => x.saved_local_path).length;
    info.visible_asset_url_unmatched = urls.filter(x => x.url && !x.saved_local_path).length;
  }
}
await Promise.all([
  writeFile(path.join(output, 'asset-manifest.json'), JSON.stringify([...assetByHash.values()], null, 2)),
  writeFile(path.join(output, 'asset-usage.json'), JSON.stringify(usageByViewport, null, 2)),
  writeFile(path.join(output, 'page-info.json'), JSON.stringify(pageInfo, null, 2)),
]);
console.log(`Saved ${assetByHash.size} downloaded assets, ${inlineByHash.size} inline SVG references and usage metadata in ${output}`);
const successful = pageInfo.filter(p => !p.error && p.fullScreenshot !== undefined);
if (successful.length === 0) {
  console.error('FAILED: no reference viewport could be captured. Do not claim verified fidelity.');
  process.exitCode = 1;
} else if (successful.length !== viewports.length || successful.some(p=>!p.fullScreenshot)) {
  console.warn(`PARTIAL: captured ${successful.length}/${viewports.length} reference viewports. Missing views remain unverified.`);
  process.exitCode = 1;
}
