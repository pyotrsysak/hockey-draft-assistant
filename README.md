# College Hockey Draft Assistant

A college hockey scouting and draft assistant that fetches Division 1 statistics from the NCAA API, ranks players using position-specific scoring algorithms, and presents them in an interactive Streamlit dashboard.

## Features

- **Live NCAA Data** — Fetches and caches stats from the NCAA API (15+ individual and team metrics)
- **Position Inference** — Automatically classifies players as G, C, D, W, or F based on stat patterns
- **Position-Weighted Scoring** — Percentile-based ranking per position (e.g., faceoffs matter more for Centers, blocks for Defensemen)
- **Draft Confidence Score** — Weights stat coverage and position certainty to flag reliable prospects
- **Clutch Boost Mode** — Optional bonus for players with high game-winning and short-handed goals
- **Interactive Dashboard** — Filter, sort, search, and compare players side-by-side

## Tech Stack

- Python 3, Streamlit, pandas, numpy, requests

## Setup

```bash
# Activate virtual environment
source venv/Scripts/activate  # Windows

# Install dependencies (if needed)
pip install streamlit pandas numpy requests
```

## Usage

**1. Run the data pipeline:**
```bash
python main.py                          # Use cached data
python main.py --refresh                # Re-fetch from NCAA API
python main.py --clutch-boost           # Enable clutch boost modifier
python main.py --min-confidence 75.0    # Set confidence threshold
```

**2. Launch the web UI:**
```bash
streamlit run app.py
```

The dashboard provides:
- **Draft Board** — All ranked players with filters by position, team, confidence
- **High Confidence Board** — Filtered view above a confidence threshold
- **Player Comparison** — Side-by-side stat comparison
- **Player Detail Pages** — Full stat breakdown per player

### Screenshots

![Dashboard overview](screenshots/Screenshot%202026-03-16%20193001.png)
*Main dashboard with sidebar controls, summary stats, and filter options*

![Draft board](screenshots/Screenshot%202026-03-16%20193039.png)
*Draft board showing players ranked by draft score with color-coded badges*

![Player detail](screenshots/Screenshot%202026-03-16%20193112.png)
*Individual player page with full stat breakdown and scoring metrics*

## Data Pipeline

1. `API_connection.py` — Fetches and caches NCAA stat pages as JSON
2. `data_tools.py` — Builds player list, enriches stats, infers positions, calculates draft scores
3. Output JSONs — `RANKED_PLAYERS.json`, `HIGH_CONFIDENCE_PLAYERS.json`, `PLAYERS_BY_POSITION.json`

## Configuration

Edit `College Hockey Stats.csv` to control which NCAA stat endpoints are fetched (currently 27 metrics across individual and team categories).
