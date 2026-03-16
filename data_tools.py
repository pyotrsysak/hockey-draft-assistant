import bisect
import csv, glob, json, re
from API_connection import get_num_pages

GOALIE_STAT_KEYS = {
    "goalie_win_percentage",
    "goals_against_average",
    "save_percentage",
    "shutouts",
}

CLASS_YEAR_SCORES = {
    "sr.": 1.0,
    "jr.": 0.75,
    "so.": 0.5,
    "fr.": 0.25,
}

STAT_COLUMN_MAP = {
    "assists_per_game": {"Assists": "assists", "Avg.": "assists_per_game"},
    "blocks": {"Blocks": "blocks"},
    "faceoffs_won": {"FO won": "faceoffs_won", "FO lost": "faceoffs_lost"},
    "game_winning_goals": {"GWG": "game_winning_goals"},
    "goalie_win_percentage": {
        "Goalie Won": "goalie_wins",
        "Goalie Loss": "goalie_losses",
        "Goalie Tied": "goalie_ties",
        "Pct.": "goalie_win_percentage",
    },
    "goals_against_average": {"GA": "goalie_ga", "Avg.": "goals_against_average"},
    "goals_per_game": {"Goals": "goals", "Avg.": "goals_per_game"},
    "points_per_game": {"Points": "points", "Avg.": "points_per_game"},
    "power_play_goals": {"Goals": "power_play_goals"},
    "save_percentage": {"GA": "goalie_ga", "Saves": "saves", "Pct.": "save_percentage"},
    "short_handed_goals": {"Goals": "short_handed_goals"},
    "shutouts": {"Shutouts": "shutouts"},
}

POSITION_METRIC_CONFIG = {
    "F": {
        "points_per_game": {"weight": 0.35},
        "goals_per_game": {"weight": 0.25},
        "assists_per_game": {"weight": 0.20},
        "power_play_goals": {"weight": 0.10},
        "game_winning_goals": {"weight": 0.05},
        "short_handed_goals": {"weight": 0.05},
    },
    "W": {
        "points_per_game": {"weight": 0.35},
        "goals_per_game": {"weight": 0.25},
        "assists_per_game": {"weight": 0.20},
        "power_play_goals": {"weight": 0.10},
        "game_winning_goals": {"weight": 0.05},
        "short_handed_goals": {"weight": 0.05},
    },
    "C": {
        "points_per_game": {"weight": 0.28},
        "goals_per_game": {"weight": 0.18},
        "assists_per_game": {"weight": 0.16},
        "faceoffs_won": {"weight": 0.18},
        "power_play_goals": {"weight": 0.08},
        "game_winning_goals": {"weight": 0.06},
        "short_handed_goals": {"weight": 0.06},
    },
    "D": {
        "blocks": {"weight": 0.35},
        "assists_per_game": {"weight": 0.20},
        "points_per_game": {"weight": 0.20},
        "goals_per_game": {"weight": 0.10},
        "power_play_goals": {"weight": 0.10},
        "game_winning_goals": {"weight": 0.05},
    },
    "G": {
        "save_percentage": {"weight": 0.45},
        "goals_against_average": {"weight": 0.30, "invert": True},
        "goalie_win_percentage": {"weight": 0.20},
        "shutouts": {"weight": 0.05},
    },
}

def bool_individual_stats(path):
    return "individual" in path


def normalize_key(value):
    value = value.strip().lower()
    value = value.replace("%", "pct")
    value = re.sub(r"[^a-z0-9]+", "_", value)
    return value.strip("_")


def parse_number(value):
    if value in (None, "", "-"):
        return None

    if isinstance(value, (int, float)):
        return float(value)

    text = str(value).strip()
    if not text:
        return None

    try:
        return float(text)
    except ValueError:
        return None


def get_class_year_score(class_year):
    if not class_year:
        return 0.0
    return CLASS_YEAR_SCORES.get(str(class_year).strip().lower(), 0.0)


def get_clutch_bonus(player_data):
    game_winning_goals = parse_number(player_data.get("game_winning_goals")) or 0.0
    short_handed_goals = parse_number(player_data.get("short_handed_goals")) or 0.0

    gwg_bonus = min(game_winning_goals * 0.0125, 0.075)
    shg_bonus = min(short_handed_goals * 0.02, 0.06)
    total_bonus = gwg_bonus + shg_bonus

    components = {}
    if gwg_bonus > 0:
        components["clutch_game_winning_goals_bonus"] = round(gwg_bonus * 100, 1)
    if shg_bonus > 0:
        components["clutch_short_handed_goals_bonus"] = round(shg_bonus * 100, 1)

    return total_bonus, components


def get_metric_config(position):
    return POSITION_METRIC_CONFIG.get(position, POSITION_METRIC_CONFIG["F"])


def build_percentile_tables(grouped_players):
    percentile_tables = {}

    for position, players in grouped_players.items():
        metric_config = get_metric_config(position)
        percentile_tables[position] = {}

        for metric_name, config in metric_config.items():
            values = []
            for player_data in players:
                raw_value = parse_number(player_data.get(metric_name))
                if raw_value is not None:
                    values.append(raw_value)

            values.sort()
            percentile_tables[position][metric_name] = {
                "values": values,
                "invert": config.get("invert", False),
            }

    return percentile_tables


def percentile_from_values(raw_value, values, invert=False):
    if raw_value is None or not values:
        return None

    if len(values) == 1:
        percentile = 1.0
    else:
        rank = bisect.bisect_right(values, raw_value) - 1
        percentile = rank / (len(values) - 1)

    if invert:
        percentile = 1.0 - percentile

    return max(0.0, min(1.0, percentile))


def adjust_stat_coverage(position, raw_coverage, percentile_breakdown):
    if position != "D":
        return raw_coverage

    blocks_percentile = percentile_breakdown.get("blocks")
    if blocks_percentile is None:
        return raw_coverage

    adjusted_coverage = raw_coverage

    # Defense data is thinner, so elite shot-blocking should count as stronger evidence.
    adjusted_coverage = max(adjusted_coverage, 0.50 + (0.20 * blocks_percentile))

    offensive_signals = [
        percentile_breakdown.get("assists_per_game"),
        percentile_breakdown.get("points_per_game"),
        percentile_breakdown.get("goals_per_game"),
        percentile_breakdown.get("power_play_goals"),
        percentile_breakdown.get("game_winning_goals"),
    ]
    present_offense = [value for value in offensive_signals if value is not None]
    if present_offense:
        adjusted_coverage = max(adjusted_coverage, raw_coverage + 0.10)

    return min(adjusted_coverage, 1.0)


def iter_stat_files(stat, path):
    pattern = f"{stat}_p*.json"
    local_files = sorted(
        glob.glob(pattern),
        key=lambda filename: int(re.search(r"_p(\d+)\.json$", filename).group(1)),
    )
    if local_files:
        return local_files

    pages = get_num_pages(path)
    if pages is None:
        return []

    return [f"{stat}_p{page}.json" for page in range(1, pages + 1)]


def extract_stat_fields(stat, subject):
    extracted = {}
    column_map = STAT_COLUMN_MAP.get(stat, {})

    for raw_key, value in subject.items():
        if raw_key in {"Rank", "Name", "Team", "Cl"}:
            continue
        if value in (None, "", "-"):
            continue

        target_key = column_map.get(raw_key)
        if target_key:
            extracted[target_key] = value
            continue

        normalized = normalize_key(raw_key)
        extracted[f"{stat}_{normalized}"] = value

    return extracted


def is_goalie(player_data):
    return any(key in player_data for key in GOALIE_STAT_KEYS)


def infer_position(player_data):
    if is_goalie(player_data):
        return {
            "Position": "G",
            "PositionConfidence": 1.0,
            "PositionEvidence": "Goalie-only stats present",
        }

    faceoffs_won = parse_number(player_data.get("faceoffs_won")) or 0
    faceoffs_lost = parse_number(player_data.get("faceoffs_lost")) or 0
    faceoff_total = faceoffs_won + faceoffs_lost
    blocks = parse_number(player_data.get("blocks")) or 0
    goals = parse_number(player_data.get("goals")) or 0
    goals_per_game = parse_number(player_data.get("goals_per_game")) or 0
    points = parse_number(player_data.get("points")) or 0
    points_per_game = parse_number(player_data.get("points_per_game")) or 0

    scores = {"C": 0.0, "D": 0.0, "W": 0.0}
    evidence = []

    if faceoff_total >= 350:
        scores["C"] += 4.0
        evidence.append(f"elite faceoff volume ({int(faceoff_total)})")
    elif faceoff_total >= 200:
        scores["C"] += 3.0
        evidence.append(f"high faceoff volume ({int(faceoff_total)})")
    elif faceoff_total >= 100:
        scores["C"] += 2.0
        evidence.append(f"some faceoff usage ({int(faceoff_total)})")

    if blocks >= 40:
        scores["D"] += 4.0
        evidence.append(f"very high block total ({int(blocks)})")
    elif blocks >= 25:
        scores["D"] += 3.0
        evidence.append(f"high block total ({int(blocks)})")
    elif blocks >= 15:
        scores["D"] += 1.5

    if goals >= 12 or goals_per_game >= 0.5:
        scores["W"] += 2.5
        evidence.append("strong goal scoring")
    elif goals >= 8 or goals_per_game >= 0.35:
        scores["W"] += 1.5

    if points >= 20 or points_per_game >= 0.9:
        scores["W"] += 1.0
    elif points >= 12 or points_per_game >= 0.6:
        scores["W"] += 0.5

    if blocks >= 25 and faceoff_total <= 40:
        scores["D"] += 1.0
    if faceoff_total >= 150 and blocks >= 20:
        scores["C"] += 1.0
        scores["D"] += 0.5

    best_position, best_score = max(scores.items(), key=lambda item: item[1])
    second_score = sorted(scores.values(), reverse=True)[1]

    if best_score == 0:
        return {
            "Position": "F",
            "PositionConfidence": 0.15,
            "PositionEvidence": "Forward/unknown due to limited player-specific data",
        }

    confidence = round(min(0.95, 0.45 + ((best_score - second_score) * 0.12) + (best_score * 0.05)), 2)
    reason = ", ".join(evidence[:3]) if evidence else "Heuristic classification from available skater stats"
    return {
        "Position": best_position,
        "PositionConfidence": confidence,
        "PositionEvidence": reason,
    }


def calculate_draft_score(player_data, percentile_tables, clutch_boost=False):
    position = player_data.get("Position", "F")
    class_bonus = get_class_year_score(player_data.get("Cl")) * 0.05
    metric_config = get_metric_config(position)
    position_tables = percentile_tables.get(position, {})
    base_score = 0.0
    metric_breakdown = {}
    weighted_coverage = 0.0
    total_weight = sum(config["weight"] for config in metric_config.values()) or 1.0

    for metric_name, config in metric_config.items():
        raw_value = parse_number(player_data.get(metric_name))
        table = position_tables.get(metric_name, {})
        percentile = percentile_from_values(
            raw_value,
            table.get("values", []),
            invert=table.get("invert", False),
        )

        if percentile is None:
            contribution = 0.0
        else:
            contribution = percentile * config["weight"]
            weighted_coverage += config["weight"]

        metric_breakdown[metric_name] = {
            "percentile": round(percentile, 3) if percentile is not None else None,
            "contribution": round(contribution * 100, 1),
        }
        base_score += contribution

    clutch_bonus, clutch_components = (0.0, {})
    if clutch_boost:
        clutch_bonus, clutch_components = get_clutch_bonus(player_data)

    # Normalize by the weight of metrics that actually have data so that a
    # missing stat (e.g. blocks for a D-man) doesn't artificially cap the score.
    # Players with full data are unaffected (weighted_coverage == total_weight).
    normalized_base = (base_score / weighted_coverage) if weighted_coverage > 0 else 0.0
    score = round(((normalized_base + class_bonus + clutch_bonus) * 100), 2)
    score_components = {
        metric: details["contribution"]
        for metric, details in metric_breakdown.items()
        if details["contribution"] > 0
    }
    if class_bonus > 0:
        score_components["class_year_bonus"] = round(class_bonus * 100, 1)
    score_components.update(clutch_components)

    raw_stat_coverage = weighted_coverage / total_weight
    position_confidence = player_data.get("PositionConfidence", 0.15)

    percentile_breakdown = {
        metric: details["percentile"]
        for metric, details in metric_breakdown.items()
        if details["percentile"] is not None
    }

    stat_coverage = adjust_stat_coverage(position, raw_stat_coverage, percentile_breakdown)
    draft_confidence = round((((stat_coverage * 0.75) + (position_confidence * 0.25)) * 100), 2)

    return (
        score,
        score_components,
        round(clutch_bonus * 100, 2),
        draft_confidence,
        round(stat_coverage * 100, 2),
        percentile_breakdown,
    )


def summarize_draft_profile(player_data):
    position = player_data.get("Position", "F")

    if position == "G":
        metrics = [
            ("save_percentage", player_data.get("save_percentage")),
            ("goals_against_average", player_data.get("goals_against_average")),
            ("goalie_win_percentage", player_data.get("goalie_win_percentage")),
        ]
    elif position == "D":
        metrics = [
            ("blocks", player_data.get("blocks")),
            ("assists_per_game", player_data.get("assists_per_game")),
            ("points_per_game", player_data.get("points_per_game")),
        ]
    elif position == "C":
        metrics = [
            ("faceoffs_won", player_data.get("faceoffs_won")),
            ("points_per_game", player_data.get("points_per_game")),
            ("goals_per_game", player_data.get("goals_per_game")),
        ]
    else:
        metrics = [
            ("points_per_game", player_data.get("points_per_game")),
            ("goals_per_game", player_data.get("goals_per_game")),
            ("assists_per_game", player_data.get("assists_per_game")),
        ]

    summary_parts = [f"{name}={value}" for name, value in metrics if value not in (None, "", "-")]
    return ", ".join(summary_parts[:3]) if summary_parts else "Limited stat coverage"


def add_position_labels(player_list):
    for player_data in player_list.values():
        player_data.update(infer_position(player_data))
    return player_list


def add_draft_scores(player_list, clutch_boost=False):
    grouped_players = {}
    ranked_groups = {}

    for player_data in player_list.values():
        grouped_players.setdefault(player_data.get("Position", "F"), []).append(player_data)

    percentile_tables = build_percentile_tables(grouped_players)

    for key, player_data in player_list.items():
        (
            draft_score,
            components,
            clutch_bonus,
            draft_confidence,
            stat_coverage,
            percentile_breakdown,
        ) = calculate_draft_score(
            player_data,
            percentile_tables,
            clutch_boost=clutch_boost,
        )
        player_data["DraftScore"] = draft_score
        player_data["DraftScoreComponents"] = components
        player_data["DraftProfile"] = summarize_draft_profile(player_data)
        player_data["DraftConfidence"] = draft_confidence
        player_data["StatCoverage"] = stat_coverage
        player_data["MetricPercentiles"] = percentile_breakdown
        player_data["NormalizationMode"] = "percentile_by_position"
        player_data["ClutchBoostActive"] = clutch_boost
        if clutch_boost:
            player_data["ClutchBoostPoints"] = clutch_bonus
        ranked_groups.setdefault(player_data.get("Position", "F"), []).append((key, player_data))

    for position, players in ranked_groups.items():
        players.sort(
            key=lambda item: (
                -(item[1].get("DraftScore") or 0),
                -(item[1].get("DraftConfidence") or 0),
                -(item[1].get("PositionConfidence") or 0),
                item[1].get("Name") or "",
            )
        )
        for rank, (_, player_data) in enumerate(players, start=1):
            player_data["RankWithinPosition"] = rank

    return player_list


def group_players_by_position(player_list):
    grouped = {"G": [], "C": [], "D": [], "W": [], "F": []}

    for player_data in player_list.values():
        grouped.setdefault(player_data["Position"], []).append(player_data)

    for position, players in grouped.items():
        players.sort(
            key=lambda player: (
                -(player.get("DraftScore") or 0),
                -(player.get("DraftConfidence") or 0),
                -(player.get("PositionConfidence") or 0),
                player.get("Team") or "",
                player.get("Name") or "",
            )
        )

    return grouped

def build_player_list(csv_filename):
    players = {}
    with open(csv_filename, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)

        for row in reader:

            path = (row.get("PATH") or "").strip()
            if not bool_individual_stats(path.lower()):
                continue

            stat = (row.get("STAT")).strip()
            for filename in iter_stat_files(stat, path):
                try:
                    with open(filename, encoding="utf-8") as handle:
                        raw = json.load(handle)
                except FileNotFoundError:
                    continue

                for subj in raw.get("data", []):

                    name = subj.get("Name")
                    team = subj.get("Team")
                    if not name:
                        continue

                    key = (name, team)
                        
                    if key not in players:
                        players[key] = {"Name": name, "Team": team, "Cl": subj.get("Cl")}
    
    return players

def populate_player_list(player_list, csv_filename):
    with open(csv_filename, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)

        for row in reader:

            path = (row.get("PATH") or "").strip()
            if not bool_individual_stats(path.lower()):
                continue

            stat = (row.get("STAT")).strip()
            for filename in iter_stat_files(stat, path):
                try:
                    with open(filename, encoding="utf-8") as handle:
                        raw = json.load(handle)
                except FileNotFoundError:
                    continue

                for subj in raw["data"]:
                    key = (subj["Name"], subj.get("Team"))

                    if key not in player_list:
                        continue

                    player_list[key].update(extract_stat_fields(stat, subj))

    return player_list

def save_players_json(dict, filename="PLAYER_STATS.json"):
    clean_dict = {
        f"{name} | {team}": data
        for (name, team), data in dict.items()
        }
    
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(clean_dict, f, indent=2, sort_keys = True)


def save_grouped_players_json(grouped_players, filename="PLAYERS_BY_POSITION.json"):
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(grouped_players, f, indent=2, sort_keys=True)


def save_ranked_players_json(player_list, filename="RANKED_PLAYERS.json"):
    ranked_players = sorted(
        player_list.values(),
        key=lambda player: (
            player.get("Position") or "",
            -(player.get("DraftScore") or 0),
            -(player.get("DraftConfidence") or 0),
            player.get("Name") or "",
        ),
    )
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(ranked_players, f, indent=2, sort_keys=True)


def get_ranked_players(player_list, min_confidence=None):
    ranked_players = sorted(
        player_list.values(),
        key=lambda player: (
            player.get("Position") or "",
            -(player.get("DraftScore") or 0),
            -(player.get("DraftConfidence") or 0),
            player.get("Name") or "",
        ),
    )

    if min_confidence is None:
        return ranked_players

    return [
        player for player in ranked_players
        if (player.get("DraftConfidence") or 0) >= min_confidence
    ]


def save_high_confidence_players_json(player_list, min_confidence=70, filename="HIGH_CONFIDENCE_PLAYERS.json"):
    ranked_players = get_ranked_players(player_list, min_confidence=min_confidence)
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(ranked_players, f, indent=2, sort_keys=True)
