// Wave-lattice tube generator — geometry core.
// SPDX-License-Identifier: MIT
//
// Same construction as cad/lib/wave_lattice.py + cad/lib/wave_mesh.py, in
// plain JavaScript on manifold-3d (WASM), so it runs in a browser or Node.
//
// The perforated wall is a stack of wavy bands. Band k's centreline is
//   r(θ) = r_c + A · sin(N·θ + k·π)
// so consecutive bands are half a wavelength apart: they touch where their
// strips cross and leave lens-shaped gaps between the crossings. Every layer
// prints as closed loops (no retractions); each lens is bridged once.
//
// Bands only touch (no overlap): manifold-3d merges touching solids into one
// closed shell. The second-to-last band is doubled so the top band holds
// both phases and the closed top ring only spans short pockets.

export const DEFAULTS = {
  outerDiameter: 90,     // mm, tips of the outer wave crests
  height: 205,           // mm, total
  lineWidth: 1.2,        // mm, strip width (a multiple of the nozzle width)
  maxGap: 2.0,           // mm, widest gap between bands (keep < smallest particle)
  wavesPerCm: 0.75,      // along the centreline; rounded to whole waves per turn
  bandHeight: 2.0,       // mm, nominal (stretched to fill the lattice zone)
  bottomSolid: 8.0,      // mm, closed wall at the bottom
  topSolid: 25.0,        // mm, closed wall at the top
  floor: 2.0,            // mm, closed floor (0 = open tube)
  topInset: 0.3,         // mm, top ring inset so the crests overlap it
  pointsPerWave: 32,     // polygon points per wavelength
};

const TAU = 2 * Math.PI;

export function spec(p) {
  const A = (p.maxGap + p.lineWidth) / 2;            // max gap = 2A − line
  const rOut = p.outerDiameter / 2;
  const rc = rOut - p.lineWidth / 2 - A;
  const rIn = rc - A - p.lineWidth / 2;
  const N = Math.max(3, Math.round(p.wavesPerCm * TAU * rc / 10));
  return { A, rOut, rc, rIn, N, wavelength: TAU * rc / N, wavesPerCm: 10 * N / (TAU * rc) };
}

// Outer and inner edge of one strip, offset ±line/2 along the curve normal.
function stripEdges(s, line, phase, n) {
  const outer = [], inner = [], h = line / 2;
  for (let i = 0; i < n; i++) {
    const th = (TAU * i) / n;
    const r = s.rc + s.A * Math.sin(s.N * th + phase);
    const dr = s.A * s.N * Math.cos(s.N * th + phase);
    const x = r * Math.cos(th), y = r * Math.sin(th);
    const tx = dr * Math.cos(th) - r * Math.sin(th);
    const ty = dr * Math.sin(th) + r * Math.cos(th);
    const t = Math.hypot(tx, ty);
    const nx = ty / t, ny = -tx / t;                 // outward normal
    outer.push([x + h * nx, y + h * ny]);
    inner.push([x - h * nx, y - h * ny]);
  }
  return { outer, inner };
}

function circle(r, n) {
  const pts = [];
  for (let i = 0; i < n; i++) pts.push([r * Math.cos((TAU * i) / n), r * Math.sin((TAU * i) / n)]);
  return pts;
}

function minRadius(pts) {
  let best = Infinity;
  for (let i = 0; i < pts.length; i++) {
    const a = pts[(i + pts.length - 1) % pts.length], b = pts[i], c = pts[(i + 1) % pts.length];
    const ab = Math.hypot(b[0] - a[0], b[1] - a[1]), bc = Math.hypot(c[0] - b[0], c[1] - b[1]);
    const ca = Math.hypot(a[0] - c[0], a[1] - c[1]);
    const cross = Math.abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]));
    if (cross > 1e-12) best = Math.min(best, (ab * bc * ca) / (2 * cross));
  }
  return best;
}

function diameter(poly) {            // longest distance between two points
  let d = 0;
  for (let i = 0; i < poly.length; i++)
    for (let j = i + 1; j < poly.length; j++)
      d = Math.max(d, Math.hypot(poly[i][0] - poly[j][0], poly[i][1] - poly[j][1]));
  return d;
}

export const LABELS = {
  outerDiameter: "Outer diameter", height: "Height", lineWidth: "Line width", maxGap: "Max gap",
  wavesPerCm: "Waves per cm", bandHeight: "Band height", bottomSolid: "Bottom wall", topSolid: "Top wall",
  floor: "Floor", topInset: "Top ring inset", pointsPerWave: "Points per wave",
};

// Radius of curvature of the centreline at a wave crest (≈ λ² / 4π²A).
export function crestRadius(s) { return (s.wavelength ** 2) / (4 * Math.PI ** 2 * s.A); }

// Validate parameters; returns a list of problems (empty = ok).
export function check(p) {
  const errs = [];
  const pos = ["outerDiameter", "height", "lineWidth", "maxGap", "wavesPerCm", "bandHeight", "pointsPerWave"];
  for (const k of pos) if (!(p[k] > 0)) errs.push(`${LABELS[k]}: enter a number above 0`);
  for (const k of ["bottomSolid", "topSolid", "floor", "topInset"]) if (!(p[k] >= 0)) errs.push(`${LABELS[k]}: enter 0 or more`);
  if (errs.length) return errs;
  if (p.pointsPerWave < 8) errs.push("Points per wave: use at least 8");
  const s = spec(p);
  if (crestRadius(s) <= p.lineWidth / 2)
    errs.push(`Waves per cm: too many for this line width and gap — the inner edge of the band would fold over itself at the crests. Lower it below about ${(0.95 * 10 / Math.sqrt(p.lineWidth / 2 * 4 * Math.PI ** 2 * s.A)).toFixed(2)}`);
  if (s.rIn <= 0) errs.push("Outer diameter: too small for this wall depth (max gap + 2 × line width)");
  if (p.floor > p.bottomSolid) errs.push("Floor: must not be thicker than the bottom wall");
  if (p.topSolid > 0 && p.topInset * 2 >= s.rOut - s.rIn) errs.push("Top ring inset: too large for the wall depth");
  const zone = p.height - p.bottomSolid - p.topSolid;
  if (zone < 2 * p.bandHeight) errs.push("Height: the perforated zone (height − bottom wall − top wall) must hold at least two bands");
  return errs;
}

// Build the tube. `wasm` is the initialised manifold-3d module.
export function build(wasm, p) {
  const { Manifold, CrossSection } = wasm;
  const errs = check(p);
  if (errs.length) throw new Error(errs.join("; "));
  const s = spec(p);
  const n = s.N * p.pointsPerWave;
  const ringN = Math.max(64, n);
  const trash = [];                        // WASM objects to free
  const keep = (o) => (trash.push(o), o);

  const strip = (phase) => {
    const e = stripEdges(s, p.lineWidth, phase, n);
    return keep(new CrossSection([e.outer, e.inner], "EvenOdd"));
  };
  const S0 = strip(0), S1 = strip(Math.PI);
  const annulus = (ri, ro) => keep(new CrossSection([circle(ro, ringN), circle(ri, ringN)], "EvenOdd"));

  const z0 = p.bottomSolid, z1 = p.height - p.topSolid;
  const count = Math.max(2, Math.round((z1 - z0) / p.bandHeight));
  const h = (z1 - z0) / count;

  const pieces = [];
  // bottom: floor disk + closed wall up to z0
  if (p.floor > 0) pieces.push(keep(new CrossSection([circle(s.rOut, ringN)])).extrude(p.floor));
  if (z0 > 0) pieces.push(annulus(s.rIn, s.rOut).extrude(z0));
  // top: closed ring, inset so the crests overlap it (none if the top wall is 0)
  if (p.height - z1 > 0)
    pieces.push(annulus(s.rIn + p.topInset, s.rOut - p.topInset).extrude(p.height - z1).translate([0, 0, z1]));
  const bands = [S0.extrude(h), S1.extrude(h)];
  for (let i = 0; i < count; i++) {
    const z = z0 + i * h, b = bands[i % 2];
    pieces.push(b.translate([0, 0, z]));
    if (i === count - 2 && p.height - z1 > 0) pieces.push(b.translate([0, 0, z + h]));   // doubled band
  }
  const tube = Manifold.union(pieces);
  for (const m of [...pieces, ...bands]) m.delete();

  // 2D figures of one band interface
  const D0 = keep(new CrossSection([stripEdges(s, p.lineWidth, 0, n).outer]));
  const D1 = keep(new CrossSection([stripEdges(s, p.lineWidth, Math.PI, n).outer]));
  const between = keep(keep(D0.add(D1)).subtract(keep(D0.intersect(D1))));
  const lenses = keep(keep(between.subtract(S0)).subtract(S1));
  const lensParts = lenses.decompose().filter((c) => (trash.push(c), c.area() > 1e-3));
  const contact = keep(S0.intersect(S1));
  // A bridge is the stretch of the upper band with nothing below it: band 1
  // minus band 0, between two contact patches.
  const unsupported = keep(S1.subtract(S0)).decompose().filter((c) => (trash.push(c), c.area() > 1e-3));
  const spans = unsupported.map((c) => diameter(c.toPolygons()[0]));
  const openInterfaces = p.height - z1 > 0 ? count - 2 : count - 1;   // a doubled top band closes one
  const lensArea = lenses.area();
  const e0 = stripEdges(s, p.lineWidth, 0, s.N * 200);

  const stats = {
    wavesPerTurn: s.N,
    wavesPerCm: s.wavesPerCm,
    wavelength: s.wavelength,
    amplitude: s.A,
    wallDepth: s.rOut - s.rIn,
    innerDiameter: 2 * s.rIn,
    maxGap: 2 * s.A - p.lineWidth,
    bands: count,
    bandHeight: h,
    bridgeSpanMax: Math.max(...spans),
    bridgeSpanMean: spans.reduce((a, b) => a + b, 0) / spans.length,
    lensesPerInterface: lensParts.length,
    contactPerInterface: contact.area(),
    contactPatches: contact.decompose().map((c) => (trash.push(c), c)).length,
    openArea: lensArea * openInterfaces,
    openFraction: (lensArea * openInterfaces) / (TAU * s.rOut * (z1 - z0)),
    minEdgeRadius: Math.min(minRadius(e0.outer), minRadius(e0.inner)),
    volume: tube.volume(),
    triangles: tube.numTri(),
    genus: tube.genus(),
    status: tube.status(),
  };
  for (const o of trash) o.delete();
  return { tube, stats };
}

// Binary STL from a manifold-3d Manifold.
export function toSTL(tube) {
  const mesh = tube.getMesh();
  const v = mesh.vertProperties, t = mesh.triVerts, np = mesh.numProp, nt = t.length / 3;
  const buf = new ArrayBuffer(84 + nt * 50), dv = new DataView(buf);
  new Uint8Array(buf, 0, 80).set(new TextEncoder().encode("wave-lattice tube, manifold-3d"));
  dv.setUint32(80, nt, true);
  let o = 84;
  for (let i = 0; i < nt; i++) {
    const a = t[3 * i] * np, b = t[3 * i + 1] * np, c = t[3 * i + 2] * np;
    const ux = v[b] - v[a], uy = v[b + 1] - v[a + 1], uz = v[b + 2] - v[a + 2];
    const wx = v[c] - v[a], wy = v[c + 1] - v[a + 1], wz = v[c + 2] - v[a + 2];
    let nx = uy * wz - uz * wy, ny = uz * wx - ux * wz, nz = ux * wy - uy * wx;
    const l = Math.hypot(nx, ny, nz) || 1;
    nx /= l; ny /= l; nz /= l;
    for (const f of [nx, ny, nz]) { dv.setFloat32(o, f, true); o += 4; }
    for (const k of [a, b, c]) for (let j = 0; j < 3; j++) { dv.setFloat32(o, v[k + j], true); o += 4; }
    o += 2;
  }
  return buf;
}

// ===========================================================================
// Dome: a hemispherical wave-lattice dome, open at the top with a polygon rim.
// Implements the rules R1–R15 of DOME_RULES.md (wave-dome-prototype).
// ===========================================================================

export const DOME_DEFAULTS = {
  domeDiameter: 100,     // outer diameter (outer wave crests)
  domeBase: 4,           // plain ring below the equator
  domeLine: 1.2,         // band line width
  domeGap: 3.0,          // widest opening between bands
  domeWavesPerCm: 0.6,   // wave density target along the band
  domeBand: 2.0,         // band pitch along the dome surface
  domeMaxDeepen: 1.5,    // waves and lines up to this much deeper towards the top
  domeStop: 32,          // lattice ends where its inner edge would pass this diameter
  domeTopHeight: 0.67,   // top layers' height as a fraction of the band pitch
  domeHole: 12,          // smallest opening the top layers are planned around
  domeDeepenFrom: 7,     // inner waves reach further in from this layer (counted from the top) …
  domeDeepenTo: 3,       // … up to this layer
  domeDeepenMax: 6,      // extra inward reach (radius) at domeDeepenTo
  domeRounding: 2.5,     // corner rounding of the top polygon
  domePoints: 32,        // mesh points per wave
};

export const DOME_LABELS = {
  domeDiameter: "Diameter", domeBase: "Base ring", domeLine: "Line width", domeGap: "Max gap",
  domeWavesPerCm: "Waves per cm", domeBand: "Band pitch", domeMaxDeepen: "Max deepening",
  domeStop: "Lattice stop", domeTopHeight: "Top layer height", domeHole: "Top opening",
  domeDeepenFrom: "Deeper inner waves from layer", domeDeepenTo: "… to layer", domeDeepenMax: "Extra inner reach",
  domeRounding: "Polygon rounding", domePoints: "Points per wave",
};

export function checkDome(p) {
  const errs = [], L = DOME_LABELS;
  for (const k of ["domeDiameter", "domeLine", "domeGap", "domeWavesPerCm", "domeBand", "domeMaxDeepen", "domeStop", "domeTopHeight", "domeHole", "domePoints"])
    if (!(p[k] > 0)) errs.push(`${L[k]}: enter a number above 0`);
  for (const k of ["domeBase", "domeDeepenMax", "domeRounding"]) if (!(p[k] >= 0)) errs.push(`${L[k]}: enter 0 or more`);
  for (const k of ["domeDeepenFrom", "domeDeepenTo"]) if (!(p[k] >= 1) || !Number.isInteger(p[k])) errs.push(`${L[k]}: enter a whole number, 1 or more`);
  if (errs.length) return errs;
  const depth = p.domeGap + 2 * p.domeLine;
  if (p.domeMaxDeepen < 1) errs.push("Max deepening: use 1 or more (1 = no deepening)");
  if (p.domeTopHeight > 1) errs.push("Top layer height: use a fraction of the band pitch, at most 1");
  if (p.domeDeepenTo > p.domeDeepenFrom) errs.push("Deeper inner waves: the 'to' layer must be at or above the 'from' layer (a smaller number)");
  if (p.domeStop >= p.domeDiameter - 2 * depth * p.domeMaxDeepen) errs.push("Lattice stop: must be well inside the dome (smaller than the diameter minus twice the deepened wall depth)");
  if (p.domeHole >= p.domeStop) errs.push("Top opening: must be smaller than the lattice stop");
  if (p.domePoints < 8) errs.push("Points per wave: use at least 8");
  return errs;
}

export function buildDome(wasm, p) {
  const { Manifold, Mesh, CrossSection } = wasm;
  const errs = checkDome(p);
  if (errs.length) throw new Error(errs.join("; "));
  const Rs = p.domeDiameter / 2, w = p.domeLine, hw = w / 2, A0 = (p.domeGap + w) / 2, b = p.domeBand;
  const R = (z) => z <= 0 ? Rs : Math.sqrt(Math.max(0, Rs * Rs - z * z));
  const lat = (z) => Math.asin(Math.min(1, Math.max(0, z) / Rs));
  const deepen = (z) => Math.min(p.domeMaxDeepen, 1 / Math.cos(lat(z)));          // R1
  const amp = (z) => A0 * deepen(z), hwz = (z) => hw * deepen(z);
  const rcOf = (z) => R(z) - hwz(z) - amp(z);                                       // R2
  const innerEdge = (z) => rcOf(z) - amp(z) - hwz(z);
  const stepAt = (z) => Math.max(0.25, b * Math.cos(lat(z)));                       // R3
  const wavesFor = (rc, A, h) => {                                                  // R5
    let N = Math.max(3, Math.round(p.domeWavesPerCm * TAU * rc / 10));
    while (N > 3) { const lam = TAU * rc / N; if (lam * lam / (4 * Math.PI ** 2 * A) > 1.5 * h) break; N--; }
    return N;
  };
  const trash = [];
  const band = (z0, z1, N, phase, f, rho = 0) => {                                  // R4
    const m = Math.max(64, N * Math.round(p.domePoints)), V = [], T = [];
    const loop = (z) => {
      const rc = f.rc(z), A = f.amp(z), h = f.hw(z), base = V.length / 3;
      for (let k = 0; k < m; k++) {
        const th = TAU * k / m, a = N * (th - rho) + phase, r = rc + A * Math.sin(a), dr = A * N * Math.cos(a);
        const tx = dr * Math.cos(th) - r * Math.sin(th), ty = dr * Math.sin(th) + r * Math.cos(th), t = Math.hypot(tx, ty);
        const nx = ty / t, ny = -tx / t, x = r * Math.cos(th), y = r * Math.sin(th);
        V.push(x + h * nx, y + h * ny, z, x - h * nx, y - h * ny, z);
      }
      return base;
    };
    const bo = loop(z0), to = loop(z1);
    const O = (s, k) => s + 2 * (k % m), I = (s, k) => s + 2 * (k % m) + 1;
    for (let k = 0; k < m; k++) {
      const k1 = k + 1;
      T.push(O(bo,k), O(bo,k1), O(to,k1),  O(bo,k), O(to,k1), O(to,k));
      T.push(I(bo,k), I(to,k1), I(bo,k1),  I(bo,k), I(to,k), I(to,k1));
      T.push(O(bo,k), I(bo,k), I(bo,k1),   O(bo,k), I(bo,k1), O(bo,k1));
      T.push(O(to,k), O(to,k1), I(to,k1),  O(to,k), I(to,k1), I(to,k));
    }
    const man = new Manifold(new Mesh({ numProp: 3, vertProperties: new Float32Array(V), triVerts: new Uint32Array(T) }));
    if (man.status() !== "NoError" || man.volume() < 0) throw new Error(`Band at height ${z0.toFixed(1)} mm could not be built (${man.status()}): try fewer waves per cm or less deepening`);
    return man;
  };

  // plan: lattice bands (R7), then the top layers (R8) — both depend only on the profile
  const plan = [];
  { let zz = 0; while (true) { const z1 = zz + stepAt(zz + stepAt(zz) / 2); if (innerEdge(z1) < p.domeStop / 2) break; plan.push([zz, z1]); zz = z1; } }
  if (plan.length < 2) throw new Error("Lattice stop: too large — the lattice would hold fewer than two bands");
  const zTop0 = plan.at(-1)[1], holeR = p.domeHole / 2, INSET = 0.3, support = 1.5 * w, hwTop = hw * p.domeMaxDeepen;
  const topPlan = [];                                     // {last, penultimate, outerPlanned}
  { let zl = zTop0;
    for (let i = 0; i < 9; i++) {
      const z1 = zl + b, nextOuter = R(z1 + b);
      const last = nextOuter < holeR + 2 * w || i === 8;
      topPlan.push({ last, penultimate: !last && R(z1 + 2 * b) < holeR + 2 * w, z1 });
      if (last) break; zl = z1;
    } }
  const nTop = topPlan.length;
  const extraFor = (fromTop) => (fromTop > p.domeDeepenFrom || fromTop < p.domeDeepenTo) ? 0
    : p.domeDeepenMax * (p.domeDeepenFrom - fromTop + 1) / (p.domeDeepenFrom - p.domeDeepenTo + 1);   // R12

  // overlap spreading (R6)
  const GOLDEN = Math.PI * (3 - Math.sqrt(5));
  let rho = 0, prevN = null, prevPhase = 0, changes = 0;
  const rotationFor = (N, phase) => {
    if (prevN !== null && N !== prevN) { changes++; rho = (prevN * rho - prevPhase + phase - (prevN - N) * changes * GOLDEN) / N; }
    prevN = N; prevPhase = phase; return rho;
  };

  const pieces = [], counts = [];
  let maxBridge = 0;
  if (p.domeBase > 0)                                                               // R13
    pieces.push(band(-p.domeBase, 0, 3, 0, { rc: () => rcOf(0), amp: () => 0, hw: () => A0 + hw - INSET }));
  plan.forEach(([z0, z1], k) => {
    const e = extraFor(nTop + plan.length - k);
    const f = e === 0 ? { rc: rcOf, amp, hw: hwz } : { rc: (zz) => rcOf(zz) - e / 2, amp: (zz) => amp(zz) + e / 2, hw: hwz };
    const N = wavesFor(f.rc(z0), f.amp(z1), hwz(z1)), ph = Math.PI * (k % 2);
    pieces.push(band(z0, z1, N, ph, f, rotationFor(N, ph)));
    counts.push(N); maxBridge = Math.max(maxBridge, TAU * f.rc(z0) / N / 2);
  });

  // top layers (R8–R11)
  const top = [];
  let prevOuter = R(zTop0), lastWavy = null, zBuilt = zTop0;
  const hTop = b * p.domeTopHeight;
  for (let i = 0; i < nTop; i++) {
    const { last, penultimate, z1 } = topPlan[i];
    const zb0 = Math.fround(zTop0 + i * hTop), zb1 = Math.fround(zTop0 + (i + 1) * hTop);
    if (last) {
      if (lastWavy) {                       // R11: rounded polygon on the inner bends of the layer below
        const n = lastWavy.N, interior = Math.PI * (n - 2) / n;
        const theta0 = lastWavy.rho + (-Math.PI / 2 - lastWavy.phase) / lastWavy.N;
        const tip = lastWavy.innerCrest + 0.1, rr = p.domeRounding;
        const Rv = tip + rr * (1 / Math.sin(interior / 2) - 1), verts = [];
        for (let j = 0; j < n; j++) { const t = theta0 + TAU * j / n; verts.push([Rv * Math.cos(t), Rv * Math.sin(t)]); }
        const poly = new CrossSection([verts]); trash.push(poly);
        let outline = poly;
        if (rr > 0) { const a = poly.offset(-rr, "Round", 2, 64); trash.push(a); outline = a.offset(rr, "Round", 2, 64); trash.push(outline); }
        const o1 = outline.offset(hwTop, "Round", 2, 64), o2 = outline.offset(-hwTop, "Round", 2, 64), d = o1.subtract(o2);
        const strip = d.simplify(1e-3); trash.push(o1, o2, d, strip);
        pieces.push(strip.extrude(zb1 - zb0).translate([0, 0, zb0]));
        top.push({ kind: "polygon", sides: n, opening: 2 * (Rv * Math.cos(Math.PI / n) - hwTop), across: 2 * (tip + hwTop) });
      } else {                              // no wavy top layer fits: a plain ring
        const outer = R(z1), f = { amp: () => 0, rc: () => (outer + holeR) / 2, hw: () => (outer - holeR) / 2 };
        pieces.push(band(zb0, zb1, 3, 0, f));
        top.push({ kind: "ring", opening: 2 * holeR });
      }
      zBuilt = zb1; break;
    }
    const nextOuter = R(z1 + b);
    const outer = penultimate ? prevOuter - INSET : R(z1);                          // R10
    const inner = Math.max(holeR, nextOuter - support - extraFor(nTop - i));        // R9
    const A = Math.max(0.3, (outer - inner) / 2 - hwTop), rc = (outer + inner) / 2;
    const N = wavesFor(rc, A, hwTop), ph = Math.PI * ((plan.length + i) % 2);
    pieces.push(band(zb0, zb1, N, ph, { amp: () => A, rc: () => rc, hw: () => hwTop }, rotationFor(N, ph)));
    lastWavy = { N, phase: ph, rho, innerCrest: inner + hwTop };
    top.push({ kind: "waves", N, outerD: 2 * outer, innerD: 2 * inner });
    prevOuter = outer; zBuilt = zb1;
  }

  const union = Manifold.union(pieces);
  for (const m of pieces) m.delete();
  for (const o of trash) o.delete();
  const tube = union.translate([0, 0, p.domeBase]); union.delete();
  const runs = []; for (const n of counts) { if (runs.length && runs.at(-1)[0] === n) runs.at(-1)[1]++; else runs.push([n, 1]); }
  const parts = tube.decompose(); const bodies = parts.length; for (const m of parts) m.delete();
  return { tube, stats: {
    shape: "dome", bands: counts.length, waveRuns: runs, changes, wavesMax: Math.max(...counts), wavesMin: Math.min(...counts),
    top, height: zBuilt + p.domeBase, latitude45: Rs * Math.SQRT1_2 + p.domeBase,
    bridgeSpanMax: maxBridge, volume: tube.volume(), triangles: tube.numTri(), genus: tube.genus(), status: tube.status(), bodies,
  } };
}

// ===========================================================================
// Polygon walls: a tube whose cross-section is a regular polygon with rounded
// corners (4 sides = square walls). The wave runs along the outline: the band
// centreline is the rounded polygon, displaced along its normal by A·sin(2πNs/L).
// ===========================================================================

export const POLY_DEFAULTS = {
  polySides: 4,          // 3–12; 4 = square
  polyWidth: 90,         // across flats, at the outer wave crests
  polyCorner: 12,        // outer corner radius (at the outer crests)
  polyHeight: 100,
  polyLine: 1.2,
  polyGap: 2.0,
  polyWavesPerCm: 0.75,
  polyBand: 2.0,
  polyBottom: 4,         // solid wall at the bottom
  polyFloor: 2,          // closed floor (0 = open)
  polyTop: 4,            // solid wall at the top
  polyInset: 0.3,        // top ring inset
  polyPoints: 32,
};

export const POLY_LABELS = {
  polySides: "Sides", polyWidth: "Width across flats", polyCorner: "Corner radius", polyHeight: "Height",
  polyLine: "Line width", polyGap: "Max gap", polyWavesPerCm: "Waves per cm", polyBand: "Band height",
  polyBottom: "Bottom wall", polyFloor: "Floor", polyTop: "Top wall", polyInset: "Top ring inset", polyPoints: "Points per wave",
};

// Rounded regular polygon with the given apothem and corner radius, flat side facing +x.
// Returns { L, at(s) -> [x, y, nx, ny] } walking counter-clockwise by arc length s.
function roundedPolygonPath(n, apothem, r) {
  const a0 = apothem - r, half = a0 * Math.tan(Math.PI / n), arc = r * TAU / n, per = 2 * half + arc;
  const L = n * per;
  const at = (s) => {
    s = ((s % L) + L) % L;
    const j = Math.min(n - 1, Math.floor(s / per)), u = s - j * per, al = TAU * j / n;
    if (u < 2 * half) {                     // straight part of side j
      const t = u - half, ux = Math.cos(al), uy = Math.sin(al);
      return [apothem * ux - t * uy, apothem * uy + t * ux, ux, uy];
    }
    const phi = al + (u - 2 * half) / Math.max(r, 1e-9);   // corner arc after side j
    const vr = a0 / Math.cos(Math.PI / n), va = al + Math.PI / n;
    const cx = vr * Math.cos(va), cy = vr * Math.sin(va);
    return [cx + r * Math.cos(phi), cy + r * Math.sin(phi), Math.cos(phi), Math.sin(phi)];
  };
  return { L, at };
}

// Region inside a rounded regular polygon (apothem, corner radius r ≥ 0), as a CrossSection.
function roundedPolygonRegion(CrossSection, n, apothem, r, trash) {
  const a0 = apothem - Math.max(0, r), vr = a0 / Math.cos(Math.PI / n), pts = [];
  for (let j = 0; j < n; j++) { const t = TAU * j / n + Math.PI / n; pts.push([vr * Math.cos(t), vr * Math.sin(t)]); }
  const sharp = new CrossSection([pts]); trash.push(sharp);
  if (r <= 0) return sharp;
  const round = sharp.offset(r, "Round", 2, 128); trash.push(round);
  return round;
}

function polySpec(p) {
  const A = (p.polyGap + p.polyLine) / 2, hw = p.polyLine / 2, reach = A + hw;
  const apothem = p.polyWidth / 2 - reach, r = p.polyCorner - reach;       // centreline
  const path = roundedPolygonPath(Math.round(p.polySides), apothem, r);
  const N = Math.max(3, Math.round(p.polyWavesPerCm * path.L / 10));
  return { A, hw, reach, apothem, r, path, N, n: Math.round(p.polySides) };
}

// Outer and inner strip edges of one polygon band (phase 0 or π).
function polyStripEdges(sp, phase, m) {
  const Q = [];
  for (let k = 0; k < m; k++) {
    const s = sp.path.L * k / m, [x, y, nx, ny] = sp.path.at(s);
    const d = sp.A * Math.sin(TAU * sp.N * k / m + phase);
    Q.push([x + d * nx, y + d * ny]);
  }
  const outer = [], inner = [];
  let folds = 0;
  for (let k = 0; k < m; k++) {
    const a = Q[(k + m - 1) % m], b = Q[(k + 1) % m], tx = b[0] - a[0], ty = b[1] - a[1], t = Math.hypot(tx, ty);
    const nx = ty / t, ny = -tx / t;
    outer.push([Q[k][0] + sp.hw * nx, Q[k][1] + sp.hw * ny]);
    inner.push([Q[k][0] - sp.hw * nx, Q[k][1] - sp.hw * ny]);
  }
  for (let k = 0; k < m; k++) {          // a fold makes an edge run backwards
    const k1 = (k + 1) % m;
    const qx = Q[k1][0] - Q[k][0], qy = Q[k1][1] - Q[k][1];
    for (const e of [outer, inner]) if ((e[k1][0] - e[k][0]) * qx + (e[k1][1] - e[k][1]) * qy <= 0) folds++;
  }
  return { outer, inner, folds };
}

export function checkPoly(p) {
  const errs = [], L = POLY_LABELS;
  for (const k of ["polyWidth", "polyHeight", "polyLine", "polyGap", "polyWavesPerCm", "polyBand", "polyPoints"])
    if (!(p[k] > 0)) errs.push(`${L[k]}: enter a number above 0`);
  for (const k of ["polyCorner", "polyBottom", "polyFloor", "polyTop", "polyInset"]) if (!(p[k] >= 0)) errs.push(`${L[k]}: enter 0 or more`);
  if (!(Number.isInteger(p.polySides) && p.polySides >= 3 && p.polySides <= 12)) errs.push("Sides: enter a whole number from 3 to 12");
  if (errs.length) return errs;
  const reach = (p.polyGap + p.polyLine) / 2 + p.polyLine / 2;
  const minCorner = 2 * reach + p.polyLine / 2;
  if (p.polyCorner < minCorner) errs.push(`Corner radius: at least ${minCorner.toFixed(1)} mm for this gap and line width, or the band folds at the corners`);
  if (p.polyCorner >= p.polyWidth / 2) errs.push("Corner radius: must be less than half the width (use a round tube for a circle)");
  if (p.polyFloor > p.polyBottom) errs.push("Floor: must not be thicker than the bottom wall");
  if (p.polyTop > 0 && 2 * p.polyInset >= 2 * reach) errs.push("Top ring inset: too large for the wall depth");
  if (p.polyHeight - p.polyBottom - p.polyTop < 2 * p.polyBand) errs.push("Height: the perforated zone (height − bottom wall − top wall) must hold at least two bands");
  if (p.polyPoints < 8) errs.push("Points per wave: use at least 8");
  return errs;
}

export function buildPoly(wasm, p) {
  const { Manifold, CrossSection } = wasm;
  const errs = checkPoly(p);
  if (errs.length) throw new Error(errs.join("; "));
  const sp = polySpec(p), trash = [], keep = (o) => (trash.push(o), o);
  const m = sp.N * Math.round(p.polyPoints);
  const e0 = polyStripEdges(sp, 0, m), e1 = polyStripEdges(sp, Math.PI, m);
  if (e0.folds || e1.folds)
    throw new Error("Corner radius or waves per cm: the band folds over itself at the corners. Use a larger corner radius or fewer waves per cm");
  const S0 = keep(new CrossSection([e0.outer, e0.inner], "EvenOdd")), S1 = keep(new CrossSection([e1.outer, e1.inner], "EvenOdd"));
  const env = (grow, shrinkInset = 0) => roundedPolygonRegion(CrossSection, sp.n, sp.apothem + grow - shrinkInset, sp.r + grow - shrinkInset, trash);

  const z0 = p.polyBottom, z1 = p.polyHeight - p.polyTop;
  const count = Math.max(2, Math.round((z1 - z0) / p.polyBand)), h = (z1 - z0) / count;
  const pieces = [];
  // Bottom wall: a ring 0.05 mm wider than the crests on each side, so the crests lie inside it
  // instead of touching its edge. The floor fills exactly the ring's hole (the same outline),
  // so the two touch along identical edges instead of overlapping (overlaps leave slivers).
  const outerB = env(sp.reach + 0.05), innerB = env(-sp.reach - 0.05);
  if (z0 > 0) {
    const ring = keep(outerB.subtract(innerB));
    const floorH = Math.min(p.polyFloor, z0);
    if (floorH > 0) {
      const plate = keep(ring.add(innerB));        // inherits the ring's outer edge points
      pieces.push(plate.extrude(floorH));
      if (z0 > floorH) pieces.push(ring.extrude(z0 - floorH).translate([0, 0, floorH]));
    } else pieces.push(ring.extrude(z0));
  } else if (p.polyFloor > 0) pieces.push(outerB.extrude(p.polyFloor));
  if (p.polyHeight - z1 > 0) {
    const topRing = keep(env(sp.reach, p.polyInset).subtract(env(-sp.reach, -p.polyInset)));
    pieces.push(topRing.extrude(p.polyHeight - z1).translate([0, 0, z1]));
  }
  const bands = [S0.extrude(h), S1.extrude(h)];
  for (let i = 0; i < count; i++) {
    const z = z0 + i * h, b = bands[i % 2];
    pieces.push(b.translate([0, 0, z]));
    if (i === count - 2 && p.polyHeight - z1 > 0) pieces.push(b.translate([0, 0, z + h]));   // doubled band under the top ring
  }
  const tube = Manifold.union(pieces);
  for (const x of [...pieces, ...bands]) x.delete();

  // figures of one band joint
  const D0 = keep(new CrossSection([e0.outer])), D1 = keep(new CrossSection([e1.outer]));
  const between = keep(keep(D0.add(D1)).subtract(keep(D0.intersect(D1))));
  const lenses = keep(keep(between.subtract(S0)).subtract(S1));
  const contact = keep(S0.intersect(S1));
  const unsupported = keep(S1.subtract(S0)).decompose().filter((c) => (trash.push(c), c.area() > 1e-3));
  const diam = (poly) => { let d = 0; for (let i = 0; i < poly.length; i++) for (let j = i + 1; j < poly.length; j++) d = Math.max(d, Math.hypot(poly[i][0] - poly[j][0], poly[i][1] - poly[j][1])); return d; };
  const spans = unsupported.map((c) => diam(c.toPolygons()[0]));
  const openInterfaces = p.polyHeight - z1 > 0 ? count - 2 : count - 1;
  const parts = tube.decompose(); const bodies = parts.length; for (const x of parts) x.delete();
  const stats = {
    shape: "polygon", sides: sp.n, wavesPerTurn: sp.N, wavesPerCm: 10 * sp.N / sp.path.L, wavelength: sp.path.L / sp.N,
    perimeter: sp.path.L, maxGap: 2 * sp.A - p.polyLine, bands: count, bandHeight: h, wallDepth: 2 * sp.reach,
    innerWidth: p.polyWidth - 4 * sp.reach, bridgeSpanMax: Math.max(...spans),
    contactPerInterface: contact.area(), contactPatches: contact.decompose().map((c) => (trash.push(c), c)).length,
    openFraction: (lenses.area() * openInterfaces) / (sp.path.L * (z1 - z0)),
    minEdgeRadius: Math.min(minRadius(e0.outer), minRadius(e0.inner)),
    volume: tube.volume(), triangles: tube.numTri(), genus: tube.genus(), status: tube.status(), bodies,
  };
  for (const o of trash) o.delete();
  return { tube, stats };
}
