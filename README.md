# Curbside Gate Suggestion (Python demo)

What this is
- A tiny, runnable simulation of how cab apps pick building gates for pickup.
- It builds a simple road graph, computes ETAs, applies legality/history/congestion rules, ranks gates, and saves a figure.

Requirements
- Python 3.9+
- pip install networkx matplotlib

Run
- Save code as curbside_demo.py
- Run:
  - pip install networkx matplotlib
  - python curbside_demo.py

What you get
- Terminal: ranked gates with reasons (ETA, walk time, legality, history, congestion, accessibility).
- File: curbside_demo.png showing building, roads, rider pin, driver start, and the route to the top gate.

Customize quickly
- Edit GATES to change legality, accessibility, history_success, congestion_factor, and notes.
- Change pin and driver_pos inside main() to simulate different scenarios.
- Tweak speed constants (WALK_SPEED, ROAD_SPEED) and penalties (ILLEGAL_PENALTY, SMALL_PENALTY).

How it works (brief)
- Builds a small graph around a building and connects gates via “spurs.”
- Snaps driver to nearest node, runs shortest-path on weighted edges for driver ETA.
- Estimates rider walk time to each gate.
- Combines costs + penalties/bonuses; sorts to pick the best gate.
- Plots the best route.

Example output (snippet)
- 1. West Gate: cost=…s (driver_eta=…s, rider_walk=…s) legal=True, accessible=True, history=0.90
  reasons: driver_eta=…; rider_walk=…; history_penalty=+…; accessible_bonus=-10s

  <img width="1280" height="800" alt="curbside_demo" src="https://github.com/user-attachments/assets/fd74cf3b-c5b1-4bdb-9c5b-950908805ba9" />
Medium 
- https://medium.com/@yadavkunal780/curbside-intelligence-how-cab-apps-pick-the-perfect-gate-and-why-it-feels-like-magic-b63a95e8ee66

Notes
- This is a learning aid, not production routing.
- For city-scale systems, replace synthetic data with real POIs, curbs, geofences, and map-matching.
