"""Database schema models."""

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ColumnInfo(BaseModel):
    """Information about a database column."""
    
    name: str = Field(..., description="Column name")
    type: str = Field(..., description="Column data type")
    nullable: bool = Field(..., description="Whether column allows NULL values")
    default: Optional[str] = Field(None, description="Default value")
    primary_key: bool = Field(False, description="Whether column is part of primary key")


class TableInfo(BaseModel):
    """Information about a database table."""
    
    name: str = Field(..., description="Table name")
    columns: List[ColumnInfo] = Field(..., description="Table columns")
    primary_keys: List[str] = Field(default_factory=list, description="Primary key columns")
    foreign_keys: Dict[str, str] = Field(default_factory=dict, description="Foreign key relationships")


class DatabaseSchema(BaseModel):
    """Complete database schema information."""
    
    tables: List[TableInfo] = Field(..., description="Database tables")
    
    def get_table(self, name: str) -> Optional[TableInfo]:
        """Get table information by name."""
        for table in self.tables:
            if table.name == name:
                return table
        return None
    
    def get_table_names(self) -> List[str]:
        """Get list of all table names."""
        return [table.name for table in self.tables]
    
    def to_context_string(self) -> str:
        """Convert schema to context string for LLM."""
        context_parts = []
        
        for table in self.tables:
            table_info = f"Table: {table.name}\n"
            table_info += "Columns:\n"
            
            for column in table.columns:
                nullable_str = "NULL" if column.nullable else "NOT NULL"
                pk_str = " (PRIMARY KEY)" if column.primary_key else ""
                table_info += f"  - {column.name}: {column.type} {nullable_str}{pk_str}\n"
            
            if table.foreign_keys:
                table_info += "Foreign Keys:\n"
                for fk_col, ref_table_col in table.foreign_keys.items():
                    table_info += f"  - {fk_col} -> {ref_table_col}\n"
            
            context_parts.append(table_info)
        
        return "\n".join(context_parts)