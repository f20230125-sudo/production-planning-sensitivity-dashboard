"""Inlines dashboard/solver.js into one self-contained file: Sensitivity-Dashboard.html"""
import os
root = os.path.dirname(os.path.abspath(__file__))
html = open(os.path.join(root, "dashboard", "index.html"), encoding="utf-8").read()
js = open(os.path.join(root, "dashboard", "solver.js"), encoding="utf-8").read()
tag = '<script src="solver.js"></script>'
assert tag in html
out = html.replace(tag, "<script>\n" + js + "\n</script>")
path = os.path.join(root, "Sensitivity-Dashboard.html")
open(path, "w", encoding="utf-8").write(out)
print("wrote", path, len(out), "bytes")
