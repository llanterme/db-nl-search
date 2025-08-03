"""Query execution service that orchestrates the entire query pipeline."""

import time
from typing import Optional

import structlog

from ..core.database import DatabaseConnector
from ..core.exceptions import QueryExecutionError, QueryValidationError
from ..models.query import QueryRequest, QueryResponse, QueryResult, SQLQuery
from ..models.schema import DatabaseSchema
from .llm_service import LLMService
from .security_service import SecurityService

logger = structlog.get_logger(__name__)


class QueryService:
    """Service that orchestrates the complete query execution pipeline."""

    def __init__(
        self,
        database_connector: DatabaseConnector,
        llm_service: LLMService,
        security_service: SecurityService,
        max_rows_default: int = 100,
        max_rows_absolute: int = 10000
    ) -> None:
        """Initialize query service.
        
        Args:
            database_connector: Database connection manager
            llm_service: LLM integration service
            security_service: SQL security validation service
            max_rows_default: Default row limit for queries
            max_rows_absolute: Absolute maximum rows allowed
        """
        self.db = database_connector
        self.llm = llm_service
        self.security = security_service
        self.max_rows_default = max_rows_default
        self.max_rows_absolute = max_rows_absolute
        self._schema_cache: Optional[DatabaseSchema] = None

    async def process_query(self, request: QueryRequest) -> QueryResponse:
        """Process a natural language query through the complete pipeline.
        
        Args:
            request: Query request with natural language question
            
        Returns:
            Complete query response with results
        """
        start_time = time.time()
        
        try:
            # Ensure database connection
            if not self.db.is_connected:
                await self.db.connect()
            
            # Get database schema (with caching)
            schema = await self._get_schema()
            
            # Translate natural language to SQL
            sql_query = await self.llm.translate_to_sql(request.question, schema)
            logger.info("SQL generated", sql=sql_query.sql, confidence=sql_query.confidence)
            
            # Validate query security and correctness
            validation = self.security.validate_query(sql_query.sql, schema)
            
            if not validation.is_valid:
                raise QueryValidationError(f"Query validation failed: {', '.join(validation.errors)}")
            
            if not validation.is_safe:
                raise QueryValidationError(
                    f"Query contains prohibited operations: {', '.join(validation.prohibited_operations)}"
                )
            
            # Enforce row limits
            max_rows = min(request.max_rows, self.max_rows_absolute)
            safe_sql = self.security.enforce_row_limit(sql_query.sql, max_rows)
            
            # Execute query
            result = await self._execute_query(safe_sql, request.timeout)
            
            # Generate natural language response if requested
            natural_response = None
            if request.include_explanation and result.success:
                try:
                    natural_response = await self.llm.generate_natural_response(
                        request.question, result.data, result.row_count
                    )
                except Exception as e:
                    logger.warning("Failed to generate natural response", error=str(e))
            
            processing_time = (time.time() - start_time) * 1000
            
            return QueryResponse(
                original_question=request.question,
                generated_sql=sql_query,
                result=result,
                natural_language_response=natural_response,
                processing_time_ms=processing_time
            )
            
        except Exception as e:
            processing_time = (time.time() - start_time) * 1000
            logger.error("Query processing failed", error=str(e), question=request.question)
            
            # Return error response
            return QueryResponse(
                original_question=request.question,
                generated_sql=SQLQuery(
                    sql="",
                    confidence=0.0,
                    explanation=f"Query processing failed: {e}"
                ),
                result=QueryResult(
                    success=False,
                    execution_time_ms=0.0,
                    error=str(e)
                ),
                processing_time_ms=processing_time
            )

    async def _get_schema(self) -> DatabaseSchema:
        """Get database schema with caching."""
        if self._schema_cache is None:
            logger.info("Introspecting database schema")
            self._schema_cache = await self.db.introspect_schema()
            logger.info("Schema cached", table_count=len(self._schema_cache.tables))
        
        return self._schema_cache

    async def _execute_query(self, sql: str, timeout: int) -> QueryResult:
        """Execute SQL query and return structured results."""
        start_time = time.time()
        
        try:
            # Set query timeout on database connector
            original_timeout = self.db.query_timeout
            self.db.query_timeout = timeout
            
            try:
                # Execute query
                data = await self.db.execute_query(sql)
                execution_time = (time.time() - start_time) * 1000
                
                # Extract column names from first row if data exists
                columns = list(data[0].keys()) if data else []
                
                logger.info("Query executed successfully", 
                           row_count=len(data), 
                           execution_time_ms=execution_time)
                
                return QueryResult(
                    success=True,
                    data=data,
                    row_count=len(data),
                    execution_time_ms=execution_time,
                    columns=columns
                )
                
            finally:
                # Restore original timeout
                self.db.query_timeout = original_timeout
                
        except Exception as e:
            execution_time = (time.time() - start_time) * 1000
            logger.error("Query execution failed", error=str(e), sql=sql[:200])
            
            return QueryResult(
                success=False,
                execution_time_ms=execution_time,
                error=str(e)
            )

    async def refresh_schema(self) -> DatabaseSchema:
        """Refresh the cached database schema."""
        logger.info("Refreshing database schema cache")
        self._schema_cache = None
        return await self._get_schema()

    async def validate_connection(self) -> bool:
        """Validate database connection status."""
        return await self.db.validate_connection()

    def get_schema_info(self) -> Optional[DatabaseSchema]:
        """Get cached schema information without refresh."""
        return self._schema_cache

    async def test_query(self, sql: str, max_rows: int = 10) -> QueryResult:
        """Test a SQL query directly (for debugging/admin purposes).
        
        Args:
            sql: SQL query to test
            max_rows: Maximum rows to return
            
        Returns:
            Query execution result
        """
        if not self.db.is_connected:
            await self.db.connect()
        
        # Get schema for validation
        schema = await self._get_schema()
        
        # Validate query
        validation = self.security.validate_query(sql, schema)
        
        if not validation.is_safe:
            raise QueryValidationError(
                f"Query contains prohibited operations: {', '.join(validation.prohibited_operations)}"
            )
        
        # Enforce row limit and execute
        safe_sql = self.security.enforce_row_limit(sql, max_rows)
        return await self._execute_query(safe_sql, 30)