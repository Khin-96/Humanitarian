"""
Excel Data API Routes
Serves data directly from the Africa aggregated Excel file
"""
from fastapi import APIRouter, Query, HTTPException
from typing import List, Dict, Any, Optional
import logging

from app.data_processing.excel_loader import excel_loader

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/excel-data", tags=["excel-data"])


@router.get("/stats")
def get_excel_stats() -> Dict[str, Any]:
    """
    Get aggregate statistics from the Excel data
    
    Returns summary statistics including:
    - Total rows
    - Total events
    - Total fatalities
    - Countries covered
    - Available columns
    """
    try:
        stats = excel_loader.get_stats()
        return {
            "success": True,
            "data": stats
        }
    except Exception as e:
        logger.error(f"Error getting stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/countries")
def get_countries() -> Dict[str, List[str]]:
    """Get list of all countries in the dataset"""
    try:
        countries = excel_loader.get_countries()
        return {
            "success": True,
            "countries": countries,
            "count": len(countries)
        }
    except Exception as e:
        logger.error(f"Error getting countries: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/data")
def get_data(
    country: Optional[str] = Query(None, description="Filter by country name"),
    limit: int = Query(100, ge=1, le=10000, description="Number of records to return"),
    offset: int = Query(0, ge=0, description="Number of records to skip")
) -> Dict[str, Any]:
    """
    Get paginated data from the Excel file
    
    Parameters:
    - country: Optional country filter
    - limit: Maximum number of records to return (1-10000)
    - offset: Number of records to skip for pagination
    """
    try:
        data = excel_loader.get_filtered_data(
            country=country,
            limit=limit,
            offset=offset
        )
        
        return {
            "success": True,
            "data": data,
            "count": len(data),
            "limit": limit,
            "offset": offset,
            "country": country
        }
    except Exception as e:
        logger.error(f"Error getting data: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/time-series")
def get_time_series(
    country: Optional[str] = Query(None, description="Filter by country name")
) -> Dict[str, Any]:
    """
    Get time series data for charts
    
    Returns aggregated data by time period (week/month) suitable for trend charts
    """
    try:
        time_series = excel_loader.get_time_series_data(country=country)
        
        return {
            "success": True,
            "data": time_series,
            "count": len(time_series),
            "country": country
        }
    except Exception as e:
        logger.error(f"Error getting time series: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/dashboard")
def get_dashboard_data(
    country: Optional[str] = Query(None, description="Filter by country name")
) -> Dict[str, Any]:
    """
    Get comprehensive dashboard data including stats and time series
    
    This endpoint combines multiple data sources for the dashboard view
    """
    try:
        stats = excel_loader.get_stats()
        time_series = excel_loader.get_time_series_data(country=country)
        countries = excel_loader.get_countries()
        
        # Get recent data sample
        recent_data = excel_loader.get_filtered_data(
            country=country,
            limit=10,
            offset=0
        )
        
        return {
            "success": True,
            "stats": stats,
            "time_series": time_series,
            "countries": countries,
            "recent_data": recent_data,
            "filter": {
                "country": country
            }
        }
    except Exception as e:
        logger.error(f"Error getting dashboard data: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/reload")
def reload_data() -> Dict[str, Any]:
    """
    Force reload of Excel data (clears cache)
    
    Use this endpoint to refresh data after the Excel file has been updated
    """
    try:
        # Clear the cache
        excel_loader.load_data.cache_clear()
        excel_loader._data_cache = None
        excel_loader._stats_cache = None
        
        # Reload data
        data = excel_loader.load_data()
        stats = excel_loader.get_stats()
        
        return {
            "success": True,
            "message": "Data reloaded successfully",
            "rows_loaded": len(data),
            "stats": stats
        }
    except Exception as e:
        logger.error(f"Error reloading data: {e}")
        raise HTTPException(status_code=500, detail=str(e))
