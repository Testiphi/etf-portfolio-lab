"""Compile the reviewed LaTeX catalogue. Node and KaTeX are build tools only."""

import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from etf_lab.content.formulas import FORMULAS, OUTPUT

COMPILER = r"""
const katex = require('katex');
if (katex.version !== '0.16.22') throw Error('Use katex@0.16.22');
const lines = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const result = {};
for (const tex of lines) {
  const out = katex.renderToString(tex, {
    output:'mathml', displayMode:true, throwOnError:true, strict:'error', trust:false
  });
  // HTML parsers switch namespaces at <math>. No XML namespace URL in offline HTML.
  result[tex] = out.slice(out.indexOf('<math'),out.indexOf('</math>')+7)
                   .replace(' xmlns="http://www.w3.org/1998/Math/MathML"', '');
}
process.stdout.write(JSON.stringify(result));
"""


def main():
    lines = [tex for _, _, *rows in FORMULAS.values() for tex in rows]
    proc = subprocess.run(
        ["node", "-e", COMPILER],
        input=json.dumps(lines),
        stdout=subprocess.PIPE,
        encoding="utf8",
        check=True,
    )
    content = (
        json.dumps(
            json.loads(proc.stdout), indent=2, ensure_ascii=False, sort_keys=True
        )
        + "\n"
    )
    if "--check" in sys.argv:
        if OUTPUT.read_text(encoding="utf8") != content:
            raise SystemExit("Run python scripts/build_math.py to update mathml.json")
    else:
        OUTPUT.write_text(content, encoding="utf8", newline="\n")


if __name__ == "__main__":
    main()
