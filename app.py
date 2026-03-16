import html
import json
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote, unquote

import pandas as pd
import streamlit as st


BASE_DIR = Path(__file__).resolve().parent
RANKED_PLAYERS_FILE = BASE_DIR / "RANKED_PLAYERS.json"
HIGH_CONFIDENCE_FILE = BASE_DIR / "HIGH_CONFIDENCE_PLAYERS.json"

DISPLAY_COLUMNS = [
    "Name",
    "Team",
    "Position",
    "DraftScore",
    "RankWithinPosition",
    "Cl",
]

COLUMN_LABELS = {
    "Name": "NAME",
    "Team": "TEAM",
    "Position": "POSITION",
    "DraftScore": "DRAFT SCORE",
    "DraftConfidence": "DRAFT CONFIDENCE",
    "RankWithinPosition": "POSITION RANK",
    "Cl": "YR",
    "StatCoverage": "STAT COVERAGE",
    "PositionEvidence": "POSITION EVIDENCE",
    "ClutchBoostActive": "CLUTCH BOOST",
}

DETAIL_META_FIELDS = [
    "Name",
    "Team",
    "Position",
    "Cl",
    "DraftScore",
    "DraftConfidence",
    "RankWithinPosition",
    "StatCoverage",
    "PositionEvidence",
    "NormalizationMode",
    "ClutchBoostActive",
    "ClutchBoostPoints",
]

EXCLUDED_STAT_FIELDS = {
    "Name",
    "Team",
    "Position",
    "Cl",
    "DraftScore",
    "DraftConfidence",
    "RankWithinPosition",
    "StatCoverage",
    "PositionEvidence",
    "DraftScoreComponents",
    "MetricPercentiles",
    "DraftProfile",
    "NormalizationMode",
    "ClutchBoostActive",
    "ClutchBoostPoints",
}


st.set_page_config(
    page_title="College Hockey Draft Assistant",
    page_icon="H",
    layout="wide",
)


def inject_styles():
    st.markdown(
        """
        <style>
        /* ── Base ── */
        .stApp {
            background: #edf5ff;
            color: #0d2137;
        }

        /* ── Top Toolbar ── */
        [data-testid="stHeader"],
        header[data-testid="stHeader"] {
            background: #2a7ac8 !important;
        }
        [data-testid="stDecoration"] {
            background: #155fa3 !important;
        }
        /* Toolbar buttons: transparent bg, white icon */
        [data-testid="stHeader"] button,
        [data-testid="stToolbar"] button {
            background: transparent !important;
            border: none !important;
            box-shadow: none !important;
            color: #ffffff !important;
        }
        [data-testid="stHeader"] button:hover,
        [data-testid="stToolbar"] button:hover {
            background: rgba(255, 255, 255, 0.18) !important;
            border-radius: 6px !important;
        }
        /* SVG icons inside toolbar buttons */
        [data-testid="stHeader"] button svg,
        [data-testid="stToolbar"] button svg {
            fill: #ffffff !important;
            color: #ffffff !important;
        }
        /* App title / any text in toolbar */
        [data-testid="stHeader"] span,
        [data-testid="stHeader"] p,
        [data-testid="stHeader"] a {
            color: #ffffff !important;
        }

        /* ── Hamburger / Main Menu Dropdown ── */
        [data-testid="stMainMenu"],
        ul[data-testid="stMainMenu"],
        [data-testid="stMainMenuPopover"] {
            background: #ffffff !important;
            border: 1px solid #8dbde8 !important;
            border-radius: 8px !important;
        }
        [data-testid="stMainMenu"] li,
        [data-testid="stMainMenu"] a,
        [data-testid="stMainMenu"] span,
        [data-testid="stMainMenu"] button,
        [data-testid="stMainMenu"] * {
            color: #0d2137 !important;
            background: transparent !important;
        }
        [data-testid="stMainMenu"] li:hover,
        [data-testid="stMainMenu"] a:hover {
            background: #daeaf8 !important;
        }
        /* Generic nav/menu popover that Streamlit uses */
        nav[data-testid="stMainMenu"] ul,
        [data-baseweb="menu"] {
            background: #ffffff !important;
        }
        [data-baseweb="menu"] li,
        [data-baseweb="menu"] [role="option"],
        [data-baseweb="menu"] [role="menuitem"] {
            background: #ffffff !important;
            color: #0d2137 !important;
        }
        [data-baseweb="menu"] li:hover,
        [data-baseweb="menu"] [role="option"]:hover,
        [data-baseweb="menu"] [role="menuitem"]:hover {
            background: #daeaf8 !important;
        }

        /* ── Sidebar ── */
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, #cde3f8 0%, #b8d4f0 100%);
            border-right: 2px solid #8dbde8;
        }
        [data-testid="stSidebar"] * {
            color: #0d2137 !important;
        }
        [data-testid="stSidebar"] h1,
        [data-testid="stSidebar"] h2,
        [data-testid="stSidebar"] h3 {
            color: #0a1e33 !important;
            font-weight: 800 !important;
        }
        [data-testid="stSidebar"] .stButton > button {
            background: #1e72be;
            color: #ffffff !important;
            border: none;
            border-radius: 10px;
            font-weight: 700;
            padding: 0.55rem 1rem;
        }
        [data-testid="stSidebar"] .stButton > button:hover {
            background: #155fa3;
        }

        /* ── Widget Labels (text above inputs/sliders/radios) ── */
        [data-testid="stWidgetLabel"] p,
        [data-testid="stWidgetLabel"] label,
        .stTextInput label,
        .stSelectbox label,
        .stMultiSelect label,
        .stSlider label,
        .stRadio label,
        .stToggle label {
            color: #0a2540 !important;
            font-weight: 600 !important;
        }

        /* ── Metric Cards ── */
        [data-testid="stMetricLabel"],
        [data-testid="stMetricLabel"] p {
            color: #0a2540 !important;
            font-weight: 700 !important;
            font-size: 0.82rem !important;
            text-transform: uppercase !important;
            letter-spacing: 0.05em !important;
        }
        [data-testid="stMetricValue"],
        [data-testid="stMetricValue"] * {
            color: #0d2137 !important;
            font-weight: 800 !important;
        }

        /* ── Inputs & Selects (blue-tinted, not gray) ── */
        .stTextInput input,
        .stSelectbox div[data-baseweb="select"] > div,
        .stMultiSelect div[data-baseweb="select"] > div,
        [data-testid="stSidebar"] .stTextInput input,
        [data-testid="stSidebar"] .stSelectbox div[data-baseweb="select"] > div,
        [data-testid="stSidebar"] .stMultiSelect div[data-baseweb="select"] > div {
            background: #daeaf8 !important;
            color: #0d2137 !important;
            border: 1px solid #8dbde8 !important;
            border-radius: 8px !important;
        }
        /* Text inside the select box (selected value) */
        div[data-baseweb="select"] span,
        div[data-baseweb="select"] input,
        div[data-baseweb="select"] div,
        div[data-baseweb="select"] p {
            color: #0d2137 !important;
        }

        /* ── Multiselect Tags (selected pills) ── */
        [data-baseweb="tag"] {
            background: #1e72be !important;
            border: none !important;
        }
        [data-baseweb="tag"] span,
        [data-baseweb="tag"] * {
            color: #ffffff !important;
        }

        /* ── Dropdown Popover (opened list) ── */
        div[data-baseweb="popover"],
        div[data-baseweb="popover"] > div,
        [data-testid="stSelectboxVirtualDropdown"],
        ul[role="listbox"],
        div[role="listbox"] {
            background: #ffffff !important;
            border: 1px solid #8dbde8 !important;
        }
        li[role="option"],
        div[role="option"] {
            background: #ffffff !important;
            color: #0d2137 !important;
        }
        li[role="option"]:hover,
        div[role="option"]:hover {
            background: #daeaf8 !important;
            color: #0a1e33 !important;
        }
        li[role="option"][aria-selected="true"],
        div[role="option"][aria-selected="true"] {
            background: #b8d4f0 !important;
            color: #0a1e33 !important;
            font-weight: 600 !important;
        }
        /* Any remaining text inside the popover */
        div[data-baseweb="popover"] * {
            color: #0d2137 !important;
        }

        /* ── Buttons ── */
        .stButton > button,
        .stDownloadButton > button {
            background: #1e72be;
            color: #ffffff !important;
            border: none;
            border-radius: 10px;
            font-weight: 700;
        }
        .stButton > button:hover,
        .stDownloadButton > button:hover {
            background: #155fa3;
        }

        /* ── Board Table ── */
        .board-table {
            width: 100%;
            border-collapse: collapse;
            font-size: 0.93rem;
            background: #ffffff;
            border-radius: 12px;
            overflow: hidden;
            border: 1px solid #b8d4f0;
            box-shadow: 0 4px 16px rgba(30, 114, 190, 0.08);
        }
        .board-table thead th {
            background: #2a7ac8;
            color: #ffffff;
            text-align: left;
            padding: 0.85rem 0.9rem;
            font-size: 0.76rem;
            letter-spacing: 0.07em;
            text-transform: uppercase;
            font-weight: 700;
        }
        .board-table thead th a {
            color: #ffffff !important;
            text-decoration: none;
        }
        .board-table thead th a:hover {
            text-decoration: underline;
        }
        .board-table tbody td {
            padding: 0.75rem 0.9rem;
            border-bottom: 1px solid #d4e8f8;
            vertical-align: middle;
            color: #0d2137;
        }
        .board-table tbody tr:nth-child(odd) {
            background: #ffffff;
        }
        .board-table tbody tr:nth-child(even) {
            background: #eef6ff;
        }
        .board-table tbody tr:hover {
            background: #daeaf8;
        }

        /* ── Player Link ── */
        .player-link {
            color: #1260ae;
            text-decoration: none;
            font-weight: 700;
        }
        .player-link:hover {
            color: #0a4080;
            text-decoration: underline;
        }

        /* ── Badges ── */
        .badge {
            display: inline-block;
            min-width: 68px;
            text-align: center;
            padding: 0.25rem 0.6rem;
            border-radius: 999px;
            font-size: 0.82rem;
            font-weight: 700;
            letter-spacing: 0.02em;
        }
        .badge-score-high, .badge-conf-high {
            background: #c8edda;
            color: #0a4a25;
        }
        .badge-score-mid, .badge-conf-mid {
            background: #fdefc2;
            color: #6b4e00;
        }
        .badge-score-low, .badge-conf-low {
            background: #f5d2d2;
            color: #7a1e1e;
        }

        /* ── Detail / Key-Value Table ── */
        .detail-table {
            width: 100%;
            border-collapse: collapse;
            background: #ffffff;
            border-radius: 10px;
            overflow: hidden;
            border: 1px solid #b8d4f0;
        }
        .detail-table th {
            width: 36%;
            background: #d4e8f8;
            color: #0a2540;
            font-weight: 700;
            padding: 0.65rem 0.85rem;
            border-bottom: 1px solid #b8d4f0;
            text-align: left;
        }
        .detail-table td {
            padding: 0.65rem 0.85rem;
            border-bottom: 1px solid #d4e8f8;
            color: #0d2137;
            text-align: left;
        }

        /* ── Section Label ── */
        .section-label {
            color: #0a2540;
            font-size: 0.75rem;
            letter-spacing: 0.09em;
            text-transform: uppercase;
            font-weight: 800;
            margin-bottom: 0.6rem;
            padding: 0.3rem 0;
            border-bottom: 2px solid #8dbde8;
        }

        /* ── Metric Help Tooltip ── */
        .metric-help {
            display: inline-block;
            margin-left: 0.3rem;
            color: #1e72be;
            font-weight: 700;
            cursor: help;
        }

        /* ── Tabs ── */
        .stTabs [data-baseweb="tab-list"] {
            background: #daeaf8;
            border-radius: 10px 10px 0 0;
            gap: 4px;
            padding: 4px 4px 0;
        }
        .stTabs [data-baseweb="tab"] {
            background: transparent;
            color: #0d2137;
            border-radius: 8px 8px 0 0;
            font-weight: 600;
            padding: 0.5rem 1.2rem;
        }
        .stTabs [aria-selected="true"] {
            background: #ffffff !important;
            color: #1e72be !important;
            font-weight: 700;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def load_json(path):
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


@st.cache_data
def load_ranked_players():
    return load_json(RANKED_PLAYERS_FILE)


@st.cache_data
def load_high_confidence_players():
    if not HIGH_CONFIDENCE_FILE.exists():
        return []
    return load_json(HIGH_CONFIDENCE_FILE)


def run_pipeline(refresh=False, clutch_boost=False, min_confidence=70.0):
    command = [sys.executable, "main.py", "--min-confidence", str(min_confidence)]
    if refresh:
        command.append("--refresh")
    if clutch_boost:
        command.append("--clutch-boost")

    result = subprocess.run(
        command,
        cwd=BASE_DIR,
        capture_output=True,
        text=True,
        check=False,
    )
    load_ranked_players.clear()
    load_high_confidence_players.clear()
    return result


def build_dataframe(players):
    dataframe = pd.DataFrame(players)
    if dataframe.empty:
        return dataframe

    dataframe["PlayerId"] = dataframe["Name"] + " | " + dataframe["Team"]
    return dataframe


def filter_players(dataframe, search_text, positions, teams, min_confidence):
    filtered = dataframe.copy()

    if search_text:
        query = search_text.lower().strip()
        filtered = filtered[
            filtered["Name"].str.lower().str.contains(query, na=False)
            | filtered["Team"].str.lower().str.contains(query, na=False)
        ]

    if positions:
        filtered = filtered[filtered["Position"].isin(positions)]

    if teams:
        filtered = filtered[filtered["Team"].isin(teams)]

    filtered = filtered[(filtered["DraftConfidence"].fillna(0)) >= min_confidence]
    return filtered


def format_badge(value, badge_type):
    numeric_value = float(value or 0)
    if numeric_value >= 75:
        badge_class = f"badge-{badge_type}-high"
    elif numeric_value >= 55:
        badge_class = f"badge-{badge_type}-mid"
    else:
        badge_class = f"badge-{badge_type}-low"
    return f"<span class='badge {badge_class}'>{numeric_value:.2f}</span>"


def format_value(column_name, value):
    if value is None:
        return "-"
    if column_name in {"DraftScore", "DraftConfidence", "StatCoverage"}:
        return f"{float(value):.2f}"
    return html.escape(str(value))


METRIC_LEGEND_HTML = """
<div style="margin: 0 0 0.85rem 0; color: #1a4a70; font-size: 0.9rem;">
  <strong title="Weighted player rating built from percentile-normalized stats within the position group. Higher = better.">Draft Score<span class="metric-help">?</span></strong>
  <span style="margin: 0 0.75rem; color: #8dbde8;">|</span>
  <strong title="How trustworthy the rating is based on stat coverage and position certainty. Higher = more reliable.">Draft Confidence<span class="metric-help">?</span></strong>
</div>
"""


def render_html_table(dataframe, visible_columns, title, sort_key, sort_dir):
    st.markdown(f"#### {title}")
    st.markdown(METRIC_LEGEND_HTML, unsafe_allow_html=True)
    if dataframe.empty:
        st.info("No players match the current filters.")
        return

    safe_columns = [column for column in visible_columns if column in dataframe.columns and column != "DraftProfile"]
    header_cells = []
    next_dir = "asc" if sort_dir == "desc" else "desc"
    for column in safe_columns:
        label = COLUMN_LABELS.get(column, column.replace("_", " ").upper())
        if column in {"Name", "Team", "Position", "DraftScore", "DraftConfidence", "RankWithinPosition", "Cl"}:
            header_link = f"?sort={quote(column)}&dir={quote(next_dir)}"
            arrow = ""
            if sort_key == column:
                arrow = " ↑" if sort_dir == "asc" else " ↓"
            header_cells.append(
                f"<th><a href='{header_link}'>{html.escape(label + arrow)}</a></th>"
            )
        else:
            header_cells.append(f"<th>{html.escape(label)}</th>")
    header_cells = "".join(header_cells)
    rows = []

    for _, row in dataframe.iterrows():
        cells = []
        for column in safe_columns:
            value = row.get(column)
            if column == "Name":
                player_id = quote(str(row["PlayerId"]))
                player_name = html.escape(str(value))
                rendered = f"<a class='player-link' href='?player={player_id}' target='_blank'>{player_name}</a>"
            elif column == "DraftScore":
                rendered = format_badge(value, "score")
            elif column == "DraftConfidence":
                rendered = format_badge(value, "conf")
            else:
                rendered = format_value(column, value)
            cells.append(f"<td>{rendered}</td>")
        rows.append(f"<tr>{''.join(cells)}</tr>")

    table_html = f"""
    <table class="board-table">
      <thead><tr>{header_cells}</tr></thead>
      <tbody>{''.join(rows)}</tbody>
    </table>
    """
    st.markdown(table_html, unsafe_allow_html=True)


def paginate_dataframe(dataframe, page_size, key_prefix):
    if dataframe.empty:
        return dataframe

    total_rows = len(dataframe)
    total_pages = max(1, (total_rows + page_size - 1) // page_size)
    page_key = f"{key_prefix}_page"
    if page_key not in st.session_state:
        st.session_state[page_key] = 1

    st.session_state[page_key] = min(max(1, st.session_state[page_key]), total_pages)

    controls = st.columns([1, 1, 3])
    if controls[0].button("← Prev", key=f"{key_prefix}_prev", use_container_width=True):
        st.session_state[page_key] = max(1, st.session_state[page_key] - 1)
    if controls[1].button("Next →", key=f"{key_prefix}_next", use_container_width=True):
        st.session_state[page_key] = min(total_pages, st.session_state[page_key] + 1)
    controls[2].markdown(
        f"<span style='color:#1a4a70; font-weight:600;'>Page {st.session_state[page_key]} of {total_pages}</span>"
        f"<span style='color:#8dbde8; margin:0 0.5rem;'>·</span>"
        f"<span style='color:#1a4a70;'>{total_rows} players</span>",
        unsafe_allow_html=True,
    )

    current_page = st.session_state[page_key]
    start_index = (current_page - 1) * page_size
    end_index = start_index + page_size
    return dataframe.iloc[start_index:end_index]


def render_key_value_table(title, data):
    st.markdown(f"<div class='section-label'>{html.escape(title)}</div>", unsafe_allow_html=True)
    rows = []
    for key, value in data.items():
        rows.append(
            "<tr>"
            f"<th>{html.escape(str(key))}</th>"
            f"<td>{html.escape(str(value))}</td>"
            "</tr>"
        )
    st.markdown(
        f"<table class='detail-table'>{''.join(rows)}</table>",
        unsafe_allow_html=True,
    )


def render_player_page(dataframe, player_id):
    player_rows = dataframe[dataframe["PlayerId"] == player_id]
    if player_rows.empty:
        st.error("Player not found in the current ranking file.")
        return

    player = player_rows.iloc[0].to_dict()

    st.title(player["Name"])
    st.caption(f"{player['Team']}  ·  {player.get('Position', 'N/A')}  ·  {player.get('Cl', 'N/A')}")
    st.markdown("[← Back to main board](./)")
    st.markdown(METRIC_LEGEND_HTML, unsafe_allow_html=True)

    metric_columns = st.columns(4)
    metric_columns[0].metric("Draft Score", f"{float(player.get('DraftScore', 0)):.2f}")
    metric_columns[1].metric("Confidence", f"{float(player.get('DraftConfidence', 0)):.2f}")
    metric_columns[2].metric("Position Rank", player.get("RankWithinPosition", "N/A"))
    metric_columns[3].metric("Coverage", f"{float(player.get('StatCoverage', 0)):.2f}")

    left_column, right_column = st.columns([1, 1])

    with left_column:
        meta_data = {
            field: player[field]
            for field in DETAIL_META_FIELDS
            if field in player and player[field] not in (None, "", {})
        }
        render_key_value_table("Profile", meta_data)

    with right_column:
        stat_data = {
            key: value
            for key, value in player.items()
            if key not in EXCLUDED_STAT_FIELDS and value not in (None, "", {})
        }
        render_key_value_table("Stats", stat_data)

    bottom_left, bottom_right = st.columns([1, 1])
    with bottom_left:
        render_key_value_table("Score Components", player.get("DraftScoreComponents", {}))
    with bottom_right:
        render_key_value_table("Metric Percentiles", player.get("MetricPercentiles", {}))


def render_compare_panel(dataframe):
    st.markdown("#### Compare Two Players")
    player_labels = dataframe["PlayerId"].dropna().tolist()
    if len(player_labels) < 2:
        st.info("Need at least two players to compare.")
        return

    compare_columns = st.columns(2)
    left_label = compare_columns[0].selectbox("Player One", player_labels, key="compare_left")
    right_label = compare_columns[1].selectbox("Player Two", player_labels, index=1, key="compare_right")

    left_player = dataframe[dataframe["PlayerId"] == left_label].iloc[0].to_dict()
    right_player = dataframe[dataframe["PlayerId"] == right_label].iloc[0].to_dict()

    compare_fields = [
        "Team",
        "Position",
        "Cl",
        "DraftScore",
        "DraftConfidence",
        "RankWithinPosition",
        "StatCoverage",
        "PositionEvidence",
    ]
    comparison_rows = []
    for field in compare_fields:
        comparison_rows.append(
            {
                "Field": field,
                left_player["Name"]: left_player.get(field, "-"),
                right_player["Name"]: right_player.get(field, "-"),
            }
        )

    st.dataframe(pd.DataFrame(comparison_rows), use_container_width=True, hide_index=True)


def main():
    inject_styles()
    ranked_players = load_ranked_players() if RANKED_PLAYERS_FILE.exists() else []
    dataframe = build_dataframe(ranked_players)

    query_params = st.query_params
    selected_player_id = query_params.get("player")
    if selected_player_id:
        render_player_page(dataframe, unquote(selected_player_id))
        return

    sort_key = query_params.get("sort", "DraftScore")
    sort_dir = query_params.get("dir", "desc")

    st.title("College Hockey Draft Assistant")
    st.caption("Run the model, filter the board, compare players, and open a detailed player page in a new tab.")

    with st.sidebar:
        st.header("Assistant Controls")
        refresh_data = st.toggle("Refresh API data", value=False)
        min_confidence = st.slider("Minimum confidence", min_value=0.0, max_value=100.0, value=70.0, step=1.0)
        selected_mode = st.radio(
            "Mode",
            options=["Standard", "Clutch"],
            horizontal=True,
        )
        run_mode = st.button("Run Assistant", use_container_width=True)

        if run_mode:
            with st.spinner("Running pipeline..."):
                result = run_pipeline(
                    refresh=refresh_data,
                    clutch_boost=(selected_mode == "Clutch"),
                    min_confidence=min_confidence,
                )
            if result.returncode == 0:
                st.success("Pipeline finished.")
            else:
                st.error("Pipeline failed.")
            if result.stdout:
                st.code(result.stdout.strip(), language="text")
            if result.stderr:
                st.code(result.stderr.strip(), language="text")
            ranked_players = load_ranked_players()
            dataframe = build_dataframe(ranked_players)

    if dataframe.empty:
        st.warning("Run the assistant once to generate ranking files.")
        return

    current_mode = "Clutch" if bool(dataframe["ClutchBoostActive"].fillna(False).any()) else "Standard"
    summary_columns = st.columns(4)
    shown_count = int((dataframe["DraftConfidence"].fillna(0) >= min_confidence).sum())
    summary_columns[0].metric("Current Board", current_mode)
    summary_columns[1].metric("Total Players", len(dataframe))
    summary_columns[2].metric("Shown in Board", shown_count)
    summary_columns[3].metric("Positions", dataframe["Position"].nunique())

    filter_column, tools_column = st.columns([2, 1])
    with filter_column:
        search_text = st.text_input("Search player or team")
        positions = st.multiselect(
            "Positions",
            options=sorted(dataframe["Position"].dropna().unique().tolist()),
        )
        teams = st.multiselect(
            "Teams",
            options=sorted(dataframe["Team"].dropna().unique().tolist()),
        )
    with tools_column:
        additional_column_options = [
            column for column in dataframe.columns
            if column not in {"PlayerId", "DraftProfile"} and column not in DISPLAY_COLUMNS
        ]
        extra_columns = st.multiselect(
            "Add Stats",
            options=sorted(additional_column_options),
            default=[],
        )
        visible_columns = DISPLAY_COLUMNS + extra_columns

    filtered_dataframe = filter_players(
        dataframe,
        search_text=search_text,
        positions=positions,
        teams=teams,
        min_confidence=min_confidence,
    )
    if sort_key not in filtered_dataframe.columns:
        sort_key = "DraftScore"
    ascending = sort_dir == "asc"
    board = filtered_dataframe.sort_values(by=sort_key, ascending=ascending, na_position="last")

    high_confidence_players = load_high_confidence_players()
    high_confidence_df = build_dataframe(high_confidence_players)
    if not high_confidence_df.empty:
        if sort_key not in high_confidence_df.columns:
            sort_key = "DraftScore"
        high_confidence_df = high_confidence_df.sort_values(by=sort_key, ascending=ascending, na_position="last")

    tabs = st.tabs(["Board", "High Confidence", "Compare"])

    with tabs[0]:
        paged_board = paginate_dataframe(board.reset_index(drop=True), 20, "board")
        render_html_table(paged_board, visible_columns, "Draft Board", sort_key, sort_dir)

    with tabs[1]:
        paged_high_conf = paginate_dataframe(high_confidence_df.reset_index(drop=True), 20, "high_conf")
        render_html_table(paged_high_conf, visible_columns, "High-Confidence Board", sort_key, sort_dir)

    with tabs[2]:
        render_compare_panel(board if not board.empty else dataframe)


if __name__ == "__main__":
    main()
