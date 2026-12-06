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
  // lid (plugs into the top wall; needs a top wall at least as tall as lidDepth)
  lidType: "none",       // none | screw | snap | glue
  lidDepth: 12,          // mm, how far the lid's plug reaches into the top wall
  lidWall: 2.4,          // mm, wall of the lid's plug
  lidTop: 2.0,           // mm, lid plate
  fit: 0.25,             // mm, clearance per side between lid and tube
  threadPitch: 3.0,      // mm, screw lid
  snapDepth: 0.6,        // mm, snap bead height
  snapSlots: 8,          // relief slots in the snap lid skirt (0 = none)
  // circulation slits in the floor and the lid plate
  floorSlits: false,
  lidSlits: false,
  slitWidth: 2.0,        // mm (keep below the smallest particle)
  slitRib: 2.0,          // mm, material between slits
  slitLength: 20,        // mm, longest slit before a cross rib
  // calibration tower (uses diameter, line width, gap, band height, inset)
  towerFrom: 1.0,        // waves per cm at the bottom section
  towerTo: 0.4,          // waves per cm at the top section
  towerStep: 0.1,
  towerSection: 10,      // mm of lattice per section
  towerRing: 6,          // mm, closed ring with the engraved value under each section
  towerRings: "label",   // label | thin | none: what separates the sections
  towerThin: 1.0,        // mm, plain ring between sections ("thin")
  // lid fit test: a short ring of the top wall and one lid per fit
  fitFrom: 0.15,         // mm
  fitTo: 0.35,           // mm
  fitStep: 0.05,         // mm
};

// Keys that are numbers typed in the form (the rest are choices).
export const NUMBER_KEYS = Object.keys(DEFAULTS).filter((k) => typeof DEFAULTS[k] === "number");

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
  lidDepth: "Lid depth", lidWall: "Plug wall", lidTop: "Lid top", fit: "Fit clearance",
  threadPitch: "Thread pitch", snapDepth: "Snap bead", snapSlots: "Relief slots",
  slitWidth: "Slit width", slitRib: "Slit rib", slitLength: "Max slit length",
  towerFrom: "From", towerTo: "To", towerStep: "Step", towerSection: "Section height", towerRing: "Label ring",
  towerThin: "Thin ring", fitFrom: "Fit from", fitTo: "Fit to", fitStep: "Fit step",
};

// Radius of curvature of the centreline at a wave crest (≈ λ² / 4π²A).
export function crestRadius(s) { return (s.wavelength ** 2) / (4 * Math.PI ** 2 * s.A); }

// Validate parameters; returns a list of problems (empty = ok).
function checkLattice(p, keys) {
  const errs = [];
  for (const k of keys) if (!(p[k] > 0)) errs.push(`${LABELS[k]}: enter a number above 0`);
  if (errs.length) return errs;
  if (p.pointsPerWave < 8) errs.push("Points per wave: use at least 8");
  const s = spec(p);
  if (crestRadius(s) <= p.lineWidth / 2)
    errs.push(`Waves per cm: too many for this line width and gap — the inner edge of the band would fold over itself at the crests. Lower it below about ${maxWavesPerCm(p).toFixed(2)}`);
  if (s.rIn <= 0) errs.push("Outer diameter: too small for this wall depth (max gap + 2 × line width)");
  return errs;
}

// Highest waves per cm before the inner band edge folds over at the crests.
export function maxWavesPerCm(p) {
  const A = (p.maxGap + p.lineWidth) / 2;
  return 0.95 * 10 / Math.sqrt(p.lineWidth / 2 * 4 * Math.PI ** 2 * A);
}

export function check(p) {
  const errs = checkLattice(p, ["outerDiameter", "height", "lineWidth", "maxGap", "wavesPerCm", "bandHeight", "pointsPerWave"]);
  for (const k of ["bottomSolid", "topSolid", "floor", "topInset"]) if (!(p[k] >= 0)) errs.push(`${LABELS[k]}: enter 0 or more`);
  if (errs.length) return errs;
  const s = spec(p);
  if (p.floor > p.bottomSolid) errs.push("Floor: must not be thicker than the bottom wall");
  if (p.topSolid > 0 && p.topInset * 2 >= s.rOut - s.rIn) errs.push("Top ring inset: too large for the wall depth");
  const zone = p.height - p.bottomSolid - p.topSolid;
  if (zone < 2 * p.bandHeight) errs.push("Height: the perforated zone (height − bottom wall − top wall) must hold at least two bands");
  const lid = p.lidType && p.lidType !== "none";
  if (lid) {
    for (const k of ["lidDepth", "lidWall", "lidTop", "fit"]) if (!(p[k] > 0)) errs.push(`${LABELS[k]}: enter a number above 0`);
    if (p.lidType === "screw" && !(p.threadPitch > 0)) errs.push("Thread pitch: enter a number above 0");
    if (p.lidType === "snap") {
      if (!(p.snapDepth > 0)) errs.push("Snap bead: enter a number above 0");
      if (!(p.snapSlots >= 0)) errs.push("Relief slots: enter 0 or more");
    }
  }
  if (p.floorSlits || (lid && p.lidSlits))
    for (const k of ["slitWidth", "slitRib", "slitLength"]) if (!(p[k] > 0)) errs.push(`${LABELS[k]}: enter a number above 0`);
  if (errs.length) return errs;
  if (lid) {
    if (p.topSolid < p.lidDepth) errs.push(`Lid depth: the lid plugs into the top wall, so the top wall must be at least as tall (${p.lidDepth} mm). Raise the top wall or lower the lid depth`);
    if (p.lidType === "screw") {
      if (p.lidDepth < 2 * p.threadPitch) errs.push("Lid depth: a screw lid needs at least two thread turns (2 × pitch)");
      if (p.threadPitch < 1.5) errs.push("Thread pitch: use at least 1.5 mm, or the thread is too fine to print");
    }
    if (p.lidType === "snap" && p.lidDepth < 4 * p.snapDepth + 3) errs.push(`Lid depth: a snap lid needs at least ${(4 * p.snapDepth + 3).toFixed(1)} mm for the bead and the lead-in`);
    const L = lidParts(s, p), collar = s.rOut - s.rIn - 2 * p.topInset;
    if (collar - L.grooveDepth < 1.2) errs.push(`Top wall: only ${(collar - L.grooveDepth).toFixed(2)} mm of wall would remain behind the ${p.lidType === "screw" ? "thread" : "snap groove"}. Raise the max gap or line width (a deeper wall), or lower the ${p.lidType === "screw" ? "thread pitch" : "snap bead"}`);
    if (p.lidWall < 1.2) errs.push("Plug wall: use at least 1.2 mm");
    if (L.rPlugIn < 3) errs.push("Plug wall: too thick for this diameter");
  }
  if (p.floorSlits && !(p.floor > 0)) errs.push("Floor slits: there is no floor (set a floor thickness)");
  return errs;
}

export function towerValues(p) {
  const out = [];
  const lo = Math.min(p.towerFrom, p.towerTo), hi = Math.max(p.towerFrom, p.towerTo);
  for (let v = hi; v >= lo - 1e-9 && out.length < 60; v -= p.towerStep) out.push(Math.round(v * 1000) / 1000);
  return out;   // highest density first: the bottom section is the easiest to print
}

export function checkTower(p) {
  const ringKey = p.towerRings === "thin" ? ["towerThin"] : p.towerRings === "none" ? [] : ["towerRing"];
  const errs = checkLattice(p, ["outerDiameter", "lineWidth", "maxGap", "bandHeight", "pointsPerWave",
    "towerFrom", "towerTo", "towerStep", "towerSection", ...ringKey]);
  if (!(p.topInset >= 0)) errs.push("Top ring inset: enter 0 or more");
  if (errs.length) return errs;
  const s = spec({ ...p, wavesPerCm: 1 });
  if (p.topInset * 2 >= s.rOut - s.rIn) errs.push("Top ring inset: too large for the wall depth");
  if (towerValues(p).length > 20) errs.push("Step: more than 20 sections. Raise the step or narrow the range");
  if (p.towerSection < 2 * p.bandHeight) errs.push("Section height: must hold at least two bands");
  if (p.towerRings === "label" && p.towerRing < 3) errs.push("Label ring: use at least 3 mm so the engraved value can be read");
  if (p.towerRings === "thin" && p.towerThin < 0.4) errs.push("Thin ring: use at least 0.4 mm (two print layers)");
  const top = Math.max(p.towerFrom, p.towerTo);
  if (top > maxWavesPerCm(p)) errs.push(`From: ${top} waves per cm folds the inner band edge for this line width and gap. Start at ${maxWavesPerCm(p).toFixed(2)} or lower`);
  return errs;
}

// Build the tube. `wasm` is the initialised manifold-3d module.
export function build(wasm, p) {
  const { Manifold, CrossSection } = wasm;
  const errs = p.skipCheck ? checkLattice(p, []) : check(p);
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
  const bi = p.bottomInset || 0;          // tower label rings sit on an inset cap
  if (z0 > 0) pieces.push(annulus(s.rIn + bi, s.rOut - bi).extrude(z0));
  // top: closed ring, inset so the crests overlap it (none if the top wall is 0)
  if (p.topSolid > 0)
    pieces.push(annulus(s.rIn + p.topInset, s.rOut - p.topInset).extrude(p.height - z1).translate([0, 0, z1]));
  const bands = [S0.extrude(h), S1.extrude(h)];
  for (let i = 0; i < count; i++) {
    const z = z0 + i * h, b = bands[i % 2];
    pieces.push(b.translate([0, 0, z]));
    if (i === count - 2 && p.topSolid > 0) pieces.push(b.translate([0, 0, z + h]));   // doubled band
  }
  const lidType = p.topSolid > 0 && p.lidType && p.lidType !== "none" ? p.lidType : "none";
  const L = lidType !== "none" ? lidParts(s, p) : null;
  let tube = Manifold.union(pieces);
  for (const m of [...pieces, ...bands]) m.delete();
  if (L) {
    const cuts = L.tubeCut(wasm, p.height), cut = Manifold.union(cuts), t2 = tube.subtract(cut);
    for (const m of [...cuts, cut, tube]) m.delete();
    tube = t2;
  }
  let floorSlitArea = 0;
  if (p.floorSlits && p.floor > 0) {
    const cs = slitPattern(wasm, s.rIn - p.slitRib, p);
    if (cs) {
      floorSlitArea = cs.area();
      const cut = cs.extrude(p.floor + 2).translate([0, 0, -1]);
      const t2 = tube.subtract(cut);
      tube.delete(); cut.delete(); cs.delete(); tube = t2;
    }
  }
  const lid = L ? L.lid(wasm, p.height) : null;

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
    floorSlitArea,
    lid: lid && {
      type: lidType,
      outerDiameter: 2 * L.rOuter,
      plugDiameter: 2 * L.rPlug,
      height: p.lidDepth + p.lidTop,
      volume: lid.manifold.volume(),
      triangles: lid.manifold.numTri(),
      genus: lid.manifold.genus(),
      status: lid.manifold.status(),
      slitArea: lid.slitArea,
      threadDepth: L.threadDepth,
      grooveDepth: L.grooveDepth,
    },
  };
  for (const o of trash) o.delete();
  return { tube, lid: lid && lid.manifold, lidPrint: lid && lid.print, stats };
}

// ---- lids -------------------------------------------------------------------
// The lid is a plug that goes into the top wall (the "collar", inset by
// topInset), so the lid plate has the tube's outer diameter. Screw: a groove
// is cut into the inside of the collar and a ridge runs around the plug.
// Snap: a groove in the collar, a bead on the plug, relief slots in the plug.
// Glue: a plain plug. Everything is built in assembly coordinates (tube top at
// z = H); `print` is the lid turned over, plate on the bed. All slopes are 45°
// or steeper; `fit` is the gap per side.
const SIN45 = Math.SQRT1_2;

export function lidParts(s, p) {
  const co = s.rOut - p.topInset, ci = s.rIn + p.topInset;   // collar radii
  const D = p.lidDepth, T = p.lidTop, c = p.fit;
  const cr = c / SIN45;                     // radial gap that gives `c` across a 45° flank
  const type = p.lidType;
  const P = p.threadPitch, d = 0.3 * P;     // thread depth; flanks rise 1.1·d (42° from vertical)
  const b = p.snapDepth;
  const rPlug = type === "screw" ? ci - cr : ci - c;                 // plug outside
  const rPlugIn = rPlug - p.lidWall;                                 // plug inside
  const rOuter = s.rOut;                                             // plate = tube outer diameter
  const grooveDepth = type === "snap" ? b + cr - c : type === "screw" ? d : 0;   // cut into the collar
  const threadDepth = type === "screw" ? d : 0;
  const seg = Math.max(96, Math.round(rOuter * 4));

  const rev = (wasm, pts) => {
    const cs = new wasm.CrossSection([pts]); const m = cs.revolve(seg); cs.delete(); return m;
  };
  // Thread ridge: the axial profile swept along a helix (z rises P per turn,
  // right-hand), growing outward from radius rBase. Lower flank z(r) =
  // −(f/2 + a) + (r − rBase)·a/d. `depth(φ)` shrinks it at its ends. The
  // collar groove is the plug ridge shifted outward by the radial clearance.
  const a = 1.1 * d, f = (P - 2 * a) / 2, ov = Math.min(0.2, 0.05 * P);
  const thread = (wasm, rBase, phi0, phi1, zc0, depth) => {
    const per = 128, M = Math.max(8, Math.ceil(((phi1 - phi0) / TAU) * per));
    const ri = rBase - ov, prof = [];
    for (let j = 0; j <= M; j++) {
      const ph = phi0 + ((phi1 - phi0) * j) / M, zc = zc0 + (P * ph) / TAU, dd = depth(ph);
      const zi = f / 2 + a + (ov * a) / d, zo = f / 2 + a - (dd * a) / d;
      prof.push([[ri, zc - zi], [rBase + dd, zc - zo], [rBase + dd, zc + zo], [ri, zc + zi]].map(([r, z]) => [r * Math.cos(ph), r * Math.sin(ph), z]));
    }
    const vp = new Float32Array((M + 1) * 12), tv = [];
    prof.forEach((ring, j) => ring.forEach((v, k) => vp.set(v, 12 * j + 3 * k)));
    for (let j = 0; j < M; j++)
      for (let k = 0; k < 4; k++) {
        const a0 = 4 * j + k, a1 = 4 * j + ((k + 1) % 4), b0 = a0 + 4, b1 = a1 + 4;
        tv.push(a0, b0, b1, a0, b1, a1);
      }
    tv.push(0, 1, 2, 0, 2, 3);
    const e = 4 * M; tv.push(e, e + 2, e + 1, e, e + 3, e + 2);
    let m = new wasm.Manifold(new wasm.Mesh({ numProp: 3, vertProperties: vp, triVerts: new Uint32Array(tv) }));
    if (m.volume() < 0 || m.status() !== "NoError") {          // wrong winding: flip
      m.delete();
      for (let i = 0; i < tv.length; i += 3) [tv[i + 1], tv[i + 2]] = [tv[i + 2], tv[i + 1]];
      m = new wasm.Manifold(new wasm.Mesh({ numProp: 3, vertProperties: vp, triVerts: new Uint32Array(tv) }));
    }
    return m;
  };
  const half = f / 2 + a + 0.2;               // ridge half-height, plus margin
  const zc0Of = (H) => H - D + half;           // lowest ridge centre (plug tip)
  const ramp = TAU / 3;                        // ends shrink over 120°
  const tipDepth = (ph) => d * (0.08 + 0.92 * Math.min(1, ph / ramp));

  return {
    rOuter, rPlug, rPlugIn, grooveDepth, threadDepth,
    // Material cut from the tube's top wall (inside of the collar).
    tubeCut(wasm, H) {
      const cuts = [];
      if (type === "screw") {
        // groove from the plug tip's depth up through the top face; its lower end shrinks out
        const zc0 = zc0Of(H), phi1 = (TAU * (H + P - zc0)) / P;
        cuts.push(thread(wasm, ci, 0, phi1, zc0, tipDepth));
      }
      if (type === "snap") {
        // groove faceted like the tube's rings but turned half a facet, so its
        // edges cross the bore's facets cleanly (no slivers in float32 STL)
        const zc = H - D / 2, apex = ci - c + b + cr, r = ci - 0.5, n = Math.max(64, s.N * p.pointsPerWave);
        const cs = new wasm.CrossSection([[[r, zc - (apex - r)], [apex, zc], [r, zc + (apex - r)]]]);
        const g = cs.revolve(n); cs.delete();
        cuts.push(g.rotate([0, 0, 180 / n])); g.delete();
      }
      return cuts;
    },
    lid(wasm, H, opts = {}) {
      const { Manifold } = wasm;
      const zb = H - D;
      const parts = [Manifold.cylinder(T, rOuter, rOuter, seg).translate([0, 0, H])];
      // plug with a 45° chamfer at the tip so it finds the bore
      const m = type === "snap" ? b + 0.3 : 0.6;
      parts.push(rev(wasm, [[rPlugIn, zb], [rPlug - m, zb], [rPlug, zb + m], [rPlug, H + 0.5], [rPlugIn, H + 0.5]]));
      if (type === "screw") {
        const zc0 = zc0Of(H), phi1 = (TAU * (H + 0.5 - zc0)) / P;
        parts.push(thread(wasm, rPlug, 0, phi1, zc0, tipDepth));
      }
      if (type === "snap") {
        const zc = H - D / 2, apex = rPlug + b, r = rPlug - 0.05;
        parts.push(rev(wasm, [[r, zc - b - 0.05], [apex, zc], [r, zc + b + 0.05]]));
      }
      let lid = Manifold.union(parts);
      for (const x of parts) x.delete();
      const cuts = [];
      if (type === "snap") {
        const n = Math.round(p.snapSlots), w = 1.5, len = 0.7 * D;
        for (let i = 0; i < n; i++)
          cuts.push(Manifold.cube([p.lidWall + b + 3, w, len + 1]).translate([rPlugIn - 1, -w / 2, zb - 1]).rotate([0, 0, (360 * i) / n]));
      }
      // label on the inside of the plate (faces up when printed: no bridges), mirrored so it reads from inside
      if (opts.label) for (const c of plateLabelCuts(wasm, opts.label, 0, 0, H + 0.5, Math.min(8, 0.3 * rPlugIn), 0.5)) {
        cuts.push(c.mirror([0, 1, 0]).translate([0, 0, -1])); c.delete();
      }
      let slitArea = 0;
      if (p.lidSlits) {
        const cs = slitPattern(wasm, rPlugIn - p.slitRib, p);
        if (cs) { slitArea = cs.area(); cuts.push(cs.extrude(T + 2).translate([0, 0, H - 1])); cs.delete(); }
      }
      if (cuts.length) {
        const cut = Manifold.union(cuts), out = lid.subtract(cut);
        for (const x of [...cuts, cut, lid]) x.delete();
        lid = out;
      }
      const print = lid.rotate([180, 0, 0]).translate([0, 0, H + T]);
      return { manifold: lid, print, slitArea };
    },
  };
}

// ---- lid fit test --------------------------------------------------------------
// A short ring of the tube's top wall (with its thread or bead) and one lid
// per clearance, the clearance engraved on top. Saves printing the whole tube.
export function fitValues(p) {
  const out = [];
  const lo = Math.min(p.fitFrom, p.fitTo), hi = Math.max(p.fitFrom, p.fitTo);
  for (let v = lo; v <= hi + 1e-9 && out.length < 20; v += p.fitStep) out.push(Math.round(v * 1000) / 1000);
  return out;
}

export function checkFitTest(p) {
  const errs = [];
  if (!p.lidType || p.lidType === "none") return ["Lid: choose a lid type for the fit test"];
  for (const k of ["fitFrom", "fitTo", "fitStep"]) if (!(p[k] > 0)) errs.push(`${LABELS[k]}: enter a number above 0`);
  if (errs.length) return errs;
  const fits = fitValues(p);
  if (fits.length > 8) errs.push("Fit step: more than 8 lids. Raise the step or narrow the range");
  for (const f of [fits[0], fits[fits.length - 1]]) for (const e of check({ ...p, fit: f })) if (!errs.includes(e)) errs.push(e);
  return errs;
}

export function buildFitTest(wasm, p) {
  const errs = checkFitTest(p);
  if (errs.length) throw new Error(errs.join("; "));
  const s = spec(p), fits = fitValues(p);
  const Hc = Math.round((p.lidDepth + 3) * 1024) / 1024;      // ring height: lid depth + 3 mm below
  const co = s.rOut - p.topInset, ci = s.rIn + p.topInset, seg = Math.max(96, Math.round(co * 4));
  const wall = wasm.Manifold.cylinder(Hc, co, co, seg).subtract(wasm.Manifold.cylinder(Hc + 2, ci, ci, seg).translate([0, 0, -1]));
  const cuts = lidParts(s, { ...p, fit: fits[0] }).tubeCut(wasm, Hc);   // collar groove does not depend on the fit
  const cut = wasm.Manifold.union(cuts), ring = wall.subtract(cut);
  for (const m of [wall, cut, ...cuts]) m.delete();
  const lids = fits.map((fit) => {
    const L = lidParts(s, { ...p, fit, lidSlits: false });
    const r = L.lid(wasm, Hc, { label: fit.toFixed(2) });
    const out = { fit, print: r.print, outerDiameter: 2 * L.rOuter, volume: r.manifold.volume(), status: r.manifold.status() };
    r.manifold.delete();
    return out;
  });
  return { ring, lids, ringHeight: Hc, ringVolume: ring.volume(), ringStatus: ring.status() };
}

// ---- slits -------------------------------------------------------------------
// Parallel slits inside radius R, split by cross ribs so none is longer than
// slitLength. Returns a CrossSection (caller deletes) or null if none fit.
export function slitPattern(wasm, R, p) {
  const w = p.slitWidth, rib = p.slitRib, pitch = w + rib, rects = [];
  if (R <= w) return null;
  const rows = Math.floor((2 * R - w) / pitch) + 1;
  for (let j = 0; j < rows; j++) {
    const y = (j - (rows - 1) / 2) * pitch, edge = Math.abs(y) + w / 2;
    if (edge >= R) continue;
    const span = 2 * Math.sqrt(R * R - edge * edge);
    if (span < 2 * w) continue;
    const k = Math.max(1, Math.ceil((span + rib) / (p.slitLength + rib)));
    const len = (span - (k - 1) * rib) / k;
    if (len < w) continue;
    for (let i = 0; i < k; i++) {
      const x = -span / 2 + i * (len + rib);
      rects.push([[x, y - w / 2], [x + len, y - w / 2], [x + len, y + w / 2], [x, y + w / 2]]);
    }
  }
  if (!rects.length) return null;
  return new wasm.CrossSection(rects, "Positive");
}

// ---- calibration tower --------------------------------------------------------
// Sections of falling waves per cm, densest at the bottom. Each section sits on
// a closed ring engraved with its actual waves per cm (seven-segment digits).
const SEGMENTS = {
  "0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd",
  "6": "afgedc", "7": "abc", "8": "abcdefg", "9": "abcdfg",
};

// Seven-segment glyph rectangles [u0, u1, v0, v1] for `text`, and its width.
function glyphs(text, th) {
  const cw = 0.6 * th, sw = Math.max(0.6, 0.16 * th), gap = 1.2 * sw;
  const rects = [];                        // [u0, u1, z0, z1] in the ring's unrolled surface
  let u = 0;
  for (const ch of text) {
    if (ch === ".") { rects.push([u, u + sw, 0, sw]); u += sw + gap; continue; }
    const on = SEGMENTS[ch] || "";
    const seg = {
      a: [0, cw, th - sw, th], d: [0, cw, 0, sw], g: [0, cw, (th - sw) / 2, (th + sw) / 2],
      f: [0, sw, th / 2, th], e: [0, sw, 0, th / 2], b: [cw - sw, cw, th / 2, th], c: [cw - sw, cw, 0, th / 2],
    };
    for (const k of on) { const r = seg[k]; rects.push([u + r[0], u + r[1], r[2], r[3]]); }
    u += cw + gap;
  }
  return { rects, total: u - gap };
}

// Engraving on a flat face at height zTop, read from above (+z), centred on (cx, cy).
function plateLabelCuts(wasm, text, cx, cy, zTop, height, depth) {
  const { rects, total } = glyphs(text, height);
  return rects.map(([u0, u1, a, b]) => wasm.Manifold.cube([u1 - u0, b - a, depth + 1])
    .translate([cx - total / 2 + u0, cy - height / 2 + a, zTop - depth]));
}

// Engraving on the outside of a ring of radius R, centred at `angle` degrees.
function labelCuts(wasm, text, R, z0, height, depth, angle) {
  const { Manifold } = wasm;
  const { rects, total } = glyphs(text, height), cuts = [];
  for (const [u0, u1, a, b] of rects) {
    const um = (u0 + u1) / 2 - total / 2, deg = angle + (um / R) * 180 / Math.PI, w = u1 - u0;
    cuts.push(Manifold.cube([depth + 1, w, b - a]).translate([R - depth, -w / 2, z0 + a]).rotate([0, 0, deg]));
  }
  return cuts;
}

export function buildTower(wasm, p) {
  const { Manifold } = wasm;
  const errs = checkTower(p);
  if (errs.length) throw new Error(errs.join("; "));
  const snap = (x) => Math.round(x * 1024) / 1024;
  const style = p.towerRings || "label";
  const ring = snap(p.towerRing), thin = snap(p.towerThin), end = 2;    // end: base and top ring without labels
  // bottom and top closed height of section i (of n)
  const closed = (i, n) => {
    const last = i === n - 1;
    if (style === "label") return [ring, last ? Math.max(2, snap(p.towerRing / 2)) : 1];
    if (style === "thin") return [i === 0 ? end : 0, last ? end : thin];
    return [i === 0 ? end : 0, last ? end : 0];
  };
  const seen = new Set(), sections = [], notes = [];
  for (const v of towerValues(p)) {
    const N = spec({ ...p, wavesPerCm: v }).N;
    if (seen.has(N)) { notes.push(`${v.toFixed(2)} rounds to the same ${N} waves per turn as the section below; skipped`); continue; }
    seen.add(N); sections.push(v);
  }
  const parts = [], rows = [];
  let z = 0;
  sections.forEach((v, i) => {
    const [bot, top] = closed(i, sections.length);
    const q = {
      ...p, wavesPerCm: v, floor: 0, lidType: "none", floorSlits: false, skipCheck: true,
      bottomSolid: bot, topSolid: top, height: snap(bot + p.towerSection + top),
      bottomInset: i === 0 ? 0 : p.topInset,
    };
    const { tube, stats } = build(wasm, q);
    const label = stats.wavesPerCm.toFixed(2);
    let labelled = tube;
    if (style === "label") {
      const R = spec(q).rOut - q.bottomInset;   // outer radius of the label ring
      const th = Math.min(ring - 1.6, 10);
      const cuts = labelCuts(wasm, label, R, (ring - th) / 2, th, 0.5, -45);
      const cut = Manifold.union(cuts);
      labelled = tube.subtract(cut);
      for (const m of [...cuts, cut, tube]) m.delete();
    }
    parts.push(labelled.translate([0, 0, z])); labelled.delete();
    rows.push({ label, z0: z, z1: z + q.height, wavesPerCm: stats.wavesPerCm, asked: v, wavesPerTurn: stats.wavesPerTurn,
      bridgeSpanMax: stats.bridgeSpanMax, contactPerInterface: stats.contactPerInterface, contactPatches: stats.contactPatches,
      openFraction: stats.openFraction, minEdgeRadius: stats.minEdgeRadius });
    z += q.height;
  });
  const tower = Manifold.union(parts);
  for (const m of parts) m.delete();
  const s = spec({ ...p, wavesPerCm: 1 });
  return {
    tube: tower,
    stats: { sections: rows, notes, height: z, outerDiameter: 2 * s.rOut, volume: tower.volume(), triangles: tower.numTri(),
      genus: tower.genus(), status: tower.status(), shells: tower.decompose().map((m) => (m.delete(), 1)).length },
  };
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
