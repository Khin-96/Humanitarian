# Data Schema Documentation

This document describes the database schema and data structures used in the HumanitarianGIS platform.

## Database Overview

The platform uses PostgreSQL with PostGIS extension for geospatial data handling.

## Entity Relationship Diagram

```
+------------------+       +------------------+       +----------------------+
|     regions      |       |  conflict_events |       | humanitarian_services|
+------------------+       +------------------+       +----------------------+
| id (PK)          |<------| id (PK)          |       | id (PK)              |
| name             |       | region_id (FK)   |       | name                 |
| country          |       | week_date        |       | service_type         |
| macro_region     |       | event_type       |       | latitude             |
| centroid_lat     |       | sub_event_type   |       | longitude            |
| centroid_lon     |       | events_count     |       | capacity             |
| geometry         |       | fatalities       |       | status               |
| population       |       | disorder_type    |       | country              |
| created_at       |       | created_at       |       | region_id (FK)       |
| updated_at       |       +------------------+       | created_at           |
+------------------+                                  +----------------------+
        |
        |
        v
+------------------+       +------------------+
|vulnerability_scores|     | population_data  |
+------------------+       +------------------+
| id (PK)          |       | id (PK)          |
| region_id (FK)   |       | region_id (FK)   |
| composite_score  |       | year             |
| conflict_intensity|      | total_population |
| fatality_rate    |       | density          |
| recency_factor   |       | source           |
| population_exposure|     | created_at       |
| service_accessibility|   +------------------+
| risk_level       |
| calculated_at    |
+------------------+
```

## Table Definitions

### regions

Stores administrative region (Admin1) information.

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | SERIAL | PRIMARY KEY | Unique identifier |
| name | VARCHAR(255) | NOT NULL | Region name |
| country | VARCHAR(100) | NOT NULL | Country name |
| iso3 | VARCHAR(3) | | ISO 3166-1 alpha-3 code |
| macro_region | VARCHAR(100) | | Macro region (e.g., Western Africa) |
| centroid_lat | DECIMAL(10,6) | | Centroid latitude |
| centroid_lon | DECIMAL(10,6) | | Centroid longitude |
| geometry | GEOMETRY(MultiPolygon, 4326) | | Region boundary polygon |
| population | BIGINT | | Total population |
| area_km2 | DECIMAL(12,2) | | Area in square kilometers |
| created_at | TIMESTAMP | DEFAULT NOW() | Record creation time |
| updated_at | TIMESTAMP | | Last update time |

**Indexes:**
- `idx_regions_country` on (country)
- `idx_regions_geometry` GIST on (geometry)
- `idx_regions_name_country` on (name, country)

### conflict_events

Stores ACLED conflict event data aggregated by week and region.

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | SERIAL | PRIMARY KEY | Unique identifier |
| region_id | INTEGER | REFERENCES regions(id) | Foreign key to regions |
| week_date | DATE | NOT NULL | Week start date |
| event_type | VARCHAR(100) | NOT NULL | Event category |
| sub_event_type | VARCHAR(100) | | Event subcategory |
| events_count | INTEGER | NOT NULL DEFAULT 0 | Number of events |
| fatalities | INTEGER | NOT NULL DEFAULT 0 | Number of fatalities |
| disorder_type | VARCHAR(100) | | Type of disorder |
| acled_id | INTEGER | | Original ACLED record ID |
| created_at | TIMESTAMP | DEFAULT NOW() | Record creation time |

**Indexes:**
- `idx_conflicts_region` on (region_id)
- `idx_conflicts_date` on (week_date)
- `idx_conflicts_event_type` on (event_type)
- `idx_conflicts_region_date` on (region_id, week_date)

**Event Types:**
- Battles
- Explosions/Remote violence
- Violence against civilians
- Riots
- Protests
- Strategic developments

### humanitarian_services

Stores locations of humanitarian services and facilities.

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | SERIAL | PRIMARY KEY | Unique identifier |
| name | VARCHAR(255) | NOT NULL | Service/facility name |
| service_type | VARCHAR(50) | NOT NULL | Type of service |
| latitude | DECIMAL(10,6) | NOT NULL | Latitude |
| longitude | DECIMAL(10,6) | NOT NULL | Longitude |
| geometry | GEOMETRY(Point, 4326) | | Point geometry |
| capacity | INTEGER | | Service capacity |
| status | VARCHAR(50) | DEFAULT 'unknown' | Operational status |
| country | VARCHAR(100) | NOT NULL | Country |
| region_id | INTEGER | REFERENCES regions(id) | Foreign key to regions |
| region_name | VARCHAR(255) | | Region name (denormalized) |
| source | VARCHAR(100) | | Data source (HDX, etc.) |
| source_id | VARCHAR(100) | | Original source ID |
| metadata | JSONB | | Additional metadata |
| created_at | TIMESTAMP | DEFAULT NOW() | Record creation time |
| updated_at | TIMESTAMP | | Last update time |

**Indexes:**
- `idx_services_type` on (service_type)
- `idx_services_country` on (country)
- `idx_services_geometry` GIST on (geometry)
- `idx_services_region` on (region_id)

**Service Types:**
- health_facility
- refugee_camp
- food_distribution
- water_point
- shelter
- education
- protection

**Status Values:**
- operational
- limited
- closed
- unknown

### vulnerability_scores

Stores calculated vulnerability indices for each region.

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | SERIAL | PRIMARY KEY | Unique identifier |
| region_id | INTEGER | REFERENCES regions(id) UNIQUE | Foreign key to regions |
| composite_score | DECIMAL(5,4) | NOT NULL | Overall vulnerability (0-1) |
| conflict_intensity | DECIMAL(5,4) | | Normalized conflict score |
| fatality_rate | DECIMAL(5,4) | | Normalized fatality score |
| recency_factor | DECIMAL(5,4) | | Time-weighted recency score |
| population_exposure | DECIMAL(5,4) | | Population-adjusted exposure |
| service_accessibility | DECIMAL(5,4) | | Service coverage score |
| risk_level | VARCHAR(20) | NOT NULL | Categorical risk level |
| trend | VARCHAR(20) | | Score trend (increasing/decreasing/stable) |
| weights_used | JSONB | | Weights used in calculation |
| calculated_at | TIMESTAMP | DEFAULT NOW() | Calculation timestamp |

**Indexes:**
- `idx_vulnerability_region` on (region_id)
- `idx_vulnerability_score` on (composite_score DESC)
- `idx_vulnerability_risk` on (risk_level)

**Risk Levels:**
- critical (0.80-1.00)
- high (0.60-0.79)
- medium (0.40-0.59)
- low (0.20-0.39)
- minimal (0.00-0.19)

### population_data

Stores population statistics by region and year.

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | SERIAL | PRIMARY KEY | Unique identifier |
| region_id | INTEGER | REFERENCES regions(id) | Foreign key to regions |
| year | INTEGER | NOT NULL | Data year |
| total_population | BIGINT | NOT NULL | Total population |
| density | DECIMAL(10,2) | | Population per km2 |
| urban_population | BIGINT | | Urban population |
| rural_population | BIGINT | | Rural population |
| source | VARCHAR(100) | | Data source |
| created_at | TIMESTAMP | DEFAULT NOW() | Record creation time |

**Indexes:**
- `idx_population_region_year` UNIQUE on (region_id, year)

## Data Import Formats

### ACLED CSV Format

Expected columns for ACLED data import:

| Column | Type | Required | Description |
|--------|------|----------|-------------|
| WEEK | String | Yes | Date in DD-Month-YYYY format |
| REGION | String | Yes | Macro region name |
| COUNTRY | String | Yes | Country name |
| ADMIN1 | String | Yes | Admin1 region name |
| EVENT_TYPE | String | Yes | Event category |
| SUB_EVENT_TYPE | String | No | Event subcategory |
| EVENTS | Integer | Yes | Event count |
| FATALITIES | Integer | Yes | Fatality count |
| POPULATION_EXPOSURE | Integer | No | Population exposed |
| DISORDER_TYPE | String | No | Disorder classification |
| ID | Integer | No | ACLED record ID |
| CENTROID_LATITUDE | Float | No | Region centroid lat |
| CENTROID_LONGITUDE | Float | No | Region centroid lon |

### Services CSV/GeoJSON Format

For CSV import:

| Column | Type | Required | Description |
|--------|------|----------|-------------|
| name | String | Yes | Service name |
| service_type | String | Yes | Service type code |
| latitude | Float | Yes | Latitude |
| longitude | Float | Yes | Longitude |
| capacity | Integer | No | Service capacity |
| status | String | No | Operational status |
| country | String | Yes | Country name |
| region | String | No | Region name |

For GeoJSON import, use Point geometry features with properties matching the CSV columns.

## Geospatial Functions

### PostGIS Functions Used

```sql
-- Find services within radius of point
SELECT * FROM humanitarian_services
WHERE ST_DWithin(
  geometry,
  ST_SetSRID(ST_MakePoint(lon, lat), 4326)::geography,
  radius_meters
);

-- Calculate area of region
SELECT ST_Area(geometry::geography) / 1000000 as area_km2
FROM regions;

-- Find region containing point
SELECT * FROM regions
WHERE ST_Contains(geometry, ST_SetSRID(ST_MakePoint(lon, lat), 4326));

-- Calculate distance between points
SELECT ST_Distance(
  geometry::geography,
  ST_SetSRID(ST_MakePoint(lon, lat), 4326)::geography
) / 1000 as distance_km
FROM humanitarian_services;
```

## Data Validation Rules

### Regions
- name cannot be empty
- country must match ISO 3166 country names
- centroid coordinates must be valid (-90 to 90 lat, -180 to 180 lon)
- geometry must be valid MultiPolygon in EPSG:4326

### Conflict Events
- week_date must be a valid date
- events_count must be >= 0
- fatalities must be >= 0
- event_type must be one of the defined types

### Services
- coordinates must be within valid ranges
- service_type must be one of the defined types
- status must be one of the defined values

### Vulnerability Scores
- All scores must be between 0 and 1
- risk_level must match the score range

## Migration Scripts

Initial schema creation is in `scripts/init_db.sql`.

For schema changes, create numbered migration files:
- `migrations/001_initial_schema.sql`
- `migrations/002_add_population_table.sql`
- etc.
