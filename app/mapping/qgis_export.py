"""
QGIS Export Utilities
Exports data in formats compatible with QGIS for advanced geospatial analysis.
"""
import geopandas as gpd
import pandas as pd
from shapely.geometry import Point
from typing import Optional, List, Dict
from datetime import datetime
import os
import json


class QGISExporter:
    """
    Exports humanitarian mapping data to QGIS-compatible formats.
    Supports GeoPackage, Shapefile, GeoJSON, and CSV.
    """
    
    CRS = "EPSG:4326"  # WGS84
    
    def __init__(self, output_dir: str = "./exports"):
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)
    
    def export_vulnerability(
            self,
            data: pd.DataFrame,
            lat_col: str = 'latitude',
            lon_col: str = 'longitude',
            format: str = 'gpkg',
            filename: str = 'vulnerability_scores'
    ) -> str:
        """
        Export vulnerability scores as geospatial data.
        
        Args:
            data: DataFrame with vulnerability data
            lat_col: Name of latitude column
            lon_col: Name of longitude column
            format: Output format ('gpkg', 'shp', 'geojson', 'csv')
            filename: Output filename (without extension)
        
        Returns:
            Path to exported file
        """
        # Create GeoDataFrame
        geometry = [
            Point(lon, lat) if pd.notna(lat) and pd.notna(lon) else None
            for lat, lon in zip(data[lat_col], data[lon_col])
        ]
        
        gdf = gpd.GeoDataFrame(data, geometry=geometry, crs=self.CRS)
        gdf = gdf.dropna(subset=['geometry'])
        
        # Add styling attributes for QGIS
        gdf['marker_size'] = gdf['vulnerability_score'].apply(
            lambda x: max(5, min(20, (x or 0) / 5))
        )
        
        gdf['marker_color'] = gdf['risk_level'].map({
            'critical': '#dc2626',
            'high': '#ea580c',
            'medium': '#ca8a04',
            'low': '#16a34a'
        }).fillna('#6b7280')
        
        return self._save_geodataframe(gdf, filename, format)
    
    def export_conflicts(
            self,
            data: pd.DataFrame,
            lat_col: str = 'latitude',
            lon_col: str = 'longitude',
            format: str = 'gpkg',
            filename: str = 'conflict_events'
    ) -> str:
        """Export conflict events as geospatial data"""
        geometry = [
            Point(lon, lat) if pd.notna(lat) and pd.notna(lon) else None
            for lat, lon in zip(data[lat_col], data[lon_col])
        ]
        
        gdf = gpd.GeoDataFrame(data, geometry=geometry, crs=self.CRS)
        gdf = gdf.dropna(subset=['geometry'])
        
        # Add QGIS styling
        event_colors = {
            'Battles': '#dc2626',
            'Violence against civilians': '#9333ea',
            'Explosions/Remote violence': '#f97316',
            'Riots': '#eab308',
            'Protests': '#22c55e',
            'Strategic developments': '#6b7280'
        }
        
        gdf['marker_color'] = gdf['event_type'].map(event_colors).fillna('#dc2626')
        gdf['marker_size'] = gdf['fatalities'].apply(
            lambda x: min(20, 5 + (x or 0) / 5)
        )
        
        return self._save_geodataframe(gdf, filename, format)
    
    def export_services(
            self,
            data: pd.DataFrame,
            lat_col: str = 'latitude',
            lon_col: str = 'longitude',
            format: str = 'gpkg',
            filename: str = 'humanitarian_services'
    ) -> str:
        """Export humanitarian services as geospatial data"""
        geometry = [
            Point(lon, lat) if pd.notna(lat) and pd.notna(lon) else None
            for lat, lon in zip(data[lat_col], data[lon_col])
        ]
        
        gdf = gpd.GeoDataFrame(data, geometry=geometry, crs=self.CRS)
        gdf = gdf.dropna(subset=['geometry'])
        
        # Add QGIS styling
        service_colors = {
            'health': '#3b82f6',
            'education': '#8b5cf6',
            'water': '#06b6d4',
            'food': '#f59e0b',
            'shelter': '#6b7280'
        }
        
        gdf['marker_color'] = gdf['service_type'].map(service_colors).fillna('#6b7280')
        
        return self._save_geodataframe(gdf, filename, format)
    
    def export_regions(
            self,
            data: pd.DataFrame,
            lat_col: str = 'latitude',
            lon_col: str = 'longitude',
            format: str = 'gpkg',
            filename: str = 'regions',
            include_boundaries: bool = False,
            boundary_col: Optional[str] = None
    ) -> str:
        """Export region data with optional boundaries"""
        if include_boundaries and boundary_col and boundary_col in data.columns:
            # Use boundary polygons if available
            from shapely import wkt
            geometry = data[boundary_col].apply(
                lambda x: wkt.loads(x) if pd.notna(x) else None
            )
        else:
            # Use centroids
            geometry = [
                Point(lon, lat) if pd.notna(lat) and pd.notna(lon) else None
                for lat, lon in zip(data[lat_col], data[lon_col])
            ]
        
        gdf = gpd.GeoDataFrame(data, geometry=geometry, crs=self.CRS)
        gdf = gdf.dropna(subset=['geometry'])
        
        return self._save_geodataframe(gdf, filename, format)
    
    def create_qgis_style(
            self,
            layer_type: str,
            output_path: Optional[str] = None
    ) -> str:
        """
        Generate QGIS style file (QML) for consistent styling.
        
        Args:
            layer_type: Type of layer ('vulnerability', 'conflicts', 'services')
            output_path: Path to save QML file
        
        Returns:
            QML content as string
        """
        styles = {
            'vulnerability': self._vulnerability_qml(),
            'conflicts': self._conflicts_qml(),
            'services': self._services_qml()
        }
        
        qml = styles.get(layer_type, styles['vulnerability'])
        
        if output_path:
            with open(output_path, 'w') as f:
                f.write(qml)
        
        return qml
    
    def create_qgis_project(
            self,
            layers: Dict[str, str],
            project_name: str = 'humanitarian_mapping'
    ) -> str:
        """
        Create a basic QGIS project file (.qgs) referencing exported layers.
        
        Args:
            layers: Dict of layer_name: file_path
            project_name: Name for the project
        
        Returns:
            Path to the created project file
        """
        # Generate basic project XML
        project_path = os.path.join(self.output_dir, f"{project_name}.qgs")
        
        layer_entries = ""
        for name, path in layers.items():
            abs_path = os.path.abspath(path)
            layer_entries += f"""
            <maplayer>
                <layername>{name}</layername>
                <datasource>{abs_path}</datasource>
                <provider>ogr</provider>
            </maplayer>
            """
        
        project_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<qgis projectname="{project_name}" version="3.28">
    <title>{project_name}</title>
    <projectCrs>
        <spatialrefsys>
            <authid>EPSG:4326</authid>
        </spatialrefsys>
    </projectCrs>
    <projectlayers>
        {layer_entries}
    </projectlayers>
</qgis>
"""
        
        with open(project_path, 'w') as f:
            f.write(project_xml)
        
        return project_path
    
    def export_all(
            self,
            vulnerability_df: Optional[pd.DataFrame] = None,
            conflicts_df: Optional[pd.DataFrame] = None,
            services_df: Optional[pd.DataFrame] = None,
            regions_df: Optional[pd.DataFrame] = None,
            format: str = 'gpkg',
            create_project: bool = True
    ) -> Dict[str, str]:
        """
        Export all data layers and optionally create QGIS project.
        
        Returns:
            Dict of layer names to file paths
        """
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        layers = {}
        
        if vulnerability_df is not None and len(vulnerability_df) > 0:
            path = self.export_vulnerability(
                vulnerability_df,
                format=format,
                filename=f'vulnerability_{timestamp}'
            )
            layers['Vulnerability Scores'] = path
        
        if conflicts_df is not None and len(conflicts_df) > 0:
            path = self.export_conflicts(
                conflicts_df,
                format=format,
                filename=f'conflicts_{timestamp}'
            )
            layers['Conflict Events'] = path
        
        if services_df is not None and len(services_df) > 0:
            path = self.export_services(
                services_df,
                format=format,
                filename=f'services_{timestamp}'
            )
            layers['Humanitarian Services'] = path
        
        if regions_df is not None and len(regions_df) > 0:
            path = self.export_regions(
                regions_df,
                format=format,
                filename=f'regions_{timestamp}'
            )
            layers['Regions'] = path
        
        if create_project and layers:
            project_path = self.create_qgis_project(
                layers,
                project_name=f'humanitarian_mapping_{timestamp}'
            )
            layers['_project'] = project_path
        
        return layers
    
    def _save_geodataframe(
            self,
            gdf: gpd.GeoDataFrame,
            filename: str,
            format: str
    ) -> str:
        """Save GeoDataFrame in specified format"""
        extensions = {
            'gpkg': '.gpkg',
            'shp': '.shp',
            'geojson': '.geojson',
            'csv': '.csv'
        }
        
        ext = extensions.get(format, '.gpkg')
        filepath = os.path.join(self.output_dir, f"{filename}{ext}")
        
        if format == 'csv':
            # For CSV, drop geometry and add lat/lon columns
            df = gdf.copy()
            df['longitude'] = df.geometry.x
            df['latitude'] = df.geometry.y
            df = df.drop(columns=['geometry'])
            df.to_csv(filepath, index=False)
        elif format == 'geojson':
            gdf.to_file(filepath, driver='GeoJSON')
        elif format == 'shp':
            gdf.to_file(filepath, driver='ESRI Shapefile')
        else:  # gpkg
            gdf.to_file(filepath, driver='GPKG')
        
        return filepath
    
    def _vulnerability_qml(self) -> str:
        """Generate QML style for vulnerability layer"""
        return """<?xml version="1.0" encoding="UTF-8"?>
<qgis>
    <renderer-v2 type="categorizedSymbol" attr="risk_level">
        <categories>
            <category symbol="0" value="critical" label="Critical"/>
            <category symbol="1" value="high" label="High"/>
            <category symbol="2" value="medium" label="Medium"/>
            <category symbol="3" value="low" label="Low"/>
        </categories>
        <symbols>
            <symbol type="marker" name="0"><layer class="SimpleMarker"><prop k="color" v="220,38,38,255"/></layer></symbol>
            <symbol type="marker" name="1"><layer class="SimpleMarker"><prop k="color" v="234,88,12,255"/></layer></symbol>
            <symbol type="marker" name="2"><layer class="SimpleMarker"><prop k="color" v="202,138,4,255"/></layer></symbol>
            <symbol type="marker" name="3"><layer class="SimpleMarker"><prop k="color" v="22,163,74,255"/></layer></symbol>
        </symbols>
    </renderer-v2>
</qgis>"""
    
    def _conflicts_qml(self) -> str:
        """Generate QML style for conflicts layer"""
        return """<?xml version="1.0" encoding="UTF-8"?>
<qgis>
    <renderer-v2 type="categorizedSymbol" attr="event_type">
        <categories>
            <category symbol="0" value="Battles" label="Battles"/>
            <category symbol="1" value="Violence against civilians" label="Violence against civilians"/>
            <category symbol="2" value="Explosions/Remote violence" label="Explosions"/>
            <category symbol="3" value="Riots" label="Riots"/>
            <category symbol="4" value="Protests" label="Protests"/>
        </categories>
        <symbols>
            <symbol type="marker" name="0"><layer class="SimpleMarker"><prop k="color" v="220,38,38,255"/></layer></symbol>
            <symbol type="marker" name="1"><layer class="SimpleMarker"><prop k="color" v="147,51,234,255"/></layer></symbol>
            <symbol type="marker" name="2"><layer class="SimpleMarker"><prop k="color" v="249,115,22,255"/></layer></symbol>
            <symbol type="marker" name="3"><layer class="SimpleMarker"><prop k="color" v="234,179,8,255"/></layer></symbol>
            <symbol type="marker" name="4"><layer class="SimpleMarker"><prop k="color" v="34,197,94,255"/></layer></symbol>
        </symbols>
    </renderer-v2>
</qgis>"""
    
    def _services_qml(self) -> str:
        """Generate QML style for services layer"""
        return """<?xml version="1.0" encoding="UTF-8"?>
<qgis>
    <renderer-v2 type="categorizedSymbol" attr="service_type">
        <categories>
            <category symbol="0" value="health" label="Health"/>
            <category symbol="1" value="education" label="Education"/>
            <category symbol="2" value="water" label="Water"/>
            <category symbol="3" value="food" label="Food"/>
            <category symbol="4" value="shelter" label="Shelter"/>
        </categories>
        <symbols>
            <symbol type="marker" name="0"><layer class="SimpleMarker"><prop k="color" v="59,130,246,255"/></layer></symbol>
            <symbol type="marker" name="1"><layer class="SimpleMarker"><prop k="color" v="139,92,246,255"/></layer></symbol>
            <symbol type="marker" name="2"><layer class="SimpleMarker"><prop k="color" v="6,182,212,255"/></layer></symbol>
            <symbol type="marker" name="3"><layer class="SimpleMarker"><prop k="color" v="245,158,11,255"/></layer></symbol>
            <symbol type="marker" name="4"><layer class="SimpleMarker"><prop k="color" v="107,114,128,255"/></layer></symbol>
        </symbols>
    </renderer-v2>
</qgis>"""
