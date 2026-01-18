# HumanitarianGIS - Conflict Mapping Platform

A comprehensive humanitarian conflict mapping and vulnerability assessment platform for Africa. This system integrates data from ACLED (Armed Conflict Location and Event Data), HDX (Humanitarian Data Exchange), and WorldPop to provide real-time conflict monitoring, humanitarian service mapping, and vulnerability analysis.

## Table of Contents

- [Features](#features)
- [Architecture](#architecture)
- [Requirements](#requirements)
- [Installation](#installation)
- [Configuration](#configuration)
- [Database Setup](#database-setup)
- [Running the Application](#running-the-application)
- [API Documentation](#api-documentation)
- [Data Import](#data-import)
- [QGIS Integration](#qgis-integration)
- [Vulnerability Index](#vulnerability-index)
- [Deployment](#deployment)

## Features

- Real-time conflict event visualization using Folium maps
- Vulnerability index calculation with configurable weights
- Humanitarian service location mapping
- Population exposure analysis
- QGIS project export for advanced GIS analysis
- GeoJSON export for data portability
- Time-series analysis of conflict trends
- Administrative region-level aggregation
- RESTful API with FastAPI

## Architecture

```
python-backend/
|-- app/
|   |-- __init__.py
|   |-- main.py                 # FastAPI application entry point
|   |-- config.py               # Configuration management
|   |-- database.py             # Database connection handling
|   |-- models.py               # SQLAlchemy ORM models
|   |-- schemas.py              # Pydantic schemas for validation
|   |-- routes/
|   |   |-- __init__.py
|   |   |-- regions.py          # Region endpoints
|   |   |-- conflicts.py        # Conflict event endpoints
|   |   |-- services.py         # Humanitarian service endpoints
|   |   |-- vulnerability.py    # Vulnerability calculation endpoints
|   |   |-- data_import.py      # Data import endpoints
|   |   |-- maps.py             # Map generation endpoints
|   |-- data_processing/
|   |   |-- __init__.py
|   |   |-- acled_processor.py      # ACLED data processing
|   |   |-- hdx_fetcher.py          # HDX API integration
|   |   |-- worldpop_processor.py   # WorldPop data processing
|   |   |-- vulnerability_calculator.py  # Vulnerability index computation
|   |-- mapping/
|       |-- __init__.py
|       |-- map_generator.py    # Folium map generation
|       |-- qgis_export.py      # QGIS project export
|-- scripts/
|   |-- init_db.sql             # Database initialization script
|-- requirements.txt
|-- .env.example
|-- README.md
```

## Requirements

### System Requirements

- Python 3.10+
- PostgreSQL 14+ with PostGIS 3.0+
- QGIS 3.22+ (optional, for advanced GIS analysis)

### Python Dependencies

Core dependencies are listed in `requirements.txt`. Key packages include:

- FastAPI - Web framework
- SQLAlchemy - ORM
- GeoAlchemy2 - Geospatial extensions for SQLAlchemy
- Pandas/GeoPandas - Data processing
- Folium - Interactive mapping
- Rasterio - Raster data processing
- HTTPX - Async HTTP client

## Installation

### 1. Clone the Repository

```bash
git clone <repository-url>
cd humanitarian-gis/python-backend
```

### 2. Create Virtual Environment

```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### Run the Application

```bash
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
``` 

### 4. Install PostGIS

On Ubuntu/Debian:
```bash
sudo apt-get install postgresql postgis postgresql-14-postgis-3
```

On macOS with Homebrew:
```bash
brew install postgresql postgis
```

### 5. Configure Environment Variables

Copy the example environment file and configure:

```bash
cp .env.example .env
```

Edit `.env` with your settings (see Configuration section).

## Configuration

Create a `.env` file with the following variables:

```env
# Database Configuration
DATABASE_URL=postgresql://user:password@localhost:5432/humanitarian_gis
POSTGIS_ENABLED=true

# API Keys
HDX_API_KEY=your_hdx_api_key
ACLED_API_KEY=your_acled_api_key
ACLED_EMAIL=your_email@example.com

# Application Settings
APP_ENV=development
DEBUG=true
SECRET_KEY=your-secret-key-here

# Data Directories
DATA_DIR=./data
CACHE_DIR=./cache
EXPORT_DIR=./exports

# Map Settings
DEFAULT_MAP_CENTER_LAT=5.0
DEFAULT_MAP_CENTER_LON=20.0
DEFAULT_MAP_ZOOM=4

# Vulnerability Weights (must sum to 1.0)
VULNERABILITY_CONFLICT_WEIGHT=0.25
VULNERABILITY_FATALITY_WEIGHT=0.30
VULNERABILITY_RECENCY_WEIGHT=0.20
VULNERABILITY_POPULATION_WEIGHT=0.15
VULNERABILITY_SERVICE_WEIGHT=0.10
```

## Database Setup

### 1. Create PostgreSQL Database

```bash
psql -U postgres
CREATE DATABASE humanitarian_gis;
\c humanitarian_gis
CREATE EXTENSION postgis;
CREATE EXTENSION postgis_topology;
\q
```

### 2. Initialize Schema

Run the initialization script:

```bash
psql -U postgres -d humanitarian_gis -f scripts/init_db.sql
```

Or using the API (after starting the server):

```bash
curl -X POST http://localhost:8000/api/admin/init-db
```

## Running the Application

### Development Mode

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Production Mode

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

### Using Docker (Optional)

```bash
docker-compose up -d
```

The API will be available at `http://localhost:8000`.

## API Documentation

Once the server is running, access the interactive API documentation:

- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

### Key Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/regions` | GET | List all administrative regions |
| `/api/regions/{id}` | GET | Get region details |
| `/api/conflicts` | GET | List conflict events |
| `/api/conflicts/timeseries` | GET | Get time-series data |
| `/api/services` | GET | List humanitarian services |
| `/api/services/nearby` | GET | Find services near coordinates |
| `/api/vulnerability` | GET | Get vulnerability scores |
| `/api/vulnerability/recalculate` | POST | Recalculate with new weights |
| `/api/maps/generate` | GET | Generate Folium map HTML |
| `/api/import/acled` | POST | Import ACLED CSV data |
| `/api/export/geojson` | GET | Export data as GeoJSON |
| `/api/export/qgis` | GET | Export QGIS project file |

## Data Import

### ACLED Data

1. Download aggregated data from [ACLED](https://acleddata.com/data-export-tool/)
2. Import via API:

```bash
curl -X POST -F "file=@Africa_aggregated_data.csv" \
  http://localhost:8000/api/import/acled
```

Or use the web interface Data Management section.

### Expected ACLED CSV Format

| Column | Type | Description |
|--------|------|-------------|
| WEEK | Date | Week start date (DD-Month-YYYY) |
| REGION | String | Macro region name |
| COUNTRY | String | Country name |
| ADMIN1 | String | First-level admin region |
| EVENT_TYPE | String | Event category |
| SUB_EVENT_TYPE | String | Event subcategory |
| EVENTS | Integer | Number of events |
| FATALITIES | Integer | Number of fatalities |
| DISORDER_TYPE | String | Type of disorder |
| CENTROID_LATITUDE | Float | Region centroid latitude |
| CENTROID_LONGITUDE | Float | Region centroid longitude |

### HDX Data

The system can automatically fetch data from HDX:

```python
from app.data_processing import HDXFetcher

fetcher = HDXFetcher()
await fetcher.fetch_health_facilities("nigeria")
```

### WorldPop Data

Population data is processed from WorldPop GeoTIFF files:

```python
from app.data_processing import WorldPopProcessor

processor = WorldPopProcessor()
await processor.process_country_population("NGA", "data/nga_ppp_2020.tif")
```

## QGIS Integration

### Exporting QGIS Project

1. Via API: `GET /api/export/qgis`
2. This generates a `.qgz` file with pre-configured layers

### Opening in QGIS

1. Download the exported `.qgz` file
2. Open QGIS and load the project file
3. Layers are pre-configured with appropriate symbology

### Layer Structure

- Conflict Events (point layer, sized by fatalities)
- Administrative Regions (polygon layer, colored by vulnerability)
- Humanitarian Services (point layer, categorized by type)
- Population Density (raster layer)

## Vulnerability Index

### Calculation Methodology

The vulnerability score is computed as a weighted composite index:

```
Vulnerability = (w1 * conflict_intensity) + 
                (w2 * fatality_rate) + 
                (w3 * recency_factor) + 
                (w4 * population_exposure) + 
                (w5 * service_accessibility_inverse)
```

### Default Weights

| Component | Weight | Description |
|-----------|--------|-------------|
| Conflict Intensity | 0.25 | Normalized event count |
| Fatality Rate | 0.30 | Fatalities per event |
| Recency Factor | 0.20 | Time-decay weighted events |
| Population Exposure | 0.15 | Population in affected area |
| Service Accessibility | 0.10 | Inverse of service coverage |

### Risk Level Classification

| Score Range | Risk Level |
|-------------|------------|
| 0.80 - 1.00 | Critical |
| 0.60 - 0.79 | High |
| 0.40 - 0.59 | Medium |
| 0.20 - 0.39 | Low |
| 0.00 - 0.19 | Minimal |

### Recalculating with Custom Weights

```bash
curl -X POST http://localhost:8000/api/vulnerability/recalculate \
  -H "Content-Type: application/json" \
  -d '{
    "conflict_weight": 0.30,
    "fatality_weight": 0.25,
    "recency_weight": 0.20,
    "population_weight": 0.15,
    "service_weight": 0.10
  }'
```

## Deployment

### Production Checklist

1. Set `APP_ENV=production` and `DEBUG=false`
2. Use a strong `SECRET_KEY`
3. Configure proper database credentials
4. Set up SSL/TLS termination
5. Configure CORS for your frontend domain
6. Set up logging and monitoring

### Environment Variables for Production

```env
APP_ENV=production
DEBUG=false
SECRET_KEY=<strong-random-key>
DATABASE_URL=postgresql://user:password@db-host:5432/humanitarian_gis
CORS_ORIGINS=https://your-frontend-domain.com
```

### Recommended Production Stack

- Gunicorn with Uvicorn workers
- Nginx as reverse proxy
- PostgreSQL with connection pooling (PgBouncer)
- Redis for caching (optional)

## Troubleshooting

### Common Issues

**PostGIS Extension Not Found**
```sql
CREATE EXTENSION postgis;
```

**Memory Error with Large Datasets**
Increase batch size in data processors or add more RAM.

**Slow Map Generation**
Enable caching and reduce the number of displayed points.

### Logging

Logs are written to stdout by default. Configure file logging in production:

```python
import logging
logging.basicConfig(filename='app.log', level=logging.INFO)
```

## License

This project is licensed under the MIT License.

## Contributing

1. Fork the repository
2. Create a feature branch
3. Submit a pull request

## Support

For issues and feature requests, please open a GitHub issue.
