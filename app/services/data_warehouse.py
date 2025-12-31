"""
Data Warehouse Service
Handles loading ingested data to PostgreSQL warehouse
"""

import pandas as pd
from sqlalchemy import create_engine, text, inspect
from typing import Optional, List, Dict
import os
import logging
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)


class DataWarehouseService:
    """Service for managing data warehouse operations"""
    
    def __init__(self):
        """Initialize data warehouse service"""
        # Get warehouse connection from environment or use DataKru's MySQL
        # Use same database infrastructure for seamless integration
        self.warehouse_url = os.getenv(
            "WAREHOUSE_DATABASE_URL",
            # Default to DataKru's MySQL - same credentials, seamless flow
            "mysql+pymysql://datakru_user:DataKru2024#@localhost/datakru"
        )
        self.engine = create_engine(self.warehouse_url, pool_pre_ping=True)
        logger.info("DataWarehouseService initialized")
    
    def create_user_schema(self, user_id: int) -> str:
        """
        Create schema/database for user's data
        For MySQL, we'll use separate databases per user (MySQL doesn't support schemas like PostgreSQL)
        
        Args:
            user_id: User ID
            
        Returns:
            Database name
        """
        db_name = f"user_{user_id}_data"
        try:
            with self.engine.connect() as conn:
                # MySQL uses CREATE DATABASE
                conn.execute(text(f"CREATE DATABASE IF NOT EXISTS {db_name}"))
                conn.commit()
            logger.info(f"Created database: {db_name}")
            return db_name
        except Exception as e:
            logger.error(f"Error creating database {db_name}: {e}")
            raise
    
    def load_dataset(
        self, 
        user_id: int, 
        dataset_id: str, 
        df: pd.DataFrame,
        table_name: Optional[str] = None,
        if_exists: str = 'replace'
    ) -> str:
        """
        Load dataset to warehouse
        
        Args:
            user_id: User ID
            dataset_id: Unique dataset identifier
            df: DataFrame to load
            table_name: Custom table name (default: dataset_{dataset_id})
            if_exists: What to do if table exists ('replace', 'append', 'fail')
            
        Returns:
            Full table name (database.table for MySQL)
        """
        try:
            # Create user database if not exists
            db_name = self.create_user_schema(user_id)
            
            # Create connection to user's database
            # Extract connection details from current URL
            from urllib.parse import urlparse
            parsed = urlparse(self.warehouse_url)
            user_db_url = f"{parsed.scheme}://{parsed.netloc.split('@')[1].split('/')[0]}/{db_name}"
            if parsed.password:
                # Reconstruct with password
                user_db_url = f"{parsed.scheme}://{parsed.username}:{parsed.password}@{parsed.hostname}:{parsed.port or 3306}/{db_name}"
            
            user_engine = create_engine(user_db_url, pool_pre_ping=True)
            
            # Generate table name
            if not table_name:
                # Clean dataset_id for table name
                table_name = f"dataset_{dataset_id}".replace('-', '_').replace('.', '_')
            
            # Clean column names for SQL compatibility
            df.columns = [col.replace(' ', '_').replace('-', '_').replace('.', '_') 
                          for col in df.columns]
            
            # Load to database (MySQL doesn't use schema parameter)
            df.to_sql(
                table_name,
                user_engine,
                if_exists=if_exists,
                index=False,
                method='multi'  # Faster for large datasets
            )
            
            full_table_name = f"{db_name}.{table_name}"
            logger.info(f"Loaded dataset to {full_table_name}: {len(df)} rows, {len(df.columns)} columns")
            
            return full_table_name
            
        except Exception as e:
            logger.error(f"Error loading dataset: {e}")
            raise
    
    def get_user_tables(self, user_id: int) -> List[Dict[str, str]]:
        """
        Get list of tables for user
        
        Args:
            user_id: User ID
            
        Returns:
            List of table information dictionaries
        """
        db_name = f"user_{user_id}_data"
        tables = []
        
        try:
            # Create connection to user's database
            from urllib.parse import urlparse
            parsed = urlparse(self.warehouse_url)
            user_db_url = f"{parsed.scheme}://{parsed.username}:{parsed.password}@{parsed.hostname}:{parsed.port or 3306}/{db_name}"
            user_engine = create_engine(user_db_url, pool_pre_ping=True)
            
            inspector = inspect(user_engine)
            table_names = inspector.get_table_names()
            
            for table_name in table_names:
                full_name = f"{db_name}.{table_name}"
                # Get row count
                with user_engine.connect() as conn:
                    result = conn.execute(
                        text(f'SELECT COUNT(*) FROM `{table_name}`')
                    )
                    row_count = result.scalar()
                
                tables.append({
                    "table_name": table_name,
                    "full_name": full_name,
                    "row_count": row_count
                })
            
            return tables
            
        except Exception as e:
            logger.error(f"Error getting user tables: {e}")
            return []
    
    def get_table_info(self, user_id: int, table_name: str) -> Dict:
        """
        Get information about a specific table
        
        Args:
            user_id: User ID
            table_name: Table name (without database)
            
        Returns:
            Table information dictionary
        """
        db_name = f"user_{user_id}_data"
        full_table_name = f"{db_name}.{table_name}"
        
        try:
            # Create connection to user's database
            from urllib.parse import urlparse
            parsed = urlparse(self.warehouse_url)
            user_db_url = f"{parsed.scheme}://{parsed.username}:{parsed.password}@{parsed.hostname}:{parsed.port or 3306}/{db_name}"
            user_engine = create_engine(user_db_url, pool_pre_ping=True)
            
            inspector = inspect(user_engine)
            columns = inspector.get_columns(table_name)
            
            with user_engine.connect() as conn:
                result = conn.execute(
                    text(f'SELECT COUNT(*) FROM `{table_name}`')
                )
                row_count = result.scalar()
            
            return {
                "table_name": table_name,
                "full_name": full_table_name,
                "row_count": row_count,
                "columns": [
                    {
                        "name": col["name"],
                        "type": str(col["type"]),
                        "nullable": col["nullable"]
                    }
                    for col in columns
                ]
            }
            
        except Exception as e:
            logger.error(f"Error getting table info: {e}")
            raise
    
    def test_connection(self) -> bool:
        """Test database connection"""
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except Exception as e:
            logger.error(f"Connection test failed: {e}")
            return False

