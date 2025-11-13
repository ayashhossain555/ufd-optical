"""Authentication module for Google Earth Engine"""

from .gee_auth import GEEAuthenticator, quick_setup

__all__ = ['GEEAuthenticator', 'quick_setup']
