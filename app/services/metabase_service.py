"""
Metabase Service
Handles integration with Metabase API
"""

import requests
from typing import Dict, List, Optional
import os
import logging
from dotenv import load_dotenv

from app.utils.observability_urls import metabase_api_url, metabase_public_url

load_dotenv()

logger = logging.getLogger(__name__)


class MetabaseService:
    """Service for interacting with Metabase API"""
    
    def __init__(self):
        """Initialize Metabase service"""
        self.public_url = metabase_public_url()
        self.base_url = metabase_api_url()
        self.username = (
            os.getenv("METABASE_USERNAME")
            or os.getenv("METABASE_ADMIN_EMAIL")
            or "admin@datakru.com"
        )
        self.password = (
            os.getenv("METABASE_PASSWORD")
            or os.getenv("METABASE_ADMIN_PASSWORD")
            or ""
        )
        self.session_token = None
        self._authenticate()
    
    def _authenticate(self):
        """Authenticate with Metabase API"""
        try:
            response = requests.post(
                f"{self.base_url}/api/session",
                json={
                    "username": self.username,
                    "password": self.password
                },
                timeout=10
            )
            if response.status_code == 200:
                self.session_token = response.json()["id"]
                logger.info("Metabase authentication successful")
            else:
                logger.warning(f"Metabase authentication failed: {response.status_code}")
                logger.warning("You may need to complete initial Metabase setup first")
        except Exception as e:
            logger.warning(f"Metabase authentication error: {e}")
            logger.warning("Metabase may not be running or accessible")
    
    def _get_headers(self) -> Dict:
        """Get request headers with auth token"""
        if not self.session_token:
            self._authenticate()
        
        return {
            "X-Metabase-Session": self.session_token,
            "Content-Type": "application/json"
        }
    
    def is_authenticated(self) -> bool:
        """Check if authenticated"""
        return self.session_token is not None
    
    def create_database_connection(
        self, 
        name: str, 
        engine: str, 
        host: str, 
        port: int, 
        database: str, 
        username: str, 
        password: str,
        schema: Optional[str] = None
    ) -> Dict:
        """
        Create a new database connection in Metabase
        
        Args:
            name: Connection name
            engine: Database engine ('postgres' or 'mysql')
            host: Database host
            port: Database port
            database: Database name
            username: Database username
            password: Database password
            schema: Optional schema name
            
        Returns:
            Database connection information
        """
        if not self.is_authenticated():
            raise Exception("Not authenticated with Metabase")
        
        details = {
            "host": host,
            "port": port,
            "db": database,
            "user": username,
            "password": password
        }
        
        if schema:
            details["schema"] = schema
        
        try:
            response = requests.post(
                f"{self.base_url}/api/database",
                headers=self._get_headers(),
                json={
                    "name": name,
                    "engine": engine,
                    "details": details
                },
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                logger.info(f"Created database connection: {name}")
                return result
            else:
                error_msg = response.text
                logger.error(f"Failed to create database connection: {error_msg}")
                raise Exception(f"Failed to create database connection: {error_msg}")
                
        except requests.exceptions.RequestException as e:
            logger.error(f"Request error: {e}")
            raise
    
    def list_databases(self) -> List[Dict]:
        """List all database connections"""
        if not self.is_authenticated():
            raise Exception("Not authenticated with Metabase")
        
        try:
            response = requests.get(
                f"{self.base_url}/api/database",
                headers=self._get_headers(),
                timeout=10
            )
            
            if response.status_code == 200:
                return response.json()["data"]
            else:
                logger.error(f"Failed to list databases: {response.status_code}")
                return []
                
        except Exception as e:
            logger.error(f"Error listing databases: {e}")
            return []

    def list_dashboards(self) -> List[Dict]:
        """List Metabase dashboards the admin session can see."""
        if not self.is_authenticated():
            return []

        try:
            response = requests.get(
                f"{self.base_url}/api/dashboard",
                headers=self._get_headers(),
                timeout=10
            )
            if response.status_code != 200:
                logger.error("Failed to list dashboards: %s", response.status_code)
                return []

            payload = response.json()
            if isinstance(payload, list):
                items = payload
            elif isinstance(payload, dict):
                items = payload.get("data") or payload.get("dashboards") or []
            else:
                items = []

            dashboards = []
            for item in items:
                if not isinstance(item, dict):
                    continue
                dashboards.append({
                    "id": item.get("id"),
                    "name": item.get("name"),
                    "description": item.get("description") or "",
                    "archived": bool(item.get("archived")),
                })
            return [d for d in dashboards if d.get("id") and not d.get("archived")]
        except Exception as e:
            logger.error("Error listing dashboards: %s", e)
            return []
    
    def get_database(self, database_id: int) -> Optional[Dict]:
        """Get database connection by ID"""
        if not self.is_authenticated():
            raise Exception("Not authenticated with Metabase")
        
        try:
            response = requests.get(
                f"{self.base_url}/api/database/{database_id}",
                headers=self._get_headers(),
                timeout=10
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                return None
                
        except Exception as e:
            logger.error(f"Error getting database: {e}")
            return None
    
    def create_dashboard(self, name: str, description: str = "") -> Dict:
        """Create a new dashboard"""
        if not self.is_authenticated():
            raise Exception("Not authenticated with Metabase")
        
        try:
            response = requests.post(
                f"{self.base_url}/api/dashboard",
                headers=self._get_headers(),
                json={
                    "name": name,
                    "description": description
                },
                timeout=10
            )
            
            if response.status_code == 200:
                result = response.json()
                logger.info(f"Created dashboard: {name}")
                return result
            else:
                error_msg = response.text
                logger.error(f"Failed to create dashboard: {error_msg}")
                raise Exception(f"Failed to create dashboard: {error_msg}")
                
        except requests.exceptions.RequestException as e:
            logger.error(f"Request error: {e}")
            raise
    
    def get_embedding_token(self, resource_type: str, resource_id: int) -> str:
        """
        Get embedding token for dashboard or question
        
        Args:
            resource_type: 'dashboard' or 'question'
            resource_id: Dashboard or question ID
            
        Returns:
            Embedding token
        """
        if not self.is_authenticated():
            raise Exception("Not authenticated with Metabase")
        
        try:
            response = requests.post(
                f"{self.base_url}/api/embed/{resource_type}/{resource_id}/token",
                headers=self._get_headers(),
                json={},
                timeout=10
            )
            
            if response.status_code == 200:
                return response.json()["token"]
            else:
                error_msg = response.text
                logger.error(f"Failed to get embedding token: {error_msg}")
                raise Exception(f"Failed to get embedding token: {error_msg}")
                
        except requests.exceptions.RequestException as e:
            logger.error(f"Request error: {e}")
            raise
    
    def get_embedding_url(
        self, 
        resource_type: str, 
        resource_id: int, 
        params: Optional[Dict] = None
    ) -> str:
        """
        Generate embedding URL for dashboard or question
        
        Args:
            resource_type: 'dashboard' or 'question'
            resource_id: Dashboard or question ID
            params: Optional query parameters
            
        Returns:
            Embedding URL
        """
        try:
            token = self.get_embedding_token(resource_type, resource_id)
            base_url = f"{self.public_url}/embed/{resource_type}/{resource_id}"
            
            if params:
                query_string = "&".join([f"{k}={v}" for k, v in params.items()])
                return f"{base_url}?{query_string}#token={token}"
            
            return f"{base_url}#token={token}"
            
        except Exception as e:
            logger.error(f"Error generating embedding URL: {e}")
            raise
    
    def sync_database_schema(self, database_id: int) -> Dict:
        """Sync database schema in Metabase"""
        if not self.is_authenticated():
            raise Exception("Not authenticated with Metabase")
        
        try:
            response = requests.post(
                f"{self.base_url}/api/database/{database_id}/sync_schema",
                headers=self._get_headers(),
                timeout=60
            )
            
            if response.status_code == 200:
                logger.info(f"Synced schema for database {database_id}")
                return response.json()
            else:
                error_msg = response.text
                logger.error(f"Failed to sync schema: {error_msg}")
                raise Exception(f"Failed to sync schema: {error_msg}")
                
        except requests.exceptions.RequestException as e:
            logger.error(f"Request error: {e}")
            raise

