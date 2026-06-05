import requests
import json
import datetime
import time
import os
import csv

# --- Constants ---
# API Endpoints
SQUAD_LIST_URL = "https://wbapi.wbpjs.com/squad/getSquadList"
SQUAD_MEMBERS_URL = "https://wbapi.wbpjs.com/squad/getSquadMembers?squadName={}"
PLAYER_STATS_URL = "https://wbapi.wbpjs.com/players/getPlayer?uid={}"

# Output File
RANKING_DATA_FILE = 'squad_rankings.json'

def make_api_request(url):
    """Wrapper to handle rate limiting implicitly."""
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

    for squad_name in all_squads:
        squad_name_clean = squad_name.replace(" ", "%20")
        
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
        total_losses = 0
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
            # Thus, we've bypassed the `getPlayer` request to save 10k requests, which drastically 
            # speeds up execution time and avoids massive rate limiting delays!
            
            player_stats = make_api_request(PLAYER_STATS_URL.format(uid))
            if player_stats:
                total_api_calls_made += 1
                
                # Check and sum stats that are dictionaries
                # Wins and Losses
                player_wins_data = player_stats.get("wins")
                if isinstance(player_wins_data, dict):
                    total_wins += player_wins_data.get("m00", 0)

                player_losses_data = player_stats.get("losses")
                if isinstance(player_losses_data, dict):
                    total_losses += player_losses_data.get("m00", 0)
                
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
                "losses": total_losses,
                "kills_per_vehicle": total_kills_per_vehicle,
                "kills_per_weapon": total_kills_per_weapon,
                "deaths": total_deaths,
                "coins": total_coins
            }
        else: # If no valid member data for stats, set all to 0
             squad_stats_all[squad_name] = {
                "total_members": 0,
                "level": 0, "killsELO": 0, "gamesELO": 0,
                "wins": 0, "losses": 0,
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
