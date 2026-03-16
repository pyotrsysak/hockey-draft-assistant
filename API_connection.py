# This file will scrape data from College Hockey websites 
# to be processed for this project

import http.client, json, time, csv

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