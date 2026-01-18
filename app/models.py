from sqlalchemy import Column, Integer, String, Float, Date, DateTime, BigInteger, ForeignKey, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from geoalchemy2 import Geometry
from app.database import Base


class Region(Base):
    __tablename__ = "regions"

    id = Column(Integer, primary_key=True, index=True)
    region_id = Column(Integer, unique=True, index=True)
    name = Column(String(255), nullable=False)
    country = Column(String(255), nullable=False)
    macro_region = Column(String(255))
    centroid = Column(Geometry("POINT", srid=4326))
    boundary = Column(Geometry("MULTIPOLYGON", srid=4326))
    population = Column(BigInteger)
    population_year = Column(Integer)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    # Relationships
    conflict_events = relationship("ConflictEvent", back_populates="region")
    humanitarian_services = relationship("HumanitarianService", back_populates="region")
    vulnerability_scores = relationship("VulnerabilityScore", back_populates="region")


class ConflictEvent(Base):
    __tablename__ = "conflict_events"

    id = Column(Integer, primary_key=True, index=True)
    region_id = Column(Integer, ForeignKey("regions.region_id"), index=True)
    event_date = Column(Date, nullable=False, index=True)
    week_start = Column(Date, nullable=False)
    event_type = Column(String(100), nullable=False, index=True)
    sub_event_type = Column(String(100))
    disorder_type = Column(String(100))
    event_count = Column(Integer, default=1)
    fatalities = Column(Integer, default=0)
    location = Column(Geometry("POINT", srid=4326))
    source = Column(String(50), default="ACLED")
    created_at = Column(DateTime, server_default=func.now())

    # Relationships
    region = relationship("Region", back_populates="conflict_events")


class HumanitarianService(Base):
    __tablename__ = "humanitarian_services"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    service_type = Column(String(100), nullable=False)  # health, education, water, food, shelter
    organization = Column(String(255))
    region_id = Column(Integer, ForeignKey("regions.region_id"))
    location = Column(Geometry("POINT", srid=4326))
    capacity = Column(Integer)
    status = Column(String(50), default="active")  # active, inactive, destroyed
    last_verified = Column(Date)
    source = Column(String(100))
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    # Relationships
    region = relationship("Region", back_populates="humanitarian_services")


class VulnerabilityScore(Base):
    __tablename__ = "vulnerability_scores"

    id = Column(Integer, primary_key=True, index=True)
    region_id = Column(Integer, ForeignKey("regions.region_id"), index=True)
    calculation_date = Column(Date, nullable=False)
    time_period = Column(String(50))  # 'last_30_days', 'last_90_days', 'last_year', 'all_time'
    total_events = Column(Integer, default=0)
    total_fatalities = Column(Integer, default=0)
    battle_events = Column(Integer, default=0)
    civilian_violence_events = Column(Integer, default=0)
    protest_events = Column(Integer, default=0)
    riot_events = Column(Integer, default=0)
    event_trend = Column(Float)
    fatality_trend = Column(Float)
    population_exposed = Column(BigInteger)
    events_per_capita = Column(Float)
    fatalities_per_capita = Column(Float)
    vulnerability_score = Column(Float)  # 0-100 normalized
    risk_level = Column(String(20))  # 'low', 'medium', 'high', 'critical'
    created_at = Column(DateTime, server_default=func.now())

    # Relationships
    region = relationship("Region", back_populates="vulnerability_scores")


class DataImport(Base):
    __tablename__ = "data_imports"

    id = Column(Integer, primary_key=True, index=True)
    source = Column(String(50), nullable=False)
    file_name = Column(String(255))
    records_imported = Column(Integer)
    records_failed = Column(Integer, default=0)
    import_date = Column(DateTime, server_default=func.now())
    status = Column(String(50), default="completed")
    error_message = Column(Text)
