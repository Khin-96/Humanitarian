"""
Humanitarian Services API Routes
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import text
from typing import List, Optional

from app.database import get_db
from app.models import HumanitarianService
from app.schemas import (
    HumanitarianServiceDetail, 
    HumanitarianServiceCreate,
    ServiceSummary,
    ServiceType,
    ServiceStatus
)

router = APIRouter(prefix="/services", tags=["humanitarian-services"])


@router.get("/", response_model=List[HumanitarianServiceDetail])
def get_services(
    service_type: Optional[ServiceType] = None,
    status: Optional[ServiceStatus] = None,
    country: Optional[str] = None,
    region_id: Optional[int] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, le=500),
    db: Session = Depends(get_db)
):
    """Get humanitarian services with filtering"""
    query = """
        SELECT 
            hs.id, hs.name, hs.service_type, hs.organization, hs.status,
            hs.region_id, hs.capacity, hs.last_verified, hs.source,
            ST_Y(hs.location) as latitude, ST_X(hs.location) as longitude
        FROM humanitarian_services hs
        LEFT JOIN regions r ON hs.region_id = r.region_id
        WHERE 1=1
    """
    params = {}
    
    if service_type:
        query += " AND hs.service_type = :service_type"
        params['service_type'] = service_type.value
    
    if status:
        query += " AND hs.status = :status"
        params['status'] = status.value
    
    if country:
        query += " AND r.country = :country"
        params['country'] = country
    
    if region_id:
        query += " AND hs.region_id = :region_id"
        params['region_id'] = region_id
    
    query += " ORDER BY hs.name OFFSET :skip LIMIT :limit"
    params['skip'] = skip
    params['limit'] = limit
    
    result = db.execute(text(query), params)
    
    return [
        HumanitarianServiceDetail(
            id=row[0],
            name=row[1],
            service_type=row[2],
            organization=row[3],
            status=row[4],
            region_id=row[5],
            capacity=row[6],
            last_verified=row[7],
            source=row[8],
            latitude=row[9],
            longitude=row[10]
        )
        for row in result.fetchall()
    ]


@router.post("/", response_model=HumanitarianServiceDetail)
def create_service(
    service: HumanitarianServiceCreate,
    db: Session = Depends(get_db)
):
    """Create a new humanitarian service"""
    db_service = HumanitarianService(
        name=service.name,
        service_type=service.service_type.value,
        organization=service.organization,
        region_id=service.region_id,
        location=f"POINT({service.longitude} {service.latitude})",
        capacity=service.capacity,
        status=service.status.value,
        source='manual'
    )
    
    db.add(db_service)
    db.commit()
    db.refresh(db_service)
    
    return HumanitarianServiceDetail(
        id=db_service.id,
        name=db_service.name,
        service_type=db_service.service_type,
        organization=db_service.organization,
        status=db_service.status,
        region_id=db_service.region_id,
        capacity=db_service.capacity,
        latitude=service.latitude,
        longitude=service.longitude,
        source=db_service.source
    )


@router.get("/summary", response_model=List[ServiceSummary])
def get_service_summary(
    country: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Get summary of humanitarian services by type"""
    query = """
        SELECT 
            hs.service_type,
            COUNT(*) as total,
            SUM(CASE WHEN hs.status = 'active' THEN 1 ELSE 0 END) as active,
            SUM(CASE WHEN hs.status = 'inactive' THEN 1 ELSE 0 END) as inactive,
            SUM(CASE WHEN hs.status = 'destroyed' THEN 1 ELSE 0 END) as destroyed
        FROM humanitarian_services hs
        LEFT JOIN regions r ON hs.region_id = r.region_id
        WHERE 1=1
    """
    params = {}
    
    if country:
        query += " AND r.country = :country"
        params['country'] = country
    
    query += " GROUP BY hs.service_type ORDER BY total DESC"
    
    result = db.execute(text(query), params)
    
    return [
        ServiceSummary(
            service_type=row[0],
            total=row[1],
            active=row[2],
            inactive=row[3],
            destroyed=row[4]
        )
        for row in result.fetchall()
    ]


@router.get("/types")
def get_service_types(db: Session = Depends(get_db)):
    """Get list of available service types"""
    result = db.execute(
        text("SELECT DISTINCT service_type FROM humanitarian_services ORDER BY service_type")
    )
    return [row[0] for row in result.fetchall()]


@router.get("/nearby")
def get_nearby_services(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    radius_km: float = Query(50, ge=1, le=500),
    service_type: Optional[ServiceType] = None,
    limit: int = Query(20, le=100),
    db: Session = Depends(get_db)
):
    """Get services within radius of a point"""
    query = """
        SELECT 
            hs.id, hs.name, hs.service_type, hs.organization, hs.status,
            hs.capacity,
            ST_Y(hs.location) as latitude, ST_X(hs.location) as longitude,
            ST_Distance(
                hs.location::geography,
                ST_SetSRID(ST_Point(:longitude, :latitude), 4326)::geography
            ) / 1000 as distance_km
        FROM humanitarian_services hs
        WHERE ST_DWithin(
            hs.location::geography,
            ST_SetSRID(ST_Point(:longitude, :latitude), 4326)::geography,
            :radius_meters
        )
    """
    params = {
        'latitude': latitude,
        'longitude': longitude,
        'radius_meters': radius_km * 1000
    }
    
    if service_type:
        query += " AND hs.service_type = :service_type"
        params['service_type'] = service_type.value
    
    query += " ORDER BY distance_km LIMIT :limit"
    params['limit'] = limit
    
    result = db.execute(text(query), params)
    
    return [
        {
            'id': row[0],
            'name': row[1],
            'service_type': row[2],
            'organization': row[3],
            'status': row[4],
            'capacity': row[5],
            'latitude': row[6],
            'longitude': row[7],
            'distance_km': round(row[8], 2)
        }
        for row in result.fetchall()
    ]


@router.get("/{service_id}", response_model=HumanitarianServiceDetail)
def get_service(service_id: int, db: Session = Depends(get_db)):
    """Get a specific service by ID"""
    result = db.execute(
        text("""
            SELECT 
                id, name, service_type, organization, status,
                region_id, capacity, last_verified, source,
                ST_Y(location) as latitude, ST_X(location) as longitude
            FROM humanitarian_services
            WHERE id = :service_id
        """),
        {'service_id': service_id}
    ).fetchone()
    
    if not result:
        raise HTTPException(status_code=404, detail="Service not found")
    
    return HumanitarianServiceDetail(
        id=result[0],
        name=result[1],
        service_type=result[2],
        organization=result[3],
        status=result[4],
        region_id=result[5],
        capacity=result[6],
        last_verified=result[7],
        source=result[8],
        latitude=result[9],
        longitude=result[10]
    )


@router.put("/{service_id}/status")
def update_service_status(
    service_id: int,
    status: ServiceStatus,
    db: Session = Depends(get_db)
):
    """Update service status"""
    service = db.query(HumanitarianService).filter(
        HumanitarianService.id == service_id
    ).first()
    
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")
    
    service.status = status.value
    db.commit()
    
    return {"success": True, "new_status": status.value}
