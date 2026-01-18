"""
WorldPop Data Processor
Processes WorldPop population raster data to extract population counts for regions.
"""
import os
import requests
import numpy as np
from typing import Optional, Dict, List, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import text
import logging

from app.models import Region
from app.database import SessionLocal
from app.config import get_settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

settings = get_settings()

# Optional imports for raster processing
try:
    import rasterio
    from rasterio.mask import mask
    from rasterstats import zonal_stats
    import geopandas as gpd
    from shapely import wkt
    RASTER_AVAILABLE = True
except ImportError:
    RASTER_AVAILABLE = False
    logger.warning("Raster libraries not available. Install rasterio and rasterstats for WorldPop support.")


class WorldPopProcessor:
    """
    Processes WorldPop population density rasters to calculate
    population counts for Admin1 regions.
    """

    # WorldPop FTP/API base URLs
    BASE_URL = "https://data.worldpop.org/GIS/Population"
    
    # African countries ISO codes
    AFRICAN_COUNTRIES = [
        'DZA', 'AGO', 'BEN', 'BWA', 'BFA', 'BDI', 'CMR', 'CPV', 'CAF', 'TCD',
        'COM', 'COG', 'COD', 'CIV', 'DJI', 'EGY', 'GNQ', 'ERI', 'SWZ', 'ETH',
        'GAB', 'GMB', 'GHA', 'GIN', 'GNB', 'KEN', 'LSO', 'LBR', 'LBY', 'MDG',
        'MWI', 'MLI', 'MRT', 'MUS', 'MAR', 'MOZ', 'NAM', 'NER', 'NGA', 'RWA',
        'STP', 'SEN', 'SYC', 'SLE', 'SOM', 'ZAF', 'SSD', 'SDN', 'TZA', 'TGO',
        'TUN', 'UGA', 'ZMB', 'ZWE'
    ]

    def __init__(self, db: Optional[Session] = None):
        self.db = db or SessionLocal()
        self._owns_session = db is None
        self.data_path = settings.worldpop_data_path
        os.makedirs(self.data_path, exist_ok=True)

    def __del__(self):
        if self._owns_session and hasattr(self, 'db'):
            self.db.close()

    def get_download_url(self, country_iso: str, year: int = 2020) -> str:
        """Generate WorldPop download URL for a country"""
        # WorldPop URL pattern for UN-adjusted population counts
        return f"{self.BASE_URL}/Global_2000_2020_Constrained/2020/BSGM/{country_iso}/{country_iso.lower()}_ppp_{year}_UNadj_constrained.tif"

    def download_raster(self, country_iso: str, year: int = 2020) -> Optional[str]:
        """Download WorldPop raster for a country"""
        if not RASTER_AVAILABLE:
            logger.error("Raster libraries not available")
            return None

        url = self.get_download_url(country_iso, year)
        filename = f"{country_iso.lower()}_ppp_{year}.tif"
        filepath = os.path.join(self.data_path, filename)

        if os.path.exists(filepath):
            logger.info(f"Raster already exists: {filepath}")
            return filepath

        logger.info(f"Downloading WorldPop raster for {country_iso}...")
        try:
            response = requests.get(url, stream=True, timeout=300)
            response.raise_for_status()

            with open(filepath, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)

            logger.info(f"Downloaded to {filepath}")
            return filepath

        except requests.RequestException as e:
            logger.error(f"Download failed for {country_iso}: {e}")
            return None

    def extract_population_for_region(
            self,
            raster_path: str,
            geometry_wkt: str
    ) -> Optional[int]:
        """Extract population count for a region geometry from raster"""
        if not RASTER_AVAILABLE:
            return None

        try:
            # Parse WKT geometry
            geom = wkt.loads(geometry_wkt)
            
            # Create GeoDataFrame for zonal stats
            gdf = gpd.GeoDataFrame({'geometry': [geom]}, crs='EPSG:4326')

            # Calculate zonal statistics
            stats = zonal_stats(
                gdf,
                raster_path,
                stats=['sum'],
                nodata=-9999
            )

            if stats and stats[0].get('sum'):
                return int(stats[0]['sum'])

            return None

        except Exception as e:
            logger.error(f"Error extracting population: {e}")
            return None

    def process_country(self, country_name: str, country_iso: str, year: int = 2020) -> Dict:
        """Process population data for all regions in a country"""
        if not RASTER_AVAILABLE:
            return {'error': 'Raster libraries not available'}

        # Download raster
        raster_path = self.download_raster(country_iso, year)
        if not raster_path:
            return {'error': f'Could not download raster for {country_iso}'}

        # Get regions for this country
        regions = self.db.query(Region).filter(
            Region.country == country_name
        ).all()

        if not regions:
            return {'error': f'No regions found for {country_name}'}

        logger.info(f"Processing {len(regions)} regions for {country_name}")

        updated = 0
        for region in regions:
            try:
                # Get boundary or create buffer around centroid
                if region.boundary:
                    geom_wkt = self.db.execute(
                        text("SELECT ST_AsText(boundary) FROM regions WHERE id = :id"),
                        {'id': region.id}
                    ).scalar()
                elif region.centroid:
                    # Create 50km buffer around centroid
                    geom_wkt = self.db.execute(
                        text("""
                            SELECT ST_AsText(
                                ST_Buffer(centroid::geography, 50000)::geometry
                            ) FROM regions WHERE id = :id
                        """),
                        {'id': region.id}
                    ).scalar()
                else:
                    continue

                population = self.extract_population_for_region(raster_path, geom_wkt)

                if population:
                    region.population = population
                    region.population_year = year
                    updated += 1

            except Exception as e:
                logger.error(f"Error processing region {region.name}: {e}")
                continue

        self.db.commit()
        logger.info(f"Updated population for {updated} regions")

        return {
            'country': country_name,
            'regions_processed': len(regions),
            'regions_updated': updated,
            'year': year
        }

    def update_from_manual_data(self, data: List[Dict]) -> int:
        """
        Update population from manually provided data.
        Useful when raster processing is not available.
        
        Expected format: [{'region_id': 1, 'population': 1000000, 'year': 2020}, ...]
        """
        updated = 0
        for item in data:
            try:
                region = self.db.query(Region).filter(
                    Region.region_id == item['region_id']
                ).first()

                if region:
                    region.population = item['population']
                    region.population_year = item.get('year', 2020)
                    updated += 1

            except Exception as e:
                logger.error(f"Error updating region {item.get('region_id')}: {e}")
                continue

        self.db.commit()
        return updated

    def get_population_summary(self) -> Dict:
        """Get summary of population data coverage"""
        result = self.db.execute(
            text("""
                SELECT 
                    country,
                    COUNT(*) as total_regions,
                    COUNT(population) as regions_with_population,
                    SUM(population) as total_population
                FROM regions
                GROUP BY country
                ORDER BY total_population DESC NULLS LAST
            """)
        )

        summary = []
        for row in result.fetchall():
            summary.append({
                'country': row[0],
                'total_regions': row[1],
                'regions_with_population': row[2],
                'total_population': row[3],
                'coverage_pct': round(row[2] / row[1] * 100, 1) if row[1] > 0 else 0
            })

        return {
            'by_country': summary,
            'total_countries': len(summary),
            'total_regions': sum(s['total_regions'] for s in summary),
            'total_population': sum(s['total_population'] or 0 for s in summary)
        }
