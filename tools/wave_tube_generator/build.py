"""Bundle the wave tube generator into one self-contained HTML file.

Inlines three.js (r128, MIT), OrbitControls, manifold-3d (Apache-2.0; JS and
WASM) and wavetube.js into src/index.html, so the result works offline as a
local file and as a hosted page (no CDN fetches at run time).

Usage:
  .venv/bin/python tools/wave_tube_generator/build.py [FRAGMENT_OUT]
Reads vendor/ and writes wave-tube-generator.html (a complete document, for
opening locally) next to this file. With FRAGMENT_OUT it also writes the
page without its document skeleton, for hosts that add their own.
"""

from __future__ import annotations

import base64
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
VENDOR = HERE / "vendor"
OUT = HERE / "wave-tube-generator.html"


def classic_manifold(src: str) -> str:
    """The ES-module build of manifold-3d as a classic script (window.ManifoldModule).

    The wasm binary is passed in as `wasmBinary`, so the module's own URL is
    never used to locate it.
    """
    src = src.replace("import.meta.url", '"https://localhost/manifold.js"')
    assert src.rstrip().endswith("export default Module;"), "unexpected manifold.js ending"
    return src.rstrip()[: -len("export default Module;")] + "window.ManifoldModule=Module;\n"


def classic_wavetube(src: str) -> str:
    """wavetube.js (ES module) wrapped as window.WaveTube."""
    names = re.findall(r"^export (?:const|function) (\w+)", src, flags=re.M)
    body = re.sub(r"^export ", "", src, flags=re.M)
    return f"window.WaveTube=(()=>{{\n{body}\nreturn {{{', '.join(names)}}};\n}})();\n"


def safe(js: str) -> str:
    return js.replace("</script", "<\\/script")


def main() -> None:
    page = (HERE / "src" / "index.html").read_text()
    parts = {
        "/*__THREE__*/": (VENDOR / "three.min.js").read_text(),
        "/*__ORBIT__*/": (VENDOR / "OrbitControls.js").read_text(),
        "/*__MANIFOLD__*/": classic_manifold((VENDOR / "manifold.js").read_text()),
        "/*__WAVETUBE__*/": classic_wavetube((HERE / "wavetube.js").read_text()),
        "__WASM_B64__": base64.b64encode((VENDOR / "manifold.wasm").read_bytes()).decode(),
    }
    for key, value in parts.items():
        assert page.count(key) == 1, key
        page = page.replace(key, safe(value))
    doc = ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
           '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
           '<style>body{margin:0}[hidden]{display:none!important}</style>\n</head>\n<body>\n'
           + page + "\n</body>\n</html>\n")
    OUT.write_text(doc)
    print(f"wrote {OUT.relative_to(HERE.parents[1])} ({OUT.stat().st_size / 1e6:.2f} MB)")
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(page)
        print(f"wrote fragment {sys.argv[1]}")


if __name__ == "__main__":
    main()
