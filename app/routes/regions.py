"""
Region API Routes
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import text
from typing import List, Optional

from app.database import get_db
from app.models import Region
from app.schemas import RegionBase, RegionDetail, RegionWithScore

router = APIRouter(prefix="/regions", tags=["regions"])


@router.get("/", response_model=List[RegionBase])
def get_regions(
    country: Optional[str] = None,
    macro_region: Optional[str] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, le=500),
    db: Session = Depends(get_db)
):
    """Get all regions with optional filtering"""
    query = db.query(Region)
    
    if country:
        query = query.filter(Region.country == country)
    if macro_region:
        query = query.filter(Region.macro_region == macro_region)
    
    regions = query.offset(skip).limit(limit).all()
    
    result = []
    for r in regions:
        # Extract lat/lon from centroid
        if r.centroid:
            coords = db.execute(
                text("SELECT ST_Y(centroid), ST_X(centroid) FROM regions WHERE id = :id"),
                {'id': r.id}
            ).fetchone()
            lat, lon = coords if coords else (None, None)
        else:
            lat, lon = None, None
            
        result.append(RegionBase(
            region_id=r.region_id,
            name=r.name,
            country=r.country,
            macro_region=r.macro_region,
            latitude=lat,
            longitude=lon,
            population=r.population
        ))
    
    return result


@router.get("/countries")
def get_countries(db: Session = Depends(get_db)):
    """Get list of all countries"""
    result = db.execute(
        text("SELECT DISTINCT country FROM regions ORDER BY country")
    )
    return [row[0] for row in result.fetchall()]


@router.get("/macro-regions")
def get_macro_regions(db: Session = Depends(get_db)):
    """Get list of all macro regions"""
    result = db.execute(
        text("SELECT DISTINCT macro_region FROM regions WHERE macro_region IS NOT NULL ORDER BY macro_region")
    )
    return [row[0] for row in result.fetchall()]


@router.get("/{region_id}", response_model=RegionDetail)
def get_region(region_id: int, db: Session = Depends(get_db)):
    """Get a specific region by ID"""
    region = db.query(Region).filter(Region.region_id == region_id).first()
    
    if not region:
        raise HTTPException(status_code=404, detail="Region not found")
    
    # Extract coordinates
    if region.centroid:
        coords = db.execute(
            text("SELECT ST_Y(centroid), ST_X(centroid) FROM regions WHERE id = :id"),
            {'id': region.id}
        ).fetchone()
        lat, lon = coords if coords else (None, None)
    else:
        lat, lon = None, None
    
    return RegionDetail(
        region_id=region.region_id,
        name=region.name,
        country=region.country,
        macro_region=region.macro_region,
        latitude=lat,
        longitude=lon,
        population=region.population,
        population_year=region.population_year,
        created_at=region.created_at
    )


@router.get("/{region_id}/with-score", response_model=RegionWithScore)
def get_region_with_score(
    region_id: int,
    time_period: str = "last_90_days",
    db: Session = Depends(get_db)
):
    """Get region with its vulnerability score"""
    result = db.execute(
        text("""
            SELECT 
                r.region_id, r.name, r.country, r.macro_region,
                ST_Y(r.centroid) as latitude, ST_X(r.centroid) as longitude,
                r.population,
                vs.vulnerability_score, vs.risk_level,
                vs.total_events, vs.total_fatalities
            FROM regions r
            LEFT JOIN vulnerability_scores vs ON r.region_id = vs.region_id
                AND vs.time_period = :time_period
            WHERE r.region_id = :region_id
            ORDER BY vs.calculation_date DESC
            LIMIT 1
        """),
        {'region_id': region_id, 'time_period': time_period}
    ).fetchone()
    
    if not result:
        raise HTTPException(status_code=404, detail="Region not found")
    
    return RegionWithScore(
        region_id=result[0],
        name=result[1],
        country=result[2],
        macro_region=result[3],
        latitude=result[4],
        longitude=result[5],
        population=result[6],
        vulnerability_score=result[7],
        risk_level=result[8],
        total_events=result[9],
        total_fatalities=result[10]
    )


@router.get("/search/")
def search_regions(
    q: str = Query(..., min_length=2),
    limit: int = Query(20, le=50),
    db: Session = Depends(get_db)
):
    """Search regions by name or country"""
    result = db.execute(
        text("""
            SELECT region_id, name, country, macro_region
            FROM regions
            WHERE name ILIKE :query OR country ILIKE :query
            ORDER BY name
            LIMIT :limit
        """),
        {'query': f'%{q}%', 'limit': limit}
    )
    
    return [
        {'region_id': row[0], 'name': row[1], 'country': row[2], 'macro_region': row[3]}
        for row in result.fetchall()
    ]
