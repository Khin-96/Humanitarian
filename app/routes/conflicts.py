"""
Conflict Events API Routes
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import text
from typing import List, Optional
from datetime import date, timedelta

from app.database import get_db
from app.models import ConflictEvent
from app.schemas import ConflictEventDetail, ConflictSummary

router = APIRouter(prefix="/conflicts", tags=["conflicts"])


@router.get("/", response_model=List[ConflictEventDetail])
def get_conflict_events(
    region_id: Optional[int] = None,
    country: Optional[str] = None,
    event_type: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, le=1000),
    db: Session = Depends(get_db)
):
    """Get conflict events with filtering"""
    query = """
        SELECT 
            ce.id, ce.region_id, ce.event_date, ce.event_type, ce.sub_event_type,
            ce.event_count, ce.fatalities, ce.disorder_type, ce.source,
            ST_Y(ce.location) as latitude, ST_X(ce.location) as longitude
        FROM conflict_events ce
        JOIN regions r ON ce.region_id = r.region_id
        WHERE 1=1
    """
    params = {}
    
    if region_id:
        query += " AND ce.region_id = :region_id"
        params['region_id'] = region_id
    
    if country:
        query += " AND r.country = :country"
        params['country'] = country
    
    if event_type:
        query += " AND ce.event_type = :event_type"
        params['event_type'] = event_type
    
    if start_date:
        query += " AND ce.event_date >= :start_date"
        params['start_date'] = start_date
    
    if end_date:
        query += " AND ce.event_date <= :end_date"
        params['end_date'] = end_date
    
    query += " ORDER BY ce.event_date DESC OFFSET :skip LIMIT :limit"
    params['skip'] = skip
    params['limit'] = limit
    
    result = db.execute(text(query), params)
    
    return [
        ConflictEventDetail(
            id=row[0],
            region_id=row[1],
            event_date=row[2],
            event_type=row[3],
            sub_event_type=row[4],
            event_count=row[5],
            fatalities=row[6],
            disorder_type=row[7],
            source=row[8],
            latitude=row[9],
            longitude=row[10]
        )
        for row in result.fetchall()
    ]


@router.get("/summary", response_model=ConflictSummary)
def get_conflict_summary(
    country: Optional[str] = None,
    days: int = Query(90, ge=1, le=365),
    db: Session = Depends(get_db)
):
    """Get conflict summary statistics"""
    cutoff_date = date.today() - timedelta(days=days)
    
    # Base filter
    country_filter = "AND r.country = :country" if country else ""
    params = {'cutoff_date': cutoff_date}
    if country:
        params['country'] = country
    
    # Total events and fatalities
    result = db.execute(
        text(f"""
            SELECT 
                COALESCE(SUM(ce.event_count), 0),
                COALESCE(SUM(ce.fatalities), 0)
            FROM conflict_events ce
            JOIN regions r ON ce.region_id = r.region_id
            WHERE ce.event_date >= :cutoff_date {country_filter}
        """),
        params
    ).fetchone()
    
    total_events = result[0]
    total_fatalities = result[1]
    
    # Events by type
    result = db.execute(
        text(f"""
            SELECT 
                ce.event_type,
                SUM(ce.event_count) as events,
                SUM(ce.fatalities) as fatalities
            FROM conflict_events ce
            JOIN regions r ON ce.region_id = r.region_id
            WHERE ce.event_date >= :cutoff_date {country_filter}
            GROUP BY ce.event_type
            ORDER BY events DESC
        """),
        params
    )
    
    events_by_type = {
        row[0]: {'events': row[1], 'fatalities': row[2]}
        for row in result.fetchall()
    }
    
    # Date range
    result = db.execute(
        text(f"""
            SELECT MIN(ce.event_date), MAX(ce.event_date)
            FROM conflict_events ce
            JOIN regions r ON ce.region_id = r.region_id
            WHERE ce.event_date >= :cutoff_date {country_filter}
        """),
        params
    ).fetchone()
    
    date_range = {
        'start': result[0].isoformat() if result[0] else None,
        'end': result[1].isoformat() if result[1] else None
    }
    
    return ConflictSummary(
        total_events=total_events,
        total_fatalities=total_fatalities,
        events_by_type=events_by_type,
        date_range=date_range
    )


@router.get("/event-types")
def get_event_types(db: Session = Depends(get_db)):
    """Get list of all event types"""
    result = db.execute(
        text("SELECT DISTINCT event_type FROM conflict_events ORDER BY event_type")
    )
    return [row[0] for row in result.fetchall()]


@router.get("/timeline")
def get_conflict_timeline(
    country: Optional[str] = None,
    region_id: Optional[int] = None,
    granularity: str = Query("week", regex="^(day|week|month)$"),
    days: int = Query(365, ge=30, le=3650),
    db: Session = Depends(get_db)
):
    """Get conflict events aggregated over time"""
    cutoff_date = date.today() - timedelta(days=days)
    
    # Date truncation based on granularity
    date_trunc = {
        'day': "DATE(event_date)",
        'week': "DATE_TRUNC('week', event_date)",
        'month': "DATE_TRUNC('month', event_date)"
    }[granularity]
    
    query = f"""
        SELECT 
            {date_trunc} as period,
            SUM(event_count) as events,
            SUM(fatalities) as fatalities
        FROM conflict_events ce
        JOIN regions r ON ce.region_id = r.region_id
        WHERE ce.event_date >= :cutoff_date
    """
    params = {'cutoff_date': cutoff_date}
    
    if country:
        query += " AND r.country = :country"
        params['country'] = country
    
    if region_id:
        query += " AND ce.region_id = :region_id"
        params['region_id'] = region_id
    
    query += f" GROUP BY {date_trunc} ORDER BY period"
    
    result = db.execute(text(query), params)
    
    return [
        {
            'period': row[0].isoformat() if row[0] else None,
            'events': row[1],
            'fatalities': row[2]
        }
        for row in result.fetchall()
    ]


@router.get("/hotspots")
def get_conflict_hotspots(
    days: int = Query(90, ge=1, le=365),
    limit: int = Query(20, le=100),
    db: Session = Depends(get_db)
):
    """Get regions with highest conflict intensity"""
    cutoff_date = date.today() - timedelta(days=days)
    
    result = db.execute(
        text("""
            SELECT 
                r.region_id, r.name, r.country,
                ST_Y(r.centroid) as latitude, ST_X(r.centroid) as longitude,
                SUM(ce.event_count) as events,
                SUM(ce.fatalities) as fatalities
            FROM conflict_events ce
            JOIN regions r ON ce.region_id = r.region_id
            WHERE ce.event_date >= :cutoff_date
            GROUP BY r.region_id, r.name, r.country, r.centroid
            ORDER BY fatalities DESC, events DESC
            LIMIT :limit
        """),
        {'cutoff_date': cutoff_date, 'limit': limit}
    )
    
    return [
        {
            'region_id': row[0],
            'name': row[1],
            'country': row[2],
            'latitude': row[3],
            'longitude': row[4],
            'events': row[5],
            'fatalities': row[6]
        }
        for row in result.fetchall()
    ]
