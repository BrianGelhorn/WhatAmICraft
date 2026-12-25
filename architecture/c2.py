"""Render the main C2 workflow, keeping all visible Structurizr relationships."""
from html import escape
from pathlib import Path
import json

w = json.loads(Path("local/c1/workspace.json").read_text())
view = next(v for v in w["views"]["containerViews"] if v["key"] == "C2")
systems = w["model"]["softwareSystems"]
system = next(s for s in systems if s["id"] == view["softwareSystemId"])
ids = {v["id"] for v in view["elements"]}
edges = {r["id"] for r in view["relationships"]}
nodes = {n["id"]: n for n in w["model"]["people"] + systems + system["containers"] if n["id"] in ids}
positions = {
    "OpenClaw": (92, 238), "ElevenLabs": (350, 52),
    "Production job": (350, 238), "Render worker": (660, 238),
    "Agent jobs": (660, 380),
    "Media files": (350, 546), "Telegram bot": (660, 546),
    "Telegram": (925, 546), "Admin": (925, 773),
    "Studio": (350, 744), "Publishing DB": (660, 744),
    "YouTube": (150, 1014), "Meta": (500, 1014), "Zernio": (850, 1014),
}
# Connector path, label anchor, optional word break.
paths = {
    ("OpenClaw","Production job"): ("M172 238 H249", 190, 207, 1),
    ("Production job","ElevenLabs"): ("M350 191 V93", 419, 118, 0),
    ("Production job","Render worker"): ("M448 238 H559", 505, 223, 0),
    ("Production job","Media files"): ("M350 285 V496", 412, 445, 0),
    ("Production job","Agent jobs"): ("M420 285 V348 H559", 495, 336, 0),
    ("Telegram bot","Agent jobs"): ("M660 499 V430", 712, 470, 1),
    ("Agent jobs","OpenClaw"): ("M562 400 H92 V279", 456, 390, 0),
    ("Telegram bot","Telegram"): ("M758 510 H842", 837, 479, 1),
    ("Telegram","Telegram bot"): ("M845 582 H761", 834, 622, 1),
    ("Telegram bot","Media files"): ("M562 546 H451", 505, 513, 1),
    ("OpenClaw","Media files"): ("M68 276 V546 H249", 145, 528, 0),
    ("Telegram bot","Publishing DB"): ("M660 593 V694", 591, 651, 0),
    ("Admin","Telegram"): ("M925 709 V587", 851, 680, 1),
    ("Admin","Studio"): ("M925 833 V844 H408 V794", 668, 833, 0),
    ("Studio","Media files"): ("M350 697 V596", 410, 651, 0),
    ("Studio","Publishing DB"): ("M448 744 H559", 505, 726, 0),
    ("Studio","YouTube"): ("M294 791 V892 H150 V973", 215, 921, 0),
    ("Studio","Meta"): ("M350 791 V912 H500 V973", 427, 937, 0),
    ("Studio","Zernio"): ("M383 791 V887 H850 V973", 678, 914, 0),
}
assert len(ids) == len(nodes) and set(positions) == {n["name"] for n in nodes.values()}
print("""<svg xmlns="http://www.w3.org/2000/svg" width="1020" height="1070" viewBox="0 0 1020 1070"
 font-family="DejaVu Sans,sans-serif" text-anchor="middle" role="img" aria-labelledby="title">
<title id="title">WhatAmICraft · C2 applications and shared data stores</title>
<defs><marker id="tip" orient="auto" markerWidth="8" markerHeight="8" refX="6" refY="4">
<polygon points="0,1 7,4 0,7" fill="#456473"/></marker></defs>
<rect width="1020" height="1070" fill="white"/>
<rect x="228" y="144" width="553" height="722" rx="14" stroke="#55968c" stroke-width="2" stroke-dasharray="7 5" fill="#f6fbf9"/>""")


def text(x, y, s, size=14, color="#274453", weight=400):
    print(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{weight}">{escape(s)}</text>')


text(640, 174, system["name"], 19, "#006d60", 700)
for n in nodes.values():
    name = n["name"]
    x, y = positions[name]
    if n in w["model"]["people"]:
        print(f'<g transform="translate({x} {y})" stroke="#915700" stroke-width="4" stroke-linecap="round" fill="none">'
              '<circle cy="-48" r="11" fill="#ffdf91"/><path d="M0 -37 V-8 M-21 -18 L0 -30 L21 -18 M-17 12 L0 -8 L17 12"/></g>')
        text(x, y+38, name, 19, "#112d37", 700)
    elif n in system["containers"]:
        store = "Store" in n["tags"].split(",")
        color = "#2e5688" if store else "#006d60"
        print(f'<rect x="{x-98}" y="{y-47}" width="196" height="94" fill="{color}" rx="6"/>')
        text(x, y-16, name, 19, "white", 700)
        text(x, y+7, n["technology"], 14, "white")
        text(x, y+30, n["description"], 13, "white")
    else:
        print(f'<rect x="{x-80}" y="{y-38}" width="160" height="76" fill="#eef3f5" stroke="#bccdd0" rx="5"/>')
        text(x, y-3, name, 18, "#112d37", 700)
        text(x, y+19, n["description"], 12 if name == "Meta" else 13)
    for r in n.get("relationships", []):
        if r["id"] not in edges:
            continue
        edges.remove(r["id"])
        path, tx, ty, split = paths.pop((name, nodes[r["destinationId"]]["name"]))
        print(f'<path d="{path}" fill="none" stroke="#456473" stroke-width="2" marker-end="url(#tip)"/>')
        words = r["description"].split()
        if split:
            text(tx, ty-17, " ".join(words[:split]))
        text(tx, ty, " ".join(words[split:]))
assert not edges and not paths, "Update C2 paths to match the model"
print("</svg>")
