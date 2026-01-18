"""
ACLED Data Processor
Handles importing and processing ACLED conflict data from CSV files.
"""
import pandas as pd
import geopandas as gpd
from shapely.geometry import Point
from datetime import datetime
from typing import Optional, Dict, List, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import text
import logging

from app.models import Region, ConflictEvent, DataImport
from app.database import SessionLocal

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ACLEDProcessor:
    """Processes ACLED aggregated conflict data"""

    EXPECTED_COLUMNS = [
        'WEEK', 'REGION', 'COUNTRY', 'ADMIN1', 'EVENT_TYPE',
        'SUB_EVENT_TYPE', 'EVENTS', 'FATALITIES', 'DISORDER_TYPE',
        'ID', 'CENTROID_LATITUDE', 'CENTROID_LONGITUDE'
    ]

    EVENT_TYPE_MAPPING = {
        'Battles': 'battles',
        'Explosions/Remote violence': 'explosions_remote_violence',
        'Violence against civilians': 'violence_against_civilians',
        'Riots': 'riots',
        'Protests': 'protests',
        'Strategic developments': 'strategic_developments'
    }

    def __init__(self, db: Optional[Session] = None):
        self.db = db or SessionLocal()
        self._owns_session = db is None

    def __del__(self):
        if self._owns_session and hasattr(self, 'db'):
            self.db.close()

    def load_csv(self, file_path: str) -> pd.DataFrame:
        """Load and validate ACLED CSV file"""
        logger.info(f"Loading ACLED data from {file_path}")

        df = pd.read_csv(file_path)

        # Validate columns
        missing_cols = set(self.EXPECTED_COLUMNS) - set(df.columns)
        if missing_cols:
            # Try with different case
            df.columns = df.columns.str.upper()
            missing_cols = set(self.EXPECTED_COLUMNS) - set(df.columns)
            if missing_cols:
                logger.warning(f"Missing columns: {missing_cols}")

        logger.info(f"Loaded {len(df)} rows with columns: {df.columns.tolist()}")
        return df

    def parse_date(self, date_str: str) -> Tuple[datetime, datetime]:
        """Parse ACLED date format (DD-Month-YYYY) and return event_date and week_start"""
        try:
            event_date = datetime.strptime(date_str, '%d-%B-%Y')
            # Week start is the date itself in this aggregated format
            week_start = event_date
            return event_date, week_start
        except ValueError as e:
            logger.error(f"Date parsing error for '{date_str}': {e}")
            raise

    def process_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """Clean and transform the dataframe"""
        logger.info("Processing dataframe...")

        # Standardize column names
        df.columns = df.columns.str.upper()

        # Parse dates
        df['EVENT_DATE'], df['WEEK_START'] = zip(*df['WEEK'].apply(self.parse_date))

        # Clean numeric columns
        df['EVENTS'] = pd.to_numeric(df['EVENTS'], errors='coerce').fillna(0).astype(int)
        df['FATALITIES'] = pd.to_numeric(df['FATALITIES'], errors='coerce').fillna(0).astype(int)
        df['CENTROID_LATITUDE'] = pd.to_numeric(df['CENTROID_LATITUDE'], errors='coerce')
        df['CENTROID_LONGITUDE'] = pd.to_numeric(df['CENTROID_LONGITUDE'], errors='coerce')
        df['ID'] = pd.to_numeric(df['ID'], errors='coerce').fillna(0).astype(int)

        # Remove rows with invalid coordinates
        df = df.dropna(subset=['CENTROID_LATITUDE', 'CENTROID_LONGITUDE'])

        logger.info(f"Processed {len(df)} valid rows")
        return df

    def extract_regions(self, df: pd.DataFrame) -> pd.DataFrame:
        """Extract unique regions from the data"""
        regions = df.groupby(['ID', 'ADMIN1', 'COUNTRY', 'REGION']).agg({
            'CENTROID_LATITUDE': 'first',
            'CENTROID_LONGITUDE': 'first'
        }).reset_index()

        regions.columns = ['region_id', 'name', 'country', 'macro_region', 'latitude', 'longitude']
        logger.info(f"Extracted {len(regions)} unique regions")
        return regions

    def import_regions(self, regions_df: pd.DataFrame) -> int:
        """Import regions to database"""
        imported = 0

        for _, row in regions_df.iterrows():
            try:
                # Check if region exists
                existing = self.db.query(Region).filter(
                    Region.region_id == row['region_id']
                ).first()

                if existing:
                    # Update centroid if needed
                    continue

                # Create new region
                region = Region(
                    region_id=int(row['region_id']),
                    name=row['name'],
                    country=row['country'],
                    macro_region=row['macro_region'],
                    centroid=f"POINT({row['longitude']} {row['latitude']})"
                )
                self.db.add(region)
                imported += 1

            except Exception as e:
                logger.error(f"Error importing region {row['name']}: {e}")
                continue

        self.db.commit()
        logger.info(f"Imported {imported} new regions")
        return imported

    def import_events(self, df: pd.DataFrame) -> Tuple[int, int]:
        """Import conflict events to database"""
        imported = 0
        failed = 0

        for _, row in df.iterrows():
            try:
                event = ConflictEvent(
                    region_id=int(row['ID']),
                    event_date=row['EVENT_DATE'],
                    week_start=row['WEEK_START'],
                    event_type=row['EVENT_TYPE'],
                    sub_event_type=row.get('SUB_EVENT_TYPE'),
                    disorder_type=row.get('DISORDER_TYPE'),
                    event_count=int(row['EVENTS']),
                    fatalities=int(row['FATALITIES']),
                    location=f"POINT({row['CENTROID_LONGITUDE']} {row['CENTROID_LATITUDE']})",
                    source='ACLED'
                )
                self.db.add(event)
                imported += 1

                # Batch commit every 1000 records
                if imported % 1000 == 0:
                    self.db.commit()
                    logger.info(f"Imported {imported} events...")

            except Exception as e:
                logger.error(f"Error importing event: {e}")
                failed += 1
                continue

        self.db.commit()
        logger.info(f"Imported {imported} events, {failed} failed")
        return imported, failed

    def process_file(self, file_path: str) -> Dict:
        """Main entry point - process entire ACLED file"""
        logger.info(f"Starting ACLED import from {file_path}")

        # Load and process data
        df = self.load_csv(file_path)
        df = self.process_dataframe(df)

        # Extract and import regions first
        regions_df = self.extract_regions(df)
        regions_imported = self.import_regions(regions_df)

        # Import events
        events_imported, events_failed = self.import_events(df)

        # Log import
        data_import = DataImport(
            source='ACLED',
            file_name=file_path,
            records_imported=events_imported,
            records_failed=events_failed,
            status='completed' if events_failed == 0 else 'completed_with_errors'
        )
        self.db.add(data_import)
        self.db.commit()

        result = {
            'regions_imported': regions_imported,
            'events_imported': events_imported,
            'events_failed': events_failed,
            'total_rows_processed': len(df)
        }

        logger.info(f"Import complete: {result}")
        return result

    def get_summary_stats(self) -> Dict:
        """Get summary statistics from imported data"""
        stats = {}

        # Total events
        stats['total_events'] = self.db.query(ConflictEvent).count()

        # Total fatalities
        result = self.db.execute(
            text("SELECT COALESCE(SUM(fatalities), 0) FROM conflict_events")
        )
        stats['total_fatalities'] = result.scalar()

        # Events by type
        result = self.db.execute(
            text("""
                SELECT event_type, COUNT(*) as count, SUM(fatalities) as fatalities
                FROM conflict_events
                GROUP BY event_type
                ORDER BY count DESC
            """)
        )
        stats['by_event_type'] = [
            {'type': row[0], 'count': row[1], 'fatalities': row[2]}
            for row in result.fetchall()
        ]

        # Events by country
        result = self.db.execute(
            text("""
                SELECT r.country, COUNT(*) as count, SUM(ce.fatalities) as fatalities
                FROM conflict_events ce
                JOIN regions r ON ce.region_id = r.region_id
                GROUP BY r.country
                ORDER BY count DESC
                LIMIT 20
            """)
        )
        stats['by_country'] = [
            {'country': row[0], 'count': row[1], 'fatalities': row[2]}
            for row in result.fetchall()
        ]

        # Date range
        result = self.db.execute(
            text("SELECT MIN(event_date), MAX(event_date) FROM conflict_events")
        )
        row = result.fetchone()
        stats['date_range'] = {
            'start': row[0].isoformat() if row[0] else None,
            'end': row[1].isoformat() if row[1] else None
        }

        return stats
