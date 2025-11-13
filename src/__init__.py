"""
Urban Flood Detection System
Main package initialization
"""

__version__ = "1.0.0"
__author__ = "Urban Flood Detection Team"
__description__ = "Automated urban flood detection using optical imagery from Google Earth Engine"

from .auth.gee_auth import GEEAuthenticator
from .data.gee_fetcher import GEEDataFetcher
from .processing.flood_detection import UrbanFloodDetector
from .validation.metrics import FloodMetrics
from .visualization.maps import FloodVisualizer

__all__ = [
    'GEEAuthenticator',
    'GEEDataFetcher',
    'UrbanFloodDetector',
    'FloodMetrics',
    'FloodVisualizer'
]
