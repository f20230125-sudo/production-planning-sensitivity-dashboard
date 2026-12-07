"""Build hosted/index.html: the landing section on top of the finished dashboard.

The standalone Sensitivity-Dashboard.html is only read, never changed.
Run from the project root: python hosted/build_hosted.py
"""
from pathlib import Path

root = Path(__file__).resolve().parent.parent
dash = (root / "Sensitivity-Dashboard.html").read_text(encoding="utf-8")
landing = (root / "hosted" / "landing.html").read_text(encoding="utf-8")

assert dash.count("<body>") == 1 and dash.count("<header>") == 1
out = dash.replace("<header>", '<header id="dashboard">', 1)
# the landing section already names the group, so drop the dashboard's own group line
out = "".join(l for l in out.splitlines(keepends=True) if '<p class="group">' not in l)
out = out.replace("<body>", "<body>\n" + landing, 1)
out = out.replace("<title>Production Plan Sensitivity Dashboard</title>",
                  "<title>Production Plan Sensitivity Dashboard</title>\n<style>html{scroll-behavior:smooth;scroll-padding-top:8px}@media (prefers-reduced-motion: reduce){html{scroll-behavior:auto}}</style>", 1)
(root / "hosted" / "index.html").write_text(out, encoding="utf-8")
print("wrote", root / "hosted" / "index.html", len(out), "bytes")
