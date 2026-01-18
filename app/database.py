from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.pool import QueuePool
import logging
import os

logger = logging.getLogger(__name__)

# Define Base first so models can always inherit from it
Base = declarative_base()
SessionLocal = None
engine = None
DB_AVAILABLE = False

try:
    from app.config import get_settings
    settings = get_settings()
    
    if settings.sync_database_url:
        engine = create_engine(
            settings.sync_database_url,
            poolclass=QueuePool,
            pool_size=5,
            max_overflow=10,
            pool_pre_ping=True,
            echo=settings.debug
        )
        
        SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        DB_AVAILABLE = True
    else:
        logger.warning("DATABASE_URL not set. Database functionality will be disabled.")

except Exception as e:
    logger.warning(f"Database configuration error: {e}. Excel-only endpoints will still work.")


def get_db():
    """Dependency for FastAPI routes"""
    if not DB_AVAILABLE or SessionLocal is None:
        raise RuntimeError("Database is not configured or unavailable. This endpoint requires database access.")
    
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Initialize database tables"""
    if DB_AVAILABLE and engine is not None:
        try:
            Base.metadata.create_all(bind=engine)
            logger.info("Database tables initialized")
        except Exception as e:
            logger.warning(f"Could not initialize database: {e}")
    else:
        logger.warning("Skipping database initialization - database not available or not configured")
