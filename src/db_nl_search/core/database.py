"""Database connection and schema introspection functionality."""

import asyncio
from typing import Any, Dict, List, Optional, Union
from urllib.parse import urlparse

import structlog
from sqlalchemy import MetaData, Table, text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine
from sqlalchemy.sql import Select

from ..models.schema import ColumnInfo, DatabaseSchema, TableInfo
from .exceptions import DatabaseConnectionError, DatabaseError

logger = structlog.get_logger(__name__)


class DatabaseConnector:
    """Manages database connections and schema introspection."""

    def __init__(self, database_url: str, query_timeout: int = 30) -> None:
        """Initialize database connector.
        
        Args:
            database_url: Database connection URL
            query_timeout: Query execution timeout in seconds
        """
        self.database_url = database_url
        self.query_timeout = query_timeout
        self._engine: Optional[AsyncEngine] = None
        self._session_factory: Optional[async_sessionmaker] = None
        self._metadata: Optional[MetaData] = None
        
    async def connect(self) -> None:
        """Establish database connection."""
        try:
            self._engine = self._create_engine()
            self._session_factory = async_sessionmaker(
                self._engine, expire_on_commit=False
            )
            
            # Test connection
            async with self._engine.begin() as conn:
                await conn.execute(text("SELECT 1"))
                
            logger.info("Database connection established", url=self._get_safe_url())
            
        except Exception as e:
            logger.error("Failed to connect to database", error=str(e))
            raise DatabaseConnectionError(f"Failed to connect to database: {e}") from e
    
    async def disconnect(self) -> None:
        """Close database connection."""
        if self._engine:
            await self._engine.dispose()
            self._engine = None
            self._session_factory = None
            self._metadata = None
            logger.info("Database connection closed")
    
    def _create_engine(self) -> AsyncEngine:
        """Create async database engine based on URL."""
        parsed_url = urlparse(self.database_url)
        
        # Convert sync URLs to async equivalents
        if parsed_url.scheme == "postgresql":
            async_url = self.database_url.replace("postgresql://", "postgresql+asyncpg://")
        elif parsed_url.scheme == "mysql":
            async_url = self.database_url.replace("mysql://", "mysql+aiomysql://")
        elif parsed_url.scheme == "sqlite":
            async_url = self.database_url.replace("sqlite://", "sqlite+aiosqlite://")
        else:
            async_url = self.database_url
        
        return create_async_engine(
            async_url,
            echo=False,
            pool_pre_ping=True,
            pool_recycle=3600,
        )
    
    def _get_safe_url(self) -> str:
        """Get database URL with credentials masked."""
        parsed = urlparse(self.database_url)
        if parsed.password:
            safe_url = self.database_url.replace(parsed.password, "***")
        else:
            safe_url = self.database_url
        return safe_url
    
    async def introspect_schema(self) -> DatabaseSchema:
        """Introspect database schema and return structured information."""
        if not self._engine:
            raise DatabaseError("Database not connected")
        
        try:
            async with self._engine.begin() as conn:
                self._metadata = MetaData()
                await conn.run_sync(self._metadata.reflect)
            
            return self._build_schema_info()
            
        except Exception as e:
            logger.error("Schema introspection failed", error=str(e))
            raise DatabaseError(f"Schema introspection failed: {e}") from e
    
    def _build_schema_info(self) -> DatabaseSchema:
        """Build structured schema information from metadata."""
        if not self._metadata:
            raise DatabaseError("Metadata not available")
        
        tables = []
        for table_name, table in self._metadata.tables.items():
            columns = self._extract_column_info(table)
            tables.append(TableInfo(
                name=table_name,
                columns=columns,
                primary_keys=[col.name for col in table.primary_key.columns],
                foreign_keys=self._extract_foreign_keys(table)
            ))
        
        return DatabaseSchema(tables=tables)
    
    def _extract_column_info(self, table: Table) -> List[ColumnInfo]:
        """Extract column information from table."""
        columns = []
        for column in table.columns:
            columns.append(ColumnInfo(
                name=column.name,
                type=str(column.type),
                nullable=column.nullable,
                default=str(column.default) if column.default else None,
                primary_key=column.primary_key
            ))
        return columns
    
    def _extract_foreign_keys(self, table: Table) -> Dict[str, str]:
        """Extract foreign key relationships."""
        foreign_keys = {}
        for fk in table.foreign_keys:
            foreign_keys[fk.parent.name] = f"{fk.column.table.name}.{fk.column.name}"
        return foreign_keys
    
    async def execute_query(
        self, 
        query: Union[str, Select], 
        parameters: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Execute a query and return results."""
        if not self._session_factory:
            raise DatabaseError("Database not connected")
        
        try:
            async with self._session_factory() as session:
                if isinstance(query, str):
                    stmt = text(query)
                else:
                    stmt = query
                
                # Execute with timeout
                result = await asyncio.wait_for(
                    session.execute(stmt, parameters or {}),
                    timeout=self.query_timeout
                )
                
                # Convert to list of dictionaries
                rows = []
                for row in result:
                    rows.append(dict(row._mapping))
                
                logger.info("Query executed successfully", row_count=len(rows))
                return rows
                
        except asyncio.TimeoutError:
            logger.error("Query execution timeout", timeout=self.query_timeout)
            raise DatabaseError(f"Query execution timeout after {self.query_timeout}s")
        except Exception as e:
            logger.error("Query execution failed", error=str(e))
            raise DatabaseError(f"Query execution failed: {e}") from e
    
    async def validate_connection(self) -> bool:
        """Validate that database connection is active."""
        if not self._engine:
            return False
        
        try:
            async with self._engine.begin() as conn:
                await conn.execute(text("SELECT 1"))
            return True
        except Exception:
            return False
    
    @property
    def is_connected(self) -> bool:
        """Check if database is connected."""
        return self._engine is not None