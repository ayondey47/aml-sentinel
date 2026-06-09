"""Counterparty flow graph, mule-ring detection, pyvis export."""
from pathlib import Path

import networkx as nx
import pandas as pd
from pyvis.network import Network


def build_graph(txns: pd.DataFrame) -> nx.DiGraph:
    g = nx.DiGraph()
    agg = txns.groupby(["sender_id", "receiver_id"])["amount"].agg(["sum", "count"])
    for (s, r), row in agg.iterrows():
        g.add_edge(s, r, amount=round(row["sum"], 2), txns=int(row["count"]))
    return g


def detect_rings(g: nx.DiGraph, min_members: int = 4,
                 min_flow: float = 5000.0) -> list[set]:
    """Customer clusters with fan-in -> consolidation shape.

    Normal traffic flows customer<->external, so customer-to-customer edges
    are the distinctive mule-ring signature; rings are connected components
    of that subgraph.
    """
    cc_edges = [(s, r) for s, r in g.edges
                if str(s).startswith("C") and str(r).startswith("C")]
    cc = g.edge_subgraph(cc_edges) if cc_edges else nx.DiGraph()
    rings = []
    for comp in nx.weakly_connected_components(cc):
        if len(comp) < min_members:
            continue
        sub = cc.subgraph(comp)
        # a hub: customer receiving from >= 3 other customers
        hubs = [n for n in comp if sub.in_degree(n) >= 3]
        flow = sum(d["amount"] for _, _, d in sub.edges(data=True))
        if hubs and flow >= min_flow:
            rings.append(set(comp))
    return rings


def export_ring_html(g: nx.DiGraph, members: set, path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    nodes = set(members)
    for m in members:
        nodes |= set(g.predecessors(m)) | set(g.successors(m))
    sub = g.subgraph(nodes)
    net = Network(height="600px", width="100%", directed=True,
                  bgcolor="#111111", font_color="#eeeeee", cdn_resources="in_line")
    for n in sub.nodes:
        is_cust = str(n).startswith("C")
        net.add_node(n, label=str(n),
                     color="#e45756" if n in members else
                           ("#4c78a8" if is_cust else "#72757e"),
                     shape="dot" if is_cust else "square")
    for s, r, d in sub.edges(data=True):
        net.add_edge(s, r, value=d["amount"], title=f"${d['amount']:,.0f} / {d['txns']} txns")
    # pyvis write_html uses the platform codec (cp1252 on Windows); write utf-8
    html = net.generate_html(str(path), notebook=False)
    path.write_text(html, encoding="utf-8")
    return path
