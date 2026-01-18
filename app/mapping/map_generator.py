"""
Standalone Folium Map Generator
Can be used independently of FastAPI for QGIS integration or batch processing.
"""
import folium
from folium import plugins
from typing import Optional, List, Dict, Tuple
from datetime import datetime
import pandas as pd
import geopandas as gpd
import json
import os


class HumanitarianMapGenerator:
    """
    Generates interactive Folium maps for humanitarian conflict analysis.
    Can work with DataFrames directly or connect to the database.
    """
    
    # Default map settings
    DEFAULT_CENTER = [5.0, 20.0]  # Central Africa
    DEFAULT_ZOOM = 4
    
    # Color schemes
    RISK_COLORS = {
        'critical': '#dc2626',
        'high': '#ea580c',
        'medium': '#ca8a04',
        'low': '#16a34a'
    }
    
    SERVICE_COLORS = {
        'health': '#3b82f6',
        'education': '#8b5cf6',
        'water': '#06b6d4',
        'food': '#f59e0b',
        'shelter': '#6b7280'
    }
    
    EVENT_COLORS = {
        'Battles': '#dc2626',
        'Violence against civilians': '#9333ea',
        'Explosions/Remote violence': '#f97316',
        'Riots': '#eab308',
        'Protests': '#22c55e',
        'Strategic developments': '#6b7280'
    }
    
    def __init__(self):
        self.map = None
        self.layers = {}
    
    def create_base_map(
            self,
            center: Optional[List[float]] = None,
            zoom: int = None,
            tiles: str = 'cartodbpositron'
    ) -> folium.Map:
        """Create base map with specified settings"""
        self.map = folium.Map(
            location=center or self.DEFAULT_CENTER,
            zoom_start=zoom or self.DEFAULT_ZOOM,
            tiles=tiles
        )
        
        # Add alternative tile layers
        folium.TileLayer('cartodbdark_matter', name='Dark').add_to(self.map)
        folium.TileLayer('openstreetmap', name='OpenStreetMap').add_to(self.map)
        folium.TileLayer(
            tiles='https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
            attr='Esri',
            name='Satellite'
        ).add_to(self.map)
        
        return self.map
    
    def add_vulnerability_layer(
            self,
            data: pd.DataFrame,
            lat_col: str = 'latitude',
            lon_col: str = 'longitude',
            score_col: str = 'vulnerability_score',
            risk_col: str = 'risk_level',
            name_col: str = 'name',
            show_labels: bool = False
    ) -> folium.FeatureGroup:
        """
        Add vulnerability score markers to map.
        
        Args:
            data: DataFrame with vulnerability data
            lat_col: Name of latitude column
            lon_col: Name of longitude column
            score_col: Name of vulnerability score column
            risk_col: Name of risk level column
            name_col: Name of region name column
        """
        if self.map is None:
            self.create_base_map()
        
        layer = folium.FeatureGroup(name='Vulnerability Scores')
        
        for _, row in data.iterrows():
            lat = row.get(lat_col)
            lon = row.get(lon_col)
            
            if pd.isna(lat) or pd.isna(lon):
                continue
            
            score = row.get(score_col, 0) or 0
            risk = row.get(risk_col, 'low')
            name = row.get(name_col, 'Unknown')
            country = row.get('country', '')
            events = row.get('total_events', 0)
            fatalities = row.get('total_fatalities', 0)
            
            color = self.RISK_COLORS.get(risk, '#6b7280')
            radius = max(5, min(20, score / 5))
            
            popup_html = self._create_vulnerability_popup(
                name, country, score, risk, events, fatalities, color
            )
            
            marker = folium.CircleMarker(
                location=[lat, lon],
                radius=radius,
                color=color,
                fill=True,
                fill_color=color,
                fill_opacity=0.6,
                popup=folium.Popup(popup_html, max_width=300),
                tooltip=f"{name}: {score:.1f}"
            )
            marker.add_to(layer)
            
            if show_labels:
                folium.Marker(
                    location=[lat, lon],
                    icon=folium.DivIcon(
                        html=f'<div style="font-size: 10px; color: {color}; font-weight: bold;">{name}</div>'
                    )
                ).add_to(layer)
        
        layer.add_to(self.map)
        self.layers['vulnerability'] = layer
        return layer
    
    def add_conflict_heatmap(
            self,
            data: pd.DataFrame,
            lat_col: str = 'latitude',
            lon_col: str = 'longitude',
            weight_col: str = 'fatalities',
            gradient: Optional[Dict] = None
    ) -> plugins.HeatMap:
        """Add conflict intensity heat map layer"""
        if self.map is None:
            self.create_base_map()
        
        heat_data = []
        for _, row in data.iterrows():
            lat = row.get(lat_col)
            lon = row.get(lon_col)
            
            if pd.isna(lat) or pd.isna(lon):
                continue
            
            weight = max(1, row.get(weight_col, 1) or 1)
            heat_data.append([lat, lon, weight])
        
        if not heat_data:
            return None
        
        default_gradient = {
            0.2: 'blue',
            0.4: 'lime',
            0.6: 'yellow',
            0.8: 'orange',
            1: 'red'
        }
        
        heatmap = plugins.HeatMap(
            heat_data,
            name='Conflict Intensity',
            min_opacity=0.3,
            radius=15,
            blur=10,
            gradient=gradient or default_gradient
        )
        heatmap.add_to(self.map)
        self.layers['heatmap'] = heatmap
        return heatmap
    
    def add_conflict_markers(
            self,
            data: pd.DataFrame,
            lat_col: str = 'latitude',
            lon_col: str = 'longitude',
            event_type_col: str = 'event_type',
            fatalities_col: str = 'fatalities',
            min_fatalities: int = 0
    ) -> folium.FeatureGroup:
        """Add individual conflict event markers"""
        if self.map is None:
            self.create_base_map()
        
        layer = folium.FeatureGroup(name='Conflict Events')
        
        for _, row in data.iterrows():
            lat = row.get(lat_col)
            lon = row.get(lon_col)
            fatalities = row.get(fatalities_col, 0) or 0
            
            if pd.isna(lat) or pd.isna(lon):
                continue
            
            if fatalities < min_fatalities:
                continue
            
            event_type = row.get(event_type_col, 'Unknown')
            color = self.EVENT_COLORS.get(event_type, '#dc2626')
            
            popup_html = f"""
            <div style="font-family: sans-serif;">
                <h4 style="margin: 0 0 8px 0; color: {color};">{event_type}</h4>
                <p><strong>Date:</strong> {row.get('event_date', 'N/A')}</p>
                <p><strong>Location:</strong> {row.get('region_name', '')} {row.get('country', '')}</p>
                <p><strong>Events:</strong> {row.get('event_count', 1)}</p>
                <p style="color: #dc2626;"><strong>Fatalities:</strong> {fatalities}</p>
            </div>
            """
            
            radius = min(20, 5 + fatalities / 5)
            
            folium.CircleMarker(
                location=[lat, lon],
                radius=radius,
                color=color,
                fill=True,
                fill_opacity=0.7,
                popup=folium.Popup(popup_html, max_width=250),
                tooltip=f"{event_type}: {fatalities} fatalities"
            ).add_to(layer)
        
        layer.add_to(self.map)
        self.layers['conflicts'] = layer
        return layer
    
    def add_services_layer(
            self,
            data: pd.DataFrame,
            lat_col: str = 'latitude',
            lon_col: str = 'longitude',
            type_col: str = 'service_type',
            name_col: str = 'name',
            cluster: bool = True
    ) -> folium.FeatureGroup:
        """Add humanitarian services markers"""
        if self.map is None:
            self.create_base_map()
        
        if cluster:
            layer = plugins.MarkerCluster(name='Humanitarian Services')
        else:
            layer = folium.FeatureGroup(name='Humanitarian Services')
        
        for _, row in data.iterrows():
            lat = row.get(lat_col)
            lon = row.get(lon_col)
            
            if pd.isna(lat) or pd.isna(lon):
                continue
            
            service_type = row.get(type_col, 'health')
            name = row.get(name_col, 'Unknown')
            
            color = self.SERVICE_COLORS.get(service_type, '#6b7280')
            icon = self._get_service_icon(service_type)
            
            popup_html = f"""
            <div style="font-family: sans-serif; min-width: 180px;">
                <h4 style="margin: 0 0 8px 0;">{name}</h4>
                <p style="margin: 0; color: #666;">{service_type.title()} Service</p>
                <hr style="margin: 8px 0;">
                <p><strong>Organization:</strong> {row.get('organization', 'N/A')}</p>
                <p><strong>Status:</strong> {row.get('status', 'active')}</p>
                <p><strong>Capacity:</strong> {row.get('capacity', 'N/A')}</p>
            </div>
            """
            
            folium.Marker(
                location=[lat, lon],
                popup=folium.Popup(popup_html, max_width=250),
                tooltip=name,
                icon=folium.Icon(
                    color=self._folium_color(color),
                    icon=icon,
                    prefix='fa'
                )
            ).add_to(layer)
        
        layer.add_to(self.map)
        self.layers['services'] = layer
        return layer
    
    def add_choropleth(
            self,
            geojson_data: Dict,
            data: pd.DataFrame,
            key_on: str,
            columns: List[str],
            fill_color: str = 'YlOrRd',
            legend_name: str = 'Value'
    ):
        """Add choropleth layer from GeoJSON"""
        if self.map is None:
            self.create_base_map()
        
        folium.Choropleth(
            geo_data=geojson_data,
            data=data,
            columns=columns,
            key_on=key_on,
            fill_color=fill_color,
            fill_opacity=0.7,
            line_opacity=0.2,
            legend_name=legend_name
        ).add_to(self.map)
    
    def add_legend(
            self,
            colors: Dict[str, str],
            title: str,
            position: str = 'bottomleft'
    ):
        """Add custom legend to map"""
        if self.map is None:
            return
        
        items = ''.join([
            f'<li><span style="background-color: {color}; width: 12px; height: 12px; display: inline-block; margin-right: 8px; border-radius: 2px;"></span>{label.title()}</li>'
            for label, color in colors.items()
        ])
        
        positions = {
            'bottomleft': 'bottom: 50px; left: 50px;',
            'bottomright': 'bottom: 50px; right: 50px;',
            'topleft': 'top: 80px; left: 50px;',
            'topright': 'top: 80px; right: 50px;'
        }
        
        legend_html = f'''
        <div style="position: fixed; {positions.get(position, positions['bottomleft'])} 
                    background: white; padding: 10px 15px; border-radius: 5px; 
                    box-shadow: 0 2px 6px rgba(0,0,0,0.3); z-index: 1000; 
                    font-family: sans-serif; font-size: 12px;">
            <h4 style="margin: 0 0 10px 0; font-size: 13px;">{title}</h4>
            <ul style="list-style: none; padding: 0; margin: 0;">{items}</ul>
        </div>
        '''
        
        self.map.get_root().html.add_child(folium.Element(legend_html))
    
    def add_controls(
            self,
            fullscreen: bool = True,
            locate: bool = True,
            measure: bool = True,
            draw: bool = False
    ):
        """Add map controls"""
        if self.map is None:
            return
        
        if fullscreen:
            plugins.Fullscreen().add_to(self.map)
        
        if locate:
            plugins.LocateControl().add_to(self.map)
        
        if measure:
            plugins.MeasureControl(position='topleft').add_to(self.map)
        
        if draw:
            plugins.Draw().add_to(self.map)
        
        # Always add layer control
        folium.LayerControl().add_to(self.map)
    
    def add_minimap(self, position: str = 'bottomright'):
        """Add mini map for navigation"""
        if self.map is None:
            return
        
        plugins.MiniMap(position=position).add_to(self.map)
    
    def save(self, filepath: str):
        """Save map to HTML file"""
        if self.map is None:
            raise ValueError("No map created. Call create_base_map() first.")
        
        os.makedirs(os.path.dirname(filepath) if os.path.dirname(filepath) else '.', exist_ok=True)
        self.map.save(filepath)
        return filepath
    
    def to_html(self) -> str:
        """Get map as HTML string"""
        if self.map is None:
            raise ValueError("No map created. Call create_base_map() first.")
        return self.map._repr_html_()
    
    def _create_vulnerability_popup(
            self,
            name: str,
            country: str,
            score: float,
            risk: str,
            events: int,
            fatalities: int,
            color: str
    ) -> str:
        """Create HTML popup for vulnerability marker"""
        return f"""
        <div style="font-family: sans-serif; min-width: 200px;">
            <h4 style="margin: 0 0 8px 0;">{name}</h4>
            <p style="margin: 0; color: #666;">{country}</p>
            <hr style="margin: 8px 0;">
            <p><strong>Vulnerability Score:</strong> {score:.1f}</p>
            <p><strong>Risk Level:</strong> <span style="color: {color}; font-weight: bold;">{risk.upper()}</span></p>
            <p><strong>Events:</strong> {events}</p>
            <p><strong>Fatalities:</strong> {fatalities}</p>
        </div>
        """
    
    def _get_service_icon(self, service_type: str) -> str:
        """Get Font Awesome icon name for service type"""
        icons = {
            'health': 'plus-square',
            'education': 'graduation-cap',
            'water': 'tint',
            'food': 'utensils',
            'shelter': 'home'
        }
        return icons.get(service_type, 'map-marker')
    
    def _folium_color(self, hex_color: str) -> str:
        """Map hex colors to Folium color names"""
        color_map = {
            '#3b82f6': 'blue',
            '#8b5cf6': 'purple',
            '#06b6d4': 'lightblue',
            '#f59e0b': 'orange',
            '#6b7280': 'gray',
            '#dc2626': 'red',
            '#16a34a': 'green'
        }
        return color_map.get(hex_color, 'blue')


def create_quick_map(
        vulnerability_df: Optional[pd.DataFrame] = None,
        conflicts_df: Optional[pd.DataFrame] = None,
        services_df: Optional[pd.DataFrame] = None,
        center: Optional[List[float]] = None,
        zoom: int = 4,
        output_path: Optional[str] = None
) -> folium.Map:
    """
    Quick function to create a combined map from DataFrames.
    
    Usage:
        map = create_quick_map(
            vulnerability_df=vuln_data,
            conflicts_df=conflict_data,
            services_df=services_data,
            output_path='output/map.html'
        )
    """
    generator = HumanitarianMapGenerator()
    generator.create_base_map(center=center, zoom=zoom)
    
    if vulnerability_df is not None and len(vulnerability_df) > 0:
        generator.add_vulnerability_layer(vulnerability_df)
        generator.add_legend(generator.RISK_COLORS, 'Risk Level')
    
    if conflicts_df is not None and len(conflicts_df) > 0:
        generator.add_conflict_heatmap(conflicts_df)
        generator.add_conflict_markers(conflicts_df, min_fatalities=10)
    
    if services_df is not None and len(services_df) > 0:
        generator.add_services_layer(services_df)
    
    generator.add_controls()
    generator.add_minimap()
    
    if output_path:
        generator.save(output_path)
    
    return generator.map
