import csv, json
from API_connection import get_num_pages

def bool_individual_stats(path):
    return "individual" in path

def build_player_list(csv_filename):
    players = {}
    with open(csv_filename, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)

        for row in reader:

            path = (row.get("PATH") or "").strip()
            if not bool_individual_stats(path.lower()):
                continue

            stat = (row.get("STAT")).strip()
            pages = get_num_pages(path)

            if pages is None:
                continue

            for page in range(1, (pages + 1)):
                filename = f"{stat}_p{page}.json"
                try:
                    raw = json.load(open(filename, encoding="utf-8"))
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
            pages = get_num_pages(path)

            if pages is None:
                continue

            for page in range(1, (pages + 1)):
                filename = f"{stat}_p{page}.json"
                try:
                    raw = json.load(open(filename, encoding="utf-8"))
                except FileNotFoundError:
                    continue

                for subj in raw["data"]:

                    # print(f"DEBUG keys: {subj.keys()}")
                    
                    key = (subj["Name"], subj.get("Team"))

                    if key not in player_list:
                        continue

                    keys = list(subj.keys())

                    if "Cl" in keys:
                        start_index = keys.index("Cl") + 1
                    else:
                        start_index = 3

                    for k in keys[start_index]:
                        v = subj.get(k)

                        if v in (None, "", "-"):
                            continue

                        player_list[key][k] = v

                    # last_key = list(subj.keys())[-1]
                    # value = subj.get(last_key)

                    # if value in (None, "", "-"):
                    #     continue

                    # player_list[key][stat] = value

                    # print("STAT from CSV:", stat)
                    # print("Available keys:", subj.keys())

    return player_list

def save_players_json(dict, filename="PLAYER_STATS.json"):
    clean_dict = {
        f"{name} | {team}": data
        for (name, team), data in dict.items()
        }
    
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(clean_dict, f, indent=2, sort_keys = True)