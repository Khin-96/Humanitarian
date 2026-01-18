"""
Data Import API Routes
"""
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, BackgroundTasks
from sqlalchemy.orm import Session
from sqlalchemy import text
from typing import Optional
import os
import tempfile
import shutil

from app.database import get_db
from app.models import DataImport
from app.schemas import DataImportRequest, DataImportResponse, ServiceType
from app.data_processing import ACLEDProcessor, HDXFetcher, VulnerabilityCalculator

router = APIRouter(prefix="/import", tags=["data-import"])


@router.post("/acled", response_model=DataImportResponse)
async def import_acled_data(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    recalculate_vulnerability: bool = Form(True),
    db: Session = Depends(get_db)
):
    """Import ACLED conflict data from uploaded CSV file"""
    if not file.filename.endswith('.csv'):
        raise HTTPException(status_code=400, detail="File must be a CSV")
    
    # Save uploaded file temporarily
    with tempfile.NamedTemporaryFile(delete=False, suffix='.csv') as tmp:
        shutil.copyfileobj(file.file, tmp)
        tmp_path = tmp.name
    
    try:
        # Process the file
        processor = ACLEDProcessor(db)
        result = processor.process_file(tmp_path)
        
        # Optionally recalculate vulnerability scores
        if recalculate_vulnerability:
            def recalculate():
                calc = VulnerabilityCalculator()
                calc.run_calculation()
            
            background_tasks.add_task(recalculate)
        
        return DataImportResponse(
            success=True,
            source="ACLED",
            records_imported=result['events_imported'],
            records_failed=result['events_failed'],
            message=f"Imported {result['events_imported']} events from {result['total_rows_processed']} rows. {result['regions_imported']} new regions added."
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    
    finally:
        # Clean up temp file
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


@router.post("/hdx-services", response_model=DataImportResponse)
async def import_hdx_services(
    file: UploadFile = File(...),
    service_type: ServiceType = Form(...),
    country: str = Form(...),
    db: Session = Depends(get_db)
):
    """Import humanitarian services from uploaded file"""
    # Determine file type
    if file.filename.endswith('.csv'):
        suffix = '.csv'
    elif file.filename.endswith(('.xlsx', '.xls')):
        suffix = '.xlsx'
    else:
        raise HTTPException(status_code=400, detail="File must be CSV or Excel")
    
    # Save uploaded file temporarily
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        shutil.copyfileobj(file.file, tmp)
        tmp_path = tmp.name
    
    try:
        fetcher = HDXFetcher(db)
        result = fetcher.import_from_csv(tmp_path, service_type.value, country)
        
        return DataImportResponse(
            success=True,
            source="HDX",
            records_imported=result['records_imported'],
            message=f"Imported {result['records_imported']} {service_type.value} services for {country}"
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


@router.get("/history")
def get_import_history(
    source: Optional[str] = None,
    limit: int = 20,
    db: Session = Depends(get_db)
):
    """Get history of data imports"""
    query = db.query(DataImport)
    
    if source:
        query = query.filter(DataImport.source == source)
    
    imports = query.order_by(DataImport.import_date.desc()).limit(limit).all()
    
    return [
        {
            'id': imp.id,
            'source': imp.source,
            'file_name': imp.file_name,
            'records_imported': imp.records_imported,
            'records_failed': imp.records_failed,
            'import_date': imp.import_date.isoformat(),
            'status': imp.status,
            'error_message': imp.error_message
        }
        for imp in imports
    ]


@router.get("/stats")
def get_data_stats(db: Session = Depends(get_db)):
    """Get statistics about imported data"""
    stats = {}
    
    # Regions
    stats['regions'] = {
        'total': db.execute(text("SELECT COUNT(*) FROM regions")).scalar(),
        'with_population': db.execute(
            text("SELECT COUNT(*) FROM regions WHERE population IS NOT NULL")
        ).scalar()
    }
    
    # Conflict events
    events_result = db.execute(
        text("""
            SELECT 
                COUNT(*),
                COALESCE(SUM(event_count), 0),
                COALESCE(SUM(fatalities), 0),
                MIN(event_date),
                MAX(event_date)
            FROM conflict_events
        """)
    ).fetchone()
    
    stats['conflict_events'] = {
        'total_records': events_result[0],
        'total_events': events_result[1],
        'total_fatalities': events_result[2],
        'date_range': {
            'start': events_result[3].isoformat() if events_result[3] else None,
            'end': events_result[4].isoformat() if events_result[4] else None
        }
    }
    
    # Humanitarian services
    services_result = db.execute(
        text("""
            SELECT service_type, status, COUNT(*)
            FROM humanitarian_services
            GROUP BY service_type, status
        """)
    )
    
    services = {}
    for row in services_result.fetchall():
        if row[0] not in services:
            services[row[0]] = {'total': 0}
        services[row[0]][row[1]] = row[2]
        services[row[0]]['total'] += row[2]
    
    stats['humanitarian_services'] = services
    
    # Vulnerability scores
    vuln_result = db.execute(
        text("""
            SELECT time_period, COUNT(DISTINCT region_id), MAX(calculation_date)
            FROM vulnerability_scores
            GROUP BY time_period
        """)
    )
    
    stats['vulnerability_scores'] = {
        row[0]: {
            'regions_covered': row[1],
            'last_calculated': row[2].isoformat() if row[2] else None
        }
        for row in vuln_result.fetchall()
    }
    
    return stats


@router.delete("/clear/{source}")
def clear_data(
    source: str,
    confirm: bool = False,
    db: Session = Depends(get_db)
):
    """Clear imported data by source (requires confirmation)"""
    if not confirm:
        raise HTTPException(
            status_code=400,
            detail="Add ?confirm=true to confirm deletion"
        )
    
    if source == 'acled':
        deleted = db.execute(text("DELETE FROM conflict_events WHERE source = 'ACLED'"))
        db.commit()
        return {"deleted": deleted.rowcount, "source": "ACLED conflict events"}
    
    elif source == 'hdx':
        deleted = db.execute(text("DELETE FROM humanitarian_services WHERE source = 'HDX'"))
        db.commit()
        return {"deleted": deleted.rowcount, "source": "HDX services"}
    
    elif source == 'vulnerability':
        deleted = db.execute(text("DELETE FROM vulnerability_scores"))
        db.commit()
        return {"deleted": deleted.rowcount, "source": "Vulnerability scores"}
    
    else:
        raise HTTPException(status_code=400, detail="Unknown source")
