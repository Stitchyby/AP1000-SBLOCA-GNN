from pathlib import Path
import csv
import html
import json

try:
    import matplotlib.pyplot as plt
    import networkx as nx
    from matplotlib.patches import Patch
    HAS_PNG_BACKEND = True
except ModuleNotFoundError:
    HAS_PNG_BACKEND = False


ROOT = Path(__file__).resolve().parents[1]
GRAPH_DIR = ROOT / "graph"
OUTPUT_DIR = GRAPH_DIR / "visualizations"

FAULTS = ["F1", "F2", "F3", "F4", "F5", "F6"]

# 手工固定位置，保证六张图的节点布局完全一致，便于比较。
BASE_POSITIONS = {
    "N01": (0.0, 6.0),       # PZR_PRESSURE
    "N02": (0.0, 5.0),       # S_SIGNAL
    "N03": (0.0, 4.0),       # CMT_COMMAND
    "N04": (-1.5, 3.0),      # AOV_A_POSITION
    "N05": (1.5, 3.0),       # AOV_B_POSITION
    "N06": (0.0, 2.0),       # CMT_FLOW
    "N07": (0.0, 1.0),       # CMT_LEVEL
    "N08": (-1.7, 0.0),      # ADS1_SIGNAL
    "N09": (-1.7, -1.0),     # ADS123_POSITION
    "N10": (1.7, 0.0),       # ADS4_SIGNAL
    "N11": (1.7, -1.0),      # ADS4_POSITION
    "N12": (3.2, 5.0),       # IRWST_STATUS
}


def read_csv(path):
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write_svg(output_path, fault, active_node_ids, active_edges, root_id, root_edges, labels, context_names, positions):
    """Dependency-free fallback so the candidate topology is always viewable in VS Code."""
    width, height = 1300, 920

    def xy(node_id):
        x, y = positions[node_id]
        return 650 + x * 145, 740 - y * 95

    def line(source, target, color, stroke_width):
        x1, y1 = xy(source)
        x2, y2 = xy(target)
        return (
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="{color}" stroke-width="{stroke_width}" marker-end="url(#arrow)"/>'
        )

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        '<defs><marker id="arrow" markerWidth="10" markerHeight="7" refX="9" refY="3.5" orient="auto"><polygon points="0 0, 10 3.5, 0 7" fill="context-stroke"/></marker></defs>',
        f'<text x="650" y="42" text-anchor="middle" font-family="Arial" font-size="24" font-weight="700" fill="#172033">AP1000 CMT V0 - Fault-specific Subgraph {fault}</text>',
    ]
    parts.extend(line(source, target, "#64748B", 2.2) for source, target in active_edges)
    parts.extend(line(source, target, "#DC2626", 4.0) for source, target in root_edges)
    for node_id in [*active_node_ids, root_id]:
        x, y = xy(node_id)
        is_root = node_id == root_id
        fill = "#FDE2E2" if is_root else "#D9EAF7"
        stroke = "#B91C1C" if is_root else "#1F4E78"
        parts.append(f'<rect x="{x-92:.1f}" y="{y-24:.1f}" width="184" height="48" rx="12" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')
        parts.append(f'<text x="{x:.1f}" y="{y+5:.1f}" text-anchor="middle" font-family="Arial" font-size="13" font-weight="700" fill="#172033">{html.escape(labels[node_id])}</text>')
    if context_names:
        context = html.escape(", ".join(context_names))
        parts.append(f'<text x="650" y="885" text-anchor="middle" font-family="Arial" font-size="13" fill="#64748B">Diagnostic context excluded from causal message passing: {context}</text>')
    parts.append("</svg>")
    output_path.write_text("\n".join(parts), encoding="utf-8")


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    node_rows = read_csv(GRAPH_DIR / "nodes_v0.csv")
    node_names = {
        row["node_id"]: row["node_name"]
        for row in node_rows
    }

    for fault in FAULTS:
        json_path = GRAPH_DIR / f"{fault}_graph.json"

        with json_path.open("r", encoding="utf-8") as stream:
            config = json.load(stream)

        active_node_ids = config["active_dynamic_node_ids"]
        active_edges = [
            (edge["source_node"], edge["target_node"])
            for edge in config["active_edges"]
        ]

        # 加入当前候选故障根节点及其特有入口边。
        root_id = config["candidate_root"]["node_id"]
        root_edges = [
            (edge["source_node"], edge["target_node"])
            for edge in config["candidate_root_edges"]
        ]

        # 故障根节点放在其目标节点左侧。
        target_y = sum(
            BASE_POSITIONS[target][1]
            for _, target in root_edges
        ) / len(root_edges)

        positions = {
            node_id: BASE_POSITIONS[node_id]
            for node_id in active_node_ids
        }
        positions[root_id] = (-3.5, target_y)

        labels = {
            node_id: node_names[node_id]
            for node_id in active_node_ids
        }
        labels[root_id] = f"Candidate {fault}"

        context_names = [
            node_names[node_id]
            for node_id in config.get("diagnostic_context_node_ids", [])
        ]

        if not HAS_PNG_BACKEND:
            output_path = OUTPUT_DIR / f"{fault}_graph.svg"
            write_svg(output_path, fault, active_node_ids, active_edges, root_id, root_edges, labels, context_names, positions)
            print(f"已生成：{output_path}")
            continue

        graph = nx.DiGraph()
        graph.add_nodes_from(active_node_ids)
        graph.add_edges_from(active_edges)
        graph.add_node(root_id)
        graph.add_edges_from(root_edges)

        plt.figure(figsize=(14, 10), dpi=150)

        # 当前候选子图的动态节点。
        nx.draw_networkx_nodes(
            graph,
            positions,
            nodelist=active_node_ids,
            node_color="#D9EAF7",
            edgecolors="#1F4E78",
            linewidths=1.8,
            node_size=3400,
        )

        # 候选故障根节点。
        nx.draw_networkx_nodes(
            graph,
            positions,
            nodelist=[root_id],
            node_color="#FDE2E2",
            edgecolors="#B91C1C",
            linewidths=2.2,
            node_size=3600,
        )

        # 当前候选子图独有的有效传播边。
        nx.draw_networkx_edges(
            graph,
            positions,
            edgelist=active_edges,
            edge_color="#64748B",
            width=1.6,
            arrows=True,
            arrowsize=19,
            arrowstyle="-|>",
            connectionstyle="arc3,rad=0.04",
            min_source_margin=24,
            min_target_margin=24,
        )

        # 当前候选故障特有的根节点边。
        nx.draw_networkx_edges(
            graph,
            positions,
            edgelist=root_edges,
            edge_color="#DC2626",
            width=3.0,
            arrows=True,
            arrowsize=24,
            arrowstyle="-|>",
            connectionstyle="arc3,rad=0.08",
            min_source_margin=25,
            min_target_margin=25,
        )

        nx.draw_networkx_labels(
            graph,
            positions,
            labels=labels,
            font_size=8.5,
            font_weight="bold",
            font_color="#172033",
        )

        plt.title(
            f"AP1000 CMT V0 — Fault-specific Subgraph {fault}",
            fontsize=16,
            fontweight="bold",
            pad=20,
        )

        plt.legend(
            handles=[
                Patch(
                    facecolor="#D9EAF7",
                    edgecolor="#1F4E78",
                    label="Active dynamic node",
                ),
                Patch(
                    facecolor="#FDE2E2",
                    edgecolor="#B91C1C",
                    label="Candidate fault root",
                ),
            ],
            loc="lower center",
            ncol=2,
            frameon=False,
        )

        plt.axis("off")
        plt.margins(0.15)
        if context_names:
            plt.figtext(
                0.5,
                0.035,
                "Diagnostic context excluded from causal message passing: " + ", ".join(context_names),
                ha="center",
                fontsize=8,
                color="#64748B",
            )
        plt.tight_layout()

        output_path = OUTPUT_DIR / f"{fault}_graph.png"

        plt.savefig(
            output_path,
            dpi=200,
            bbox_inches="tight",
            facecolor="white",
        )
        plt.close()

        print(f"已生成：{output_path}")

    print("\n六张候选图全部生成完成。")


if __name__ == "__main__":
    main()
