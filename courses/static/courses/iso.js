/* ============================================================
   iso.js — محرّك الرسوم الأيزومترية خطوة بخطوة
   يرسم مشهد من قائمة عناصر (نصوص) وإطارات (hl + نص)، ويحرّك
   الحزم على المسارات، ويُبرز العناصر النشطة في كل إطار.
   كل الرسم مولَّد بالكود — مفيش أي أصول خارجية.
   ============================================================ */
(function () {
  'use strict';

  const VB = { w: 900, h: 390 };

  const PALETTE = [
    { top: '#dbe8f6', left: '#c0d4ea', right: '#a3bdd9' }, // أزرق
    { top: '#fce0c0', left: '#f1cba1', right: '#dfb07f' }, // برتقالي
    { top: '#e8dff6', left: '#d6c8ec', right: '#bfaadb' }, // بنفسجي
    { top: '#e2eed2', left: '#cce0b7', right: '#b2cb9a' }, // أخضر
    { top: '#f8dad3', left: '#edc1b7', right: '#dca294' }, // وردي
    { top: '#fbeabd', left: '#efd99c', right: '#dbc27f' }, // أصفر
    { top: '#d6ebe8', left: '#b8d9d4', right: '#97c4be' }, // تركواز
    { top: '#e5e0d5', left: '#d3ccbc', right: '#bdb4a1' }, // رمادي دافي
  ];
  const INK = '#1d1b18';

  /* ---------- تحديد نوع العنصر من اسمه ---------- */
  const RULES = [
    ['crowd', /(مستخدم|مستخدمين|يوزر|زوار|ناس|users?|people|visitors?|عملاء|customers?|مشتركين)/i],
    ['laptop', /(متصفح|براوزر|browser|لابتوب|laptop|جهاز|كمبيوتر|client|هاتف|phone|موبايل|تطبيق\b)/i],
    ['balancer', /(load ?balancer|موازن|بلانس|\blb\b|router|راوتر|بوابة|gateway|resolver|ريزولفر|بروكسي|proxy)/i],
    ['database', /(قاعدة|داتا ?بيس|database|\bdb\b|postgres|mysql|مخزن|storage|تخزين|\bs3\b|قرص|disk)/i],
    ['cache', /(كاش|cache|redis|ريديس|memcach)/i],
    ['cdn', /(cdn|edge|سحابة|cloud|سحاب|شبكة|network|إنترنت|انترنت|internet|\bisp\b)/i],
    ['queue', /(طابور|queue|كيو|رسائل|message|broker|كافكا|kafka|pub\/?sub|event)/i],
    ['shield', /(أمان|امان|security|auth|مصادقة|تشفير|ssl|tls|درع|حماية|\bwaf\b)/i],
    ['server', /(سيرفر|خادم|server|instance|\bpod\b|worker|خدمة|service|باك ?إند|backend)/i],
    ['window', /(صفحة|page|واجهة|frontend|فرونت|\bui\b|موقع|site|shop|متجر)/i],
  ];
  function kindOf(name) {
    const s = String(name || '');
    for (const [kind, re] of RULES) if (re.test(s)) return kind;
    return 'box';
  }

  /* ---------- أدوات ---------- */
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const f1 = (n) => Math.round(n * 10) / 10;
  const approxW = (t) => Math.max(40, String(t).length * 7.2 + 20);

  /* ---------- أشكال أساسية ---------- */
  function boxFaces(cx, baseY, a, H, pal) {
    const b = a * 0.5;
    const topY = baseY - H;
    const T = [cx, topY - b], R = [cx + a, topY], B = [cx, topY + b], L = [cx - a, topY];
    const B2 = [cx, topY + b + H], R2 = [cx + a, topY + H], L2 = [cx - a, topY + H];
    const p = (pts) => pts.map((q) => f1(q[0]) + ',' + f1(q[1])).join(' ');
    return {
      top: `<polygon points="${p([T, R, B, L])}" fill="${pal.top}" stroke="${INK}" stroke-width="1.8" stroke-linejoin="round"/><polygon points="${p([T, R, B, L])}" fill="url(#isoSheen)" pointer-events="none"/>`,
      left: `<polygon points="${p([L, B, B2, L2])}" fill="${pal.left}" stroke="${INK}" stroke-width="1.8" stroke-linejoin="round"/><polygon points="${p([L, B, B2, L2])}" fill="url(#isoShade)" pointer-events="none"/>`,
      right: `<polygon points="${p([B, R, R2, B2])}" fill="${pal.right}" stroke="${INK}" stroke-width="1.8" stroke-linejoin="round"/><polygon points="${p([B, R, R2, B2])}" fill="url(#isoShade)" pointer-events="none"/>`,
      geo: { T, R, B, L, B2, R2, L2, a, b, topY, baseY },
    };
  }

  function drawBox(cx, baseY, a, H, pal, deco) {
    const f = boxFaces(cx, baseY, a, H, pal);
    let s = f.top + f.left + f.right;
    if (deco) s += deco(f.geo, pal);
    return s;
  }

  function serverDeco(cx, g, pal) {
    // وحدات مركّبة على الوش الأمامي الأيمن + لمبات
    let s = '';
    const H = g.baseY - g.topY;
    const rows = 3;
    for (let i = 0; i < rows; i++) {
      const y0 = 9 + i * ((H - 14) / rows);
      const bh = Math.max(9, (H - 18) / rows - 4);
      s += `<polygon points="${f1(g.B[0] + 7)},${f1(g.B[1] + y0)} ${f1(g.R[0] - 7)},${f1(g.R[1] + y0)} ${f1(g.R[0] - 7)},${f1(g.R[1] + y0 + bh)} ${f1(g.B[0] + 7)},${f1(g.B[1] + y0 + bh)}"
        fill="${pal.top}" stroke="${INK}" stroke-width="1.1" opacity=".9"/>`;
      s += `<circle cx="${f1(g.R[0] - 14)}" cy="${f1(g.R[1] + y0 + bh / 2)}" r="2.2" fill="#3f8f4e" stroke="${INK}" stroke-width=".8"/>`;
      s += `<path d="M${f1(g.B[0] + 13)},${f1(g.B[1] + y0 + bh / 2)} L${f1(g.B[0] + 34)},${f1(g.B[1] + y0 + bh / 2)}" stroke="${INK}" stroke-width="1.1" opacity=".3"/>`;
    }
    return s;
  }

  function drawCylinder(cx, baseY, a, H, pal) {
    const b = a * 0.4;
    const topY = baseY - H;
    const body = `M${f1(cx - a)},${f1(topY)} L${f1(cx - a)},${f1(topY + H)} A${a},${b} 0 0 0 ${f1(cx + a)},${f1(topY + H)} L${f1(cx + a)},${f1(topY)} Z`;
    let rings = '';
    for (let i = 1; i <= 2; i++) {
      const y = topY + (H * i) / 3 + 3;
      rings += `<path d="M${f1(cx - a)},${f1(y)} A${a},${b} 0 0 0 ${f1(cx + a)},${f1(y)}" fill="none" stroke="${INK}" stroke-width="1.2" opacity=".4"/>`;
    }
    return `<path d="${body}" fill="${pal.left}" stroke="${INK}" stroke-width="1.8" stroke-linejoin="round"/>
      <ellipse cx="${cx}" cy="${f1(topY)}" rx="${a}" ry="${b}" fill="${pal.top}" stroke="${INK}" stroke-width="1.8"/>
      ${rings}
      <ellipse cx="${cx}" cy="${f1(topY)}" rx="${f1(a * 0.4)}" ry="${f1(b * 0.4)}" fill="none" stroke="${INK}" stroke-width="1.1" opacity=".35"/>`;
  }

  function hexPts(cx, cy, r) {
    const out = [];
    for (let i = 0; i < 6; i++) {
      const ang = (Math.PI / 180) * (60 * i - 30);
      out.push([cx + r * Math.cos(ang), cy + r * 0.88 * Math.sin(ang)]);
    }
    return out;
  }

  function drawHex(cx, baseY, r, H, pal, glyph) {
    const topY = baseY - H;
    const A = hexPts(cx, topY, r), B = hexPts(cx, topY + H, r);
    const p = (arr) => arr.map((q) => f1(q[0]) + ',' + f1(q[1])).join(' ');
    let sides = '';
    for (let i = 0; i < 6; i++) {
      const j = (i + 1) % 6;
      if (A[j][1] > topY + r * 0.1) {
        sides += `<polygon points="${p([A[i], A[j], B[j], B[i]])}" fill="${pal.left}" stroke="${INK}" stroke-width="1.8" stroke-linejoin="round"/>`;
      }
    }
    return `${sides}<polygon points="${p(A)}" fill="${pal.top}" stroke="${INK}" stroke-width="1.8" stroke-linejoin="round"/>${glyph ? glyph(cx, topY, r) : ''}`;
  }

  function drawCloud(cx, baseY, r, H, pal) {
    const y = baseY - H;
    const cloud = (dy) => `M${f1(cx - r)},${f1(y + dy)} a${f1(r * 0.42)},${f1(r * 0.36)} 0 0 1 ${f1(r * 0.36)},${f1(-r * 0.34)} a${f1(r * 0.4)},${f1(r * 0.38)} 0 0 1 ${f1(r * 0.62)},${f1(-r * 0.2)} a${f1(r * 0.42)},${f1(r * 0.4)} 0 0 1 ${f1(r * 0.5)},${f1(r * 0.4)} a${f1(r * 0.34)},${f1(r * 0.3)} 0 0 1 ${f1(-r * 0.16)},${f1(r * 0.5)} z`;
    return `<path d="${cloud(H)}" fill="${pal.left}" stroke="${INK}" stroke-width="1.8" stroke-linejoin="round"/>
      <path d="${cloud(0)}" fill="${pal.top}" stroke="${INK}" stroke-width="1.8" stroke-linejoin="round"/>`;
  }

  function drawShield(cx, baseY, r, H, pal) {
    const y = baseY - H;
    const sh = (dy) => `M${cx},${f1(y - r * 0.9 + dy)} L${f1(cx + r * 0.85)},${f1(y - r * 0.5 + dy)} L${f1(cx + r * 0.72)},${f1(y + r * 0.4 + dy)} Q${cx},${f1(y + r * 1.2 + dy)} ${f1(cx - r * 0.72)},${f1(y + r * 0.4 + dy)} L${f1(cx - r * 0.85)},${f1(y - r * 0.5 + dy)} Z`;
    return `<path d="${sh(H)}" fill="${pal.right}" stroke="${INK}" stroke-width="1.8" stroke-linejoin="round"/>
      <path d="${sh(0)}" fill="${pal.top}" stroke="${INK}" stroke-width="1.8" stroke-linejoin="round"/>`;
  }

  function drawLaptop(cx, baseY, pal) {
    const a = 84, H = 17;
    const f = boxFaces(cx, baseY, a, H, pal);
    const g = f.geo;
    const sw = a * 1.02, sh = 66;
    const bx = cx, by = g.topY + 3;
    const screen = [
      [bx - sw, by - 5],
      [bx + sw, by - 5],
      [bx + sw - 13, by - 5 - sh],
      [bx - sw + 13, by - 5 - sh],
    ];
    const inner = [
      [bx - sw + 11, by - 10],
      [bx + sw - 11, by - 10],
      [bx + sw - 21, by - sh + 5],
      [bx - sw + 21, by - sh + 5],
    ];
    const p = (pts) => pts.map((q) => f1(q[0]) + ',' + f1(q[1])).join(' ');
    let bars = '';
    for (let i = 0; i < 4; i++) {
      const t = 0.14 + i * 0.17;
      bars += `<path d="M${f1(bx - sw + 20)},${f1(by - 9 - sh * t)} L${f1(bx + sw - (i === 3 ? 46 : 24))},${f1(by - 9 - sh * t)}" stroke="${INK}" stroke-width="1.3" opacity=".35"/>`;
    }
    let keys = '';
    for (let r = 0; r < 2; r++) {
      keys += `<path d="M${f1(cx - a * 0.6)},${f1(g.topY + 9 + r * 6)} L${f1(cx + a * 0.6)},${f1(g.topY + 9 + r * 6)}" stroke="${INK}" stroke-width="1" opacity=".22"/>`;
    }
    return `${f.top}${f.left}${f.right}
      <polygon points="${p(screen)}" fill="${pal.left}" stroke="${INK}" stroke-width="1.8" stroke-linejoin="round"/>
      <polygon points="${p(inner)}" fill="#fbf7f1" stroke="${INK}" stroke-width="1.1"/>
      ${bars}${keys}`;
  }

  function drawCrowd(cx, baseY, pal) {
    const a = 80, H = 14;
    const f = boxFaces(cx, baseY, a, H, pal);
    const g = f.geo;
    const cols = ['#dbe8f6', '#fce0c0', '#e8dff6', '#e2eed2', '#f8dad3', '#fbeabd'];
    let figs = '';
    let k = 0;
    const rows = [3, 2];
    for (let row = 0; row < rows.length; row++) {
      const count = rows[row];
      for (let i = 0; i < count; i++) {
        const px = cx - (count - 1) * 16 + i * 32 + row * 16;
        const py = g.topY - row * 22 + (row ? 5 : 0);
        const c = cols[k++ % cols.length];
        figs += `<g>
          <circle cx="${f1(px)}" cy="${f1(py - 30)}" r="7.4" fill="${c}" stroke="${INK}" stroke-width="1.5"/>
          <path d="M${f1(px - 8)},${f1(py - 1)} l0,-11 q8,-7 16,0 l0,11 z" fill="${c}" stroke="${INK}" stroke-width="1.5" stroke-linejoin="round"/>
        </g>`;
      }
    }
    return `${f.top}${figs}`;
  }

  function drawQueue(cx, baseY, pal) {
    let s = '';
    for (let i = 0; i < 3; i++) s += drawBox(cx, baseY - i * 22, 58, 13, pal);
    return s;
  }

  function drawWindow(cx, baseY, pal) {
    const w = 96, h = 66;
    const x = cx - w / 2, y = baseY - h - 34;
    return `<g>
      <rect x="${x}" y="${y}" width="${w}" height="${h}" rx="8" fill="${pal.top}" stroke="${INK}" stroke-width="1.8"/>
      <path d="M${x},${y + 14} L${x + w},${y + 14}" stroke="${INK}" stroke-width="1.3" opacity=".6"/>
      <circle cx="${x + 9}" cy="${y + 7}" r="2" fill="${INK}" opacity=".5"/>
      <circle cx="${x + 16}" cy="${y + 7}" r="2" fill="${INK}" opacity=".5"/>
      <rect x="${x + 9}" y="${y + 22}" width="${w - 18}" height="7" rx="2" fill="${pal.left}" stroke="${INK}" stroke-width="1"/>
      <rect x="${x + 9}" y="${y + 34}" width="${w - 34}" height="7" rx="2" fill="${pal.left}" stroke="${INK}" stroke-width="1"/>
    </g>`;
  }

  /* ---------- رموز داخل العناصر ---------- */
  const GLYPH = {
    balancer: (cx, cy, r) => `<g stroke="${INK}" stroke-width="1.8" fill="none" stroke-linecap="round">
        <path d="M${cx},${cy - 12} L${cx},${cy + 2}"/>
        <path d="M${cx},${cy + 2} L${cx - 15},${cy + 14}"/>
        <path d="M${cx},${cy + 2} L${cx},${cy + 16}"/>
        <path d="M${cx},${cy + 2} L${cx + 15},${cy + 14}"/>
        <circle cx="${cx - 15}" cy="${cy + 14}" r="2.6" fill="${INK}" stroke="none"/>
        <circle cx="${cx}" cy="${cy + 16}" r="2.6" fill="${INK}" stroke="none"/>
        <circle cx="${cx + 15}" cy="${cy + 14}" r="2.6" fill="${INK}" stroke="none"/>
        <circle cx="${cx}" cy="${cy - 14}" r="3.2" fill="${INK}" stroke="none"/>
      </g>`,
    cache: (cx, cy, r) => `<path d="M${cx + 4},${cy - r * 0.62} L${cx - 9},${cy + 3} L${cx - 1},${cy + 3} L${cx - 5},${cy + r * 0.62} L${cx + 9},${cy - 3} L${cx + 1},${cy - 3} Z" fill="${INK}" opacity=".8"/>`,
    shield: (cx, cy, r) => `<path d="M${cx},${cy - r * 0.5} l${r * 0.36},${r * 0.16} l-${r * 0.04},${r * 0.22} q-${r * 0.32},${r * 0.36} -${r * 0.32},${r * 0.02} l-${r * 0.04},-${r * 0.22} z" fill="${INK}" opacity=".75"/>`,
    cdn: (cx, cy, r) => `<g stroke="${INK}" stroke-width="1.3" fill="none" opacity=".5">
        <circle cx="${cx}" cy="${cy}" r="${r * 0.4}"/>
        <ellipse cx="${cx}" cy="${cy}" rx="${r * 0.17}" ry="${r * 0.4}"/>
        <path d="M${cx - r * 0.4},${cy} L${cx + r * 0.4},${cy}"/>
      </g>`,
    db: (cx, cy, r) => `<g stroke="${INK}" stroke-width="1.3" fill="none" opacity=".45">
        <path d="M${cx - r * 0.22},${cy - r * 0.1} L${cx - r * 0.22},${cy + r * 0.24} M${cx + r * 0.22},${cy - r * 0.1} L${cx + r * 0.22},${cy + r * 0.24}"/>
        <path d="M${cx - r * 0.22},${cy} L${cx + r * 0.22},${cy} M${cx - r * 0.22},${cy + r * 0.12} L${cx + r * 0.22},${cy + r * 0.12}"/>
      </g>`,
  };

  const BOTTOM = {
    laptop: 42, crowd: 40, database: 24, cache: 28, balancer: 56, cdn: 34,
    queue: 30, shield: 66, window: 4, server: 32, box: 29,
  };

  const HEIGHT = {
    laptop: 110, crowd: 55, database: 96, cache: 74, balancer: 76, cdn: 78,
    queue: 80, shield: 78, window: 100, server: 96, box: 86,
  };

  function drawProp(kind, cx, baseY, pal, scale) {
    const s = scale || 1;
    switch (kind) {
      case 'laptop': return drawLaptop(cx, baseY, pal);
      case 'crowd': return drawCrowd(cx, baseY, pal);
      case 'database': return drawCylinder(cx, baseY, 58 * s, 84 * s, pal) + GLYPH.db(cx, baseY - 92 * s, 68);
      case 'cache': return drawBox(cx, baseY, 56 * s, 58 * s, pal) + GLYPH.cache(cx, baseY - 64 * s, 24);
      case 'balancer': return drawHex(cx, baseY, 62 * s, 38 * s, pal, GLYPH.balancer);
      case 'cdn': return drawCloud(cx, baseY, 64 * s, 34 * s, pal) + GLYPH.cdn(cx, baseY - 52 * s, 50);
      case 'queue': return drawQueue(cx, baseY, pal);
      case 'shield': return drawShield(cx, baseY, 56 * s, 28 * s, pal) + GLYPH.shield(cx, baseY - 42 * s, 50);
      case 'window': return drawWindow(cx, baseY, pal);
      case 'server': return drawBox(cx, baseY, 62 * s, 84 * s, pal, (g) => serverDeco(cx, g, pal));
      default: return drawBox(cx, baseY, 56 * s, 66 * s, pal, (g, p) => `
        <path d="M${f1(cx - g.a * 0.42)},${f1(g.topY)} L${f1(cx + g.a * 0.42)},${f1(g.topY)}" stroke="${p === pal ? INK : INK}" stroke-width="1.1" opacity=".28"/>
        <circle cx="${f1(cx)}" cy="${f1(g.topY + 22)}" r="4" fill="none" stroke="${INK}" stroke-width="1.2" opacity=".35"/>`);
    }
  }

  /* ---------- المشهد ---------- */
  const NS = 'http://www.w3.org/2000/svg';
  const ICON = { crowd: 'user', laptop: 'user', balancer: 'balance', database: 'database', cache: 'bolt', cdn: 'cloud', queue: 'queue', shield: 'shield', window: 'window', server: 'server', box: 'box' };
  const FAIL_RE = /(وقع|يقع|وقعت|فشل|يفشل|عطل|تعطل|مات|بيموت|خطأ|غلط|crash|fail|down|error|timeout)/i;
  const ease = (t) => (t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2);

  function layout(n) {
    const DX = 200, DY = 200;
    const cols = n <= 4 ? n : Math.ceil(n / 2);
    return Array.from({ length: n }, (_, i) => {
      const row = Math.floor(i / cols);
      const c0 = i % cols;
      const col = row % 2 ? cols - 1 - c0 : c0;
      const x = col * DX + (row % 2 ? DX * 0.35 : 0);
      const y = row * DY + (col % 2 ? -52 : 0);
      return { x, y };
    });
  }

  function Scene(host, opts) {
    const isStatic = !!opts.static;
    const nodes = (opts.nodes || []).slice();
    const frames = (opts.frames || []).slice();
    const n = nodes.length;
    if (!n || !host) return null;

    const pos = layout(n).map((p, i) => ({ x: p.x, y: p.y, kind: ((opts.kinds && opts.kinds[i]) || kindOf(nodes[i])), name: nodes[i] }));
    let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
    pos.forEach((p) => {
      const h = HEIGHT[p.kind] || 90;
      minX = Math.min(minX, p.x - 92); maxX = Math.max(maxX, p.x + 92);
      minY = Math.min(minY, p.y - h - 40); maxY = Math.max(maxY, p.y + 74);
    });
    let vw = maxX - minX, vh = maxY - minY;
    const MINW = 640, MINH = 400;
    const cxm = (minX + maxX) / 2, cym = (minY + maxY) / 2;
    vw = Math.max(vw + 30, MINW); vh = Math.max(vh + 30, MINH);
    const VBX = cxm - vw / 2, VBY = cym - vh / 2;

    const svg = document.createElementNS(NS, 'svg');
    svg.setAttribute('class', 'stage-svg');
    svg.setAttribute('viewBox', `${f1(VBX)} ${f1(VBY)} ${f1(vw)} ${f1(vh)}`);
    svg.setAttribute('preserveAspectRatio', 'xMidYMid meet');
    svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', opts.title || (document.documentElement.lang === 'en' ? 'Animated diagram' : 'رسم توضيحي متحرك'));
    host.innerHTML = '';
    host.appendChild(svg);
    svg.innerHTML = `<defs>
      <pattern id="isoFloor" width="40" height="23.1" patternUnits="userSpaceOnUse" patternTransform="translate(0 0)">
        <path d="M0 11.55 20 0l20 11.55L20 23.1z" fill="none" stroke="var(--line-strong)" stroke-width=".7" opacity=".45"/>
      </pattern>
      <linearGradient id="isoSheen" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".7"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
      <linearGradient id="isoShade" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#2a1a08" stop-opacity=".22"/></linearGradient>
      <marker id="isoArrow" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M1,1 L9,5 L1,9 z" fill="var(--ink)"/></marker>
      <filter id="isoGlow" x="-40%" y="-40%" width="180%" height="180%"><feGaussianBlur stdDeviation="8" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
    </defs>
    <g class="cam"><rect class="floor" x="${f1(VBX - 400)}" y="${f1(VBY - 300)}" width="${f1(vw + 800)}" height="${f1(vh + 600)}" fill="url(#isoFloor)" opacity=".8"/>
    <g class="layer-links"></g><g class="layer-ents"></g><g class="layer-packets"></g><g class="layer-over"></g></g>
    <g class="meter" opacity="0"><rect class="meter-bg" rx="16" height="34"/><text class="meter-num" dominant-baseline="central" text-anchor="middle" font-size="18"></text></g>`;
    const cam = svg.querySelector('.cam');
    const gLinks = svg.querySelector('.layer-links');
    const gEnts = svg.querySelector('.layer-ents');
    const gPk = svg.querySelector('.layer-packets');
    const gOver = svg.querySelector('.layer-over');
    const meter = svg.querySelector('.meter');
    const meterTxt = meter.querySelector('.meter-num');
    const meterBg = meter.querySelector('.meter-bg');
    const hasMs = !isStatic && frames.some((f) => f.ms != null);
    const reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    let msShown = 0;
    function paintMeter(v, tone) {
      if (!hasMs) return;
      meterTxt.textContent = '⏱ ' + Math.round(v) + ' ms';
      meter.setAttribute('class', 'meter' + (tone ? ' meter--' + tone : ''));
      meter.setAttribute('opacity', 1);
      let tw = 90; try { tw = meterTxt.getComputedTextLength(); } catch (e) {}
      const w = Math.max(110, tw + 30), cx = VBX + vw / 2, y0 = VBY + vh - 46;
      meterBg.setAttribute('x', f1(cx - w / 2)); meterBg.setAttribute('y', f1(y0)); meterBg.setAttribute('width', f1(w));
      meterTxt.setAttribute('x', f1(cx)); meterTxt.setAttribute('y', f1(y0 + 17.5));
    }

    /* العناصر */
    const entEls = pos.map((p, i) => {
      const pal = PALETTE[i % PALETTE.length];
      const k = 1;
      const h = HEIGHT[p.kind] || 90;
      const g = document.createElementNS(NS, 'g');
      g.setAttribute('class', 'ent is-hidden');
      g.innerHTML = `<ellipse class="halo" cx="${f1(p.x)}" cy="${f1(p.y - h * 0.45)}" rx="${f1(h * 0.78)}" ry="${f1(h * 0.62)}" fill="${pal.top}" opacity="0" filter="url(#isoGlow)"/>
        <ellipse cx="${f1(p.x)}" cy="${f1(p.y + 6)}" rx="${p.kind === 'crowd' ? 84 : 56}" ry="${p.kind === 'crowd' ? 17 : 12}" fill="#3c2814" opacity=".12"/>
        <g class="ent-body">${drawProp(p.kind, p.x, p.y, pal, k)}</g>`;
      const ly = p.y + Math.max(30, (BOTTOM[p.kind] || 30) + 16);
      const lbl = document.createElementNS(NS, 'g');
      lbl.setAttribute('class', 'pill');
      lbl.innerHTML = `<rect class="pill-bg" rx="13" height="26"/><svg class="pill-ico-wrap" width="15" height="15" style="color:var(--ink)"><use href="#i-${ICON[p.kind] || 'box'}" class="pill-ico"/></svg><text class="pill-txt" font-size="12.5" dominant-baseline="central"></text>`;
      lbl.querySelector('text').textContent = p.name;
      g.appendChild(lbl);
      lbl.__at = { x: p.x, y: ly };
      gEnts.appendChild(g);
      return g;
    });
    function layPills() {
      entEls.forEach((g) => {
        const lbl = g.querySelector('.pill');
        const t = lbl.querySelector('text');
        let tw = 40;
        try { tw = t.getComputedTextLength(); } catch (e) { tw = String(t.textContent).length * 7.4; }
        if (!tw) tw = String(t.textContent).length * 7.4;
        const w = tw + 15 + 28;
        const x0 = lbl.__at.x - w / 2, y0 = lbl.__at.y;
        const bg = lbl.querySelector('.pill-bg');
        bg.setAttribute('x', f1(x0)); bg.setAttribute('y', f1(y0)); bg.setAttribute('width', f1(w));
        const ic = lbl.querySelector('svg');
        ic.setAttribute('x', f1(x0 + 8)); ic.setAttribute('y', f1(y0 + 5.5));
        t.setAttribute('x', f1(x0 + 28)); t.setAttribute('y', f1(y0 + 13.5));
      });
    }
    requestAnimationFrame(layPills);
    setTimeout(layPills, 400);

    /* الأسهم */
    const edges = {};
    function anchor(i) { const p = pos[i]; return { x: p.x, y: p.y - (HEIGHT[p.kind] || 90) * 0.38 }; }
    function getEdge(a, b, dashed) {
      const key = a + '>' + b;
      if (edges[key]) return edges[key];
      const A = anchor(a), B = anchor(b);
      const dx = B.x - A.x, dy = B.y - A.y, len = Math.hypot(dx, dy) || 1;
      const ux = dx / len, uy = dy / len, cut = 62;
      const x1 = A.x + ux * cut, y1 = A.y + uy * cut * 0.8, x2 = B.x - ux * (cut + 4), y2 = B.y - uy * (cut + 4) * 0.8;
      const p = document.createElementNS(NS, 'path');
      p.setAttribute('d', `M${f1(x1)},${f1(y1)} L${f1(x2)},${f1(y2)}`);
      p.setAttribute('class', 'link' + (dashed ? ' link--dashed' : '') + ' is-hidden');
      p.setAttribute('marker-end', 'url(#isoArrow)');
      p.style.opacity = 0;
      gLinks.appendChild(p);
      edges[key] = { el: p, a, b, len: p.getTotalLength() };
      return edges[key];
    }
    for (let i = 0; i < n - 1; i++) getEdge(i, i + 1, false);

    /* حالة التشغيل */
    let current = 0, paused = false, raf = null, lastT = 0, clock = 0, seq = null, timeline = [];
    let info = { added: [], moved: [], hl: [] };
    let lastFx = -1;
    const zoom = { k: 1, x: 0, y: 0 };

    function revealedUpTo(idx) {
      const set = new Set();
      if (isStatic) { for (let i = 0; i < n; i++) set.add(i); return set; }
      for (let f = 0; f <= idx && f < frames.length; f++) (frames[f].hl || []).forEach((i) => { if (i >= 0 && i < n) set.add(i); });
      return set;
    }

    function clearTransient() {
      gPk.innerHTML = '';
      gOver.innerHTML = '';
    }

    function buildTimeline(hl, failAt) {
      // قايمة مقاطع: كل مقطع حزمة بتتحرك على سهم
      const segs = [];
      const chain = hl.filter((v, k) => k === 0 || v !== hl[k - 1]);
      for (let k = 0; k < chain.length - 1; k++) {
        const e = getEdge(chain[k], chain[k + 1], Math.abs(chain[k] - chain[k + 1]) !== 1);
        segs.push({ e, dir: 1, kind: 'req', to: chain[k + 1] });
      }
      if (failAt == null) for (let k = chain.length - 2; k >= 0; k--) segs.push({ e: getEdge(chain[k], chain[k + 1], false), dir: -1, kind: 'res', to: chain[k] });
      return segs;
    }

    function startLoop(hl, text) {
      if (raf) cancelAnimationFrame(raf);
      clearTransient();
      const failed = FAIL_RE.test(text || '') && !isStatic && hl.length >= 2;
      const failAt = failed ? hl[hl.length - 1] : null;
      timeline = buildTimeline(hl, failAt);
      if (!timeline.length) { raf = null; return; }
      const HOP = 760, GAP = 1000;
      const total = timeline.length * HOP + GAP;
      const pk = document.createElementNS(NS, 'g');
      pk.setAttribute('class', 'pkt pkt--req');
      pk.innerHTML = '<circle r="6.5"/>';
      const trail = [0.5, 0.3, 0.16].map((o, k) => { const c = document.createElementNS(NS, 'circle'); c.setAttribute('class', 'pkt-trail'); c.setAttribute('r', 5.5 - k * 1.3); c.setAttribute('opacity', 0); c.style.setProperty('--o', o); gPk.appendChild(c); return c; });
      const hist = [];
      gPk.appendChild(pk);
      const fr = frames[current] || {};
      const msFrom = msShown;
      const msTo = fr.ms != null ? fr.ms : null;
      clock = 0; lastT = 0;
      let fired = -1;
      function fx(i, ok) {
        const p = pos[i];
        const cy = p.y - (HEIGHT[p.kind] || 90) * 0.5;
        const g = document.createElementNS(NS, 'g');
        g.setAttribute('class', 'fx ' + (ok ? 'fx--ok' : 'fx--fail'));
        g.innerHTML = ok
          ? `<circle class="fx-ring" cx="${f1(p.x)}" cy="${f1(cy)}" r="26"/>`
          : `<circle class="fx-ring" cx="${f1(p.x)}" cy="${f1(cy)}" r="18"/><path class="fx-x" d="M${f1(p.x - 6)},${f1(cy - 6)} L${f1(p.x + 6)},${f1(cy + 6)} M${f1(p.x + 6)},${f1(cy - 6)} L${f1(p.x - 6)},${f1(cy + 6)}"/>`;
        gOver.appendChild(g);
        setTimeout(() => g.remove(), 900);
      }
      function tick(now) {
        if (!lastT) lastT = now;
        const dt = Math.min(64, now - lastT); lastT = now;
        if (!paused) clock += dt;
        const c = clock % total;
        if (c < timeline.length * HOP) {
          const si = Math.floor(c / HOP);
          const seg = timeline[si];
          const t = ease((c - si * HOP) / HOP);
          const L = seg.e.len;
          const pt = seg.e.el.getPointAtLength(seg.dir > 0 ? t * L : (1 - t) * L);
          pk.setAttribute('transform', `translate(${f1(pt.x)} ${f1(pt.y)})`);
          pk.setAttribute('class', 'pkt ' + (seg.kind === 'res' ? 'pkt--back' : failed && si === timeline.length - 1 ? 'pkt--fail' : 'pkt--req'));
          pk.style.opacity = 1;
          hist.unshift([pt.x, pt.y]); if (hist.length > 14) hist.pop();
          trail.forEach((c, k) => { const h = hist[(k + 1) * 3]; if (h) { c.setAttribute('cx', f1(h[0])); c.setAttribute('cy', f1(h[1])); c.setAttribute('opacity', c.style.getPropertyValue('--o')); } });
          if (msTo != null) {
            const q = reduce ? 1 : ease(Math.min(1, c / (timeline.length * HOP * 0.92)));
            paintMeter(msFrom + (msTo - msFrom) * q, fr.tone);
          }
          const arrivedIdx = si + (t > 0.97 ? 1 : 0);
          if (arrivedIdx !== fired && t > 0.97) {
            fired = arrivedIdx;
            fx(seg.to, true);
          }
        } else {
          pk.style.opacity = 0;
          trail.forEach((c) => c.setAttribute('opacity', 0));
          if (msTo != null) { paintMeter(msTo, fr.tone); msShown = msTo; }
          if (fired !== -2) { fired = -2; if (failAt != null) fx(failAt, false); }
        }
        if (c < 30) fired = -1;
        raf = requestAnimationFrame(tick);
      }
      raf = requestAnimationFrame(tick);
    }

    function applyZoom() {
      cam.setAttribute('transform', `translate(${f1(zoom.x)} ${f1(zoom.y)}) scale(${f1(zoom.k * 1000) / 1000})`);
      if (opts.onZoom) opts.onZoom(zoom.k !== 1 || zoom.x !== 0 || zoom.y !== 0);
      host.classList.toggle('is-zoomed', zoom.k !== 1 || zoom.x !== 0 || zoom.y !== 0);
    }
    function fit() { zoom.k = 1; zoom.x = 0; zoom.y = 0; applyZoom(); }
    function zoomBy(f, cx, cy) {
      const k2 = Math.max(0.6, Math.min(3, zoom.k * f));
      const r = k2 / zoom.k;
      const pt = { x: cx == null ? VBX + vw / 2 : cx, y: cy == null ? VBY + vh / 2 : cy };
      zoom.x = pt.x - (pt.x - zoom.x) * r; zoom.y = pt.y - (pt.y - zoom.y) * r; zoom.k = k2;
      applyZoom();
    }
    function svgPoint(ev) {
      const r = svg.getBoundingClientRect();
      const s = Math.min(r.width / vw, r.height / vh);
      const ox = r.left + (r.width - vw * s) / 2, oy = r.top + (r.height - vh * s) / 2;
      return { x: VBX + (ev.clientX - ox) / s, y: VBY + (ev.clientY - oy) / s, s };
    }
    const onWheel = (ev) => {
      if (document.documentElement.getAttribute('data-layout') === 'stack') return;
      ev.preventDefault();
      const p = svgPoint(ev);
      zoomBy(ev.deltaY < 0 ? 1.12 : 1 / 1.12, p.x, p.y);
    };
    let drag = null;
    const onDown = (ev) => {
      if (!host.classList.contains('is-zoomed')) return;
      const p = svgPoint(ev);
      drag = { sx: ev.clientX, sy: ev.clientY, x: zoom.x, y: zoom.y, s: p.s };
      host.classList.add('is-dragging');
      try { host.setPointerCapture(ev.pointerId); } catch (e) {}
    };
    const onMove = (ev) => {
      if (!drag) return;
      zoom.x = drag.x + (ev.clientX - drag.sx) / drag.s; zoom.y = drag.y + (ev.clientY - drag.sy) / drag.s;
      applyZoom();
    };
    const onUp = () => { drag = null; host.classList.remove('is-dragging'); };
    if (!isStatic) {
      host.addEventListener('wheel', onWheel, { passive: false });
      host.addEventListener('pointerdown', onDown);
      host.addEventListener('pointermove', onMove);
      host.addEventListener('pointerup', onUp);
      host.addEventListener('pointercancel', onUp);
      host.addEventListener('dblclick', fit);
    }

    function setFrame(idx, animate) {
      const f = frames[idx];
      if (!f) return info;
      const prev = new Set(); for (let k = 0; k < idx; k++) (frames[k].hl || []).forEach((i) => prev.add(i));
      current = idx;
      const hl = (f.hl || []).filter((i) => i >= 0 && i < n);
      const shown = revealedUpTo(idx);
      const added = hl.filter((i) => !prev.has(i) && !isStatic);
      entEls.forEach((el, i) => {
        const vis = shown.has(i);
        const on = !isStatic && hl.indexOf(i) >= 0;
        el.classList.toggle('is-hidden', !vis);
        el.classList.toggle('is-on', on);
        el.classList.toggle('is-dim', !isStatic && vis && hl.length > 0 && !on);
        const halo = el.querySelector('.halo'); if (halo) halo.setAttribute('opacity', on ? '.55' : '0');
        const body = el.querySelector('.ent-body'); if (body) body.style.transitionDelay = (animate === false ? 0 : Math.min(i * 35, 200)) + 'ms';
      });
      Object.keys(edges).forEach((k) => {
        const e = edges[k];
        const vis = shown.has(e.a) && shown.has(e.b) && (e.b === e.a + 1 || hl.indexOf(e.a) >= 0 && hl.indexOf(e.b) >= 0);
        e.el.style.opacity = vis ? (isStatic ? 0.9 : 1) : 0;
        const act = !isStatic && hl.indexOf(e.a) >= 0 && hl.indexOf(e.b) >= 0 && Math.abs(hl.indexOf(e.a) - hl.indexOf(e.b)) === 1;
        e.el.classList.toggle('link--off', vis && !isStatic && !act);
      });
      // مكان الوصلة المستعملة: شغّالة بس
      if (animate !== false && !isStatic) {
        hl.forEach((i) => {
          const p = pos[i];
          const s = document.createElementNS(NS, 'ellipse');
          s.setAttribute('class', 'spot'); s.setAttribute('cx', f1(p.x)); s.setAttribute('cy', f1(p.y + 6)); s.setAttribute('rx', 64); s.setAttribute('ry', 22);
          gOver.appendChild(s); setTimeout(() => s.remove(), 1600);
        });
      }
      const moved = [];
      for (let k = 0; k < hl.length - 1; k++) moved.push([hl[k], hl[k + 1]]);
      info = { added, moved, hl, label: f.label || '', ms: f.ms == null ? null : f.ms };
      if (hasMs && f.ms == null) meter.setAttribute('opacity', 0);
      if (hasMs && reduce && f.ms != null) { paintMeter(f.ms, f.tone); msShown = f.ms; }
      const chain = hl.length >= 2 ? hl : (isStatic ? nodes.map((_, i) => i) : []);
      if (chain.length >= 2) startLoop(chain, f.text || ''); else { if (raf) cancelAnimationFrame(raf); raf = null; clearTransient(); }
      if (f.badge && hl.length) {
        const bi = (f.badge_at != null && f.badge_at >= 0 && f.badge_at < n) ? f.badge_at : hl[hl.length - 1];
        const p = pos[bi], h = HEIGHT[p.kind] || 90;
        const g = document.createElementNS(NS, 'g');
        g.setAttribute('class', 'badge badge--' + (f.tone || 'info'));
        g.innerHTML = '<rect class="badge-bg" rx="12" height="24"/><text class="badge-txt" font-size="12.5" dominant-baseline="central" text-anchor="middle"></text>';
        const t = g.querySelector('text'); t.textContent = f.badge; gOver.appendChild(g);
        let tw = 50; try { tw = t.getComputedTextLength(); } catch (e) {}
        const w = tw + 24, by = p.y - h - 30, bg = g.querySelector('rect');
        bg.setAttribute('x', f1(p.x - w / 2)); bg.setAttribute('y', f1(by)); bg.setAttribute('width', f1(w));
        t.setAttribute('x', f1(p.x)); t.setAttribute('y', f1(by + 13));
      }
      // تسمية السهم
      if (f.label && hl.length >= 2) {
        const a = anchor(hl[0]), b = anchor(hl[1]);
        const mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2 - 22;
        const g = document.createElementNS(NS, 'g');
        g.setAttribute('class', 'link-label');
        g.innerHTML = `<rect class="pill-bg" rx="12" height="24"/><text class="pill-txt" font-size="12" dominant-baseline="central" text-anchor="middle"></text>`;
        const t = g.querySelector('text'); t.textContent = f.label; gOver.appendChild(g);
        let tw = 40; try { tw = t.getComputedTextLength(); } catch (e) {}
        const w = tw + 22, bg = g.querySelector('rect');
        bg.setAttribute('x', f1(mx - w / 2)); bg.setAttribute('y', f1(my - 12)); bg.setAttribute('width', f1(w));
        t.setAttribute('x', f1(mx)); t.setAttribute('y', f1(my + 1));
      }
      return info;
    }

    function replay() { paused = false; fit(); setFrame(current, true); }
    function pause() { paused = true; }
    function play() { paused = false; }
    function destroy() {
      if (raf) cancelAnimationFrame(raf);
      host.removeEventListener('wheel', onWheel); host.removeEventListener('pointerdown', onDown);
      host.removeEventListener('pointermove', onMove); host.removeEventListener('pointerup', onUp);
      host.removeEventListener('dblclick', fit);
      host.classList.remove('is-zoomed', 'is-dragging');
      svg.remove();
    }

    return { setFrame, replay, pause, play, fit, zoomBy, destroy, isPaused: () => paused, info: () => info, nodeKinds: pos.map((p) => p.kind), positions: pos };
  }

  window.IsoScene = Scene;
})();
