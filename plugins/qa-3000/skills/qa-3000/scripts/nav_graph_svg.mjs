// Draws the navigation map as one SVG; run by `nav_graph.py picture --write` as `bun run nav_graph_svg.mjs`
// with the picture data (nav_graph.py picture_data) on stdin, the SVG on stdout.
//
// ELK (elkjs 0.9.3, fetched by bun on first run) lays it out: one partition per journey stage, so the
// stages are columns in order left to right; routes inside a stage stay out of the layout and are drawn as
// arcs on the column's right side, which keeps each stage in one column. Every route end has its own
// port, so a hub like Home spreads its arrows along its side. Text widths come from a metrics table, not a
// DOM, so the same data gives the same picture on every machine.

const ACCENT = ['#f59e0b', '#ec4899', '#6366f1', '#10b981', '#0ea5e9', '#8b5cf6', '#f97316', '#64748b', '#f43f5e', '#14b8a6'];
const SANS = 'Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif';
const MONO = 'ui-monospace, "SF Mono", Menlo, Consolas, monospace';
// Helvetica-like advance widths in em, padded 8% for heavier system faces.
const EM = { a: .556, b: .556, c: .5, d: .556, e: .556, f: .278, g: .556, h: .556, i: .222, j: .222, k: .5, l: .222, m: .833,
  n: .556, o: .556, p: .556, q: .556, r: .333, s: .5, t: .278, u: .556, v: .5, w: .722, x: .5, y: .5, z: .5, '-': .333, '_': .556,
  '/': .278, ':': .278, '.': .278, ',': .278, ' ': .278, '+': .584, '(': .333, ')': .333, '·': .278, '—': 1, '<': .584, '>': .584 };
const textW = (t, px, mono) => mono ? t.length * px * .6
  : [...t].reduce((w, c) => w + (EM[c] ?? (/[0-9]/.test(c) ? .556 : /[A-Z]/.test(c) ? .667 : .6)), 0) * px * 1.08;
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const r1 = v => Math.round(v * 10) / 10;

function curve(pts) {                         // ELK spline sections: start, then control points and ends
  if (pts.length >= 4 && (pts.length - 1) % 3 === 0) {
    let d = `M${r1(pts[0].x)},${r1(pts[0].y)}`;
    for (let i = 1; i < pts.length; i += 3) d += ` C${r1(pts[i].x)},${r1(pts[i].y)} ${r1(pts[i + 1].x)},${r1(pts[i + 1].y)} ${r1(pts[i + 2].x)},${r1(pts[i + 2].y)}`;
    return d;
  }
  let d = `M${r1(pts[0].x)},${r1(pts[0].y)}`;   // otherwise a polyline with rounded corners
  for (let i = 1; i < pts.length - 1; i++) {
    const a = pts[i - 1], b = pts[i], c = pts[i + 1];
    const l1 = Math.hypot(b.x - a.x, b.y - a.y) || 1, l2 = Math.hypot(c.x - b.x, c.y - b.y) || 1, r = Math.min(16, l1 / 2, l2 / 2);
    d += ` L${r1(b.x - (b.x - a.x) / l1 * r)},${r1(b.y - (b.y - a.y) / l1 * r)} Q${r1(b.x)},${r1(b.y)} ${r1(b.x + (c.x - b.x) / l2 * r)},${r1(b.y + (c.y - b.y) / l2 * r)}`;
  }
  const z = pts[pts.length - 1];
  return d + ` L${r1(z.x)},${r1(z.y)}`;
}

export async function renderNavSvg(D, elk) {
  const stageOf = Object.fromEntries(D.nodes.map(n => [n.id, n.stage]));
  const pf = n => (n.platforms || []).length ? ' · ' + n.platforms.join(', ') : '';
  const NW = n => Math.ceil(Math.max(textW(n.id, 14), textW((n.kind || '') + pf(n), 11, true)) + 34), NH = 48;
  const cross = D.edges.map((e, i) => ({ e, i })).filter(x => stageOf[x.e.s] !== stageOf[x.e.t]);
  const graph = { id: 'root', layoutOptions: {
      'elk.algorithm': 'layered', 'elk.direction': 'RIGHT', 'elk.partitioning.activate': 'true',
      'elk.separateConnectedComponents': 'false', 'elk.edgeRouting': 'SPLINES', 'elk.layered.edgeRouting.splines.mode': 'CONSERVATIVE',
      'elk.layered.spacing.nodeNodeBetweenLayers': '96', 'elk.spacing.nodeNode': '20', 'elk.spacing.edgeEdge': '12',
      'elk.spacing.edgeNode': '18', 'elk.edgeLabels.placement': 'CENTER', 'elk.layered.thoroughness': '60',
      // screens keep their journey order down each column: a funnel reads top to bottom as it is walked
      'elk.layered.considerModelOrder.strategy': 'NODES_AND_EDGES', 'elk.layered.crossingMinimization.forceNodeModelOrder': 'true',
      'elk.layered.nodePlacement.strategy': 'NETWORK_SIMPLEX', 'elk.padding': '[top=150,left=40,bottom=110,right=40]' },
    children: D.nodes.map(n => ({ id: n.id, width: NW(n), height: NH,
      layoutOptions: { 'elk.partitioning.partition': String(n.stage), 'elk.portConstraints': 'FIXED_SIDE',
        'elk.nodeSize.constraints': '[PORTS, MINIMUM_SIZE]', 'elk.nodeSize.minimum': `(${NW(n)},${NH})`, 'elk.spacing.portPort': '10' },
      ports: [...cross.filter(x => x.e.s === n.id).map(x => ({ id: `${n.id}:o${x.i}`, width: 1, height: 1, layoutOptions: { 'elk.port.side': 'EAST' } })),
              ...cross.filter(x => x.e.t === n.id).map(x => ({ id: `${n.id}:i${x.i}`, width: 1, height: 1, layoutOptions: { 'elk.port.side': 'WEST' } }))] })),
    edges: cross.map(({ e, i }) => ({ id: 'e' + i, sources: [`${e.s}:o${i}`], targets: [`${e.t}:i${i}`],
      labels: [{ text: e.label, width: Math.ceil(textW(e.label, 11) + 18), height: 20 }] })) };
  const res = await elk.layout(graph);
  const P = Object.fromEntries(res.children.map(c => [c.id, c]));
  const W = Math.ceil(res.width), H = Math.ceil(res.height);
  const o = [];
  o.push(`<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">`);
  o.push(`<style>
  .bg{fill:#f8fafc} .col{fill:#fff;stroke:#e2e8f0} .nm{font:600 16px ${SANS};fill:#0f172a} .cnt{font:500 13px ${SANS};fill:#94a3b8}
  .badge-t{font:700 13px ${SANS};fill:#fff} .title{font:700 26px ${SANS};fill:#0f172a} .sub{font:400 14px ${SANS};fill:#64748b}
  .card{fill:#fff;stroke:#e2e8f0} .nid{font:600 14px ${SANS};fill:#0f172a} .nk{font:400 11px ${MONO};fill:#64748b}
  .gap .card{fill:none;stroke:#cbd5e1;stroke-dasharray:5 4} .gap .nid{fill:#94a3b8;font-weight:500} .gap .nk{fill:#b6c0cd}
  .edge{fill:none;stroke:#475569;stroke-width:1.6;stroke-linecap:round} .paper{stroke:#64748b;stroke-dasharray:7 6}
  .pill{fill:#fff;stroke:#e2e8f0} .pt{font:500 11px ${SANS};fill:#334155} .ah{fill:#475569} .lg{font:400 13px ${SANS};fill:#64748b}
  .pf{fill:#4f46e5;font-weight:600} .pf0{fill:#b6bdc9;font-weight:600}
  @media (prefers-color-scheme: dark){
  .bg{fill:#0b1120} .col{fill:#111827;stroke:#1f2937} .nm,.title,.nid{fill:#e5e7eb} .sub,.lg,.nk{fill:#94a3b8} .cnt{fill:#64748b}
  .card{fill:#1e293b;stroke:#334155} .gap .card{stroke:#475569} .gap .nid{fill:#64748b} .edge,.paper{stroke:#94a3b8} .ah{fill:#94a3b8}
  .pill{fill:#1e293b;stroke:#334155} .pt{fill:#cbd5e1} .pf{fill:#a5b4fc} .pf0{fill:#475569}}
</style>`);
  o.push(`<defs><filter id="sh" x="-10%" y="-20%" width="120%" height="160%"><feDropShadow dx="0" dy="1" stdDeviation="1.4" flood-color="#0f172a" flood-opacity=".09"/></filter>
<marker id="ar" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path class="ah" d="M1,1.5 L9,5 L1,8.5 Q2.6,5 1,1.5z"/></marker></defs>`);
  o.push(`<rect class="bg" width="${W}" height="${H}"/>`);
  o.push(`<text class="title" x="40" y="52">${esc(D.title)}</text><text class="sub" x="40" y="78">${esc(D.sub)}</text>`);
  D.stages.forEach((st, k) => {
    const cs = D.nodes.filter(n => n.stage === k).map(n => P[n.id]);
    if (!cs.length) return;
    const x0 = Math.min(...cs.map(c => c.x)) - 18, x1 = Math.max(...cs.map(c => c.x + c.width)) + 18;
    o.push(`<rect class="col" x="${r1(x0)}" y="100" width="${r1(x1 - x0)}" height="${H - 160}" rx="18"/>`);
    o.push(`<rect x="${r1(x0)}" y="100" width="${r1(x1 - x0)}" height="${H - 160}" rx="18" fill="${ACCENT[k % 10]}" fill-opacity=".045"/>`);
    o.push(`<circle cx="${r1(x0 + 30)}" cy="128" r="12" fill="${ACCENT[k % 10]}"/><text class="badge-t" x="${r1(x0 + 30)}" y="132.5" text-anchor="middle">${k + 1}</text>`);
    o.push(`<text class="nm" x="${r1(x0 + 50)}" y="134">${esc(st)}</text><text class="cnt" x="${r1(x1 - 16)}" y="134" text-anchor="end">${cs.length}</text>`);
  });
  for (const e of D.edges) {                  // routes inside a stage: an arc on the column's right side
    if (stageOf[e.s] !== stageOf[e.t]) continue;
    const p = P[e.s], q = P[e.t], x = Math.max(p.x + p.width, q.x + q.width) + 14 + Math.min(34, Math.abs(q.y - p.y) / 7);
    o.push(`<path class="edge${e.paper ? ' paper' : ''}" d="M${r1(p.x + p.width)},${r1(p.y + p.height / 2)} C${r1(x)},${r1(p.y + p.height / 2)} ${r1(x)},${r1(q.y + q.height / 2)} ${r1(q.x + q.width)},${r1(q.y + q.height / 2)}" marker-end="url(#ar)"/>`);
  }
  const pills = [];
  for (const e of res.edges) {
    const E = D.edges[+e.id.slice(1)];
    for (const s of e.sections || []) o.push(`<path class="edge${E.paper ? ' paper' : ''}" d="${curve([s.startPoint, ...(s.bendPoints || []), s.endPoint])}" marker-end="url(#ar)"/>`);
    for (const l of e.labels || []) pills.push(`<rect class="pill" x="${r1(l.x)}" y="${r1(l.y)}" width="${r1(l.width)}" height="${r1(l.height)}" rx="10"/><text class="pt" x="${r1(l.x + l.width / 2)}" y="${r1(l.y + 14)}" text-anchor="middle">${esc(l.text)}</text>`);
  }
  o.push(...pills);
  for (const n of D.nodes) {
    const c = P[n.id];
    o.push(`<g class="node${n.gap ? ' gap' : ''}" transform="translate(${r1(c.x)},${r1(c.y)})">`
      + (n.gap ? `<rect class="card" width="${c.width}" height="${c.height}" rx="10"/>`
               : `<rect class="card" width="${c.width}" height="${c.height}" rx="10" filter="url(#sh)"/><rect x="0" y="0" width="4" height="${c.height}" rx="2" fill="${ACCENT[n.stage % 10]}"/>`)
      + `<text class="nid" x="16" y="${r1(c.height / 2 - 3)}">${esc(n.id)}</text><text class="nk" x="16" y="${r1(c.height / 2 + 13)}">${esc(n.kind || '')}${(n.platforms || []).map((p, j) =>
        `<tspan class="${(n.uncovered || []).includes(p) ? 'pf0' : 'pf'}">${j ? ', ' : ' · '}${esc(p)}</tspan>`).join('')}</text></g>`);
  }
  o.push(`<g transform="translate(40,${H - 40})"><path class="edge" d="M0,0 H40" marker-end="url(#ar)"/><text class="lg" x="50" y="4.5">route walked live (NAV id on the pill)</text>
<path class="edge paper" d="M330,0 H370" marker-end="url(#ar)"/><text class="lg" x="380" y="4.5">route taken from code or e2e, not walked yet</text>
<rect x="700" y="-12" width="40" height="24" rx="7" fill="none" stroke="#cbd5e1" stroke-dasharray="5 4"/><text class="lg" x="750" y="4.5">no route touches the screen yet</text>
<text class="lg" x="1010" y="4.5"><tspan class="pf">· android</tspan>, <tspan class="pf0">iOS</tspan> — where the screen exists (none: everywhere); grey — no route on it there yet</text>
<text class="lg" x="1700" y="4.5">transitions seen only in code are in the map (leads-to), not drawn</text></g>`);
  o.push('</svg>');
  return o.join('\n');
}

if (import.meta.main) {
  // elkjs's fake worker exports itself only where `self` is undefined (Node); bun defines `self`
  globalThis.self = undefined;
  const { default: ELK } = await import('elkjs@0.9.3');
  const data = JSON.parse(await Bun.stdin.text());
  process.stdout.write(await renderNavSvg(data, new ELK()));
}
