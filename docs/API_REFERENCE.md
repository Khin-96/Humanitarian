# API Reference

This document provides detailed documentation for all API endpoints in the HumanitarianGIS platform.

## Base URL

```
http://localhost:8000
```

## Authentication

Currently, the API does not require authentication. For production deployments, implement API key or OAuth2 authentication.

## Response Format

All responses are returned in JSON format with the following structure:

**Success Response:**
```json
{
  "data": [...],
  "meta": {
    "total": 100,
    "page": 1,
    "per_page": 20
  }
}
```

**Error Response:**
```json
{
  "detail": "Error message",
  "status_code": 400
}
```

---

## Health Check

### GET /health

Check API and database connectivity status.

**Response:**
```json
{
  "status": "healthy",
  "database": "connected",
  "version": "1.0.0"
}
```

---

## Regions

### GET /api/regions

Retrieve a list of administrative regions.

**Query Parameters:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| country | string | null | Filter by country name |
| macro_region | string | null | Filter by macro region |
| min_vulnerability | float | null | Minimum vulnerability score |
| limit | integer | 100 | Maximum records to return |
| offset | integer | 0 | Number of records to skip |

**Example Request:**
```bash
curl "http://localhost:8000/api/regions?country=Nigeria&limit=10"
```

**Response:**
```json
[
  {
    "id": 1,
    "name": "Borno",
    "country": "Nigeria",
    "macro_region": "Western Africa",
    "centroid_lat": 11.5,
    "centroid_lon": 13.0,
    "total_events": 1245,
    "total_fatalities": 3567,
    "vulnerability_score": 0.92
  }
]
```

### GET /api/regions/{id}

Retrieve details for a specific region.

**Path Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| id | integer | Region ID |

**Response:**
```json
{
  "id": 1,
  "name": "Borno",
  "country": "Nigeria",
  "macro_region": "Western Africa",
  "centroid_lat": 11.5,
  "centroid_lon": 13.0,
  "total_events": 1245,
  "total_fatalities": 3567,
  "vulnerability_score": 0.92,
  "geometry": {
    "type": "Polygon",
    "coordinates": [...]
  }
}
```

### GET /api/regions/countries

Retrieve a list of all countries in the database.

**Response:**
```json
["Algeria", "Angola", "Benin", "Botswana", ...]
```

### GET /api/regions/macro-regions

Retrieve a list of all macro regions.

**Response:**
```json
["Northern Africa", "Western Africa", "Eastern Africa", "Central Africa", "Southern Africa"]
```

---

## Conflicts

### GET /api/conflicts

Retrieve conflict events.

**Query Parameters:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| region_id | integer | null | Filter by region ID |
| country | string | null | Filter by country |
| event_type | string | null | Filter by event type |
| start_date | date | null | Start date (YYYY-MM-DD) |
| end_date | date | null | End date (YYYY-MM-DD) |
| limit | integer | 100 | Maximum records |
| offset | integer | 0 | Records to skip |

**Example Request:**
```bash
curl "http://localhost:8000/api/conflicts?country=Nigeria&event_type=Battles&limit=50"
```

**Response:**
```json
[
  {
    "id": 1,
    "region_id": 1,
    "week_date": "2024-01-01",
    "event_type": "Battles",
    "sub_event_type": "Armed clash",
    "events_count": 5,
    "fatalities": 12,
    "disorder_type": "Political violence"
  }
]
```

### GET /api/conflicts/timeseries

Get aggregated time-series data for conflict trends.

**Query Parameters:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| country | string | null | Filter by country |
| region_id | integer | null | Filter by region |
| months | integer | 12 | Number of months to include |

**Response:**
```json
[
  {
    "week": "2024-01-01",
    "events": 45,
    "fatalities": 78
  },
  {
    "week": "2024-01-08",
    "events": 52,
    "fatalities": 91
  }
]
```

### GET /api/conflicts/event-types

Get breakdown of events by type.

**Query Parameters:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| country | string | null | Filter by country |
| region_id | integer | null | Filter by region |

**Response:**
```json
[
  {
    "event_type": "Battles",
    "count": 1245,
    "percentage": 35.2
  },
  {
    "event_type": "Violence against civilians",
    "count": 876,
    "percentage": 24.8
  }
]
```

---

## Humanitarian Services

### GET /api/services

Retrieve humanitarian service locations.

**Query Parameters:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| service_type | string | null | Filter by service type |
| country | string | null | Filter by country |
| status | string | null | Filter by status |
| limit | integer | 100 | Maximum records |
| offset | integer | 0 | Records to skip |

**Service Types:**
- health_facility
- refugee_camp
- food_distribution
- water_point
- shelter
- education
- protection

**Response:**
```json
[
  {
    "id": 1,
    "name": "Maiduguri General Hospital",
    "service_type": "health_facility",
    "latitude": 11.8333,
    "longitude": 13.1500,
    "capacity": 500,
    "status": "operational",
    "country": "Nigeria",
    "region_name": "Borno"
  }
]
```

### GET /api/services/types

Get list of available service types.

**Response:**
```json
["health_facility", "refugee_camp", "food_distribution", "water_point", "shelter", "education", "protection"]
```

### GET /api/services/nearby

Find services near a specific location.

**Query Parameters:**

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| lat | float | Yes | Latitude |
| lon | float | Yes | Longitude |
| radius_km | float | No | Search radius in km (default: 50) |

**Example Request:**
```bash
curl "http://localhost:8000/api/services/nearby?lat=11.8&lon=13.1&radius_km=100"
```

**Response:**
```json
[
  {
    "id": 1,
    "name": "Maiduguri General Hospital",
    "service_type": "health_facility",
    "latitude": 11.8333,
    "longitude": 13.1500,
    "distance_km": 12.5,
    "status": "operational"
  }
]
```

---

## Vulnerability

### GET /api/vulnerability

Retrieve vulnerability scores for all regions.

**Query Parameters:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| country | string | null | Filter by country |
| min_score | float | null | Minimum vulnerability score |
| risk_level | string | null | Filter by risk level |
| limit | integer | 100 | Maximum records |

**Risk Levels:** critical, high, medium, low, minimal

**Response:**
```json
[
  {
    "region_id": 1,
    "region_name": "Borno",
    "country": "Nigeria",
    "composite_score": 0.92,
    "conflict_intensity": 0.95,
    "fatality_rate": 0.88,
    "recency_factor": 0.91,
    "population_exposure": 0.85,
    "service_accessibility": 0.75,
    "risk_level": "critical",
    "calculated_at": "2024-01-15T10:30:00Z"
  }
]
```

### GET /api/vulnerability/region/{region_id}

Get vulnerability details for a specific region.

**Response:**
```json
{
  "region_id": 1,
  "region_name": "Borno",
  "country": "Nigeria",
  "composite_score": 0.92,
  "components": {
    "conflict_intensity": {
      "value": 0.95,
      "weight": 0.25,
      "contribution": 0.2375
    },
    "fatality_rate": {
      "value": 0.88,
      "weight": 0.30,
      "contribution": 0.264
    },
    "recency_factor": {
      "value": 0.91,
      "weight": 0.20,
      "contribution": 0.182
    },
    "population_exposure": {
      "value": 0.85,
      "weight": 0.15,
      "contribution": 0.1275
    },
    "service_accessibility": {
      "value": 0.75,
      "weight": 0.10,
      "contribution": 0.075
    }
  },
  "risk_level": "critical",
  "trend": "increasing",
  "calculated_at": "2024-01-15T10:30:00Z"
}
```

### POST /api/vulnerability/recalculate

Recalculate vulnerability scores with custom weights.

**Request Body:**
```json
{
  "conflict_weight": 0.30,
  "fatality_weight": 0.25,
  "recency_weight": 0.20,
  "population_weight": 0.15,
  "service_weight": 0.10
}
```

**Note:** Weights must sum to 1.0

**Response:**
```json
{
  "message": "Vulnerability scores recalculated",
  "regions_updated": 847,
  "calculation_time_ms": 1234
}
```

---

## Maps

### GET /api/maps/generate

Generate an interactive Folium map.

**Query Parameters:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| map_type | string | combined | Map type (conflicts, services, vulnerability, combined) |
| country | string | null | Filter by country |
| show_services | boolean | true | Show service markers |
| show_conflicts | boolean | true | Show conflict events |

**Response:**
Returns HTML content for the interactive map.

### GET /api/maps/embed

Get embeddable map iframe code.

**Response:**
```json
{
  "iframe": "<iframe src='...' width='100%' height='600'></iframe>",
  "url": "http://localhost:8000/api/maps/render/abc123"
}
```

---

## Data Import

### POST /api/import/acled

Import ACLED conflict data from CSV file.

**Request:**
- Content-Type: multipart/form-data
- File field: `file`

**Example Request:**
```bash
curl -X POST -F "file=@africa_data.csv" \
  http://localhost:8000/api/import/acled
```

**Response:**
```json
{
  "message": "Import successful",
  "records_imported": 15234,
  "records_updated": 0,
  "records_skipped": 12,
  "errors": []
}
```

### POST /api/import/services

Import humanitarian services data.

**Request:**
- Content-Type: multipart/form-data
- File field: `file`

**Response:**
```json
{
  "message": "Import successful",
  "records_imported": 456,
  "records_updated": 23,
  "records_skipped": 5
}
```

---

## Export

### GET /api/export/geojson

Export data as GeoJSON.

**Query Parameters:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| type | string | regions | Data type (regions, services, conflicts) |
| country | string | null | Filter by country |

**Response:**
Returns GeoJSON FeatureCollection as file download.

### GET /api/export/qgis

Export QGIS project file.

**Response:**
Returns .qgz file as download.

### GET /api/export/csv

Export data as CSV.

**Query Parameters:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| type | string | conflicts | Data type |
| country | string | null | Filter by country |

**Response:**
Returns CSV file as download.

---

## Dashboard

### GET /api/dashboard/stats

Get aggregate statistics for the dashboard.

**Response:**
```json
{
  "total_regions": 847,
  "total_events": 24563,
  "total_fatalities": 12847,
  "total_services": 1234,
  "high_risk_regions": 42,
  "countries_covered": 54,
  "date_range": {
    "start": "2020-01-01",
    "end": "2024-01-15"
  }
}
```

---

## Error Codes

| Status Code | Description |
|-------------|-------------|
| 200 | Success |
| 201 | Created |
| 400 | Bad Request - Invalid parameters |
| 404 | Not Found - Resource does not exist |
| 422 | Validation Error - Invalid data format |
| 500 | Internal Server Error |

---

## Rate Limiting

The API currently does not implement rate limiting. For production, consider implementing:
- 100 requests per minute for general endpoints
- 10 requests per minute for data import/export endpoints

---

## Changelog

### v1.0.0
- Initial API release
- Core endpoints for regions, conflicts, services
- Vulnerability calculation
- Map generation
- Data import/export
