from API_connection import save_json
from data_tools import build_player_list, populate_player_list, save_players_json

import csv, json

filename = "College Hockey Stats.csv"

save_json(filename)

players = build_player_list(filename)

players_updated = {}
players_updated = populate_player_list(players, filename)

save_players_json(players_updated)

# print(players_updated)

# I now want to loop through the csv, connect to the api, and take all the data and sort them into json files