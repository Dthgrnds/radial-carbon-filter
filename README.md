# Radial-flow activated carbon filter

A 3D-printable radial-flow activated carbon filter for resin 3D printing
fumes, with an optional VOC sensor that shows when the carbon is spent.

Air enters through the perforated outer wall, passes radially through a
30 mm bed of activated carbon granules, is collected by the perforated inner
tube and is pulled out by a 120 mm fan on the lid. The outlet takes a 100 mm
flexible duct.

**Status:** project setup — no parts designed yet.

## Build it
1. Print the parts in `exports/stl/` (see `docs/printing.md`).
2. Buy the generic parts in `docs/bom.md`.
3. Follow `docs/assembly.md`.

## Change it
All models are parametric (build123d). Edit `cad/params.py`, then:

```sh
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python build.py
```

## Licenses
Hardware: CERN-OHL-S-2.0. Code and firmware: MIT. See `LICENSE`.
