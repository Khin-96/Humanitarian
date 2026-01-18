from fastapi import APIRouter
import logging

logger = logging.getLogger(__name__)

def create_dummy_router(name: str):
    router = APIRouter(prefix=f"/{name}", tags=[name])
    @router.get("/")
    async def disabled():
        return {"error": f"Router '{name}' is disabled due to missing dependencies (like pandas)."}
    return router

# Excel data router is our priority and should work without pandas
try:
    from .excel_data import router as excel_data_router
except ImportError as e:
    logger.error(f"Failed to import excel_data router: {e}")
    excel_data_router = create_dummy_router("excel-data")

# Other routers might depend on pandas/geopandas
try:
    from .regions import router as regions_router
except ImportError:
    regions_router = create_dummy_router("regions")

try:
    from .conflicts import router as conflicts_router
except ImportError:
    conflicts_router = create_dummy_router("conflicts")

try:
    from .services import router as services_router
except ImportError:
    services_router = create_dummy_router("services")

try:
    from .vulnerability import router as vulnerability_router
except ImportError:
    vulnerability_router = create_dummy_router("vulnerability")

try:
    from .data_import import router as data_import_router
except ImportError:
    data_import_router = create_dummy_router("data-import")

try:
    from .maps import router as maps_router
except ImportError:
    maps_router = create_dummy_router("maps")

__all__ = [
    'regions_router',
    'conflicts_router',
    'services_router',
    'vulnerability_router',
    'data_import_router',
    'maps_router',
    'excel_data_router'
]
