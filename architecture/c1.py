"""Render the Structurizr C1 view. Run: bash architecture/render.sh"""
import json
from pathlib import Path

w = json.loads(Path("local/c1/workspace.json").read_text())
v = next(x for x in w["views"]["systemContextViews"] if x["key"] == "C1")
elements = {x["id"] for x in v["elements"]}
edges = {x["id"] for x in v["relationships"]}
q = json.dumps
print("""digraph {
graph [bgcolor="white",pad=.25,nodesep=.35,ranksep=.65]
node [shape=box,style="rounded,filled",fontname="DejaVu Sans Bold",fontsize=15,
      color="#bccdd0",fillcolor="#eef3f5",fontcolor="#112d37",margin=".22,.16"]
edge [color="#50717b",fontcolor="#264953",fontname="DejaVu Sans",fontsize=12,arrowsize=.75]""")
for n in w["model"]["people"] + w["model"]["softwareSystems"]:
    if n["id"] not in elements:
        continue
    style = ""
    if n["id"] == v["softwareSystemId"]:
        style = 'fillcolor="#006d60" fontcolor="white" fontsize=20'
    elif n in w["model"]["people"]:
        style = 'fillcolor="#ffdf91" shape=ellipse'
    label = n["name"] if n["name"] != "Meta" else "Meta\nInstagram and Facebook"
    print(n["id"], "[label=", q(label, ensure_ascii=False), style, "]")
    for r in n.get("relationships", []):
        if r["id"] in edges:
            print(n["id"], "->", r["destinationId"], "[label=", q(r["description"], ensure_ascii=False), "]")
print("}")
