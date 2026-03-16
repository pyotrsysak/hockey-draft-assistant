import argparse
import json

from API_connection import get_latest_local_update, save_json
from data_tools import (
    add_draft_scores,
    add_position_labels,
    build_player_list,
    get_ranked_players,
    group_players_by_position,
    populate_player_list,
    save_grouped_players_json,
    save_high_confidence_players_json,
    save_players_json,
    save_ranked_players_json,
)


def build_outputs(csv_filename, clutch_boost=False, min_confidence=70):
    players = build_player_list(csv_filename)
    players = populate_player_list(players, csv_filename)
    players = add_position_labels(players)
    players = add_draft_scores(players, clutch_boost=clutch_boost)

    save_players_json(players)
    save_grouped_players_json(group_players_by_position(players))
    save_ranked_players_json(players)
    save_high_confidence_players_json(players, min_confidence=min_confidence)
    return players


def summarize_run(csv_filename, players, clutch_boost=False, min_confidence=70):
    latest_update = get_latest_local_update(csv_filename) or "Unknown"
    position_counts = {}
    high_confidence_count = 0

    for player in players.values():
        position = player.get("Position", "Unknown")
        position_counts[position] = position_counts.get(position, 0) + 1
        if (player.get("DraftConfidence") or 0) >= min_confidence:
            high_confidence_count += 1

    mode = "clutch_boost" if clutch_boost else "standard"
    print(f"API last update: {latest_update}")
    print(f"Scoring mode: {mode}")
    print(f"Players processed: {len(players)}")
    print(f"High-confidence threshold: {min_confidence}")
    print(f"High-confidence players: {high_confidence_count}")
    print("Players by position:", json.dumps(dict(sorted(position_counts.items())), sort_keys=True))


def parse_args():
    parser = argparse.ArgumentParser(description="College Hockey Draft Assistant")
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="Download the latest NCAA stat pages before rebuilding outputs.",
    )
    parser.add_argument(
        "--clutch-boost",
        action="store_true",
        help="Boost players who score game-winning goals and short-handed goals.",
    )
    parser.add_argument(
        "--min-confidence",
        type=float,
        default=70,
        help="Minimum DraftConfidence for the high-confidence export.",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    csv_filename = "College Hockey Stats.csv"

    if args.refresh:
        save_json(csv_filename)

    players = build_outputs(
        csv_filename,
        clutch_boost=args.clutch_boost,
        min_confidence=args.min_confidence,
    )
    summarize_run(
        csv_filename,
        players,
        clutch_boost=args.clutch_boost,
        min_confidence=args.min_confidence,
    )


if __name__ == "__main__":
    main()
