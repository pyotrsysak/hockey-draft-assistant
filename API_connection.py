# This file will scrape data from College Hockey websites
# to be processed for this project

import csv
import datetime
import glob
import http.client
import json
import os
import re
import time

LAST_CALL = 0.0

def get_stat_path(path, page):
    if path == "n/a":
        return None
    elif page == 1:
        url = path
    else:
        url = path + "/p" + str(page)
    return url

def get_num_pages(PATH):
    data_init = get_ncaa_data(PATH)
    if data_init is None:
        return None

    num_pages = int(data_init.get("pages", 1))
    if num_pages < 1:
        return None

    return num_pages

def get_ncaa_data(path, host="ncaa-api.henrygd.me", min_interval=0.2, timeout=10):
    global LAST_CALL
    header = {"User-Agent": "CollegeHockeyDraftAssistant/1.0"}

    if not path: return None

    elapsed = time.time() - LAST_CALL
    if elapsed < min_interval:
        time.sleep(min_interval - elapsed)
    try:
        conn = http.client.HTTPSConnection(host, timeout=timeout)
        conn.request("GET", path, headers=header)
        res = conn.getresponse()
        data = res.read().decode("utf-8")
        conn.close()
        LAST_CALL = time.time()

    except Exception:
        LAST_CALL = time.time()
        return None

    if res.status != 200:
        return None

    try:
        return json.loads(data)
    except json.JSONDecodeError:
        return None
    
def row_has_path(row):
    path = (row.get("PATH") or "").strip().lower()
    return path and path != "n/a"

def has_rows(data):
    return isinstance(data, dict) and isinstance(data.get("data"), list) and len(data["data"]) > 0

def save_json(csv_filename):
    with open(csv_filename, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        
        for row in reader:
            if not row_has_path(row):
                continue

            # num_pages = int((row.get("PAGES") or "1").strip())
            path_init = row["PATH"]
            name = row["STAT"]

            num_pages = get_num_pages(path_init)
            if num_pages is None:
                continue

            for old_file in glob.glob(f"{name}_p*.json"):
                if os.path.isfile(old_file):
                    os.remove(old_file)

            for page in range(1, num_pages + 1):
            
                path_updated = get_stat_path(path_init, page)  
                if not path_updated:
                    continue

                data = get_ncaa_data(path_updated)
                if not has_rows(data):
                    break

                filename = f"{name}_p{page}.json"
                with open(filename, "w", encoding="utf-8") as out:
                    json.dump(data, out, indent=2)

                # print("Saved: ", filename)


def parse_updated_timestamp(updated_text):
    if not updated_text:
        return None

    patterns = [
        r"([A-Za-z]+,\s+[A-Za-z]+\s+\d{1,2},\s+\d{4}\s+\d{1,2}:\d{2}\s+[ap]m)",
        r"(Through games\s+[A-Za-z]+,\s+[A-Za-z]+\s+\d{1,2},\s+\d{4})",
        r"(Through Games\s+[A-Z]{3}\.\s+\d{1,2},\s+\d{4})",
    ]

    for pattern in patterns:
        match = re.search(pattern, updated_text)
        if not match:
            continue

        token = match.group(1)
        normalized = token.replace("Through games ", "").replace("Through Games ", "")
        normalized = normalized.replace(".", "")
        for date_format in (
            "%A, %B %d, %Y %I:%M %p",
            "%A, %B %d, %Y",
            "%b %d, %Y",
        ):
            try:
                return datetime.datetime.strptime(normalized, date_format)
            except ValueError:
                continue

    return None


def get_latest_local_update(csv_filename):
    latest_update = None
    latest_dt = None

    with open(csv_filename, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)

        for row in reader:
            if not row_has_path(row):
                continue

            stat_name = row["STAT"]
            matches = glob.glob(f"{stat_name}_p*.json")
            if not matches:
                continue

            filename = sorted(matches)[0]
            try:
                with open(filename, encoding="utf-8") as handle:
                    data = json.load(handle)
            except (FileNotFoundError, json.JSONDecodeError):
                continue

            updated = data.get("updated")
            parsed_dt = parse_updated_timestamp(updated)
            if updated and (latest_dt is None or (parsed_dt is not None and parsed_dt > latest_dt)):
                latest_update = updated
                latest_dt = parsed_dt

    return latest_update
