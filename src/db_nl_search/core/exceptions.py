"""Custom exceptions for the database query system."""


class DatabaseError(Exception):
    """Base exception for database-related errors."""
    pass


class DatabaseConnectionError(DatabaseError):
    """Exception raised when database connection fails."""
    pass


class QueryValidationError(DatabaseError):
    """Exception raised when SQL query validation fails."""
    pass


class QueryExecutionError(DatabaseError):
    """Exception raised when query execution fails."""
    pass


class LLMError(Exception):
    """Base exception for LLM-related errors."""
    pass


class LLMAPIError(LLMError):
    """Exception raised when LLM API call fails."""
    pass


class QueryTranslationError(LLMError):
    """Exception raised when natural language to SQL translation fails."""
    pass


class SecurityError(Exception):
    """Exception raised for security-related violations."""
    pass


class UnauthorizedQueryError(SecurityError):
    """Exception raised when query contains unauthorized operations."""
    pass


class RateLimitError(Exception):
    """Exception raised when rate limits are exceeded."""
    pass