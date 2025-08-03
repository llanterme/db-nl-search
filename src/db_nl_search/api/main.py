"""FastAPI application main module."""

from contextlib import asynccontextmanager
from typing import AsyncGenerator

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from ..core.database import DatabaseConnector
from ..services.llm_service import LLMService
from ..services.query_service import QueryService
from ..services.security_service import SecurityService
from ..utils.config import Settings, get_settings, validate_settings
from ..utils.logging import configure_logging
from .routes import router

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan manager."""
    settings = get_settings()
    
    # Configure logging
    configure_logging(settings.log_level, settings.log_format)
    logger.info("Application starting", version="0.1.0")
    
    # Validate settings
    validate_settings(settings)
    
    # Initialize services
    db_connector = DatabaseConnector(
        database_url=settings.database_url,
        query_timeout=settings.query_timeout
    )
    
    llm_service = LLMService(
        api_key=settings.openai_api_key,
        model=settings.llm_model,
        max_tokens=settings.llm_max_tokens,
        temperature=settings.llm_temperature
    )
    
    security_service = SecurityService(
        max_query_length=settings.max_query_length,
        max_unions=settings.max_unions
    )
    
    query_service = QueryService(
        database_connector=db_connector,
        llm_service=llm_service,
        security_service=security_service,
        max_rows_default=settings.max_rows_default,
        max_rows_absolute=settings.max_rows_absolute
    )
    
    # Connect to database
    try:
        await db_connector.connect()
        logger.info("Database connection established")
    except Exception as e:
        logger.error("Failed to connect to database", error=str(e))
        raise
    
    # Store services in app state
    app.state.settings = settings
    app.state.query_service = query_service
    app.state.db_connector = db_connector
    
    logger.info("Application startup complete")
    
    yield
    
    # Cleanup
    logger.info("Application shutting down")
    await db_connector.disconnect()
    logger.info("Application shutdown complete")


def create_app() -> FastAPI:
    """Create and configure FastAPI application."""
    app = FastAPI(
        title="Database Natural Language Query System",
        description="Translate natural language questions into SQL queries with LLM integration",
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan
    )
    
    # Add CORS middleware
    settings = get_settings()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=settings.cors_methods,
        allow_headers=["*"],
    )
    
    # Include routes
    app.include_router(router, prefix="/api/v1")
    
    @app.get("/health")
    async def health_check():
        """Health check endpoint."""
        return {"status": "healthy", "version": "0.1.0"}
    
    @app.get("/")
    async def root():
        """Root endpoint."""
        return {
            "message": "Database Natural Language Query System",
            "version": "0.1.0",
            "docs": "/docs"
        }
    
    return app


# Create app instance
app = create_app()