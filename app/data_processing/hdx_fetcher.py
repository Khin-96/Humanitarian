"""
HDX Data Fetcher
Fetches humanitarian service data from the Humanitarian Data Exchange (HDX).
"""
import requests
import pandas as pd
from typing import Optional, Dict, List
from sqlalchemy.orm import Session
from sqlalchemy import text
import logging
import os

from app.models import HumanitarianService, Region, DataImport
from app.database import SessionLocal
from app.config import get_settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

settings = get_settings()


class HDXFetcher:
    """
    Fetches and processes humanitarian service data from HDX.
    Supports health facilities, education, WASH, and food security datasets.
    """

    BASE_URL = "https://data.humdata.org/api/3/action"

    # Common HDX datasets for humanitarian services
    DATASET_MAPPINGS = {
        'health_facilities': {
            'search_terms': ['health facilities', 'hospitals', 'clinics'],
            'service_type': 'health'
        },
        'education': {
            'search_terms': ['schools', 'education facilities'],
            'service_type': 'education'
        },
        'wash': {
            'search_terms': ['water points', 'WASH', 'sanitation'],
            'service_type': 'water'
        },
        'food_security': {
            'search_terms': ['food distribution', 'nutrition', 'food security'],
            'service_type': 'food'
        },
        'idp_camps': {
            'search_terms': ['IDP camps', 'refugee camps', 'displacement'],
            'service_type': 'shelter'
        }
    }

    def __init__(self, db: Optional[Session] = None):
        self.db = db or SessionLocal()
        self._owns_session = db is None
        self.api_key = settings.hdx_api_key

    def __del__(self):
        if self._owns_session and hasattr(self, 'db'):
            self.db.close()

    def search_datasets(self, query: str, country: Optional[str] = None, rows: int = 10) -> List[Dict]:
        """Search HDX for datasets matching query"""
        params = {
            'q': query,
            'rows': rows
        }

        if country:
            params['fq'] = f'groups:{country.lower()}'

        try:
            response = requests.get(
                f"{self.BASE_URL}/package_search",
                params=params,
                headers={'Authorization': self.api_key} if self.api_key else {}
            )
            response.raise_for_status()
            data = response.json()

            if data.get('success'):
                return data['result']['results']
            return []

        except requests.RequestException as e:
            logger.error(f"HDX API error: {e}")
            return []

    def get_dataset_resources(self, dataset_id: str) -> List[Dict]:
        """Get downloadable resources for a dataset"""
        try:
            response = requests.get(
                f"{self.BASE_URL}/package_show",
                params={'id': dataset_id},
                headers={'Authorization': self.api_key} if self.api_key else {}
            )
            response.raise_for_status()
            data = response.json()

            if data.get('success'):
                return data['result'].get('resources', [])
            return []

        except requests.RequestException as e:
            logger.error(f"HDX API error: {e}")
            return []

    def download_resource(self, resource_url: str, save_path: str) -> bool:
        """Download a resource file"""
        try:
            response = requests.get(resource_url, stream=True)
            response.raise_for_status()

            os.makedirs(os.path.dirname(save_path), exist_ok=True)

            with open(save_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)

            logger.info(f"Downloaded resource to {save_path}")
            return True

        except requests.RequestException as e:
            logger.error(f"Download error: {e}")
            return False

    def process_health_facilities(self, file_path: str, country: str) -> int:
        """Process health facilities CSV/Excel file"""
        logger.info(f"Processing health facilities from {file_path}")

        # Try different file formats
        try:
            if file_path.endswith('.csv'):
                df = pd.read_csv(file_path)
            else:
                df = pd.read_excel(file_path)
        except Exception as e:
            logger.error(f"Error reading file: {e}")
            return 0

        # Common column mappings for health facility data
        column_mappings = {
            'name': ['name', 'facility_name', 'health_facility_name', 'hf_name'],
            'latitude': ['latitude', 'lat', 'y', 'coord_y'],
            'longitude': ['longitude', 'lon', 'long', 'x', 'coord_x'],
            'type': ['type', 'facility_type', 'hf_type', 'category'],
            'organization': ['organization', 'org', 'operator', 'owner'],
            'capacity': ['capacity', 'beds', 'num_beds'],
            'status': ['status', 'operational_status', 'is_operational']
        }

        # Normalize column names
        df.columns = df.columns.str.lower().str.strip()

        # Map columns
        mapped_df = pd.DataFrame()
        for target, sources in column_mappings.items():
            for source in sources:
                if source in df.columns:
                    mapped_df[target] = df[source]
                    break

        if 'name' not in mapped_df.columns or 'latitude' not in mapped_df.columns:
            logger.error("Required columns (name, latitude, longitude) not found")
            return 0

        # Clean coordinates
        mapped_df['latitude'] = pd.to_numeric(mapped_df['latitude'], errors='coerce')
        mapped_df['longitude'] = pd.to_numeric(mapped_df['longitude'], errors='coerce')
        mapped_df = mapped_df.dropna(subset=['latitude', 'longitude'])

        # Import to database
        imported = 0
        for _, row in mapped_df.iterrows():
            try:
                # Find matching region
                region = self._find_region(row['latitude'], row['longitude'])

                service = HumanitarianService(
                    name=str(row.get('name', 'Unknown')),
                    service_type='health',
                    organization=str(row.get('organization', '')) if pd.notna(row.get('organization')) else None,
                    region_id=region.region_id if region else None,
                    location=f"POINT({row['longitude']} {row['latitude']})",
                    capacity=int(row['capacity']) if pd.notna(row.get('capacity')) else None,
                    status='active',
                    source='HDX'
                )
                self.db.add(service)
                imported += 1

                if imported % 100 == 0:
                    self.db.commit()

            except Exception as e:
                logger.error(f"Error importing facility: {e}")
                continue

        self.db.commit()
        logger.info(f"Imported {imported} health facilities")
        return imported

    def _find_region(self, lat: float, lon: float) -> Optional[Region]:
        """Find region containing the point"""
        # First try boundary match
        result = self.db.execute(
            text("""
                SELECT region_id FROM regions 
                WHERE ST_Contains(boundary, ST_SetSRID(ST_Point(:lon, :lat), 4326))
                LIMIT 1
            """),
            {'lat': lat, 'lon': lon}
        )
        row = result.fetchone()
        if row:
            return self.db.query(Region).filter(Region.region_id == row[0]).first()

        # Fallback to nearest centroid
        result = self.db.execute(
            text("""
                SELECT region_id FROM regions 
                WHERE centroid IS NOT NULL
                ORDER BY ST_Distance(centroid, ST_SetSRID(ST_Point(:lon, :lat), 4326))
                LIMIT 1
            """),
            {'lat': lat, 'lon': lon}
        )
        row = result.fetchone()
        if row:
            return self.db.query(Region).filter(Region.region_id == row[0]).first()

        return None

    def import_from_csv(self, file_path: str, service_type: str, country: str) -> Dict:
        """Generic CSV import for humanitarian services"""
        logger.info(f"Importing {service_type} services from {file_path}")

        if service_type == 'health':
            imported = self.process_health_facilities(file_path, country)
        else:
            # Generic processing
            imported = self._generic_import(file_path, service_type)

        # Log import
        data_import = DataImport(
            source='HDX',
            file_name=file_path,
            records_imported=imported,
            status='completed'
        )
        self.db.add(data_import)
        self.db.commit()

        return {
            'file': file_path,
            'service_type': service_type,
            'records_imported': imported
        }

    def _generic_import(self, file_path: str, service_type: str) -> int:
        """Generic import for various service types"""
        try:
            if file_path.endswith('.csv'):
                df = pd.read_csv(file_path)
            else:
                df = pd.read_excel(file_path)
        except Exception as e:
            logger.error(f"Error reading file: {e}")
            return 0

        df.columns = df.columns.str.lower().str.strip()

        # Find coordinate columns
        lat_col = next((c for c in df.columns if 'lat' in c), None)
        lon_col = next((c for c in df.columns if 'lon' in c or 'lng' in c), None)
        name_col = next((c for c in df.columns if 'name' in c), df.columns[0])

        if not lat_col or not lon_col:
            logger.error("Could not find coordinate columns")
            return 0

        imported = 0
        for _, row in df.iterrows():
            try:
                lat = pd.to_numeric(row[lat_col], errors='coerce')
                lon = pd.to_numeric(row[lon_col], errors='coerce')

                if pd.isna(lat) or pd.isna(lon):
                    continue

                region = self._find_region(lat, lon)

                service = HumanitarianService(
                    name=str(row[name_col])[:255],
                    service_type=service_type,
                    region_id=region.region_id if region else None,
                    location=f"POINT({lon} {lat})",
                    status='active',
                    source='HDX'
                )
                self.db.add(service)
                imported += 1

            except Exception as e:
                continue

        self.db.commit()
        return imported

    def get_service_summary(self) -> Dict:
        """Get summary of imported humanitarian services"""
        result = self.db.execute(
            text("""
                SELECT service_type, status, COUNT(*) 
                FROM humanitarian_services 
                GROUP BY service_type, status
            """)
        )

        summary = {}
        for row in result.fetchall():
            service_type = row[0]
            if service_type not in summary:
                summary[service_type] = {'total': 0, 'by_status': {}}
            summary[service_type]['by_status'][row[1]] = row[2]
            summary[service_type]['total'] += row[2]

        return summary
