-- Enable PostGIS extension
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS postgis_topology;

-- Create regions table (Admin1 boundaries)
CREATE TABLE IF NOT EXISTS regions (
    id SERIAL PRIMARY KEY,
    region_id INTEGER UNIQUE,
    name VARCHAR(255) NOT NULL,
    country VARCHAR(255) NOT NULL,
    macro_region VARCHAR(255),
    centroid GEOMETRY(Point, 4326),
    boundary GEOMETRY(MultiPolygon, 4326),
    population BIGINT,
    population_year INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create conflict events table
CREATE TABLE IF NOT EXISTS conflict_events (
    id SERIAL PRIMARY KEY,
    region_id INTEGER REFERENCES regions(region_id),
    event_date DATE NOT NULL,
    week_start DATE NOT NULL,
    event_type VARCHAR(100) NOT NULL,
    sub_event_type VARCHAR(100),
    disorder_type VARCHAR(100),
    event_count INTEGER DEFAULT 1,
    fatalities INTEGER DEFAULT 0,
    location GEOMETRY(Point, 4326),
    source VARCHAR(50) DEFAULT 'ACLED',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create humanitarian services table
CREATE TABLE IF NOT EXISTS humanitarian_services (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    service_type VARCHAR(100) NOT NULL, -- health, education, water, food, shelter
    organization VARCHAR(255),
    region_id INTEGER REFERENCES regions(region_id),
    location GEOMETRY(Point, 4326),
    capacity INTEGER,
    status VARCHAR(50) DEFAULT 'active', -- active, inactive, destroyed
    last_verified DATE,
    source VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create vulnerability scores table (precomputed)
CREATE TABLE IF NOT EXISTS vulnerability_scores (
    id SERIAL PRIMARY KEY,
    region_id INTEGER REFERENCES regions(region_id),
    calculation_date DATE NOT NULL,
    time_period VARCHAR(50), -- 'last_30_days', 'last_90_days', 'last_year', 'all_time'
    total_events INTEGER DEFAULT 0,
    total_fatalities INTEGER DEFAULT 0,
    battle_events INTEGER DEFAULT 0,
    civilian_violence_events INTEGER DEFAULT 0,
    protest_events INTEGER DEFAULT 0,
    riot_events INTEGER DEFAULT 0,
    event_trend FLOAT, -- positive = increasing, negative = decreasing
    fatality_trend FLOAT,
    population_exposed BIGINT,
    events_per_capita FLOAT,
    fatalities_per_capita FLOAT,
    vulnerability_score FLOAT, -- 0-100 normalized score
    risk_level VARCHAR(20), -- 'low', 'medium', 'high', 'critical'
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(region_id, calculation_date, time_period)
);

-- Create data imports log table
CREATE TABLE IF NOT EXISTS data_imports (
    id SERIAL PRIMARY KEY,
    source VARCHAR(50) NOT NULL,
    file_name VARCHAR(255),
    records_imported INTEGER,
    records_failed INTEGER DEFAULT 0,
    import_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(50) DEFAULT 'completed',
    error_message TEXT
);

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_conflict_events_region ON conflict_events(region_id);
CREATE INDEX IF NOT EXISTS idx_conflict_events_date ON conflict_events(event_date);
CREATE INDEX IF NOT EXISTS idx_conflict_events_type ON conflict_events(event_type);
CREATE INDEX IF NOT EXISTS idx_conflict_events_location ON conflict_events USING GIST(location);
CREATE INDEX IF NOT EXISTS idx_regions_centroid ON regions USING GIST(centroid);
CREATE INDEX IF NOT EXISTS idx_regions_boundary ON regions USING GIST(boundary);
CREATE INDEX IF NOT EXISTS idx_humanitarian_services_location ON humanitarian_services USING GIST(location);
CREATE INDEX IF NOT EXISTS idx_vulnerability_region_date ON vulnerability_scores(region_id, calculation_date);

-- Create view for latest vulnerability scores
CREATE OR REPLACE VIEW latest_vulnerability AS
SELECT DISTINCT ON (region_id) 
    vs.*,
    r.name as region_name,
    r.country,
    r.macro_region,
    ST_X(r.centroid) as longitude,
    ST_Y(r.centroid) as latitude
FROM vulnerability_scores vs
JOIN regions r ON vs.region_id = r.region_id
WHERE vs.time_period = 'last_90_days'
ORDER BY region_id, calculation_date DESC;

-- Function to update timestamps
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Triggers for updated_at
CREATE TRIGGER update_regions_updated_at BEFORE UPDATE ON regions
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_humanitarian_services_updated_at BEFORE UPDATE ON humanitarian_services
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
