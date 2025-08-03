"""Query-related data models."""

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    """Request model for natural language query."""
    
    question: str = Field(..., min_length=1, description="Natural language question")
    database_id: Optional[str] = Field(None, description="Database identifier")
    max_rows: int = Field(100, ge=1, le=10000, description="Maximum number of rows to return")
    include_explanation: bool = Field(False, description="Whether to include query explanation")
    timeout: int = Field(30, ge=1, le=300, description="Query timeout in seconds")


class SQLQuery(BaseModel):
    """Generated SQL query information."""
    
    sql: str = Field(..., description="Generated SQL query")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence score")
    explanation: Optional[str] = Field(None, description="Query explanation")
    tables_used: List[str] = Field(default_factory=list, description="Tables referenced in query")
    estimated_rows: Optional[int] = Field(None, description="Estimated number of result rows")


class QueryResult(BaseModel):
    """Query execution result."""
    
    success: bool = Field(..., description="Whether query executed successfully")
    data: List[Dict[str, Any]] = Field(default_factory=list, description="Query result data")
    row_count: int = Field(0, description="Number of rows returned")
    execution_time_ms: float = Field(..., description="Query execution time in milliseconds")
    columns: List[str] = Field(default_factory=list, description="Column names in result")
    error: Optional[str] = Field(None, description="Error message if query failed")


class QueryResponse(BaseModel):
    """Complete response for a natural language query."""
    
    original_question: str = Field(..., description="Original natural language question")
    generated_sql: SQLQuery = Field(..., description="Generated SQL query")
    result: QueryResult = Field(..., description="Query execution result")
    natural_language_response: Optional[str] = Field(None, description="Natural language response")
    processing_time_ms: float = Field(..., description="Total processing time in milliseconds")


class QueryValidation(BaseModel):
    """SQL query validation result."""
    
    is_valid: bool = Field(..., description="Whether query is valid")
    is_safe: bool = Field(..., description="Whether query is safe to execute")
    errors: List[str] = Field(default_factory=list, description="Validation errors")
    warnings: List[str] = Field(default_factory=list, description="Validation warnings")
    prohibited_operations: List[str] = Field(default_factory=list, description="Prohibited operations found")
    tables_accessed: List[str] = Field(default_factory=list, description="Tables that would be accessed")