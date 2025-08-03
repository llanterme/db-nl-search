"""LLM service for natural language to SQL translation."""

import json
import re
from typing import Optional

import structlog
from openai import AsyncOpenAI
from pydantic import BaseModel

from ..core.exceptions import LLMAPIError, QueryTranslationError
from ..models.query import SQLQuery
from ..models.schema import DatabaseSchema

logger = structlog.get_logger(__name__)


class LLMResponse(BaseModel):
    """Structured response from LLM."""
    
    sql: str
    confidence: float
    explanation: str
    tables_used: list[str]
    estimated_rows: Optional[int] = None


class LLMService:
    """Service for interacting with Language Learning Models."""

    def __init__(
        self,
        api_key: str,
        model: str = "gpt-4o-mini",
        max_tokens: int = 1000,
        temperature: float = 0.1
    ) -> None:
        """Initialize LLM service.
        
        Args:
            api_key: OpenAI API key
            model: Model to use for translation
            max_tokens: Maximum tokens in response
            temperature: Sampling temperature
        """
        self.client = AsyncOpenAI(api_key=api_key)
        self.model = model
        self.max_tokens = max_tokens
        self.temperature = temperature

    async def translate_to_sql(
        self,
        question: str,
        schema: DatabaseSchema
    ) -> SQLQuery:
        """Translate natural language question to SQL query.
        
        Args:
            question: Natural language question
            schema: Database schema information
            
        Returns:
            Generated SQL query with metadata
        """
        try:
            prompt = self._build_prompt(question, schema)
            response = await self._call_llm(prompt)
            return self._parse_response(response)
            
        except Exception as e:
            logger.error("SQL translation failed", error=str(e), question=question)
            raise QueryTranslationError(f"Failed to translate question to SQL: {e}") from e

    def _build_prompt(self, question: str, schema: DatabaseSchema) -> str:
        """Build prompt for LLM with schema context."""
        schema_context = schema.to_context_string()
        
        return f"""You are a SQL expert. Convert the natural language question to a SQL query.

Database Schema:
{schema_context}

Rules:
1. Only use SELECT statements (no INSERT, UPDATE, DELETE, DROP, etc.)
2. Use proper JOIN syntax when referencing multiple tables
3. Apply appropriate WHERE clauses for filtering
4. Use LIMIT to prevent excessive results
5. Return valid SQL that matches the exact table and column names from the schema

Question: {question}

Respond with a JSON object containing:
- "sql": the SQL query string
- "confidence": confidence score between 0 and 1
- "explanation": brief explanation of the query logic
- "tables_used": array of table names referenced
- "estimated_rows": estimated number of result rows (optional)

Example response:
{{
    "sql": "SELECT name, email FROM users WHERE age > 18 LIMIT 100",
    "confidence": 0.95,
    "explanation": "Retrieves name and email for users older than 18",
    "tables_used": ["users"],
    "estimated_rows": 50
}}"""

    async def _call_llm(self, prompt: str) -> str:
        """Make API call to LLM."""
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are a SQL expert that converts natural language to SQL queries. Always respond with valid JSON."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                max_tokens=self.max_tokens,
                temperature=self.temperature,
                response_format={"type": "json_object"}
            )
            
            content = response.choices[0].message.content
            if not content:
                raise LLMAPIError("Empty response from LLM")
            
            logger.info("LLM API call successful", 
                       model=self.model, 
                       tokens_used=response.usage.total_tokens if response.usage else 0)
            
            return content
            
        except Exception as e:
            logger.error("LLM API call failed", error=str(e))
            raise LLMAPIError(f"LLM API call failed: {e}") from e

    def _parse_response(self, response: str) -> SQLQuery:
        """Parse LLM response into structured format."""
        try:
            # Clean response and parse JSON
            cleaned_response = self._clean_json_response(response)
            parsed = json.loads(cleaned_response)
            
            # Validate required fields
            llm_response = LLMResponse(**parsed)
            
            # Clean and validate SQL
            sql = self._clean_sql(llm_response.sql)
            
            return SQLQuery(
                sql=sql,
                confidence=llm_response.confidence,
                explanation=llm_response.explanation,
                tables_used=llm_response.tables_used,
                estimated_rows=llm_response.estimated_rows
            )
            
        except (json.JSONDecodeError, ValueError) as e:
            logger.error("Failed to parse LLM response", error=str(e), response=response)
            raise QueryTranslationError(f"Invalid LLM response format: {e}") from e

    def _clean_json_response(self, response: str) -> str:
        """Clean and extract JSON from response."""
        # Remove markdown code blocks if present
        response = re.sub(r'^```json\s*', '', response, flags=re.MULTILINE)
        response = re.sub(r'\s*```$', '', response, flags=re.MULTILINE)
        
        # Find JSON object boundaries
        start = response.find('{')
        end = response.rfind('}') + 1
        
        if start == -1 or end == 0:
            raise ValueError("No JSON object found in response")
        
        return response[start:end]

    def _clean_sql(self, sql: str) -> str:
        """Clean and validate SQL query."""
        # Remove extra whitespace and normalize
        sql = ' '.join(sql.split())
        
        # Ensure query ends with semicolon
        if not sql.endswith(';'):
            sql += ';'
        
        return sql

    async def generate_natural_response(
        self,
        question: str,
        query_result: dict,
        row_count: int
    ) -> str:
        """Generate natural language response from query results.
        
        Args:
            question: Original question
            query_result: Query execution results
            row_count: Number of rows returned
            
        Returns:
            Natural language response
        """
        try:
            # Limit data for context (first few rows)
            sample_data = query_result[:3] if len(query_result) > 3 else query_result
            
            prompt = f"""Convert the SQL query results into a natural language response.

Original Question: {question}
Number of Results: {row_count}
Sample Data: {json.dumps(sample_data, indent=2, default=str)}

Provide a clear, concise summary of the results. Focus on answering the original question.
If there are many results, provide a summary rather than listing everything.
Be factual and avoid speculation."""

            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are a helpful assistant that explains database query results in natural language."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                max_tokens=300,
                temperature=0.3
            )
            
            content = response.choices[0].message.content
            if not content:
                return f"Found {row_count} results for your question."
            
            return content.strip()
            
        except Exception as e:
            logger.error("Failed to generate natural response", error=str(e))
            return f"Found {row_count} results for your question."