# SquadLink Data API

Provides the data endpoints for the SquadLink bot. This repository fetches, processes, and serves weekly rankings and historical member count data for squads.

## Requirements & Attribution

**⚠️ Credit Required:** 
If you use our data or this API in your own projects, websites, or discord bots, you **MUST** credit us. Please provide an explicit mention and link back to **SquadLink** in a visible section of your project (e.g., in an "About" command, footer, or credits page).

## Live API Endpoints

Once hosted, you can make `GET` requests to the following endpoints:

### 0. `GET /health`
Simple endpoint used to check if the API is online and to keep the service "warm" (prevent spin-down).

### 1. `GET /api/v1/squads`
Returns the entire JSON payload of all current squad rankings.

### 2. `GET /api/v1/squads/{squad_name}`
Returns the specific stats for a single squad.

### 3. `GET /api/v1/rankings/{metric}`
Rank squads based on a specific variable. You can add a `?limit=X` query parameter to get the top X squads. If no limit is provided, the full ranked list is returned.

Available metrics:
- `/api/v1/rankings/level`: Ranked by average Level.
- `/api/v1/rankings/killsELO`: Ranked by average Kills ELO.
- `/api/v1/rankings/gamesELO`: Ranked by average Games ELO.
- `/api/v1/rankings/coins`: Ranked by total Coins.
- `/api/v1/rankings/members`: Ranked by total Member Count.

**Example Request:** `GET /api/v1/rankings/killsELO?limit=10`
**Response Example:**
```json
{
  "metric": "killsELO",
  "total_squads": 542,
  "limit": 10,
  "rankings": [
    {
      "squad": "TOP_SQUAD",
      "stats": { "total_members": 20, "level": 100, "killsELO": 2500, ... }
    },
    ...
  ],
  "last_updated": 1780289247.585727
}
```

### 4. `GET /api/v1/history/member-counts`
Downloads the `squad_member_counts.csv` file for historical growth tracking.