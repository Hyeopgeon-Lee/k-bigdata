#!/usr/bin/env python3
"""Free source-level GEO regression checks. Run from any working directory."""
from pathlib import Path
import ast, json, re
ROOT = Path(__file__).resolve().parents[1]
def read(p): return (ROOT / p).read_text(encoding="utf-8")
def count(p):
    return re.findall(r'data-department-stat="totalVideos">(\d+)</span>', read(p))
for p in ("ai-software/index.html", "seoul-it-college/index.html", "career-portfolio/index.html"):
    assert count(p), f"missing shared stat marker: {p}"
    assert set(count(p)) <= set(count("index.html")), f"fallback mismatch: {p}"
for p in ("index.html", "ai-software/index.html", "data-analysis/index.html", "backend-software/index.html", "seoul-it-college/index.html", "career-portfolio/index.html", "employment/index.html"):
    page=read(p)
    assert '<link rel="canonical"' in page, p
    schemas=re.findall(r'<script type="application/ld\+json">([\s\S]*?)</script>', page)
    assert schemas, p
    for schema in schemas: json.loads(schema)
# Exercise the existing build transform, without network or unrelated media generation.
tree=ast.parse(read("tools/build_site.py"))
fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="apply_department_stats")
ns={"re":re}
exec(compile(ast.Module(body=[fn],type_ignores=[]),"<stats>","exec"),ns)
for p in ("ai-software/index.html", "seoul-it-college/index.html"):
    assert 'data-department-stat="totalVideos">300</span>' in ns["apply_department_stats"](read(p),{"totalVideos":300})
    assert ns["apply_department_stats"](read(p),{}) == read(p)
print("GEO source regression: PASS")
