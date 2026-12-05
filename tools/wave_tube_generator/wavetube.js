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

  // Band heights and positions are snapped to 1/1024 mm, which binary floats
  // (and float32 STL) hold exactly. Otherwise a stretched band height such as
  // 1.9907 makes band k's top and band k+1's bottom differ by ~1e-15 mm, the
  // bands no longer touch exactly and the tube falls apart into shells.
  const snap = (x) => Math.round(x * 1024) / 1024;
  const z0 = snap(p.bottomSolid), zTop = p.height - p.topSolid;
  const count = Math.max(2, Math.round((zTop - z0) / p.bandHeight));
  const h = snap((zTop - z0) / count);
  const z1 = z0 + count * h;                // within 0.001 mm of zTop per band

  const pieces = [];
  // bottom: floor disk + closed wall up to z0
  if (p.floor > 0) pieces.push(keep(new CrossSection([circle(s.rOut, ringN)])).extrude(p.floor));
  if (z0 > 0) pieces.push(annulus(s.rIn, s.rOut).extrude(z0));
  // top: closed ring, inset so the crests overlap it (none if the top wall is 0)
  if (p.topSolid > 0)
    pieces.push(annulus(s.rIn + p.topInset, s.rOut - p.topInset).extrude(p.height - z1).translate([0, 0, z1]));
  const bands = [S0.extrude(h), S1.extrude(h)];
  for (let i = 0; i < count; i++) {
    const z = z0 + i * h, b = bands[i % 2];
    pieces.push(b.translate([0, 0, z]));
    if (i === count - 2 && p.topSolid > 0) pieces.push(b.translate([0, 0, z + h]));   // doubled band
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
  const openInterfaces = p.topSolid > 0 ? count - 2 : count - 1;   // a doubled top band closes one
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
