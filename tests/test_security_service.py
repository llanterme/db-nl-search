"""Tests for the security service."""

import pytest

from db_nl_search.models.schema import ColumnInfo, DatabaseSchema, TableInfo
from db_nl_search.services.security_service import SecurityService


@pytest.fixture
def security_service():
    """Create a security service instance for testing."""
    return SecurityService(max_query_length=1000, max_unions=3)


@pytest.fixture
def sample_schema():
    """Create a sample database schema for testing."""
    users_table = TableInfo(
        name="users",
        columns=[
            ColumnInfo(name="id", type="INTEGER", nullable=False, primary_key=True),
            ColumnInfo(name="name", type="VARCHAR", nullable=False),
            ColumnInfo(name="email", type="VARCHAR", nullable=False),
        ],
        primary_keys=["id"],
        foreign_keys={}
    )
    
    return DatabaseSchema(tables=[users_table])


def test_validate_safe_query(security_service, sample_schema):
    """Test validation of a safe SELECT query."""
    query = "SELECT name, email FROM users WHERE id = 1;"
    
    validation = security_service.validate_query(query, sample_schema)
    
    assert validation.is_valid
    assert validation.is_safe
    assert len(validation.errors) == 0
    assert len(validation.prohibited_operations) == 0


def test_validate_dangerous_query(security_service, sample_schema):
    """Test validation of a dangerous query with prohibited operations."""
    query = "DELETE FROM users WHERE id = 1;"
    
    validation = security_service.validate_query(query, sample_schema)
    
    assert not validation.is_safe
    assert "DELETE" in validation.prohibited_operations


def test_validate_empty_query(security_service, sample_schema):
    """Test validation of an empty query."""
    query = ""
    
    validation = security_service.validate_query(query, sample_schema)
    
    assert not validation.is_valid
    assert not validation.is_safe
    assert "Query cannot be empty" in validation.errors


def test_validate_long_query(security_service, sample_schema):
    """Test validation of an overly long query."""
    query = "SELECT * FROM users WHERE " + "id = 1 AND " * 100 + "name = 'test';"
    
    validation = security_service.validate_query(query, sample_schema)
    
    assert not validation.is_valid
    assert any("Query too long" in error for error in validation.errors)


def test_enforce_row_limit_no_existing_limit(security_service):
    """Test enforcing row limit on query without existing LIMIT."""
    query = "SELECT * FROM users WHERE age > 18"
    max_rows = 100
    
    result = security_service.enforce_row_limit(query, max_rows)
    
    assert "LIMIT 100" in result
    assert result.endswith(";")


def test_enforce_row_limit_with_existing_limit(security_service):
    """Test enforcing row limit on query with existing LIMIT."""
    query = "SELECT * FROM users LIMIT 1000;"
    max_rows = 100
    
    result = security_service.enforce_row_limit(query, max_rows)
    
    assert "LIMIT 100" in result
    assert "LIMIT 1000" not in result


def test_check_prohibited_keywords(security_service):
    """Test detection of prohibited keywords."""
    test_cases = [
        ("SELECT * FROM users", []),
        ("INSERT INTO users VALUES (1, 'test')", ["INSERT"]),
        ("UPDATE users SET name = 'test'", ["UPDATE"]),
        ("DELETE FROM users", ["DELETE"]),
        ("DROP TABLE users", ["DROP"]),
    ]
    
    for query, expected in test_cases:
        found = security_service._check_prohibited_keywords(query)
        assert found == expected


def test_sanitize_query(security_service):
    """Test query sanitization."""
    query = "SELECT * FROM users -- this is a comment\nWHERE id = 1;"
    
    sanitized = security_service.sanitize_query(query)
    
    assert "--" not in sanitized
    assert "\n" not in sanitized
    assert sanitized == "SELECT * FROM users WHERE id = 1;"