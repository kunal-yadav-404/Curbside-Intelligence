# curbside_demo.py
# Minimal demo: suggest building gates for pickup using routing + simple ranking.
# Dependencies: networkx, matplotlib

import math
import random
from dataclasses import dataclass
from typing import Dict, Tuple, List
import networkx as nx
import matplotlib.pyplot as plt

random.seed(42)

# ---- Config ----
WALK_SPEED = 1.4        # m/s (walking inside/around building)
ROAD_SPEED = 10.0       # m/s (average near curbs)
ILLEGAL_PENALTY = 300.0 # seconds penalty if gate is illegal/stopping not allowed
SMALL_PENALTY = 30.0    # seconds minor safety/operational penalties

@dataclass
class Gate:
    name: str
    pos: Tuple[float, float]
    legal: bool
    accessible: bool
    history_success: float  # 0..1
    congestion_factor: float  # multiplier for local road edges (>=1)
    notes: str

# ---- Synthetic map: one building and surrounding roads ----
# Building rectangle: (0,0) to (100,60)
BUILDING_MINX, BUILDING_MINY = 0.0, 0.0
BUILDING_MAXX, BUILDING_MAXY = 100.0, 60.0

def pin_inside_building(pin):
    x, y = pin
    return BUILDING_MINX <= x <= BUILDING_MAXX and BUILDING_MINY <= y <= BUILDING_MAXY

# Gates at the midpoints of each side
GATES = [
    Gate("West Gate",  (0.0, 30.0),  True,  True,  0.90, 1.0,  "Wide curb, shaded"),
    Gate("East Gate",  (100.0, 30.0),True,  False, 0.70, 1.3,  "Valet line often busy"),
    Gate("North Gate", (50.0, 60.0), True,  True,  0.85, 1.1,  "Ramp access"),
    Gate("South Gate", (50.0, 0.0),  False, True,  0.20, 1.0,  "No stopping zone (daytime)"),
]

# Road graph: outer ring roads and spurs to each gate curb
def build_graph(gates: List[Gate]) -> nx.Graph:
    G = nx.Graph()

    # Outer roads (rectangle around building)
    outer_nodes = {
        "W_top":   (-10.0, 70.0),
        "W_mid":   (-10.0, 30.0),
        "W_bot":   (-10.0, -10.0),
        "E_top":   (110.0, 70.0),
        "E_mid":   (110.0, 30.0),
        "E_bot":   (110.0, -10.0),
        "N_left":  (-10.0, 70.0),
        "N_right": (110.0, 70.0),
        "S_left":  (-10.0, -10.0),
        "S_right": (110.0, -10.0),
    }
    # Avoid duplicates for top/bot rows
    outer_nodes = {
        "W_mid":   (-10.0, 30.0),
        "E_mid":   (110.0, 30.0),
        "N_left":  (-10.0, 70.0),
        "N_right": (110.0, 70.0),
        "S_left":  (-10.0, -10.0),
        "S_right": (110.0, -10.0),
    }
    for nid, pos in outer_nodes.items():
        G.add_node(nid, pos=pos)

    def add_edge(a, b, speed=ROAD_SPEED, congestion=1.0):
        ax, ay = G.nodes[a]["pos"]
        bx, by = G.nodes[b]["pos"]
        length = math.hypot(ax - bx, ay - by)
        weight = (length / speed) * congestion
        G.add_edge(a, b, length=length, speed=speed, weight=weight)

    # Outer edges: left/right verticals and top/bottom horizontals
    add_edge("N_left", "W_mid")   # left vertical segment
    add_edge("W_mid", "S_left")
    add_edge("N_right", "E_mid")  # right vertical segment
    add_edge("E_mid", "S_right")
    add_edge("N_left", "N_right") # top horizontal
    add_edge("S_left", "S_right") # bottom horizontal

    # Spurs from outer roads to gate curbs
    gate_nodes = {}
    for g in gates:
        nid = f"gate_{g.name.replace(' ', '_')}"
        gate_nodes[g.name] = nid
        G.add_node(nid, pos=g.pos)

        # Connect gate to nearest outer road with a spur
        # Pick nearest of W_mid, E_mid, N_left/N_right, S_left/S_right based on side
        gx, gy = g.pos
        # Choose an outer anchor by side proximity
        candidates = ["W_mid", "E_mid", "N_left", "N_right", "S_left", "S_right"]
        best = min(candidates, key=lambda c: dist(G.nodes[c]["pos"], g.pos))
        # Add spur with congestion factor of the gate
        add_edge(best, nid, speed=ROAD_SPEED, congestion=g.congestion_factor)

    return G, gate_nodes

def dist(a, b):
    ax, ay = a
    bx, by = b
    return math.hypot(ax - bx, ay - by)

# Map-matching: snap a free-floating position to nearest graph node
def snap_to_graph(G: nx.Graph, pos: Tuple[float, float]) -> str:
    best_node, best_d = None, 1e9
    for nid, data in G.nodes(data=True):
        d = dist(pos, data["pos"])
        if d < best_d:
            best_node, best_d = nid, d
    return best_node

# Compute driver ETA to each gate node
def driver_etas(G: nx.Graph, start_node: str, gate_nodes: Dict[str, str]) -> Dict[str, float]:
    etas = {}
    for gate_name, nid in gate_nodes.items():
        try:
            etas[gate_name] = nx.shortest_path_length(G, start_node, nid, weight="weight")
        except nx.NetworkXNoPath:
            etas[gate_name] = float("inf")
    return etas

# Compute rider walking time from pin to gate through building
def rider_walk_eta(pin: Tuple[float, float], gate_pos: Tuple[float, float]) -> float:
    d = dist(pin, gate_pos)
    return d / WALK_SPEED

# Rank gates by combined cost
@dataclass
class GateScore:
    gate: Gate
    driver_eta: float
    rider_eta: float
    cost: float
    reasons: List[str]

def rank_gates(pin: Tuple[float, float], driver_pos: Tuple[float, float]) -> Tuple[List[GateScore], nx.Graph, Dict[str, str], str]:
    G, gate_nodes = build_graph(GATES)
    start_node = snap_to_graph(G, driver_pos)
    etas = driver_etas(G, start_node, gate_nodes)

    scores: List[GateScore] = []
    for g in GATES:
        d_eta = etas[g.name]
        r_eta = rider_walk_eta(pin, g.pos)
        cost = d_eta + r_eta

        reasons = []
        reasons.append(f"driver_eta={d_eta:.1f}s")
        reasons.append(f"rider_walk={r_eta:.1f}s")

        if not g.legal:
            cost += ILLEGAL_PENALTY
            reasons.append(f"illegal_penalty=+{ILLEGAL_PENALTY:.0f}s")

        # Prefer higher historical success (reduce cost slightly)
        hist_bonus = (1.0 - g.history_success) * 40.0  # convert into seconds penalty
        cost += hist_bonus
        reasons.append(f"history_penalty=+{hist_bonus:.0f}s")

        # Minor penalty if congestion_factor is high
        if g.congestion_factor > 1.0:
            extra = (g.congestion_factor - 1.0) * SMALL_PENALTY
            cost += extra
            reasons.append(f"congestion_penalty=+{extra:.0f}s")

        # Prefer accessible gates a bit
        if g.accessible:
            cost -= 10.0
            reasons.append("accessible_bonus=-10s")

        scores.append(GateScore(gate=g, driver_eta=d_eta, rider_eta=r_eta, cost=cost, reasons=reasons))

    scores.sort(key=lambda s: s.cost)
    return scores, G, gate_nodes, start_node

# Plot result and save image
def plot_scene(G: nx.Graph, gate_nodes: Dict[str, str], start_node: str, best_gate: GateScore, pin: Tuple[float, float], out="curbside_demo.png"):
    fig, ax = plt.subplots(figsize=(8,5))
    # Draw building
    bx = [BUILDING_MINX, BUILDING_MAXX, BUILDING_MAXX, BUILDING_MINX, BUILDING_MINX]
    by = [BUILDING_MINY, BUILDING_MINY, BUILDING_MAXY, BUILDING_MAXY, BUILDING_MINY]
    ax.plot(bx, by, color="black", linewidth=1.5, label="Building")

    # Draw road edges
    for u, v, data in G.edges(data=True):
        ux, uy = G.nodes[u]["pos"]
        vx, vy = G.nodes[v]["pos"]
        ax.plot([ux, vx], [uy, vy], color="#888", linewidth=1.2)

    # Plot gates
    for g in GATES:
        x, y = g.pos
        color = "green" if g.legal else "red"
        ax.scatter([x],[y], c=color, s=60, zorder=3)
        ax.text(x+1, y+1, g.name, fontsize=9)

    # Pin and driver
    ax.scatter([pin[0]],[pin[1]], c="blue", s=60, marker="x", label="Rider pin", zorder=4)
    sx, sy = G.nodes[start_node]["pos"]
    ax.scatter([sx],[sy], c="purple", s=60, marker="s", label="Driver start", zorder=4)

    # Draw shortest path to best gate
    best_nid = gate_nodes[best_gate.gate.name]
    path = nx.shortest_path(G, start_node, best_nid, weight="weight")
    px = [G.nodes[n]["pos"][0] for n in path]
    py = [G.nodes[n]["pos"][1] for n in path]
    ax.plot(px, py, color="dodgerblue", linewidth=2.5, label=f"Path to {best_gate.gate.name}")

    ax.set_title("Curbside Gate Suggestion Demo")
    ax.legend(loc="lower left")
    ax.set_aspect("equal", adjustable="box")
    ax.set_xlim(-20, 120)
    ax.set_ylim(-20, 80)
    plt.tight_layout()
    plt.savefig(out, dpi=160)
    print(f"Saved figure: {out}")

def main():
    # Rider pin inside building (center-ish)
    pin = (50.0, 30.0)
    assert pin_inside_building(pin), "Pin must be inside the building for this demo."

    # Driver starting position near the west outer road
    driver_pos = (-10.0, 40.0)

    scores, G, gate_nodes, start_node = rank_gates(pin, driver_pos)

    print("\nRanked gates (lower cost is better):")
    for i, s in enumerate(scores, 1):
        print(f"{i}. {s.gate.name}: cost={s.cost:.1f}s "
              f"(driver_eta={s.driver_eta:.1f}s, rider_walk={s.rider_eta:.1f}s) "
              f"legal={s.gate.legal}, accessible={s.gate.accessible}, history={s.gate.history_success:.2f}")
        print("   reasons: " + "; ".join(s.reasons))

    best = scores[0]
    plot_scene(G, gate_nodes, start_node, best, pin)

if __name__ == "__main__":
    main()
