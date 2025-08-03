"""API routes for the database query system."""

from typing import Dict, List

import structlog
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import JSONResponse

from ..core.exceptions import (
    DatabaseConnectionError,
    DatabaseError,
    QueryTranslationError,
    QueryValidationError,
    UnauthorizedQueryError,
)
from ..models.query import QueryRequest, QueryResponse, QueryResult
from ..models.schema import DatabaseSchema, TableInfo
from ..services.query_service import QueryService

logger = structlog.get_logger(__name__)

router = APIRouter()


def get_query_service(request: Request) -> QueryService:
    """Dependency to get query service from app state."""
    return request.app.state.query_service


@router.post(
    "/query",
    response_model=QueryResponse,
    summary="Execute natural language query",
    description="Translate a natural language question into SQL and execute it against the database."
)
async def execute_query(
    query_request: QueryRequest,
    query_service: QueryService = Depends(get_query_service)
) -> QueryResponse:
    """Execute a natural language query."""
    try:
        logger.info("Processing query request", question=query_request.question)
        response = await query_service.process_query(query_request)
        
        if not response.result.success:
            logger.warning("Query execution failed", error=response.result.error)
        
        return response
        
    except QueryValidationError as e:
        logger.error("Query validation failed", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Query validation failed: {e}"
        )
    
    except UnauthorizedQueryError as e:
        logger.error("Unauthorized query attempt", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Query not authorized: {e}"
        )
    
    except QueryTranslationError as e:
        logger.error("Query translation failed", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Failed to translate query: {e}"
        )
    
    except DatabaseConnectionError as e:
        logger.error("Database connection failed", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connection failed"
        )
    
    except Exception as e:
        logger.error("Unexpected error processing query", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error"
        )


@router.get(
    "/schema",
    response_model=DatabaseSchema,
    summary="Get database schema",
    description="Retrieve the current database schema information including tables and columns."
)
async def get_schema(
    query_service: QueryService = Depends(get_query_service)
) -> DatabaseSchema:
    """Get database schema information."""
    try:
        schema = query_service.get_schema_info()
        if schema is None:
            # Force schema refresh if not cached
            schema = await query_service.refresh_schema()
        
        logger.info("Schema retrieved", table_count=len(schema.tables))
        return schema
        
    except DatabaseError as e:
        logger.error("Failed to retrieve schema", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to retrieve database schema"
        )


@router.post(
    "/schema/refresh",
    response_model=DatabaseSchema,
    summary="Refresh database schema",
    description="Force refresh of the cached database schema information."
)
async def refresh_schema(
    query_service: QueryService = Depends(get_query_service)
) -> DatabaseSchema:
    """Refresh the cached database schema."""
    try:
        logger.info("Refreshing database schema")
        schema = await query_service.refresh_schema()
        logger.info("Schema refreshed", table_count=len(schema.tables))
        return schema
        
    except DatabaseError as e:
        logger.error("Failed to refresh schema", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to refresh database schema"
        )


@router.get(
    "/schema/tables",
    response_model=List[str],
    summary="Get table names",
    description="Get a list of all table names in the database."
)
async def get_table_names(
    query_service: QueryService = Depends(get_query_service)
) -> List[str]:
    """Get list of table names."""
    try:
        schema = query_service.get_schema_info()
        if schema is None:
            schema = await query_service.refresh_schema()
        
        table_names = schema.get_table_names()
        logger.info("Table names retrieved", count=len(table_names))
        return table_names
        
    except DatabaseError as e:
        logger.error("Failed to retrieve table names", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to retrieve table names"
        )


@router.get(
    "/schema/tables/{table_name}",
    response_model=TableInfo,
    summary="Get table information",
    description="Get detailed information about a specific table including columns and relationships."
)
async def get_table_info(
    table_name: str,
    query_service: QueryService = Depends(get_query_service)
) -> TableInfo:
    """Get information about a specific table."""
    try:
        schema = query_service.get_schema_info()
        if schema is None:
            schema = await query_service.refresh_schema()
        
        table_info = schema.get_table(table_name)
        if table_info is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Table '{table_name}' not found"
            )
        
        logger.info("Table info retrieved", table_name=table_name)
        return table_info
        
    except HTTPException:
        raise
    except DatabaseError as e:
        logger.error("Failed to retrieve table info", error=str(e), table_name=table_name)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to retrieve table information"
        )


@router.post(
    "/sql/test",
    response_model=QueryResult,
    summary="Test SQL query",
    description="Test a SQL query directly (for debugging/admin purposes). Limited to 10 rows."
)
async def test_sql_query(
    sql_query: Dict[str, str],
    query_service: QueryService = Depends(get_query_service)
) -> QueryResult:
    """Test a SQL query directly."""
    try:
        sql = sql_query.get("sql", "").strip()
        if not sql:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="SQL query is required"
            )
        
        logger.info("Testing SQL query", sql=sql[:100])
        result = await query_service.test_query(sql, max_rows=10)
        
        return result
        
    except QueryValidationError as e:
        logger.error("SQL test validation failed", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Query validation failed: {e}"
        )
    
    except UnauthorizedQueryError as e:
        logger.error("Unauthorized SQL test attempt", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Query not authorized: {e}"
        )
    
    except DatabaseError as e:
        logger.error("SQL test execution failed", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Query execution failed"
        )


@router.get(
    "/health/database",
    summary="Database health check",
    description="Check if the database connection is healthy."
)
async def database_health_check(
    query_service: QueryService = Depends(get_query_service)
) -> JSONResponse:
    """Check database connection health."""
    try:
        is_connected = await query_service.validate_connection()
        
        if is_connected:
            return JSONResponse(
                status_code=status.HTTP_200_OK,
                content={"status": "healthy", "database": "connected"}
            )
        else:
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content={"status": "unhealthy", "database": "disconnected"}
            )
            
    except Exception as e:
        logger.error("Database health check failed", error=str(e))
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "unhealthy", "error": str(e)}
        )