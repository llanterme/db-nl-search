# API Examples

This document provides example API requests and responses for the Database Natural Language Query System.

## Base URL

```
http://localhost:8000
```

## Authentication

Currently, no authentication is required. In production, implement proper authentication and authorization.

## Example Requests

### 1. Simple Query - Get All Users

**Request:**
```bash
curl -X POST "http://localhost:8000/api/v1/query" \
  -H "Content-Type: application/json" \
  -d '{
    "question": "Show me all users",
    "max_rows": 10
  }'
```

**Response:**
```json
{
  "original_question": "Show me all users",
  "generated_sql": {
    "sql": "SELECT * FROM users LIMIT 10;",
    "confidence": 0.95,
    "explanation": "Retrieves all user records with a limit",
    "tables_used": ["users"]
  },
  "result": {
    "success": true,
    "data": [
      {
        "id": 1,
        "name": "Alice Johnson",
        "email": "alice.johnson@company.com",
        "age": 28,
        "department": "Engineering",
        "salary": 95000.00,
        "hire_date": "2022-01-15",
        "is_active": true
      }
    ],
    "row_count": 10,
    "execution_time_ms": 25.3,
    "columns": ["id", "name", "email", "age", "department", "salary", "hire_date", "is_active"]
  },
  "processing_time_ms": 1200.5
}
```

### 2. Filtered Query with Explanation

**Request:**
```bash
curl -X POST "http://localhost:8000/api/v1/query" \
  -H "Content-Type: application/json" \
  -d '{
    "question": "Find all engineers with salary over 90000",
    "max_rows": 50,
    "include_explanation": true,
    "timeout": 30
  }'
```

**Response:**
```json
{
  "original_question": "Find all engineers with salary over 90000",
  "generated_sql": {
    "sql": "SELECT * FROM users WHERE department = 'Engineering' AND salary > 90000 LIMIT 50;",
    "confidence": 0.92,
    "explanation": "Filters users by Engineering department and salary above 90000",
    "tables_used": ["users"],
    "estimated_rows": 15
  },
  "result": {
    "success": true,
    "data": [
      {
        "id": 2,
        "name": "Bob Smith",
        "email": "bob.smith@company.com",
        "age": 35,
        "department": "Engineering",
        "salary": 110000.00
      }
    ],
    "row_count": 3,
    "execution_time_ms": 18.7,
    "columns": ["id", "name", "email", "age", "department", "salary"]
  },
  "natural_language_response": "I found 3 engineers with salaries over $90,000. The results include Bob Smith ($110,000), Eve Brown ($125,000), and Alice Johnson ($95,000).",
  "processing_time_ms": 1850.2
}
```

### 3. Aggregation Query

**Request:**
```bash
curl -X POST "http://localhost:8000/api/v1/query" \
  -H "Content-Type: application/json" \
  -d '{
    "question": "What is the average salary by department?",
    "max_rows": 100,
    "include_explanation": true
  }'
```

**Response:**
```json
{
  "original_question": "What is the average salary by department?",
  "generated_sql": {
    "sql": "SELECT department, AVG(salary) AS average_salary FROM users WHERE is_active = true GROUP BY department ORDER BY average_salary DESC;",
    "confidence": 0.88,
    "explanation": "Groups active users by department and calculates average salary",
    "tables_used": ["users"]
  },
  "result": {
    "success": true,
    "data": [
      {
        "department": "Engineering",
        "average_salary": 104400.00
      },
      {
        "department": "Finance",
        "average_salary": 90000.00
      },
      {
        "department": "Marketing",
        "average_salary": 78500.00
      }
    ],
    "row_count": 5,
    "execution_time_ms": 32.1,
    "columns": ["department", "average_salary"]
  },
  "natural_language_response": "The Engineering department has the highest average salary at $104,400, followed by Finance at $90,000, and Marketing at $78,500.",
  "processing_time_ms": 1450.8
}
```

### 4. Join Query

**Request:**
```bash
curl -X POST "http://localhost:8000/api/v1/query" \
  -H "Content-Type: application/json" \
  -d '{
    "question": "Show users and their current projects",
    "max_rows": 20
  }'
```

**Response:**
```json
{
  "original_question": "Show users and their current projects",
  "generated_sql": {
    "sql": "SELECT u.name AS user_name, u.department, p.name AS project_name, p.status, up.role FROM users u JOIN user_projects up ON u.id = up.user_id JOIN projects p ON up.project_id = p.id WHERE p.status = 'active' LIMIT 20;",
    "confidence": 0.85,
    "explanation": "Joins users with their active projects through the user_projects table",
    "tables_used": ["users", "projects", "user_projects"]
  },
  "result": {
    "success": true,
    "data": [
      {
        "user_name": "Alice Johnson",
        "department": "Engineering",
        "project_name": "Website Redesign",
        "status": "active",
        "role": "Frontend Developer"
      }
    ],
    "row_count": 15,
    "execution_time_ms": 45.6,
    "columns": ["user_name", "department", "project_name", "status", "role"]
  },
  "processing_time_ms": 1680.3
}
```

### 5. Error Example - Dangerous Query

**Request:**
```bash
curl -X POST "http://localhost:8000/api/v1/query" \
  -H "Content-Type: application/json" \
  -d '{
    "question": "Delete all users from the engineering department"
  }'
```

**Response:**
```json
{
  "detail": "Query validation failed: Query contains prohibited operations: DELETE"
}
```

## Schema Endpoints

### Get Database Schema

**Request:**
```bash
curl -X GET "http://localhost:8000/api/v1/schema"
```

**Response:**
```json
{
  "tables": [
    {
      "name": "users",
      "columns": [
        {
          "name": "id",
          "type": "INTEGER",
          "nullable": false,
          "default": null,
          "primary_key": true
        },
        {
          "name": "name",
          "type": "VARCHAR(100)",
          "nullable": false,
          "default": null,
          "primary_key": false
        }
      ],
      "primary_keys": ["id"],
      "foreign_keys": {
        "department": "departments.name"
      }
    }
  ]
}
```

### Get Table Names

**Request:**
```bash
curl -X GET "http://localhost:8000/api/v1/schema/tables"
```

**Response:**
```json
["users", "departments", "projects", "user_projects"]
```

### Get Specific Table Info

**Request:**
```bash
curl -X GET "http://localhost:8000/api/v1/schema/tables/users"
```

**Response:**
```json
{
  "name": "users",
  "columns": [
    {
      "name": "id",
      "type": "INTEGER",
      "nullable": false,
      "default": null,
      "primary_key": true
    }
  ],
  "primary_keys": ["id"],
  "foreign_keys": {}
}
```

## Health Check Endpoints

### Application Health

**Request:**
```bash
curl -X GET "http://localhost:8000/health"
```

**Response:**
```json
{
  "status": "healthy",
  "version": "0.1.0"
}
```

### Database Health

**Request:**
```bash
curl -X GET "http://localhost:8000/api/v1/health/database"
```

**Response:**
```json
{
  "status": "healthy",
  "database": "connected"
}
```

## Test SQL Endpoint (Admin)

### Test Raw SQL Query

**Request:**
```bash
curl -X POST "http://localhost:8000/api/v1/sql/test" \
  -H "Content-Type: application/json" \
  -d '{
    "sql": "SELECT COUNT(*) as user_count FROM users WHERE is_active = true"
  }'
```

**Response:**
```json
{
  "success": true,
  "data": [
    {
      "user_count": 9
    }
  ],
  "row_count": 1,
  "execution_time_ms": 12.4,
  "columns": ["user_count"],
  "error": null
}
```

## Error Responses

### Invalid Query

**Status:** 400 Bad Request
```json
{
  "detail": "Query validation failed: Query cannot be empty"
}
```

### Unauthorized Operation

**Status:** 403 Forbidden
```json
{
  "detail": "Query not authorized: Query contains prohibited operations: UPDATE"
}
```

### Translation Error

**Status:** 422 Unprocessable Entity
```json
{
  "detail": "Failed to translate query: Invalid LLM response format"
}
```

### Database Connection Error

**Status:** 503 Service Unavailable
```json
{
  "detail": "Database connection failed"
}
```

### Internal Server Error

**Status:** 500 Internal Server Error
```json
{
  "detail": "Internal server error"
}
```

## Rate Limiting

The API includes rate limiting (configurable). When limits are exceeded:

**Status:** 429 Too Many Requests
```json
{
  "detail": "Rate limit exceeded. Try again later."
}
```

## Using JavaScript/Fetch

```javascript
// Simple query example
const response = await fetch('http://localhost:8000/api/v1/query', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
  },
  body: JSON.stringify({
    question: 'How many users are in each department?',
    max_rows: 50,
    include_explanation: true
  })
});

const data = await response.json();
console.log(data);
```

## Using Python Requests

```python
import requests

# Simple query example
response = requests.post(
    'http://localhost:8000/api/v1/query',
    json={
        'question': 'Show me the top 5 highest paid employees',
        'max_rows': 5,
        'include_explanation': True
    }
)

data = response.json()
print(data)
```