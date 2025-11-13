"""
Google Earth Engine Authentication Module

Handles OAuth2 authentication with Google Earth Engine using
environment variables for client credentials.
"""

import os
import ee
from pathlib import Path
from typing import Optional
from loguru import logger
from dotenv import load_dotenv


class GEEAuthenticator:
    """
    Handles Google Earth Engine authentication and initialization.
    
    This class manages the authentication flow using OAuth2 credentials
    stored in environment variables.
    """
    
    def __init__(self, env_path: Optional[str] = None):
        """
        Initialize the GEE authenticator.
        
        Args:
            env_path: Path to .env file. If None, searches in project root.
        """
        self.env_path = env_path or Path(__file__).parent.parent.parent / '.env'
        self.is_authenticated = False
        self.project_id = None
        
        # Load environment variables
        load_dotenv(self.env_path)
        
        logger.info("GEE Authenticator initialized")
    
    def authenticate(self, force_reauth: bool = False) -> bool:
        """
        Authenticate with Google Earth Engine.
        
        Args:
            force_reauth: If True, force re-authentication even if already authenticated.
            
        Returns:
            bool: True if authentication successful, False otherwise.
        """
        try:
            # Get credentials from environment
            client_id = os.getenv('GEE_CLIENT_ID')
            client_secret = os.getenv('GEE_CLIENT_SECRET')
            self.project_id = os.getenv('GEE_PROJECT_ID')
            
            if not client_id or not client_secret:
                logger.warning("GEE credentials not found in environment. Running standard authentication...")
                ee.Authenticate()
            else:
                logger.info("Using OAuth2 credentials from environment")
                if force_reauth or not self.is_authenticated:
                    ee.Authenticate()
            
            self.is_authenticated = True
            logger.success("✓ GEE authentication successful")
            return True
            
        except Exception as e:
            logger.error(f"Authentication failed: {str(e)}")
            logger.info("Please run: python -c 'import ee; ee.Authenticate()' manually")
            return False
    
    def initialize(self, project: Optional[str] = None, opt_url: Optional[str] = None) -> bool:
        """
        Initialize Earth Engine with project credentials.
        
        Args:
            project: GEE project ID. If None, uses from environment.
            opt_url: Optional custom Earth Engine API URL.
            
        Returns:
            bool: True if initialization successful, False otherwise.
        """
        try:
            if not self.is_authenticated:
                logger.warning("Not authenticated. Attempting authentication...")
                if not self.authenticate():
                    return False
            
            project_id = project or self.project_id
            
            if not project_id:
                logger.warning("No project ID provided. Initializing without project...")
                ee.Initialize(opt_url=opt_url)
            else:
                logger.info(f"Initializing GEE with project: {project_id}")
                ee.Initialize(project=project_id, opt_url=opt_url)
            
            # Verify initialization with a simple query
            test = ee.String('Hello from GEE!').getInfo()
            logger.success(f"✓ GEE initialized successfully: {test}")
            return True
            
        except Exception as e:
            logger.error(f"Initialization failed: {str(e)}")
            return False
    
    def setup(self, force_reauth: bool = False, project: Optional[str] = None) -> bool:
        """
        Complete setup: authenticate and initialize in one step.
        
        Args:
            force_reauth: If True, force re-authentication.
            project: GEE project ID. If None, uses from environment.
            
        Returns:
            bool: True if setup successful, False otherwise.
        """
        logger.info("Setting up Google Earth Engine...")
        
        if not self.authenticate(force_reauth=force_reauth):
            return False
        
        if not self.initialize(project=project):
            return False
        
        logger.success("✓ GEE setup complete and ready to use")
        return True
    
    def verify_connection(self) -> bool:
        """
        Verify that Earth Engine connection is working.
        
        Returns:
            bool: True if connection is working, False otherwise.
        """
        try:
            # Try to access a simple dataset
            dataset = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED').limit(1)
            count = dataset.size().getInfo()
            logger.info(f"✓ Connection verified - able to access Sentinel-2 data")
            return True
        except Exception as e:
            logger.error(f"Connection verification failed: {str(e)}")
            return False
    
    def get_user_info(self) -> dict:
        """
        Get information about the authenticated user.
        
        Returns:
            dict: User information or empty dict if failed.
        """
        try:
            # This is a placeholder - actual user info retrieval depends on GEE API
            logger.info("User info retrieval not fully implemented in current GEE API")
            return {
                'project_id': self.project_id,
                'authenticated': self.is_authenticated
            }
        except Exception as e:
            logger.error(f"Failed to get user info: {str(e)}")
            return {}


# Convenience function for quick setup
def quick_setup(force_reauth: bool = False, project: Optional[str] = None) -> GEEAuthenticator:
    """
    Quick setup function for GEE authentication and initialization.
    
    Args:
        force_reauth: If True, force re-authentication.
        project: GEE project ID. If None, uses from environment.
        
    Returns:
        GEEAuthenticator: Initialized authenticator instance.
        
    Raises:
        RuntimeError: If setup fails.
    """
    auth = GEEAuthenticator()
    if not auth.setup(force_reauth=force_reauth, project=project):
        raise RuntimeError("Failed to setup Google Earth Engine")
    return auth


if __name__ == "__main__":
    # Test authentication
    authenticator = GEEAuthenticator()
    if authenticator.setup():
        print("✓ Authentication test successful!")
        authenticator.verify_connection()
    else:
        print("✗ Authentication test failed!")
