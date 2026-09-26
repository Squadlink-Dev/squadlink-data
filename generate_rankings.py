import requests
import json
import datetime
import time
import os
import csv
from urllib.parse import quote

# --- Constants ---
# API Endpoints
SQUAD_LIST_URL = "https://wbapi.wbpjs.com/squad/getSquadList"
SQUAD_MEMBERS_URL = "https://wbapi.wbpjs.com/squad/getSquadMembers?squadName={}"
PLAYER_STATS_URL = "https://wbapi.wbpjs.com/players/getPlayer?uid={}"

# Output File
RANKING_DATA_FILE = 'squad_rankings.json'

def make_api_request(url, max_retries=3):
    """Wrapper to handle rate limiting and transient 500 errors."""
    retries = 0
    while True:
        try:
            response = requests.get(url)
            if response.status_code == 429:
                # Get retry time from header (e.g., 60 seconds), default to 60 if not present
                reset_time = int(response.headers.get('ratelimit-reset', 60))
                print(f"    - Rate limit hit! Sleeping for {reset_time} seconds...")
                time.sleep(reset_time)
                continue
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            if response.status_code == 429:
                reset_time = int(response.headers.get('ratelimit-reset', 60))
                print(f"    - Rate limit hit (HTTPError)! Sleeping for {reset_time} seconds...")
                time.sleep(reset_time)
                continue
            
            if response.status_code == 500 and retries < max_retries:
                retries += 1
                wait_time = 5 * retries  # 5s, 10s, 15s...
                print(f"    - 500 Internal Server Error (Attempt {retries}/{max_retries}). Retrying in {wait_time}s...")
                time.sleep(wait_time)
                continue
                
            print(f"    - HTTP Error: {e}")
            return None
        except requests.exceptions.RequestException as e:
            print(f"    - Request Error: {e}")
            return None

def update_member_tracking_csv(squad_stats_all):
    """Updates a CSV file with the current date's member count for each squad."""
    csv_file = 'squad_member_counts.csv'
    current_date = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d')
    
    rows = {}
    headers = ['Squad']
    
    if os.path.exists(csv_file):
        with open(csv_file, 'r', newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            if reader.fieldnames:
                headers = reader.fieldnames
            for row in reader:
                rows[row['Squad']] = row
                
    if current_date not in headers:
        headers.append(current_date)
        
    for squad, stats in squad_stats_all.items():
        if squad not in rows:
            rows[squad] = {'Squad': squad}
        rows[squad][current_date] = stats.get('total_members', 0)
        
    with open(csv_file, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writeheader()
        for squad in sorted(rows.keys(), key=lambda s: str(s).lower()):
            writer.writerow(rows[squad])
    
    print(f"Updated member counts tracker: {csv_file}")

# --- Main Data Collection Function ---
def generate_ranking_data():
    """Fetches data for all squads and generates a ranking JSON."""
    all_squads = []
    
    print("Fetching squad list...")
    all_squads = make_api_request(SQUAD_LIST_URL)
    if not all_squads:
        print("Error fetching squad list.")
        return

    print(f"Fetched {len(all_squads)} squads.")

    squad_stats_all = {}
    total_api_calls_made = 1 # We just made 1 call

    print("Starting detailed data collection for each squad...")

    for squad_entry in all_squads:
        if isinstance(squad_entry, str):
            squad_name = squad_entry
        elif isinstance(squad_entry, dict):
            # API now returns objects like {"squad": "NAME", ...}
            squad_name = squad_entry.get("squad") or squad_entry.get("name")
        else:
            squad_name = None

        if not isinstance(squad_name, str) or not squad_name.strip():
            print(f"    - Invalid squad entry: {squad_entry!r}. Skipping.")
            continue

        squad_name_clean = quote(squad_name.strip(), safe="")
        
        print(f"  > Processing squad: {squad_name}")

        member_data = make_api_request(SQUAD_MEMBERS_URL.format(squad_name_clean))
        total_api_calls_made += 1

        if not member_data or not isinstance(member_data, list):
            print(f"    - No members found for {squad_name}. Skipping.")
            continue

        squad_levels = []
        squad_kills_elo = []
        squad_games_elo = []
        total_wins = 0
        total_wins_deathmatch = 0
        total_wins_capture_point = 0
        total_wins_vehicle_escort = 0
        total_wins_package_drop = 0
        total_wins_missile_launch = 0
        total_wins_battle_royale = 0
        
        total_losses = 0
        total_losses_deathmatch = 0
        total_losses_capture_point = 0
        total_losses_vehicle_escort = 0
        total_losses_package_drop = 0
        total_losses_missile_launch = 0

        total_kills_per_vehicle = 0
        total_kills_per_weapon = 0
        total_deaths = 0
        total_coins = 0
        
        for member in member_data:
            uid = member.get("uid")
            if not uid:
                continue

            # We can use the data straight from `member` response to avoid the `getPlayer` calls!
            # Since GET /squad/getSquadMembers gives: level, killsELO, gamesELO, coins
            squad_levels.append(member.get("level", 0))
            squad_kills_elo.append(member.get("killsELO", 0))
            squad_games_elo.append(member.get("gamesELO", 0))
            total_coins += member.get("coins", 0)

            # NOTE: If we want to get wins, losses, kills, deaths... we HAVE to call `getPlayer`
            # which takes ~8 hours for 10,000+ members at 20 requests/minute.
            
            player_stats = make_api_request(PLAYER_STATS_URL.format(uid))
            if player_stats:
                total_api_calls_made += 1
                
                # Check and sum stats that are dictionaries
                # Wins
                player_wins_data = player_stats.get("wins", {})
                if isinstance(player_wins_data, dict):
                    # Individual Win Categories
                    dm_w = player_wins_data.get("m00", 0)
                    cp_w = player_wins_data.get("m07", 0)
                    ve_w = player_wins_data.get("m08", 0)
                    pd_w = player_wins_data.get("m09", 0)
                    ml_w = player_wins_data.get("m10", 0)
                    br_w = player_wins_data.get("m11", 0)
                    
                    total_wins_deathmatch += dm_w
                    total_wins_capture_point += cp_w
                    total_wins_vehicle_escort += ve_w
                    total_wins_package_drop += pd_w
                    total_wins_missile_launch += ml_w
                    total_wins_battle_royale += br_w
                    
                    # Total Wins (Legacy field)
                    total_wins += (dm_w + cp_w + ve_w + pd_w + ml_w + br_w)

                # Losses
                player_losses_data = player_stats.get("losses", {})
                if isinstance(player_losses_data, dict):
                    # Individual Loss Categories
                    dm_l = player_losses_data.get("m00", 0)
                    cp_l = player_losses_data.get("m07", 0)
                    ve_l = player_losses_data.get("m08", 0)
                    pd_l = player_losses_data.get("m09", 0)
                    ml_l = player_losses_data.get("m10", 0)
                    
                    total_losses_deathmatch += dm_l
                    total_losses_capture_point += cp_l
                    total_losses_vehicle_escort += ve_l
                    total_losses_package_drop += pd_l
                    total_losses_missile_launch += ml_l
                    
                    # Total Losses (Legacy field)
                    total_losses += (dm_l + cp_l + ve_l + pd_l + ml_l)
                
                # Kills per vehicle (ignore v30)
                kills_per_vehicle_data = player_stats.get("kills_per_vehicle", {})
                if isinstance(kills_per_vehicle_data, dict):
                    total_kills_per_vehicle += sum(v for k, v in kills_per_vehicle_data.items() if k != "v30")

                # Kills per weapon
                kills_per_weapon_data = player_stats.get("kills_per_weapon", {})
                if isinstance(kills_per_weapon_data, dict):
                    total_kills_per_weapon += sum(kills_per_weapon_data.values())
                
                # Deaths
                deaths_data = player_stats.get("deaths", {})
                if isinstance(deaths_data, dict):
                    total_deaths += sum(deaths_data.values())

        if member_data:
            squad_stats_all[squad_name] = {
                "total_members": len(member_data),
                "level": sum(squad_levels) / len(squad_levels) if squad_levels else 0,
                "killsELO": sum(squad_kills_elo) / len(squad_kills_elo) if squad_kills_elo else 0,
                "gamesELO": sum(squad_games_elo) / len(squad_games_elo) if squad_games_elo else 0,
                "wins": total_wins,
                "wins_deathmatch": total_wins_deathmatch,
                "wins_capture_point": total_wins_capture_point,
                "wins_vehicle_escort": total_wins_vehicle_escort,
                "wins_package_drop": total_wins_package_drop,
                "wins_missile_launch": total_wins_missile_launch,
                "wins_battle_royale": total_wins_battle_royale,
                "losses": total_losses,
                "losses_deathmatch": total_losses_deathmatch,
                "losses_capture_point": total_losses_capture_point,
                "losses_vehicle_escort": total_losses_vehicle_escort,
                "losses_package_drop": total_losses_package_drop,
                "losses_missile_launch": total_losses_missile_launch,
                "kills_per_vehicle": total_kills_per_vehicle,
                "kills_per_weapon": total_kills_per_weapon,
                "deaths": total_deaths,
                "coins": total_coins
            }
        else: # If no valid member data for stats, set all to 0
             squad_stats_all[squad_name] = {
                "total_members": 0,
                "level": 0, "killsELO": 0, "gamesELO": 0,
                "wins": 0, "wins_deathmatch": 0, "wins_capture_point": 0, "wins_vehicle_escort": 0, "wins_package_drop": 0, "wins_missile_launch": 0, "wins_battle_royale": 0,
                "losses": 0, "losses_deathmatch": 0, "losses_capture_point": 0, "losses_vehicle_escort": 0, "losses_package_drop": 0, "losses_missile_launch": 0,
                "kills_per_vehicle": 0, "kills_per_weapon": 0, "deaths": 0, "coins": 0
            }
        
        print(f"  > Done processing {squad_name}. Total squads processed: {len(squad_stats_all)}.")
        time.sleep(1) # Base delay

    final_data = {
        "last_updated": datetime.datetime.now(datetime.timezone.utc).timestamp(),
        "squad_stats": squad_stats_all
    }

    with open(RANKING_DATA_FILE, 'w') as f:
        json.dump(final_data, f, indent=4)
        
    update_member_tracking_csv(squad_stats_all)
    
    print(f"\nSuccessfully generated {RANKING_DATA_FILE} with data for {len(squad_stats_all)} squads.")
    print(f"Total API calls made during this update: {total_api_calls_made}")

if __name__ == '__main__':
    generate_ranking_data()
