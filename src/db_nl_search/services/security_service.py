"""SQL security and validation service."""

import re
from typing import List, Set

import sqlparse
import structlog
from sqlparse import sql, tokens

from ..core.exceptions import SecurityError, UnauthorizedQueryError
from ..models.query import QueryValidation
from ..models.schema import DatabaseSchema

logger = structlog.get_logger(__name__)


class SecurityService:
    """Service for validating and securing SQL queries."""

    # Prohibited SQL keywords that indicate write operations
    PROHIBITED_KEYWORDS = {
        'INSERT', 'UPDATE', 'DELETE', 'DROP', 'CREATE', 'ALTER', 'TRUNCATE',
        'MERGE', 'REPLACE', 'GRANT', 'REVOKE', 'COMMIT', 'ROLLBACK', 
        'SAVEPOINT', 'LOCK', 'UNLOCK', 'EXEC', 'EXECUTE', 'CALL'
    }
    
    # Potentially dangerous functions
    DANGEROUS_FUNCTIONS = {
        'LOAD_FILE', 'INTO OUTFILE', 'INTO DUMPFILE', 'SYSTEM',
        'SHELL', 'EVAL', 'EXECUTE', 'EXEC', 'SP_EXECUTESQL'
    }
    
    # Comment patterns that could be used for SQL injection
    COMMENT_PATTERNS = [
        r'--',         # SQL line comments
        r'/\*.*?\*/',  # SQL block comments
        r'#',          # MySQL line comments
    ]

    def __init__(self, max_query_length: int = 10000, max_unions: int = 5) -> None:
        """Initialize security service.
        
        Args:
            max_query_length: Maximum allowed query length
            max_unions: Maximum number of UNION clauses allowed
        """
        self.max_query_length = max_query_length
        self.max_unions = max_unions

    def validate_query(self, sql_query: str, schema: DatabaseSchema) -> QueryValidation:
        """Validate SQL query for security and correctness.
        
        Args:
            sql_query: SQL query to validate
            schema: Database schema for validation
            
        Returns:
            Validation result with security assessment
        """
        errors = []
        warnings = []
        prohibited_operations = []
        tables_accessed = []
        
        try:
            # Basic validation
            if not sql_query.strip():
                errors.append("Query cannot be empty")
                return QueryValidation(
                    is_valid=False,
                    is_safe=False,
                    errors=errors,
                    warnings=warnings,
                    prohibited_operations=prohibited_operations,
                    tables_accessed=tables_accessed
                )
            
            # Length check
            if len(sql_query) > self.max_query_length:
                errors.append(f"Query too long (max {self.max_query_length} characters)")
            
            # Parse SQL
            try:
                parsed = sqlparse.parse(sql_query)[0]
            except Exception as e:
                errors.append(f"SQL parsing failed: {e}")
                return QueryValidation(
                    is_valid=False,
                    is_safe=False,
                    errors=errors,
                    warnings=warnings,
                    prohibited_operations=prohibited_operations,
                    tables_accessed=tables_accessed
                )
            
            # Security validations
            prohibited_operations.extend(self._check_prohibited_keywords(sql_query))
            prohibited_operations.extend(self._check_dangerous_functions(sql_query))
            
            # Structure validations
            union_count = self._count_unions(sql_query)
            if union_count > self.max_unions:
                warnings.append(f"High number of UNION clauses ({union_count})")
            
            # Extract table names
            tables_accessed = self._extract_table_names(parsed)
            
            # Validate table existence
            invalid_tables = self._validate_table_existence(tables_accessed, schema)
            if invalid_tables:
                errors.append(f"Unknown tables: {', '.join(invalid_tables)}")
            
            # Check for suspicious patterns
            suspicious_patterns = self._check_suspicious_patterns(sql_query)
            if suspicious_patterns:
                warnings.extend(suspicious_patterns)
            
            is_valid = len(errors) == 0
            is_safe = len(prohibited_operations) == 0 and is_valid
            
            if prohibited_operations:
                logger.warning("Prohibited operations detected", 
                             operations=prohibited_operations, 
                             query=sql_query[:100])
            
            return QueryValidation(
                is_valid=is_valid,
                is_safe=is_safe,
                errors=errors,
                warnings=warnings,
                prohibited_operations=prohibited_operations,
                tables_accessed=tables_accessed
            )
            
        except Exception as e:
            logger.error("Query validation failed", error=str(e))
            return QueryValidation(
                is_valid=False,
                is_safe=False,
                errors=[f"Validation error: {e}"],
                warnings=warnings,
                prohibited_operations=prohibited_operations,
                tables_accessed=tables_accessed
            )

    def _check_prohibited_keywords(self, query: str) -> List[str]:
        """Check for prohibited SQL keywords."""
        query_upper = query.upper()
        found_keywords = []
        
        for keyword in self.PROHIBITED_KEYWORDS:
            # Use word boundaries to avoid false positives
            pattern = r'\b' + re.escape(keyword) + r'\b'
            if re.search(pattern, query_upper):
                found_keywords.append(keyword)
        
        return found_keywords

    def _check_dangerous_functions(self, query: str) -> List[str]:
        """Check for dangerous SQL functions."""
        query_upper = query.upper()
        found_functions = []
        
        for function in self.DANGEROUS_FUNCTIONS:
            if function in query_upper:
                found_functions.append(function)
        
        return found_functions

    def _count_unions(self, query: str) -> int:
        """Count number of UNION clauses in query."""
        query_upper = query.upper()
        return len(re.findall(r'\bUNION\b', query_upper))

    def _extract_table_names(self, parsed: sql.Statement) -> List[str]:
        """Extract table names from parsed SQL."""
        tables = set()
        
        def extract_from_token(token):
            if token.ttype is tokens.Name and hasattr(token, 'value'):
                # Check if this might be a table name (simple heuristic)
                if isinstance(token.parent, sql.IdentifierList):
                    tables.add(token.value)
                elif isinstance(token.parent, sql.Identifier):
                    tables.add(token.value)
            
            if hasattr(token, 'tokens'):
                for subtoken in token.tokens:
                    extract_from_token(subtoken)
        
        # Look for FROM and JOIN clauses
        for token in parsed.flatten():
            if token.ttype is tokens.Keyword and token.value.upper() in ('FROM', 'JOIN', 'INNER JOIN', 'LEFT JOIN', 'RIGHT JOIN'):
                # The next identifier token might be a table name
                continue
            
            if token.ttype is tokens.Name:
                # This is a simplified approach - in production you'd want more sophisticated parsing
                tables.add(token.value)
        
        # Filter out common SQL keywords that might be detected as names
        sql_keywords = {'SELECT', 'WHERE', 'ORDER', 'BY', 'GROUP', 'HAVING', 'LIMIT', 'OFFSET'}
        tables = {t for t in tables if t.upper() not in sql_keywords and len(t) > 0}
        
        return list(tables)

    def _validate_table_existence(self, tables: List[str], schema: DatabaseSchema) -> List[str]:
        """Validate that referenced tables exist in schema."""
        schema_tables = set(schema.get_table_names())
        invalid_tables = []
        
        for table in tables:
            if table not in schema_tables:
                invalid_tables.append(table)
        
        return invalid_tables

    def _check_suspicious_patterns(self, query: str) -> List[str]:
        """Check for suspicious patterns that might indicate injection attempts."""
        warnings = []
        query_upper = query.upper()
        
        # Check for excessive comments
        comment_count = sum(len(re.findall(pattern, query, re.DOTALL)) 
                          for pattern in self.COMMENT_PATTERNS)
        if comment_count > 5:
            warnings.append("Excessive use of SQL comments")
        
        # Check for string concatenation that might be injection
        if re.search(r'[\'"]\s*\+\s*[\'"]', query):
            warnings.append("Suspicious string concatenation detected")
        
        # Check for multiple statements (semicolon followed by non-whitespace)
        if re.search(r';\s*\w', query):
            warnings.append("Multiple SQL statements detected")
        
        # Check for nested queries (very basic check)
        select_count = len(re.findall(r'\bSELECT\b', query_upper))
        if select_count > 3:
            warnings.append(f"High number of nested SELECT statements ({select_count})")
        
        # Check for attempts to access system tables (basic patterns)
        system_patterns = [
            r'\binformation_schema\b',
            r'\bsys\.',
            r'\bmaster\.',
            r'\bmysql\.',
            r'\bpg_catalog\b'
        ]
        
        for pattern in system_patterns:
            if re.search(pattern, query, re.IGNORECASE):
                warnings.append("Access to system tables detected")
                break
        
        return warnings

    def enforce_row_limit(self, query: str, max_rows: int) -> str:
        """Enforce row limit on query by adding LIMIT clause if not present."""
        query_upper = query.upper().strip()
        
        # Remove trailing semicolon for processing
        if query_upper.endswith(';'):
            query = query[:-1].strip()
            query_upper = query_upper[:-1].strip()
        
        # Check if LIMIT already exists
        if 'LIMIT' not in query_upper:
            query += f' LIMIT {max_rows}'
        else:
            # Parse existing limit and enforce maximum
            limit_match = re.search(r'LIMIT\s+(\d+)', query_upper)
            if limit_match:
                existing_limit = int(limit_match.group(1))
                if existing_limit > max_rows:
                    # Replace with enforced limit
                    query = re.sub(r'LIMIT\s+\d+', f'LIMIT {max_rows}', query, flags=re.IGNORECASE)
        
        return query + ';'

    def sanitize_query(self, query: str) -> str:
        """Sanitize query by removing potentially dangerous elements."""
        # Remove SQL comments
        for pattern in self.COMMENT_PATTERNS:
            query = re.sub(pattern, '', query, flags=re.DOTALL)
        
        # Normalize whitespace
        query = ' '.join(query.split())
        
        return query.strip()