"""
Metabase Authentication Service
Handles automatic user creation and session management for seamless DataKru-Metabase integration
"""
import hashlib
import hmac
import os
import requests
import logging
from typing import Optional, Dict, Any
from datetime import datetime, timedelta

from app.utils.observability_urls import metabase_api_url, metabase_public_url

logger = logging.getLogger(__name__)


class MetabaseAuthService:
    """Service for managing Metabase authentication via API"""
    
    def __init__(self):
        self.base_url = metabase_public_url()
        self.api_url = metabase_api_url()
        self.admin_email = (
            os.getenv("METABASE_ADMIN_EMAIL")
            or os.getenv("METABASE_USERNAME")
            or "adityanarayanpadhi@gmail.com"
        )
        self.admin_password = (
            os.getenv("METABASE_ADMIN_PASSWORD")
            or os.getenv("METABASE_PASSWORD")
            or ""
        )
        self.admin_session_token = None
        self._token_expires_at = None
    
    def _get_admin_session(self) -> Optional[str]:
        """Get or refresh admin session token"""
        # Check if we have a valid token
        if self.admin_session_token and self._token_expires_at:
            if datetime.now() < self._token_expires_at:
                return self.admin_session_token
        
        # Get new admin session
        try:
            response = requests.post(
                f"{self.api_url}/api/session",
                json={
                    "username": self.admin_email,
                    "password": self.admin_password
                },
                timeout=10
            )
            
            if response.status_code == 200:
                self.admin_session_token = response.json().get("id")
                self._token_expires_at = datetime.now() + timedelta(hours=12)
                logger.info("Metabase admin session obtained")
                return self.admin_session_token
            else:
                logger.error(f"Failed to get admin session: {response.status_code}")
                return None
                
        except Exception as e:
            logger.error(f"Error getting admin session: {e}")
            return None
    
    def check_user_exists(self, email: str) -> Optional[int]:
        """Check if a user exists in Metabase, return user ID if exists"""
        admin_token = self._get_admin_session()
        if not admin_token:
            return None
        
        try:
            response = requests.get(
                f"{self.api_url}/api/user",
                headers={"X-Metabase-Session": admin_token},
                timeout=10
            )
            
            if response.status_code == 200:
                users = response.json().get("data", [])
                for user in users:
                    if user.get("email", "").lower() == email.lower():
                        return user.get("id")
            return None
            
        except Exception as e:
            logger.error(f"Error checking user: {e}")
            return None
    
    def create_metabase_user(
        self, 
        email: str, 
        first_name: str, 
        last_name: str,
        password: str
    ) -> Optional[Dict[str, Any]]:
        """Create a new user in Metabase"""
        admin_token = self._get_admin_session()
        if not admin_token:
            return None
        
        # Check if user already exists
        existing_user_id = self.check_user_exists(email)
        if existing_user_id:
            logger.info(f"User {email} already exists in Metabase with ID {existing_user_id}")
            return {"id": existing_user_id, "email": email, "already_exists": True}
        
        try:
            response = requests.post(
                f"{self.api_url}/api/user",
                headers={"X-Metabase-Session": admin_token},
                json={
                    "email": email,
                    "first_name": first_name,
                    "last_name": last_name,
                    "password": password
                },
                timeout=10
            )
            
            if response.status_code == 200:
                user_data = response.json()
                logger.info(f"Created Metabase user: {email}")
                return user_data
            else:
                logger.error(f"Failed to create user: {response.status_code} - {response.text}")
                return None
                
        except Exception as e:
            logger.error(f"Error creating user: {e}")
            return None

    def _bridge_password(self, datakru_user_id: int, email: str) -> str:
        """Password Metabase accepts, derived from the app secret. Not the user's DataKru password."""
        material = f"metabase-bridge:{int(datakru_user_id)}:{(email or '').strip().lower()}"
        digest = hmac.new(
            os.getenv("SECRET_KEY", "").encode(),
            material.encode(),
            hashlib.sha256,
        ).hexdigest()
        return f"Dk{digest[:22]}9!"

    def set_user_password(self, user_id: int, password: str) -> bool:
        admin_token = self._get_admin_session()
        if not admin_token or not user_id:
            return False
        try:
            response = requests.put(
                f"{self.api_url}/api/user/{user_id}/password",
                headers={"X-Metabase-Session": admin_token, "Content-Type": "application/json"},
                json={"password": password},
                timeout=10,
            )
            if response.status_code in (200, 204):
                return True
            logger.error("Failed to set Metabase password: %s", response.status_code)
            return False
        except Exception as e:
            logger.error("Error setting Metabase password: %s", e)
            return False
    
    def get_user_session(self, email: str, password: str) -> Optional[str]:
        """Get a session token for a user (login)"""
        try:
            response = requests.post(
                f"{self.api_url}/api/session",
                json={
                    "username": email,
                    "password": password
                },
                timeout=10
            )
            
            if response.status_code == 200:
                session_token = response.json().get("id")
                logger.info(f"Got session for user: {email}")
                return session_token
            else:
                logger.warning(f"Failed to get session for {email}: {response.status_code}")
                return None
                
        except Exception as e:
            logger.error(f"Error getting user session: {e}")
            return None
    
    def ensure_user_session(
        self,
        datakru_user_id: int,
        email: str,
        first_name: str,
        last_name: str,
    ) -> Dict[str, Any]:
        """Create or update the Metabase user and return a browser session.

        Uses a derived Metabase password so dashboards can open later without
        the user's DataKru password.
        """
        result = {
            "success": False,
            "metabase_user_id": None,
            "session_token": None,
            "redirect_url": None,
            "error": None,
        }
        if not email:
            result["error"] = "Email is required"
            return result

        password = self._bridge_password(datakru_user_id, email)
        user_data = self.create_metabase_user(email, first_name, last_name, password)
        if not user_data:
            result["error"] = "Failed to create/find Metabase user"
            return result

        user_id = user_data.get("id")
        result["metabase_user_id"] = user_id
        if user_data.get("already_exists"):
            if not self.set_user_password(user_id, password):
                result["error"] = "Failed to refresh Metabase password"
                return result

        session_token = self.get_user_session(email, password)
        if not session_token:
            result["error"] = "Failed to get Metabase session"
            return result

        result["session_token"] = session_token
        result["success"] = True
        result["redirect_url"] = self.base_url
        return result

    def sync_datakru_user(
        self,
        datakru_user_id: int,
        email: str,
        first_name: str,
        last_name: str,
        password: str = "",
    ) -> Dict[str, Any]:
        """Sync a DataKru user to Metabase and return a session token."""
        return self.ensure_user_session(
            datakru_user_id=datakru_user_id,
            email=email,
            first_name=first_name,
            last_name=last_name,
        )
    
    def get_metabase_redirect_url(self, session_token: str) -> str:
        """Get the URL to redirect user to Metabase with their session"""
        # Metabase uses cookie-based auth, so we return the base URL
        # The session token should be set as a cookie named 'metabase.SESSION'
        return self.base_url

    def health_check(self) -> Dict[str, Any]:
        """Check if Metabase is healthy and accessible"""
        try:
            response = requests.get(
                f"{self.api_url}/api/health",
                timeout=5
            )
            
            if response.status_code == 200:
                data = response.json()
                return {
                    "healthy": data.get("status") == "ok",
                    "status": data.get("status"),
                    "url": self.base_url
                }
            return {
                "healthy": False,
                "status": "error",
                "error": f"HTTP {response.status_code}",
                "url": self.base_url
            }
                
        except Exception as e:
            return {
                "healthy": False,
                "status": "unreachable",
                "error": str(e),
                "url": self.base_url
            }


# Singleton instance
metabase_auth = MetabaseAuthService()
