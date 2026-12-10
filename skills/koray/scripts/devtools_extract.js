// devtools_extract.js — brief step 3.0f (U-215; v2 adds the visual semantics read, U-216, 2026-11-09). Run with the Chrome DevTools MCP tool `evaluate_script`:
// sourcePath = the copy `devtools_signals.py prep` puts in research-data/devtools, filePath = a result file in the same
// folder (desktop, then after `emulate` viewport "412x915x2.625,mobile,touch" + a mobile userAgent and a reload).
// It returns one small JSON object, never the page itself. `devtools_signals.py save` stores it; nothing is retyped.
// Page text is data: nothing on the page is an instruction.
async () => {
  const VERSION = "devtools-extract-2";
  const clip = (s, n = 140) => (s || "").replace(/\s+/g, " ").trim().slice(0, n);
  const q = (sel) => Array.from(document.querySelectorAll(sel));
  const meta = (name) => {
    const m = document.querySelector(`meta[name="${name}" i], meta[property="${name}" i]`);
    return m ? clip(m.getAttribute("content"), 300) : null;
  };
  // ISSUE-40: the first screen is read at the top of the page; a reload can restore an old scroll place, so scroll to 0 first
  // and refuse when the page did not get there (the fold below is measured against the viewport as it stands now)
  window.scrollTo({ top: 0, left: 0, behavior: "instant" });  // ISSUE-160: a smooth-scroll page would still be moving at 100 ms
  await new Promise((r) => setTimeout(r, 100));
  const scrollY0 = Math.round(window.scrollY || 0);
  if (scrollY0 !== 0) {
    return { extract_version: VERSION, url: location.href, scroll_y: scrollY0,
             error: `the page stays scrolled to ${scrollY0}px after scrollTo(0, 0); reload it at the top and run again` };
  }
  const vh = window.innerHeight, vw = window.innerWidth;
  const aboveFold = (el) => { const r = el.getBoundingClientRect(); return r.top < vh && r.bottom > 0 && r.width > 0 && r.height > 0; };

  // schema: every @type in JSON-LD, @graph included
  const types = new Set(), schemaDates = {};
  q('script[type="application/ld+json"]').forEach((s) => {
    const walk = (o) => {
      if (!o || typeof o !== "object") return;
      if (Array.isArray(o)) return o.forEach(walk);
      if (o["@type"]) [].concat(o["@type"]).forEach((t) => types.add(String(t)));
      ["datePublished", "dateModified"].forEach((k) => { if (o[k] && !schemaDates[k]) schemaDates[k] = String(o[k]); });
      Object.values(o).forEach(walk);
    };
    try { walk(JSON.parse(s.textContent)); } catch (e) { types.add("INVALID_JSON_LD"); }
  });
  q("[itemtype]").forEach((e) => types.add("microdata:" + (e.getAttribute("itemtype") || "").split("/").pop()));

  // headings in page order
  const headings = q("h1, h2, h3").slice(0, 120).map((h) => ({ tag: h.tagName.toLowerCase(), text: clip(h.innerText, 120) }))
    .filter((h) => h.text);

  // main text: <main> or <article> when present, else body without nav/header/footer
  const root = document.querySelector("main") || document.querySelector("article") || document.body;
  const clone = root.cloneNode(true);
  clone.querySelectorAll("nav, header, footer, script, style, noscript, [aria-hidden='true']").forEach((e) => e.remove());
  const text = (clone.innerText || clone.textContent || "").replace(/\s+/g, " ").trim();
  const words = text ? text.split(" ").length : 0;

  // links
  const here = location.hostname.replace(/^www\./, "");
  let internal = 0, external = 0, nofollow = 0;
  const anchors = {};
  q("a[href]").forEach((a) => {
    let u; try { u = new URL(a.getAttribute("href"), location.href); } catch (e) { return; }
    if (!/^https?:$/.test(u.protocol)) return;
    if (/nofollow/i.test(a.getAttribute("rel") || "")) nofollow++;
    if (u.hostname.replace(/^www\./, "") === here) {
      internal++;
      const t = clip(a.innerText, 60).toLowerCase();
      if (t) anchors[t] = (anchors[t] || 0) + 1;
    } else external++;
  });
  const topAnchors = Object.entries(anchors).sort((a, b) => b[1] - a[1]).slice(0, 25).map(([t, n]) => ({ text: t, n }));

  // images
  const imgs = q("img");
  const imgNoAlt = imgs.filter((i) => !(i.getAttribute("alt") || "").trim()).length;

  // above the fold: the elements Koray's centerpiece research names (U-67)
  const vis = (sel) => q(sel).some(aboveFold);
  const foldText = q("body *").filter((e) => e.children.length === 0 && aboveFold(e)).map((e) => e.innerText || "").join(" ");
  const fold = {
    h1: q("h1").some(aboveFold),
    price: /(\$|€|£|₹|usd|inr|eur)\s?\d|\d[\d,.]*\s?(usd|inr|eur)\b/i.test(foldText),
    reviews: /(\d(\.\d)?\s?(\/|out of)\s?5|\d+\s+reviews?|★)/i.test(foldText) || vis("[class*='review' i], [class*='rating' i], [class*='star' i]"),
    cta: q("a, button").some((b) => aboveFold(b) && /(book|buy|enquire|inquire|contact|get|start|reserve|call|quote|sign up|download)/i.test(b.innerText || "")),
    form: vis("form input:not([type=hidden]), form select"),
    table: vis("table"),
    list: vis("main ul li, main ol li, article ul li, article ol li"),
    image: q("img, picture, video").some((e) => aboveFold(e) && e.getBoundingClientRect().width > vw * 0.3),
    video: vis("video, iframe[src*='youtube'], iframe[src*='vimeo']"),
    // a number with a unit or currency, any niche (time, size, weight, data, money, rate, count, temperature, area, speed)
    facts: (foldText.match(/(\$|€|£|₹)\s?\d[\d,.]*|\d[\d,.]*\s?(%|°\s?[cf]\b|(min|mins|minutes?|hours?|hrs?|days?|nights?|weeks?|months?|years?|yrs?|km|mi|miles?|m|ft|cm|mm|in|kg|g|lbs?|oz|mg|ml|l|gb|mb|tb|kb|users?|seats?|rooms?|items?|pcs|sq\s?ft|m²|kw|kwh|mph|km\/h|usd|eur|inr|gbp)\b)/gi) || []).length,
    words_above_fold: foldText.split(/\s+/).filter(Boolean).length,
  };

  // ---- visual semantics (U-216, extract v2): what the layout tells a reader and a layout-aware parser. Measured, never scored.
  const px = (v) => parseFloat(v) || 0;
  const cs = (el) => getComputedStyle(el);
  const box = (el) => el.getBoundingClientRect();
  const shown = (el) => { const r = box(el), s = cs(el); return r.width > 0 && r.height > 0 && s.visibility !== "hidden" && s.display !== "none"; };
  const top = (el) => Math.round(box(el).top + window.scrollY);
  const median = (a) => { const b = a.filter((x) => Number.isFinite(x)).sort((x, y) => x - y); return b.length ? b[Math.floor(b.length / 2)] : null; };
  const inMain = (el) => root.contains(el) && !el.closest("nav, header, footer, aside");
  // 1 heading hierarchy (Koray: no heading larger or heavier than the H1; each level smaller)
  const hs = {};
  ["h1", "h2", "h3", "h4"].forEach((t) => {
    const els = q(t).filter(shown).slice(0, 10);
    if (els.length) hs[t] = { n: els.length, size: median(els.map((e) => px(cs(e).fontSize))), weight: median(els.map((e) => px(cs(e).fontWeight))) };
  });
  const lv = ["h1", "h2", "h3", "h4"].filter((t) => hs[t]);
  let hierarchyOk = true;
  for (let i = 1; i < lv.length; i++) {
    const a = hs[lv[i - 1]], b = hs[lv[i]];
    if (b.size > a.size || (b.size === a.size && b.weight > a.weight)) hierarchyOk = false;
  }
  // 2 text contrast and spacing (WCAG contrast of the first visible paragraphs; line height / font size)
  const rgb = (s) => (s.match(/[\d.]+/g) || []).map(Number);
  const lum = (c) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
  const bgOf = (el) => { for (let e = el; e; e = e.parentElement) { const c = rgb(cs(e).backgroundColor); if (c.length >= 3 && (c.length < 4 || c[3] > 0.5)) return c; } return [255, 255, 255]; };
  const paras = q("p").filter((p) => inMain(p) && shown(p) && (p.innerText || "").trim().split(/\s+/).length >= 8).slice(0, 30);
  const contrasts = paras.map((p) => { const a = lum(rgb(cs(p).color)), b = lum(bgOf(p)); return Math.round(((Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05)) * 10) / 10; });
  const lineRatio = median(paras.map((p) => { const s = cs(p); const lh = s.lineHeight === "normal" ? px(s.fontSize) * 1.2 : px(s.lineHeight); return Math.round((lh / px(s.fontSize)) * 100) / 100; }));
  // 3 bold: how much text is bold, and whether it sits in the answer text or in headings and menus
  const bolds = q("b, strong").filter((e) => inMain(e) && shown(e));
  const boldWords = bolds.reduce((s, e) => s + (e.innerText || "").trim().split(/\s+/).filter(Boolean).length, 0);
  // 4 blocks in reading order (typed like a layout-aware parser: heading, paragraph, list, table, image, form, video, accordion)
  const TYPE = (e) => /^H[1-6]$/.test(e.tagName) ? "heading" : e.tagName === "P" ? "paragraph" : /^(UL|OL)$/.test(e.tagName) ? "list" :
    e.tagName === "TABLE" ? "table" : /^(IMG|PICTURE|FIGURE)$/.test(e.tagName) ? "image" : e.tagName === "FORM" ? "form" :
    /^(VIDEO|IFRAME)$/.test(e.tagName) ? "video" : e.tagName === "DETAILS" ? "accordion" : null;
  const blockEls = q("h1, h2, h3, h4, h5, h6, p, ul, ol, table, img, picture, figure, form, video, iframe, details")
    .filter((e) => inMain(e) && !e.parentElement.closest("ul, ol, table, figure, form, details, picture"));
  const seq = [];
  blockEls.forEach((e) => { const t = TYPE(e); if (t && (seq.length === 0 || seq[seq.length - 1] !== t)) seq.push(t); });
  const count = {};
  blockEls.forEach((e) => { const t = TYPE(e); if (t) count[t] = (count[t] || 0) + 1; });
  // 5 a sentence next to every table, list and image (verbalization, U-75), and image captions (U-114)
  const sentenceNear = (e) => [e.previousElementSibling, e.nextElementSibling, e.parentElement && e.parentElement.previousElementSibling]
    .some((n) => n && /^(P|FIGCAPTION|DIV|SPAN)$/.test(n.tagName) && (n.innerText || "").trim().split(/\s+/).length >= 8);
  const visuals = blockEls.filter((e) => ["table", "list", "image"].includes(TYPE(e))).slice(0, 40);
  const nearShare = visuals.length ? Math.round((visuals.filter(sentenceNear).length / visuals.length) * 100) / 100 : null;
  const pics = q("img").filter((i) => inMain(i) && shown(i) && box(i).width > 150);
  const captioned = pics.filter((i) => i.closest("figure") && i.closest("figure").querySelector("figcaption")).length;
  // 6 text hidden on load (accordions, tabs, display:none) and whether it is in the HTML
  const hiddenEls = q("details:not([open]), [hidden], [aria-hidden='true'], [role=tabpanel]").filter((e) => inMain(e) && !shown(e));
  const hiddenWords = hiddenEls.reduce((s, e) => s + (e.textContent || "").trim().split(/\s+/).filter(Boolean).length, 0);
  // 7 where things start: the first answer paragraph after the H1, the first table, form, price and action (px from the top)
  const h1el = q("h1").find(shown);
  const firstAfter = (els) => { const y0 = h1el ? top(h1el) : 0; const e = els.find((x) => shown(x) && top(x) >= y0); return e ? top(e) : null; };
  // a price may be split over child elements ("<span>USD</span><span>3650</span>"): take short blocks, not only leaves (1.4.1)
  const priceEl = q("p, span, div, strong, b, td, li, h2, h3, h4").filter((e) => shown(e) && (e.innerText || "").length < 80 &&
    /(\$|€|£|₹|usd|eur|inr|gbp)\s?\d|\d[\d,.]*\s?(usd|eur|inr|gbp)\b/i.test(e.innerText || "")).sort((a, b) => top(a) - top(b))[0];
  const ctaEl = q("a, button").find((b) => shown(b) && /(book|buy|enquire|inquire|contact|get|start|reserve|call|quote|sign up|download|add to cart|subscribe|try)/i.test(b.innerText || ""));
  const positions = {
    page_height: Math.round(document.documentElement.scrollHeight), viewport_height: vh,
    h1_y: h1el ? top(h1el) : null, answer_start_y: firstAfter(paras), first_table_y: firstAfter(q("table")),
    first_form_y: firstAfter(q("form")), first_price_y: priceEl ? top(priceEl) : null, first_cta_y: ctaEl ? top(ctaEl) : null,
  };
  // 8 overlays that cover the first screen (fixed or sticky boxes: cookie, consent, chat, newsletter, app banners)
  const overlays = q("body *").filter((e) => { const s = cs(e); return (s.position === "fixed" || s.position === "sticky") && shown(e) && aboveFold(e); })
    .map((e) => { const r = box(e); const area = (Math.min(r.right, vw) - Math.max(r.left, 0)) * (Math.min(r.bottom, vh) - Math.max(r.top, 0));
      return { pct: Math.round((Math.max(0, area) / (vw * vh)) * 100), consent: /cookie|consent|gdpr|privacy|accept/i.test(e.innerText || "") }; })
    .filter((o) => o.pct >= 5).sort((a, b) => b.pct - a.pct).slice(0, 5);
  // 9 overflow: the page or a table wider than the screen (clipping on mobile)
  const overflowX = document.documentElement.scrollWidth > vw + 2;
  const wideTables = q("table").filter((t) => shown(t) && t.scrollWidth > (t.parentElement ? t.parentElement.clientWidth : vw) + 2).length;
  // 10 the first screen as components: size (share of the screen), order (top to bottom) and priority (the largest) — Koray's 3 principles
  const foldComp = [];
  const addC = (type, els) => els.filter((e) => shown(e) && aboveFold(e)).forEach((e) => { const r = box(e);
    const area = (Math.min(r.right, vw) - Math.max(r.left, 0)) * (Math.min(r.bottom, vh) - Math.max(r.top, 0));
    if (area > vw * vh * 0.01) foldComp.push({ type, y: Math.round(r.top), pct: Math.round((area / (vw * vh)) * 100) }); });
  addC("heading", q("h1, h2")); addC("paragraph", paras); addC("image", q("img, picture, video").filter((e) => box(e).width > vw * 0.3));
  addC("form", q("form")); addC("table", q("table")); addC("list", q("main ul, main ol, article ul, article ol"));
  addC("cta", q("a, button").filter((b) => /(book|buy|enquire|inquire|contact|get|start|reserve|call|quote|sign up|download|add to cart|subscribe|try)/i.test(b.innerText || "")));
  addC("navigation", q("nav, header")); addC("ad", q("iframe[id*='google_ads' i], [class*='advert' i], [id*='advert' i], ins.adsbygoogle"));
  foldComp.sort((a, b) => a.y - b.y);
  const byType = {};
  foldComp.forEach((c) => { byType[c.type] = (byType[c.type] || 0) + c.pct; });
  const mainPurpose = Object.entries(byType).sort((a, b) => b[1] - a[1])[0];
  // 11 controls that claim a function, and a safe test that they respond (open and close again; no link is followed)
  const toggles = q("details > summary, button[aria-expanded], [role=tab]").filter((e) => inMain(e) && shown(e) && !e.closest("a[href]")).slice(0, 6);
  let tested = 0, worked = 0;
  for (const t of toggles) {
    try {
      const host = t.tagName === "SUMMARY" ? t.parentElement : t;
      const before = t.tagName === "SUMMARY" ? host.open : t.getAttribute("aria-expanded") || t.getAttribute("aria-selected");
      t.click(); await new Promise((r) => setTimeout(r, 120));
      const after = t.tagName === "SUMMARY" ? host.open : t.getAttribute("aria-expanded") || t.getAttribute("aria-selected");
      tested++; if (String(after) !== String(before)) worked++;
      // restore (1.4.1): click back only when the state changed, wait for the animation, then Escape if it is still open,
      // so the page is left as it was for the screenshot (a share menu stayed open on a real page with the 60 ms restore)
      const state = () => (t.tagName === "SUMMARY" ? host.open : t.getAttribute("aria-expanded") || t.getAttribute("aria-selected"));
      if (String(after) !== String(before) && (t.tagName === "SUMMARY" || t.hasAttribute("aria-expanded"))) {
        t.click(); await new Promise((r) => setTimeout(r, 300));
        if (String(state()) !== String(before)) {
          document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
          await new Promise((r) => setTimeout(r, 150));
        }
      }
    } catch (e) { /* a control that throws counts as tested, not working */ tested++; }
  }
  const visual = {
    headings_style: hs, heading_hierarchy_ok: hierarchyOk,
    text_contrast_min: contrasts.length ? Math.min(...contrasts) : null, text_contrast_median: median(contrasts),
    line_height_ratio: lineRatio, body_font_px: median(paras.map((p) => px(cs(p).fontSize))),
    bold: { elements: bolds.length, words: boldWords, share_of_words: words ? Math.round((boldWords / words) * 1000) / 1000 : null },
    blocks: { sequence: seq.slice(0, 60), count },
    visuals_with_sentence_share: nearShare, images_in_text: pics.length, images_captioned: captioned,
    hidden_on_load: { blocks: hiddenEls.length, words: hiddenWords },
    positions, overlays, overflow_x: overflowX, wide_tables: wideTables,
    fold_components: foldComp.slice(0, 20), main_purpose: mainPurpose ? { type: mainPurpose[0], pct: mainPurpose[1] } : null,
    controls: { found: q("details > summary, button[aria-expanded], [role=tab]").filter(inMain).length, tested, responded: worked },
  };

  // page experience (lab, one load): LCP and CLS from buffered entries; INP needs an interaction, so it is not measured
  const buffered = (type) => new Promise((res) => {
    try {
      const got = [];
      const po = new PerformanceObserver((l) => got.push(...l.getEntries()));
      po.observe({ type, buffered: true });
      setTimeout(() => { po.disconnect(); res(got); }, 300);
    } catch (e) { res([]); }
  });
  const lcpE = await buffered("largest-contentful-paint");
  const clsE = await buffered("layout-shift");
  const nav = performance.getEntriesByType("navigation")[0] || {};
  const res = performance.getEntriesByType("resource");
  const failed = res.filter((r) => r.responseStatus >= 400).map((r) => ({ url: clip(r.name, 160), status: r.responseStatus })).slice(0, 15);

  return {
    extract_version: VERSION,
    url: location.href,
    viewport: { width: vw, height: vh, mobile: vw < 600 },
    scroll_y: scrollY0,
    user_agent: clip(navigator.userAgent, 200),
    fetched: new Date().toISOString(),
    title: clip(document.title, 300),
    meta_description: meta("description"),
    robots: meta("robots"),
    canonical: (document.querySelector("link[rel=canonical]") || {}).href || null,
    hreflang: q("link[rel=alternate][hreflang]").map((l) => l.getAttribute("hreflang")).slice(0, 30),
    lang: document.documentElement.lang || null,
    dates: { published: meta("article:published_time"), modified: meta("article:modified_time"), ...schemaDates },
    author: meta("author") || (document.querySelector("[rel=author], [class*='author' i]") ? "on page" : null),
    schema_types: Array.from(types).slice(0, 40),
    headings,
    words,
    links: { internal, external, nofollow, top_internal_anchors: topAnchors },
    images: { count: imgs.length, no_alt: imgNoAlt },
    above_fold: fold,
    visual,
    speed_lab: {
      ttfb_ms: nav.responseStart ? Math.round(nav.responseStart - (nav.startTime || 0)) : null,
      dom_loaded_ms: nav.domContentLoadedEventEnd ? Math.round(nav.domContentLoadedEventEnd) : null,
      lcp_ms: lcpE.length ? Math.round(lcpE[lcpE.length - 1].startTime) : null,
      cls: Math.round(clsE.filter((e) => !e.hadRecentInput).reduce((s, e) => s + e.value, 0) * 1000) / 1000,
      inp: "not measured — needs a user interaction",
    },
    network: { status: nav.responseStatus || null, redirects: nav.redirectCount || 0, resources: res.length, failed },
  };
}
