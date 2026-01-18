"""
Pydantic schemas for API request/response validation
"""
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import date, datetime
from enum import Enum


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ServiceType(str, Enum):
    HEALTH = "health"
    EDUCATION = "education"
    WATER = "water"
    FOOD = "food"
    SHELTER = "shelter"


class ServiceStatus(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    DESTROYED = "destroyed"


class TimePeriod(str, Enum):
    LAST_30_DAYS = "last_30_days"
    LAST_90_DAYS = "last_90_days"
    LAST_YEAR = "last_year"
    ALL_TIME = "all_time"


# Region Schemas
class RegionBase(BaseModel):
    region_id: int
    name: str
    country: str
    macro_region: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    population: Optional[int] = None


class RegionDetail(RegionBase):
    population_year: Optional[int] = None
    created_at: Optional[datetime] = None


class RegionWithScore(RegionBase):
    vulnerability_score: Optional[float] = None
    risk_level: Optional[RiskLevel] = None
    total_events: Optional[int] = None
    total_fatalities: Optional[int] = None


# Conflict Event Schemas
class ConflictEventBase(BaseModel):
    region_id: int
    event_date: date
    event_type: str
    sub_event_type: Optional[str] = None
    event_count: int = 1
    fatalities: int = 0


class ConflictEventDetail(ConflictEventBase):
    id: int
    disorder_type: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    source: str = "ACLED"


class ConflictSummary(BaseModel):
    total_events: int
    total_fatalities: int
    events_by_type: dict
    date_range: dict


# Vulnerability Score Schemas
class VulnerabilityScoreBase(BaseModel):
    region_id: int
    vulnerability_score: float
    risk_level: RiskLevel
    time_period: str


class VulnerabilityScoreDetail(VulnerabilityScoreBase):
    calculation_date: date
    total_events: int
    total_fatalities: int
    battle_events: int
    civilian_violence_events: int
    protest_events: int
    riot_events: int
    event_trend: Optional[float] = None
    fatality_trend: Optional[float] = None
    events_per_capita: Optional[float] = None
    fatalities_per_capita: Optional[float] = None


class VulnerabilityMapData(BaseModel):
    region_id: int
    name: str
    country: str
    latitude: float
    longitude: float
    vulnerability_score: float
    risk_level: RiskLevel
    total_events: int
    total_fatalities: int


# Humanitarian Service Schemas
class HumanitarianServiceBase(BaseModel):
    name: str
    service_type: ServiceType
    organization: Optional[str] = None
    status: ServiceStatus = ServiceStatus.ACTIVE


class HumanitarianServiceCreate(HumanitarianServiceBase):
    region_id: Optional[int] = None
    latitude: float
    longitude: float
    capacity: Optional[int] = None


class HumanitarianServiceDetail(HumanitarianServiceBase):
    id: int
    region_id: Optional[int] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    capacity: Optional[int] = None
    last_verified: Optional[date] = None
    source: Optional[str] = None


class ServiceSummary(BaseModel):
    service_type: str
    total: int
    active: int
    inactive: int
    destroyed: int


# Data Import Schemas
class DataImportRequest(BaseModel):
    source: str = Field(..., description="Data source (ACLED, HDX, WorldPop)")
    file_path: str = Field(..., description="Path to the data file")
    country: Optional[str] = None
    service_type: Optional[ServiceType] = None


class DataImportResponse(BaseModel):
    success: bool
    source: str
    records_imported: int
    records_failed: int = 0
    message: Optional[str] = None


# Map Layer Schemas
class MapLayerConfig(BaseModel):
    show_conflict_events: bool = True
    show_services: bool = True
    show_vulnerability: bool = True
    time_period: TimePeriod = TimePeriod.LAST_90_DAYS
    service_types: List[ServiceType] = []
    risk_levels: List[RiskLevel] = []
    countries: List[str] = []


class MapBounds(BaseModel):
    north: float
    south: float
    east: float
    west: float


# Analysis Request Schemas
class AnalysisRequest(BaseModel):
    region_ids: Optional[List[int]] = None
    countries: Optional[List[str]] = None
    time_period: TimePeriod = TimePeriod.LAST_90_DAYS
    include_trends: bool = True


class TrendAnalysis(BaseModel):
    region_id: int
    region_name: str
    event_trend: float
    fatality_trend: float
    trend_direction: str  # 'increasing', 'decreasing', 'stable'


# Dashboard Stats
class DashboardStats(BaseModel):
    total_regions: int
    total_events: int
    total_fatalities: int
    total_services: int
    regions_by_risk: dict
    top_affected_countries: List[dict]
    recent_trends: dict


# API Response Wrappers
class PaginatedResponse(BaseModel):
    items: List
    total: int
    page: int
    page_size: int
    total_pages: int


class APIResponse(BaseModel):
    success: bool
    data: Optional[dict] = None
    message: Optional[str] = None
    errors: Optional[List[str]] = None
