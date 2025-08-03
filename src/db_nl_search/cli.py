"""Command-line interface for the database query system."""

import asyncio
import sys
from typing import Optional

import typer
import uvicorn
from rich.console import Console
from rich.table import Table

from .core.database import DatabaseConnector
from .services.llm_service import LLMService
from .services.query_service import QueryService
from .services.security_service import SecurityService
from .utils.config import get_settings, validate_settings
from .utils.logging import configure_logging

app = typer.Typer(help="Database Natural Language Query System")
console = Console()


@app.command()
def serve(
    host: str = typer.Option("0.0.0.0", help="Host to bind the server"),
    port: int = typer.Option(8000, help="Port to bind the server"),
    reload: bool = typer.Option(False, help="Enable auto-reload for development"),
    workers: int = typer.Option(1, help="Number of worker processes"),
) -> None:
    """Start the API server."""
    try:
        settings = get_settings()
        validate_settings(settings)
        
        console.print(f"🚀 Starting server on {host}:{port}")
        
        uvicorn.run(
            "db_nl_search.api.main:app",
            host=host,
            port=port,
            reload=reload,
            workers=workers if not reload else 1,
            log_level=settings.log_level.lower(),
        )
    except Exception as e:
        console.print(f"❌ Failed to start server: {e}", style="red")
        sys.exit(1)


@app.command()
def query(
    question: str = typer.Argument(..., help="Natural language question to ask"),
    max_rows: int = typer.Option(10, help="Maximum number of rows to return"),
    explain: bool = typer.Option(False, help="Include explanation of the query"),
) -> None:
    """Execute a natural language query."""
    asyncio.run(_execute_query(question, max_rows, explain))


async def _execute_query(question: str, max_rows: int, explain: bool) -> None:
    """Execute query asynchronously."""
    try:
        # Initialize services
        settings = get_settings()
        validate_settings(settings)
        configure_logging(settings.log_level, "console")
        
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
        
        console.print(f"🤔 Processing question: {question}")
        
        from .models.query import QueryRequest
        request = QueryRequest(
            question=question,
            max_rows=max_rows,
            include_explanation=explain
        )
        
        response = await query_service.process_query(request)
        
        # Display results
        if response.result.success:
            console.print("✅ Query executed successfully!", style="green")
            console.print(f"📊 Generated SQL: {response.generated_sql.sql}")
            console.print(f"🎯 Confidence: {response.generated_sql.confidence:.2f}")
            
            if response.generated_sql.explanation:
                console.print(f"💡 Explanation: {response.generated_sql.explanation}")
            
            # Display data in table format
            if response.result.data:
                table = Table(title=f"Results ({response.result.row_count} rows)")
                
                # Add columns
                for column in response.result.columns:
                    table.add_column(column)
                
                # Add rows (limit to first 20 for display)
                display_rows = response.result.data[:20]
                for row in display_rows:
                    table.add_row(*[str(row.get(col, "")) for col in response.result.columns])
                
                console.print(table)
                
                if len(response.result.data) > 20:
                    console.print(f"... and {len(response.result.data) - 20} more rows")
            else:
                console.print("No data returned")
            
            if response.natural_language_response:
                console.print(f"🗣️  Summary: {response.natural_language_response}")
            
            console.print(f"⏱️  Processing time: {response.processing_time_ms:.1f}ms")
        else:
            console.print("❌ Query failed!", style="red")
            console.print(f"Error: {response.result.error}")
            
            if response.generated_sql.sql:
                console.print(f"Generated SQL: {response.generated_sql.sql}")
        
        await db_connector.disconnect()
        
    except Exception as e:
        console.print(f"❌ Error: {e}", style="red")
        sys.exit(1)


@app.command()
def schema() -> None:
    """Display database schema information."""
    asyncio.run(_show_schema())


async def _show_schema() -> None:
    """Display schema asynchronously."""
    try:
        settings = get_settings()
        validate_settings(settings)
        configure_logging(settings.log_level, "console")
        
        db_connector = DatabaseConnector(
            database_url=settings.database_url,
            query_timeout=settings.query_timeout
        )
        
        await db_connector.connect()
        schema = await db_connector.introspect_schema()
        
        console.print(f"📊 Database Schema ({len(schema.tables)} tables)")
        
        for table in schema.tables:
            table_info = Table(title=f"Table: {table.name}")
            table_info.add_column("Column")
            table_info.add_column("Type")
            table_info.add_column("Nullable")
            table_info.add_column("Key")
            
            for column in table.columns:
                key_info = ""
                if column.primary_key:
                    key_info = "PK"
                elif column.name in table.foreign_keys:
                    key_info = f"FK -> {table.foreign_keys[column.name]}"
                
                table_info.add_row(
                    column.name,
                    column.type,
                    "Yes" if column.nullable else "No",
                    key_info
                )
            
            console.print(table_info)
            console.print()
        
        await db_connector.disconnect()
        
    except Exception as e:
        console.print(f"❌ Error: {e}", style="red")
        sys.exit(1)


@app.command()
def test_connection() -> None:
    """Test database connection."""
    asyncio.run(_test_connection())


async def _test_connection() -> None:
    """Test connection asynchronously."""
    try:
        settings = get_settings()
        validate_settings(settings)
        configure_logging(settings.log_level, "console")
        
        console.print("🔍 Testing database connection...")
        
        db_connector = DatabaseConnector(
            database_url=settings.database_url,
            query_timeout=settings.query_timeout
        )
        
        await db_connector.connect()
        is_connected = await db_connector.validate_connection()
        
        if is_connected:
            console.print("✅ Database connection successful!", style="green")
        else:
            console.print("❌ Database connection failed!", style="red")
            sys.exit(1)
        
        await db_connector.disconnect()
        
    except Exception as e:
        console.print(f"❌ Connection error: {e}", style="red")
        sys.exit(1)


def main() -> None:
    """Main CLI entry point."""
    app()


if __name__ == "__main__":
    main()