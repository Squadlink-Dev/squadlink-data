from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
import json
import os

# --- Models for Documentation (Swagger UI) ---

class SquadStats(BaseModel):
    total_members: int = Field(..., example=0)
    level: float = Field(..., example=0.0)
    killsELO: float = Field(..., example=0.0)
    gamesELO: float = Field(..., example=0.0)
    wins: int = Field(..., example=0)
    wins_deathmatch: int = Field(0, example=0)
    wins_capture_point: int = Field(0, example=0)
    wins_vehicle_escort: int = Field(0, example=0)
    wins_package_drop: int = Field(0, example=0)
    wins_missile_launch: int = Field(0, example=0)
    wins_battle_royale: int = Field(0, example=0)
    losses: int = Field(..., example=0)
    losses_deathmatch: int = Field(0, example=0)
    losses_capture_point: int = Field(0, example=0)
    losses_vehicle_escort: int = Field(0, example=0)
    losses_package_drop: int = Field(0, example=0)
    losses_missile_launch: int = Field(0, example=0)
    kills_per_vehicle: int = Field(..., example=0)
    kills_per_weapon: int = Field(..., example=0)
    deaths: int = Field(..., example=0)
    coins: int = Field(..., example=0)

class AllSquadsResponse(BaseModel):
    last_updated: float = Field(..., example=0.0)
    squad_stats: Dict[str, SquadStats]

class SquadResponse(BaseModel):
    squad: str = Field(..., example="SQUAD")
    stats: SquadStats
    last_updated: float = Field(..., example=0.0)

class RankingEntry(BaseModel):
    squad: str = Field(..., example="SQUAD")
    stats: Dict[str, Any] = Field(..., example={"total_members": 0})

class RankingResponse(BaseModel):
    metric: str = Field(..., example="total_members")
    total_squads: int = Field(..., example=0)
    limit: Optional[int] = Field(None, example=0)
    rankings: List[RankingEntry]
    last_updated: float = Field(..., example=0.0)

class ErrorIssue(BaseModel):
    message: str = Field(..., example="string")

class ErrorResponse(BaseModel):
    message: str = Field(..., example="string")
    code: str = Field(..., example="string")
    issues: List[ErrorIssue] = Field(default_factory=list)

# --- App Initialization ---

app = FastAPI(
    title="SquadLink API", 
    description="API to access squad rankings and historical member counts.",
    version="1.0.0",
    responses={
        400: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        429: {"model": ErrorResponse}
    }
)

RANKING_FILE = "squad_rankings.json"
CSV_FILE = "squad_member_counts.csv"

# --- Helper Functions ---

def load_rankings():
    if not os.path.exists(RANKING_FILE):
        raise HTTPException(
            status_code=404, 
            detail={"message": "Ranking data not found.", "code": "NOT_FOUND", "issues": []}
        )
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
    
    # Format the result - now ONLY returning the requested metric
    result = []
    for name, stats in sorted_squads:
        result.append({
            "squad": name,
            "stats": {metric: stats.get(metric, 0)}
        })
    
    if limit:
        result = result[:limit]
        
    return {
        "metric": metric,
        "total_squads": len(sorted_squads),
        "limit": limit,
        "rankings": result,
        "last_updated": data.get("last_updated")
    }

# --- Endpoints ---

@app.api_route("/health", methods=["GET", "HEAD"], tags=["General"])
def health_check():
    """Simple health check endpoint to keep the server warm."""
    return {"status": "ok"}

@app.get("/", tags=["General"])
def read_root():
    """Welcome endpoint with listed API routes."""
    return {
        "message": "Welcome to the SquadLink API", 
        "endpoints": {
            "squads": "/api/v1/squads",
            "specific_squad": "/api/v1/squads/{squad_name}",
            "history": "/api/v1/history/member-counts",
            "rankings": "/api/v1/rankings/{metric}"
        }
    }

@app.get("/api/v1/squads", tags=["Squads"], response_model=AllSquadsResponse)
def get_all_squads():
    """Returns the entire squad rankings JSON payload."""
    return load_rankings()

@app.get("/api/v1/squads/{squad_name}", tags=["Squads"], response_model=SquadResponse)
def get_squad(squad_name: str):
    """Returns detailed statistics for a specific squad."""
    data = load_rankings()
    squads = data.get("squad_stats", {})
    
    if squad_name not in squads:
        raise HTTPException(
            status_code=404, 
            detail={"message": f"Squad '{squad_name}' not found.", "code": "NOT_FOUND", "issues": []}
        )
    
    return {"squad": squad_name, "stats": squads[squad_name], "last_updated": data.get("last_updated")}

@app.get("/api/v1/rankings/level", tags=["Rankings"], response_model=RankingResponse)
def get_rankings_by_level(limit: Optional[int] = Query(None, description="Number of top squads to return")):
    """Returns squads ranked by average Level. Output only includes squad name and level."""
    return sort_squads("level", limit)

@app.get("/api/v1/rankings/killsELO", tags=["Rankings"], response_model=RankingResponse)
def get_rankings_by_kills_elo(limit: Optional[int] = Query(None, description="Number of top squads to return")):
    """Returns squads ranked by average Kills ELO. Output only includes squad name and killsELO."""
    return sort_squads("killsELO", limit)

@app.get("/api/v1/rankings/gamesELO", tags=["Rankings"], response_model=RankingResponse)
def get_rankings_by_games_elo(limit: Optional[int] = Query(None, description="Number of top squads to return")):
    """Returns squads ranked by average Games ELO. Output only includes squad name and gamesELO."""
    return sort_squads("gamesELO", limit)

@app.get("/api/v1/rankings/wins", tags=["Rankings"], response_model=RankingResponse)
def get_rankings_by_wins(limit: Optional[int] = Query(None, description="Number of top squads to return")):
    """Returns squads ranked by total Wins. Output only includes squad name and wins."""
    return sort_squads("wins", limit)

@app.get("/api/v1/rankings/losses", tags=["Rankings"], response_model=RankingResponse)
def get_rankings_by_losses(limit: Optional[int] = Query(None, description="Number of top squads to return")):
    """Returns squads ranked by total Losses. Output only includes squad name and losses."""
    return sort_squads("losses", limit)

@app.get("/api/v1/rankings/coins", tags=["Rankings"], response_model=RankingResponse)
def get_rankings_by_coins(limit: Optional[int] = Query(None, description="Number of top squads to return")):
    """Returns squads ranked by total Coins. Output only includes squad name and coins."""
    return sort_squads("coins", limit)

@app.get("/api/v1/rankings/members", tags=["Rankings"], response_model=RankingResponse)
def get_rankings_by_members(limit: Optional[int] = Query(None, description="Number of top squads to return")):
    """Returns squads ranked by total Member Count. Output only includes squad name and total_members."""
    return sort_squads("total_members", limit)

@app.get("/api/v1/history/member-counts", tags=["History"])
def get_csv():
    """Returns the historical member count CSV file showing growth over time."""
    if not os.path.exists(CSV_FILE):
        raise HTTPException(
            status_code=404, 
            detail={"message": "CSV tracking data not found.", "code": "NOT_FOUND", "issues": []}
        )
    return FileResponse(CSV_FILE, media_type="text/csv", filename="squad_member_counts.csv")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
