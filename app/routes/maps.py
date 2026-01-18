"""
Map Generation API Routes
Generates Folium maps for embedding or download
"""
from fastapi import APIRouter, Depends, Query, Response
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from sqlalchemy import text
from typing import Optional, List
import folium
from folium import plugins
import json

from app.database import get_db
from app.schemas import TimePeriod, RiskLevel, ServiceType

router = APIRouter(prefix="/maps", tags=["maps"])

# Color schemes
RISK_COLORS = {
    'critical': '#dc2626',  # red-600
    'high': '#ea580c',      # orange-600
    'medium': '#ca8a04',    # yellow-600
    'low': '#16a34a'        # green-600
}

SERVICE_COLORS = {
    'health': '#3b82f6',    # blue-500
    'education': '#8b5cf6', # violet-500
    'water': '#06b6d4',     # cyan-500
    'food': '#f59e0b',      # amber-500
    'shelter': '#6b7280'    # gray-500
}

EVENT_COLORS = {
    'Battles': '#dc2626',
    'Violence against civilians': '#9333ea',
    'Explosions/Remote violence': '#f97316',
    'Riots': '#eab308',
    'Protests': '#22c55e',
    'Strategic developments': '#6b7280'
}


@router.get("/vulnerability", response_class=HTMLResponse)
def get_vulnerability_map(
    time_period: TimePeriod = TimePeriod.LAST_90_DAYS,
    countries: Optional[str] = None,
    risk_levels: Optional[str] = None,
    center_lat: float = Query(5.0, ge=-90, le=90),
    center_lon: float = Query(20.0, ge=-180, le=180),
    zoom: int = Query(4, ge=1, le=18),
    db: Session = Depends(get_db)
):
    """Generate vulnerability choropleth map"""
    # Build query
    query = """
        SELECT DISTINCT ON (vs.region_id)
            vs.region_id, r.name, r.country,
            ST_Y(r.centroid) as latitude, ST_X(r.centroid) as longitude,
            vs.vulnerability_score, vs.risk_level,
            vs.total_events, vs.total_fatalities
        FROM vulnerability_scores vs
        JOIN regions r ON vs.region_id = r.region_id
        WHERE vs.time_period = :time_period
            AND r.centroid IS NOT NULL
    """
    params = {'time_period': time_period.value}
    
    if countries:
        country_list = [c.strip() for c in countries.split(',')]
        query += " AND r.country = ANY(:countries)"
        params['countries'] = country_list
    
    if risk_levels:
        level_list = [l.strip() for l in risk_levels.split(',')]
        query += " AND vs.risk_level = ANY(:risk_levels)"
        params['risk_levels'] = level_list
    
    query += " ORDER BY vs.region_id, vs.calculation_date DESC"
    
    result = db.execute(text(query), params)
    data = result.fetchall()
    
    # Create map
    m = folium.Map(
        location=[center_lat, center_lon],
        zoom_start=zoom,
        tiles='cartodbpositron'
    )
    
    # Add vulnerability markers
    for row in data:
        region_id, name, country, lat, lon, score, risk, events, fatalities = row
        
        if lat is None or lon is None:
            continue
        
        color = RISK_COLORS.get(risk, '#6b7280')
        
        # Scale radius by score
        radius = max(5, min(20, (score or 0) / 5))
        
        popup_html = f"""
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
        
        folium.CircleMarker(
            location=[lat, lon],
            radius=radius,
            color=color,
            fill=True,
            fill_color=color,
            fill_opacity=0.6,
            popup=folium.Popup(popup_html, max_width=300),
            tooltip=f"{name}: {score:.1f}"
        ).add_to(m)
    
    # Add legend
    legend_html = _create_legend(RISK_COLORS, "Risk Level")
    m.get_root().html.add_child(folium.Element(legend_html))
    
    return m._repr_html_()


@router.get("/services", response_class=HTMLResponse)
def get_services_map(
    service_types: Optional[str] = None,
    country: Optional[str] = None,
    center_lat: float = Query(5.0, ge=-90, le=90),
    center_lon: float = Query(20.0, ge=-180, le=180),
    zoom: int = Query(4, ge=1, le=18),
    db: Session = Depends(get_db)
):
    """Generate humanitarian services map"""
    query = """
        SELECT 
            hs.id, hs.name, hs.service_type, hs.organization, hs.status,
            hs.capacity,
            ST_Y(hs.location) as latitude, ST_X(hs.location) as longitude,
            r.name as region_name, r.country
        FROM humanitarian_services hs
        LEFT JOIN regions r ON hs.region_id = r.region_id
        WHERE hs.location IS NOT NULL
    """
    params = {}
    
    if service_types:
        type_list = [t.strip() for t in service_types.split(',')]
        query += " AND hs.service_type = ANY(:types)"
        params['types'] = type_list
    
    if country:
        query += " AND r.country = :country"
        params['country'] = country
    
    result = db.execute(text(query), params)
    data = result.fetchall()
    
    # Create map
    m = folium.Map(
        location=[center_lat, center_lon],
        zoom_start=zoom,
        tiles='cartodbpositron'
    )
    
    # Create marker clusters by service type
    clusters = {}
    for stype in SERVICE_COLORS.keys():
        clusters[stype] = plugins.MarkerCluster(name=stype.title())
    
    for row in data:
        sid, name, stype, org, status, capacity, lat, lon, region, country = row
        
        if lat is None or lon is None:
            continue
        
        color = SERVICE_COLORS.get(stype, '#6b7280')
        icon = _get_service_icon(stype)
        
        popup_html = f"""
        <div style="font-family: sans-serif; min-width: 180px;">
            <h4 style="margin: 0 0 8px 0;">{name}</h4>
            <p style="margin: 0; color: #666;">{stype.title()} Service</p>
            <hr style="margin: 8px 0;">
            <p><strong>Organization:</strong> {org or 'N/A'}</p>
            <p><strong>Status:</strong> {status}</p>
            <p><strong>Capacity:</strong> {capacity or 'N/A'}</p>
            <p><strong>Region:</strong> {region or 'N/A'}</p>
        </div>
        """
        
        marker = folium.Marker(
            location=[lat, lon],
            popup=folium.Popup(popup_html, max_width=250),
            tooltip=name,
            icon=folium.Icon(color=_folium_color(color), icon=icon, prefix='fa')
        )
        
        if stype in clusters:
            marker.add_to(clusters[stype])
        else:
            marker.add_to(m)
    
    # Add clusters to map
    for cluster in clusters.values():
        cluster.add_to(m)
    
    # Add layer control
    folium.LayerControl().add_to(m)
    
    return m._repr_html_()


@router.get("/conflicts", response_class=HTMLResponse)
def get_conflicts_map(
    days: int = Query(90, ge=1, le=365),
    event_types: Optional[str] = None,
    country: Optional[str] = None,
    center_lat: float = Query(5.0, ge=-90, le=90),
    center_lon: float = Query(20.0, ge=-180, le=180),
    zoom: int = Query(4, ge=1, le=18),
    db: Session = Depends(get_db)
):
    """Generate conflict events heat map"""
    from datetime import date, timedelta
    cutoff = date.today() - timedelta(days=days)
    
    query = """
        SELECT 
            ce.event_type, ce.event_count, ce.fatalities,
            ST_Y(ce.location) as latitude, ST_X(ce.location) as longitude,
            r.name, r.country, ce.event_date
        FROM conflict_events ce
        JOIN regions r ON ce.region_id = r.region_id
        WHERE ce.event_date >= :cutoff
            AND ce.location IS NOT NULL
    """
    params = {'cutoff': cutoff}
    
    if event_types:
        type_list = [t.strip() for t in event_types.split(',')]
        query += " AND ce.event_type = ANY(:types)"
        params['types'] = type_list
    
    if country:
        query += " AND r.country = :country"
        params['country'] = country
    
    result = db.execute(text(query), params)
    data = result.fetchall()
    
    # Create map
    m = folium.Map(
        location=[center_lat, center_lon],
        zoom_start=zoom,
        tiles='cartodbdark_matter'
    )
    
    # Prepare heat map data
    heat_data = []
    for row in data:
        etype, events, fatalities, lat, lon, region, country, edate = row
        if lat and lon:
            # Weight by fatalities
            weight = max(1, fatalities) if fatalities else 1
            heat_data.append([lat, lon, weight])
    
    # Add heat map layer
    if heat_data:
        plugins.HeatMap(
            heat_data,
            min_opacity=0.3,
            radius=15,
            blur=10,
            gradient={0.2: 'blue', 0.4: 'lime', 0.6: 'yellow', 0.8: 'orange', 1: 'red'}
        ).add_to(m)
    
    # Add markers for high-fatality events
    for row in data:
        etype, events, fatalities, lat, lon, region, country, edate = row
        if lat and lon and fatalities and fatalities >= 10:
            color = EVENT_COLORS.get(etype, '#dc2626')
            
            popup_html = f"""
            <div style="font-family: sans-serif;">
                <h4 style="margin: 0 0 8px 0;">{etype}</h4>
                <p><strong>Date:</strong> {edate}</p>
                <p><strong>Location:</strong> {region}, {country}</p>
                <p><strong>Events:</strong> {events}</p>
                <p style="color: #dc2626;"><strong>Fatalities:</strong> {fatalities}</p>
            </div>
            """
            
            folium.CircleMarker(
                location=[lat, lon],
                radius=min(20, 5 + fatalities / 5),
                color=color,
                fill=True,
                fill_opacity=0.7,
                popup=folium.Popup(popup_html, max_width=250)
            ).add_to(m)
    
    return m._repr_html_()


@router.get("/combined", response_class=HTMLResponse)
def get_combined_map(
    time_period: TimePeriod = TimePeriod.LAST_90_DAYS,
    show_vulnerability: bool = True,
    show_services: bool = True,
    show_conflicts: bool = True,
    country: Optional[str] = None,
    center_lat: float = Query(5.0, ge=-90, le=90),
    center_lon: float = Query(20.0, ge=-180, le=180),
    zoom: int = Query(4, ge=1, le=18),
    db: Session = Depends(get_db)
):
    """Generate combined map with all layers"""
    m = folium.Map(
        location=[center_lat, center_lon],
        zoom_start=zoom,
        tiles='cartodbpositron'
    )
    
    # Add tile layer options
    folium.TileLayer('cartodbdark_matter', name='Dark').add_to(m)
    folium.TileLayer('openstreetmap', name='OpenStreetMap').add_to(m)
    
    country_filter = "AND r.country = :country" if country else ""
    base_params = {'country': country} if country else {}
    
    # Vulnerability layer
    if show_vulnerability:
        vuln_group = folium.FeatureGroup(name='Vulnerability')
        
        result = db.execute(
            text(f"""
                SELECT DISTINCT ON (vs.region_id)
                    r.name, ST_Y(r.centroid), ST_X(r.centroid),
                    vs.vulnerability_score, vs.risk_level
                FROM vulnerability_scores vs
                JOIN regions r ON vs.region_id = r.region_id
                WHERE vs.time_period = :time_period
                    AND r.centroid IS NOT NULL
                    {country_filter}
                ORDER BY vs.region_id, vs.calculation_date DESC
            """),
            {**base_params, 'time_period': time_period.value}
        )
        
        for row in result.fetchall():
            name, lat, lon, score, risk = row
            if lat and lon:
                color = RISK_COLORS.get(risk, '#6b7280')
                folium.CircleMarker(
                    location=[lat, lon],
                    radius=max(5, min(15, (score or 0) / 7)),
                    color=color,
                    fill=True,
                    fill_opacity=0.5,
                    tooltip=f"{name}: {score:.1f}"
                ).add_to(vuln_group)
        
        vuln_group.add_to(m)
    
    # Services layer
    if show_services:
        services_group = folium.FeatureGroup(name='Humanitarian Services')
        
        result = db.execute(
            text(f"""
                SELECT 
                    hs.name, hs.service_type,
                    ST_Y(hs.location), ST_X(hs.location)
                FROM humanitarian_services hs
                LEFT JOIN regions r ON hs.region_id = r.region_id
                WHERE hs.status = 'active'
                    AND hs.location IS NOT NULL
                    {country_filter.replace('r.country', 'COALESCE(r.country, hs.name)')}
            """),
            base_params
        )
        
        for row in result.fetchall():
            name, stype, lat, lon = row
            if lat and lon:
                color = SERVICE_COLORS.get(stype, '#6b7280')
                folium.CircleMarker(
                    location=[lat, lon],
                    radius=4,
                    color=color,
                    fill=True,
                    fill_opacity=0.8,
                    tooltip=f"{name} ({stype})"
                ).add_to(services_group)
        
        services_group.add_to(m)
    
    # Conflicts layer (heat map)
    if show_conflicts:
        from datetime import date, timedelta
        days = {'last_30_days': 30, 'last_90_days': 90, 'last_year': 365}.get(time_period.value, 90)
        cutoff = date.today() - timedelta(days=days)
        
        result = db.execute(
            text(f"""
                SELECT 
                    ST_Y(ce.location), ST_X(ce.location), ce.fatalities
                FROM conflict_events ce
                JOIN regions r ON ce.region_id = r.region_id
                WHERE ce.event_date >= :cutoff
                    AND ce.location IS NOT NULL
                    {country_filter}
            """),
            {**base_params, 'cutoff': cutoff}
        )
        
        heat_data = [
            [row[0], row[1], max(1, row[2] or 1)]
            for row in result.fetchall()
            if row[0] and row[1]
        ]
        
        if heat_data:
            plugins.HeatMap(
                heat_data,
                name='Conflict Intensity',
                min_opacity=0.2,
                radius=12,
                blur=8
            ).add_to(m)
    
    # Add layer control
    folium.LayerControl().add_to(m)
    
    # Add fullscreen
    plugins.Fullscreen().add_to(m)
    
    return m._repr_html_()


def _create_legend(colors: dict, title: str) -> str:
    """Create HTML legend for map"""
    items = ''.join([
        f'<li><span style="background-color: {color}; width: 12px; height: 12px; display: inline-block; margin-right: 8px; border-radius: 2px;"></span>{label.title()}</li>'
        for label, color in colors.items()
    ])
    
    return f'''
    <div style="position: fixed; bottom: 50px; left: 50px; background: white; padding: 10px 15px; border-radius: 5px; box-shadow: 0 2px 6px rgba(0,0,0,0.3); z-index: 1000; font-family: sans-serif; font-size: 12px;">
        <h4 style="margin: 0 0 10px 0; font-size: 13px;">{title}</h4>
        <ul style="list-style: none; padding: 0; margin: 0;">{items}</ul>
    </div>
    '''


def _get_service_icon(service_type: str) -> str:
    """Get Font Awesome icon for service type"""
    icons = {
        'health': 'plus-square',
        'education': 'graduation-cap',
        'water': 'tint',
        'food': 'utensils',
        'shelter': 'home'
    }
    return icons.get(service_type, 'map-marker')


def _folium_color(hex_color: str) -> str:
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
