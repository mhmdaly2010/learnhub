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
      top: `<polygon points="${p([T, R, B, L])}" fill="${pal.top}" stroke="${INK}" stroke-width="1.8" stroke-linejoin="round"/>`,
      left: `<polygon points="${p([L, B, B2, L2])}" fill="${pal.left}" stroke="${INK}" stroke-width="1.8" stroke-linejoin="round"/>`,
      right: `<polygon points="${p([B, R, R2, B2])}" fill="${pal.right}" stroke="${INK}" stroke-width="1.8" stroke-linejoin="round"/>`,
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
  function Scene(host, opts) {
    const isStatic = !!opts.static;
    const nodes = (opts.nodes || []).slice();
    const frames = (opts.frames || []).slice();
    const n = nodes.length;
    if (!n || !host) return null;

    const marginX = 60;
    const spanX = VB.w - marginX * 2;
    const stepX = n > 1 ? spanX / (n - 1) : 0;
    const pos = nodes.map((name, i) => {
      const x = VB.w - marginX - i * stepX; // RTL: البداية من اليمين
      const wave = Math.sin((i / Math.max(1, n - 1)) * Math.PI * 1.55);
      const y = 300 - wave * 30;
      return { x, y, kind: kindOf(name), name };
    });

    const svgNS = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(svgNS, 'svg');
    svg.setAttribute('viewBox', `0 0 ${VB.w} ${VB.h}`);
    svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', opts.title || 'رسم توضيحي متحرك');
    host.innerHTML = '';
    host.appendChild(svg);

    const defs = document.createElementNS(svgNS, 'defs');
    defs.innerHTML = `<marker id="isoArrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
        <path d="M0,0 L10,5 L0,10 z" fill="#34302b" opacity=".5"/></marker>
      <filter id="isoGlow" x="-40%" y="-40%" width="180%" height="180%">
        <feGaussianBlur stdDeviation="7" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>`;
    svg.appendChild(defs);

    const gEdges = document.createElementNS(svgNS, 'g');
    const gNodes = document.createElementNS(svgNS, 'g');
    const gPackets = document.createElementNS(svgNS, 'g');
    svg.appendChild(gEdges);
    svg.appendChild(gNodes);
    svg.appendChild(gPackets);

    const edgeEls = [];
    for (let i = 0; i < n - 1; i++) {
      const a = pos[i], b = pos[i + 1];
      const mx = (a.x + b.x) / 2;
      const my = (a.y + b.y) / 2 - 30;
      const p = document.createElementNS(svgNS, 'path');
      p.setAttribute('d', `M${f1(a.x)},${f1(a.y - 8)} Q${f1(mx)},${f1(my)} ${f1(b.x)},${f1(b.y - 8)}`);
      p.setAttribute('class', 'iso-edge');
      p.setAttribute('marker-end', 'url(#isoArrow)');
      gEdges.appendChild(p);
      edgeEls.push(p);
    }

    const spacing = n > 1 ? spanX / (n - 1) : spanX;
    const k = Math.max(0.78, Math.min(n <= 4 ? 1.7 : n <= 6 ? 1.5 : 1.25, (spacing * 1.02) / 138));
    const nodeEls = pos.map((p, i) => {
      const pal = PALETTE[i % PALETTE.length];
      const g = document.createElementNS(svgNS, 'g');
      g.setAttribute('class', 'iso-node');
      const h = HEIGHT[p.kind] || 90;
      g.innerHTML = `<ellipse class="halo" cx="${f1(p.x)}" cy="${f1(p.y - h * 0.45)}" rx="${f1(h * 0.78)}" ry="${f1(h * 0.62)}"
          fill="${pal.top}" opacity="0" filter="url(#isoGlow)"/>
        <ellipse cx="${f1(p.x)}" cy="${f1(p.y + 5)}" rx="${p.kind === 'crowd' ? 78 : 46}" ry="${p.kind === 'crowd' ? 14 : 9}"
          fill="#3c2814" opacity="0.10"/>
        <g class="prop" transform="translate(${f1(p.x)},${f1(p.y)}) scale(${k}) translate(${f1(-p.x)},${f1(-p.y)})">${drawProp(p.kind, p.x, p.y, pal, 1)}</g>`;
      const w = approxW(p.name);
      const ly = p.y + Math.max(26, (BOTTOM[p.kind] || 30) * k + 12);
      const lbl = document.createElementNS(svgNS, 'g');
      lbl.setAttribute('class', 'lbl');
      lbl.innerHTML = `<rect x="${f1(p.x - w / 2)}" y="${f1(ly)}" width="${w}" height="24" rx="12"
          fill="#fbf7f1" stroke="${INK}" stroke-width="1.4"/>
        <text x="${f1(p.x)}" y="${f1(ly + 16)}" text-anchor="middle" font-size="12.5" font-weight="700"
          font-family="'JetBrains Mono','IBM Plex Sans Arabic',sans-serif" fill="${INK}">${esc(p.name)}</text>`;
      g.appendChild(lbl);
      gNodes.appendChild(g);
      return g;
    });

    let current = -1;
    let raf = null;
    let paused = false;
    let packets = [];

    function clearPackets() {
      packets.forEach((pk) => pk.el.remove());
      packets = [];
      if (raf) cancelAnimationFrame(raf);
      raf = null;
    }

    function loop(mode, edges) {
      clearPackets();
      if (!edges.length) return;
      const t0 = performance.now();
      const DUR = mode === 'burst' ? 1500 : 2400;
      edges.forEach((ei) => {
        const path = edgeEls[ei];
        if (!path) return;
        const len = path.getTotalLength();
        const count = mode === 'burst' ? 2 : 1;
        for (let j = 0; j < count; j++) {
          const c = document.createElementNS(svgNS, 'circle');
          c.setAttribute('r', mode === 'burst' ? '4' : '3.4');
          c.setAttribute('class', 'iso-packet');
          c.setAttribute('opacity', '0');
          gPackets.appendChild(c);
          packets.push({ el: c, path, len, offset: j / count });
        }
      });
      function tick(now) {
        if (paused) { raf = requestAnimationFrame(tick); return; }
        const el = now - t0;
        if (el > DUR * 2) { loop(mode, edges); return; }
        packets.forEach((pk) => {
          const t = (el / DUR + pk.offset) % 1;
          const pt = pk.path.getPointAtLength(t * pk.len);
          pk.el.setAttribute('cx', f1(pt.x));
          pk.el.setAttribute('cy', f1(pt.y));
          pk.el.setAttribute('opacity', String(Math.min(1, Math.sin(t * Math.PI) * 1.7)));
        });
        raf = requestAnimationFrame(tick);
      }
      raf = requestAnimationFrame(tick);
    }

    function activeEdgeIdx() {
      return edgeEls.map((e, i) => (e.classList.contains('on') ? i : -1)).filter((i) => i >= 0);
    }

    function setFrame(idx, animate) {
      const f = frames[idx];
      if (!f) return;
      current = idx;
      const hl = (f.hl || []).filter((i) => i >= 0 && i < n);
      nodeEls.forEach((el, i) => {
        const on = hl.indexOf(i) >= 0;
        el.classList.toggle('on', on && !isStatic);
        el.classList.toggle('dim', !isStatic && hl.length > 0 && !on);
        el.querySelector('.prop').style.transitionDelay = (animate === false ? 0 : Math.min(i * 35, 200)) + 'ms';
      });
      edgeEls.forEach((e) => e.classList.remove('on'));
      if (isStatic) { clearPackets(); return; }
      const activeEdges = [];
      for (let k = 0; k < hl.length - 1; k++) {
        if (Math.abs(hl[k] - hl[k + 1]) === 1) activeEdges.push(Math.min(hl[k], hl[k + 1]));
      }
      activeEdges.forEach((ei) => edgeEls[ei] && edgeEls[ei].classList.add('on'));
      loop(activeEdges.length ? 'burst' : 'idle', activeEdges.length ? activeEdges : activeEdgeIdx());
    }

    function replay() { paused = false; setFrame(current, true); }
    function pause() { paused = true; }
    function play() { paused = false; if (!raf) loop('idle', activeEdgeIdx()); }
    function destroy() { clearPackets(); svg.remove(); }

    return { setFrame, replay, pause, play, destroy, nodeKinds: pos.map((p) => p.kind), positions: pos };
  }

  window.IsoScene = Scene;
})();
