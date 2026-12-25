"""Render the Structurizr C1 view on an orthogonal grid (bash architecture/render.sh)."""
import json
from html import escape
from pathlib import Path

workspace = json.loads(Path("local/c1/workspace.json").read_text())
view = next(v for v in workspace["views"]["systemContextViews"] if v["key"] == "C1")
visible = {e["id"] for e in view["elements"]}
links = {r["id"] for r in view["relationships"]}
model = workspace["model"]
nodes = {n["id"]: n for n in model["people"] + model["softwareSystems"] if n["id"] in visible}
grid = [
    ["Admin", "Telegram", "OpenClaw"],
    ["ElevenLabs", "WhatAmICraft", "Zernio"],
    ["YouTube", "Meta", "TikTok"],
]
positions = {name: (112 + 358*i, 70 + 306*j)
             for j, row in enumerate(grid) for i, name in enumerate(row)}
# Each route has an SVG path and a label anchor. Boxes are 196 x 88.
routes = {
    ("Admin", "Telegram"): ("M140 70 H369", 291, 44),
    ("Admin", "WhatAmICraft"): ("M112 133 V210 H404 V329", 258, 195),
    ("Telegram", "WhatAmICraft"): ("M448 114 V329", 393, 177),
    ("WhatAmICraft", "Telegram"): ("M492 332 V117", 547, 177),
    ("OpenClaw", "WhatAmICraft"): ("M828 114 V210 H536 V329", 682, 195),
    ("WhatAmICraft", "OpenClaw"): ("M553 332 V268 H886 V117", 694, 255),
    ("WhatAmICraft", "ElevenLabs"): ("M372 376 H213", 291, 350),
    ("WhatAmICraft", "Zernio"): ("M568 376 H727", 649, 350),
    ("WhatAmICraft", "YouTube"): ("M404 420 V530 H112 V635", 258, 514),
    ("WhatAmICraft", "Meta"): ("M470 420 V635", 539, 530),
    ("Zernio", "TikTok"): ("M828 420 V635", 758, 530),
}
assert set(positions) == {n["name"] for n in nodes.values()}, "Update C1 grid"
print("""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 940 752" width="940" height="752"
 font-family="DejaVu Sans, sans-serif" text-anchor="middle" role="img" aria-labelledby="title">
<title id="title">WhatAmICraft · C1 system context</title>
<defs><marker id="tip" orient="auto" markerWidth="8" markerHeight="8" refX="6" refY="4">
<polygon points="0,1 7,4 0,7" fill="#456473"/></marker></defs>
<rect width="940" height="752" fill="white"/>""")


def label(x, y, text, size=14, color="#274453", weight=400):
    print(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
          f'font-weight="{weight}">{escape(text)}</text>')


for node in nodes.values():
    name = node["name"]
    x, y = positions[name]
    bg, fg, sub, border = "#eef3f5", "#112d37", "#405965", "#bccdd0"
    if node["id"] == view["softwareSystemId"]:
        bg, fg, sub, border = "#006d60", "#fff", "#c5f9ed", "#006d60"
    if node in model["people"]:
        print(f'<g transform="translate({x} {y})" stroke="#915700" stroke-width="4" '
              'stroke-linecap="round" stroke-linejoin="round" fill="none">'
              '<circle cy="-48" r="11" fill="#ffdf91"/>'
              '<path d="M0 -37 V-8 M-21 -18 L0 -30 L21 -18 M-17 12 L0 -8 L17 12"/></g>')
        label(x, y+36, name, 19, fg, 700)
        label(x, y+54, node["description"], 13, sub)
    else:
        print(f'<rect x="{x-98}" y="{y-44}" width="196" height="88" '
              f'fill="{bg}" stroke="{border}" rx="5"/>')
        label(x, y-3, name, 20, fg, 700)
        label(x, y+21, "Quiz production" if name == "WhatAmICraft" else node["description"], 13, sub)
    for rel in node.get("relationships", []):
        if rel["id"] not in links:
            continue
        path, tx, ty = routes.pop((name, nodes[rel["destinationId"]]["name"]))
        print(f'<path d="{path}" fill="none" stroke="#456473" stroke-width="2" marker-end="url(#tip)"/>')
        caption = rel["description"]
        if len(caption) > 16 or (tx in (393, 547) and len(caption) > 10):
            first, rest = caption.split(" ", 1)
            label(tx, ty-17, first)
            label(tx, ty, rest)
        else:
            label(tx, ty, caption)
assert not routes, "C1 relationships have changed; update routes"
print("</svg>")
