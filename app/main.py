"""
Humanitarian Conflict Mapping Platform - FastAPI Application
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from contextlib import asynccontextmanager
import logging

from app.config import get_settings
from app.database import init_db
from app.routes import (
    regions_router,
    conflicts_router,
    services_router,
    vulnerability_router,
    data_import_router,
    maps_router,
    excel_data_router
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events"""
    logger.info("Starting Humanitarian Conflict Mapping Platform...")
    # Initialize database tables
    init_db()
    logger.info("Database initialized")
    yield
    logger.info("Shutting down...")


app = FastAPI(
    title="Humanitarian Conflict Mapping Platform",
    description="""
    A comprehensive platform for mapping conflict events, vulnerability assessment,
    and humanitarian service coordination in Africa.
    
    ## Features
    
    * **Conflict Data** - Import and analyze ACLED conflict event data
    * **Vulnerability Scores** - Calculate and track regional vulnerability indices
    * **Humanitarian Services** - Map health, education, water, food, and shelter services
    * **Interactive Maps** - Generate Folium maps for visualization
    * **HDX Integration** - Import humanitarian datasets from HDX
    * **WorldPop Integration** - Population data for per-capita analysis
    * **Excel Data** - Direct access to Africa aggregated data
    
    ## Data Sources
    
    * ACLED (Armed Conflict Location & Event Data)
    * HDX (Humanitarian Data Exchange)
    * WorldPop (Population estimates)
    * Africa Aggregated Data (Excel)
    """,
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(regions_router, prefix="/api/v1")
app.include_router(conflicts_router, prefix="/api/v1")
app.include_router(services_router, prefix="/api/v1")
app.include_router(vulnerability_router, prefix="/api/v1")
app.include_router(data_import_router, prefix="/api/v1")
app.include_router(maps_router, prefix="/api/v1")
app.include_router(excel_data_router, prefix="/api/v1")


@app.get("/", response_class=HTMLResponse)
async def root():
    """Landing page with API documentation link"""
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Humanitarian Conflict Mapping Platform</title>
        <style>
            body {
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
                max-width: 800px;
                margin: 50px auto;
                padding: 20px;
                background: #f5f5f5;
            }
            .container {
                background: white;
                border-radius: 8px;
                padding: 40px;
                box-shadow: 0 2px 10px rgba(0,0,0,0.1);
            }
            h1 { color: #1a1a1a; margin-bottom: 10px; }
            .subtitle { color: #666; font-size: 18px; margin-bottom: 30px; }
            .links { display: flex; gap: 15px; margin-top: 30px; }
            a.btn {
                display: inline-block;
                padding: 12px 24px;
                background: #2563eb;
                color: white;
                text-decoration: none;
                border-radius: 6px;
                font-weight: 500;
            }
            a.btn:hover { background: #1d4ed8; }
            a.btn.secondary { background: #6b7280; }
            a.btn.secondary:hover { background: #4b5563; }
            .features { margin-top: 30px; }
            .features h3 { color: #333; margin-bottom: 15px; }
            .features ul { color: #555; line-height: 1.8; }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>Humanitarian Conflict Mapping Platform</h1>
            <p class="subtitle">Conflict analysis and humanitarian service mapping for Africa</p>
            
            <div class="features">
                <h3>Available Endpoints</h3>
                <ul>
                    <li><strong>/api/v1/regions</strong> - Admin1 region data</li>
                    <li><strong>/api/v1/conflicts</strong> - Conflict events and analysis</li>
                    <li><strong>/api/v1/services</strong> - Humanitarian services</li>
                    <li><strong>/api/v1/vulnerability</strong> - Vulnerability scores and dashboard</li>
                    <li><strong>/api/v1/import</strong> - Data import endpoints</li>
                    <li><strong>/api/v1/maps</strong> - Interactive Folium maps</li>
                </ul>
            </div>
            
            <div class="links">
                <a href="/docs" class="btn">API Documentation</a>
                <a href="/redoc" class="btn secondary">ReDoc</a>
                <a href="/api/v1/maps/combined" class="btn secondary">View Map</a>
            </div>
        </div>
    </body>
    </html>
    """


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "humanitarian-mapping-platform"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=settings.debug
    )
