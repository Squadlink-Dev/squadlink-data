from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from typing import Optional
import json
import os

app = FastAPI(
    title="SquadLink API", 
    description="API to access squad rankings and historical member counts.",
    version="1.0.0"
)

RANKING_FILE = "squad_rankings.json"
CSV_FILE = "squad_member_counts.csv"

def load_rankings():
    if not os.path.exists(RANKING_FILE):
        raise HTTPException(status_code=404, detail="Ranking data not found.")
    with open(RANKING_FILE, "r") as f:
        return json.load(f)

def sort_squads(metric: str, limit: Optional[int] = None):
    data = load_rankings()
    squads = data.get("squad_stats", {})
    
    # Sort squads by the metric in descending order
    sorted_squads = sorted(
        squads.items(), 
        key=lambda item: item[1].get(metric, 0), 
        reverse=True
    )
    
    # Format the result
    result = [
        {"squad": name, "stats": stats} 
        for name, stats in sorted_squads
    ]
    
    if limit:
        result = result[:limit]
        
    return {
        "metric": metric,
        "total_squads": len(sorted_squads),
        "limit": limit if limit else "none",
        "rankings": result,
        "last_updated": data.get("last_updated")
    }

@app.get("/", tags=["General"])
def read_root():
    return {
        "message": "Welcome to the SquadLink API", 
        "endpoints": {
            "squads": "/api/v1/squads",
            "specific_squad": "/api/v1/squads/{squad_name}",
            "history": "/api/v1/history/member-counts",
            "rankings": "/api/v1/rankings/{metric}"
        }
    }

@app.get("/api/v1/squads", tags=["Squads"])
def get_all_squads():
    """Returns the entire squad rankings JSON."""
    return load_rankings()

@app.get("/api/v1/squads/{squad_name}", tags=["Squads"])
def get_squad(squad_name: str):
    """Returns data for a specific squad."""
    data = load_rankings()
    squads = data.get("squad_stats", {})
    
    if squad_name not in squads:
        raise HTTPException(status_code=404, detail=f"Squad '{squad_name}' not found.")
    
    return {"squad": squad_name, "stats": squads[squad_name], "last_updated": data.get("last_updated")}

@app.get("/api/v1/rankings/level", tags=["Rankings"])
def get_rankings_by_level(limit: Optional[int] = Query(None, description="Number of top squads to return")):
    """Returns squads ranked by average Level."""
    return sort_squads("level", limit)

@app.get("/api/v1/rankings/killsELO", tags=["Rankings"])
def get_rankings_by_kills_elo(limit: Optional[int] = Query(None, description="Number of top squads to return")):
    """Returns squads ranked by average Kills ELO."""
    return sort_squads("killsELO", limit)

@app.get("/api/v1/rankings/gamesELO", tags=["Rankings"])
def get_rankings_by_games_elo(limit: Optional[int] = Query(None, description="Number of top squads to return")):
    """Returns squads ranked by average Games ELO."""
    return sort_squads("gamesELO", limit)

@app.get("/api/v1/rankings/coins", tags=["Rankings"])
def get_rankings_by_coins(limit: Optional[int] = Query(None, description="Number of top squads to return")):
    """Returns squads ranked by total Coins."""
    return sort_squads("coins", limit)

@app.get("/api/v1/rankings/members", tags=["Rankings"])
def get_rankings_by_members(limit: Optional[int] = Query(None, description="Number of top squads to return")):
    """Returns squads ranked by total Member Count."""
    return sort_squads("total_members", limit)

@app.get("/api/v1/history/member-counts", tags=["History"])
def get_csv():
    """Returns the historical member count CSV file."""
    if not os.path.exists(CSV_FILE):
        raise HTTPException(status_code=404, detail="CSV tracking data not found.")
    return FileResponse(CSV_FILE, media_type="text/csv", filename="squad_member_counts.csv")
    """Returns the historical member count CSV file."""
    if not os.path.exists(CSV_FILE):
        raise HTTPException(status_code=404, detail="CSV tracking data not found.")
    return FileResponse(CSV_FILE, media_type="text/csv", filename="squad_member_counts.csv")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
