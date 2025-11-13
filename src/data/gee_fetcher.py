"""
Google Earth Engine Data Fetcher Module

Automated fetching of satellite imagery from Google Earth Engine
with support for Sentinel-2 and Landsat missions.
"""

import ee
from typing import List, Tuple, Dict, Optional, Union
from datetime import datetime
from loguru import logger
import numpy as np


class GEEDataFetcher:
    """
    Fetches satellite imagery from Google Earth Engine.
    
    Supports Sentinel-2 and Landsat-8/9 with cloud masking,
    region of interest filtering, and date range selection.
    """
    
    SENTINEL2_SR = "COPERNICUS/S2_SR_HARMONIZED"
    LANDSAT8_SR = "LANDSAT/LC08/C02/T1_L2"
    LANDSAT9_SR = "LANDSAT/LC09/C02/T1_L2"
    
    def __init__(self, satellite: str = 'sentinel2'):
        """
        Initialize the GEE data fetcher.
        
        Args:
            satellite: Satellite mission ('sentinel2', 'landsat8', 'landsat9').
        """
        self.satellite = satellite.lower()
        self.collection_id = self._get_collection_id()
        logger.info(f"GEE Data Fetcher initialized for {satellite}")
    
    def _get_collection_id(self) -> str:
        """Get the GEE collection ID for the specified satellite."""
        collections = {
            'sentinel2': self.SENTINEL2_SR,
            'landsat8': self.LANDSAT8_SR,
            'landsat9': self.LANDSAT9_SR
        }
        return collections.get(self.satellite, self.SENTINEL2_SR)
    
    @staticmethod
    def create_roi(coordinates: Union[List[List[float]], ee.Geometry]) -> ee.Geometry:
        """
        Create a Region of Interest (ROI) geometry.
        
        Args:
            coordinates: Either a list of [lon, lat] pairs or an ee.Geometry object.
                        For rectangle: [[min_lon, min_lat], [max_lon, max_lat]]
                        For polygon: [[lon1, lat1], [lon2, lat2], ...]
            
        Returns:
            ee.Geometry: Earth Engine geometry object.
        """
        if isinstance(coordinates, ee.Geometry):
            return coordinates
        
        if len(coordinates) == 2:
            # Rectangle format
            min_lon, min_lat = coordinates[0]
            max_lon, max_lat = coordinates[1]
            return ee.Geometry.Rectangle([min_lon, min_lat, max_lon, max_lat])
        else:
            # Polygon format
            return ee.Geometry.Polygon([coordinates])
    
    def cloud_mask_sentinel2(self, image: ee.Image) -> ee.Image:
        """
        Apply cloud mask to Sentinel-2 images using QA60 band.
        
        Args:
            image: Sentinel-2 image.
            
        Returns:
            ee.Image: Cloud-masked image.
        """
        qa = image.select('QA60')
        cloud_bit_mask = 1 << 10
        cirrus_bit_mask = 1 << 11
        
        mask = (qa.bitwiseAnd(cloud_bit_mask).eq(0)
                .And(qa.bitwiseAnd(cirrus_bit_mask).eq(0)))
        
        return image.updateMask(mask)
    
    def cloud_mask_landsat(self, image: ee.Image) -> ee.Image:
        """
        Apply cloud mask to Landsat images using QA_PIXEL band.
        
        Args:
            image: Landsat image.
            
        Returns:
            ee.Image: Cloud-masked image.
        """
        qa = image.select('QA_PIXEL')
        cloud_bit_mask = 1 << 3
        cloud_shadow_bit_mask = 1 << 4
        
        mask = (qa.bitwiseAnd(cloud_bit_mask).eq(0)
                .And(qa.bitwiseAnd(cloud_shadow_bit_mask).eq(0)))
        
        return image.updateMask(mask)
    
    def fetch_collection(self,
                        start_date: str,
                        end_date: str,
                        roi: Union[List[List[float]], ee.Geometry],
                        max_cloud_cover: float = 30,
                        apply_cloud_mask: bool = True) -> ee.ImageCollection:
        """
        Fetch image collection from GEE.
        
        Args:
            start_date: Start date in 'YYYY-MM-DD' format.
            end_date: End date in 'YYYY-MM-DD' format.
            roi: Region of interest coordinates or ee.Geometry.
            max_cloud_cover: Maximum cloud cover percentage (0-100).
            apply_cloud_mask: Whether to apply cloud masking.
            
        Returns:
            ee.ImageCollection: Filtered image collection.
        """
        try:
            # Create ROI geometry
            roi_geometry = self.create_roi(roi)
            
            # Build collection query
            collection = (ee.ImageCollection(self.collection_id)
                         .filterBounds(roi_geometry)
                         .filterDate(start_date, end_date))
            
            # Apply cloud cover filter
            if self.satellite == 'sentinel2':
                collection = collection.filterMetadata('CLOUDY_PIXEL_PERCENTAGE', 'less_than', max_cloud_cover)
            else:
                collection = collection.filterMetadata('CLOUD_COVER', 'less_than', max_cloud_cover)
            
            # Apply cloud masking
            if apply_cloud_mask:
                if self.satellite == 'sentinel2':
                    collection = collection.map(self.cloud_mask_sentinel2)
                else:
                    collection = collection.map(self.cloud_mask_landsat)
            
            # Get collection size
            size = collection.size().getInfo()
            logger.info(f"✓ Found {size} images for date range {start_date} to {end_date}")
            
            if size == 0:
                logger.warning(f"No images found. Try increasing max_cloud_cover or expanding date range.")
            
            return collection
            
        except Exception as e:
            logger.error(f"Failed to fetch collection: {str(e)}")
            raise
    
    def get_least_cloudy_image(self,
                               start_date: str,
                               end_date: str,
                               roi: Union[List[List[float]], ee.Geometry],
                               max_cloud_cover: float = 50) -> Optional[ee.Image]:
        """
        Get the least cloudy image in the specified date range.
        
        Args:
            start_date: Start date in 'YYYY-MM-DD' format.
            end_date: End date in 'YYYY-MM-DD' format.
            roi: Region of interest.
            max_cloud_cover: Maximum cloud cover percentage.
            
        Returns:
            ee.Image: Least cloudy image or None if no images found.
        """
        try:
            collection = self.fetch_collection(start_date, end_date, roi, max_cloud_cover, apply_cloud_mask=False)
            
            # Sort by cloud cover
            if self.satellite == 'sentinel2':
                sorted_collection = collection.sort('CLOUDY_PIXEL_PERCENTAGE')
            else:
                sorted_collection = collection.sort('CLOUD_COVER')
            
            # Get first (least cloudy) image
            image = sorted_collection.first()
            
            # Get metadata
            cloud_property = 'CLOUDY_PIXEL_PERCENTAGE' if self.satellite == 'sentinel2' else 'CLOUD_COVER'
            cloud_cover = image.get(cloud_property).getInfo()
            date = ee.Date(image.get('system:time_start')).format('YYYY-MM-dd').getInfo()
            
            logger.info(f"✓ Selected image from {date} with {cloud_cover:.2f}% cloud cover")
            
            # Apply cloud mask
            if self.satellite == 'sentinel2':
                image = self.cloud_mask_sentinel2(image)
            else:
                image = self.cloud_mask_landsat(image)
            
            return image
            
        except Exception as e:
            logger.error(f"Failed to get least cloudy image: {str(e)}")
            return None
    
    def get_image_by_date(self,
                         target_date: str,
                         roi: Union[List[List[float]], ee.Geometry],
                         date_buffer_days: int = 5) -> Optional[ee.Image]:
        """
        Get image closest to target date.
        
        Args:
            target_date: Target date in 'YYYY-MM-DD' format.
            roi: Region of interest.
            date_buffer_days: Number of days before/after to search.
            
        Returns:
            ee.Image: Closest image or None if not found.
        """
        try:
            # Calculate date range
            target = datetime.strptime(target_date, '%Y-%m-%d')
            from datetime import timedelta
            start = (target - timedelta(days=date_buffer_days)).strftime('%Y-%m-%d')
            end = (target + timedelta(days=date_buffer_days)).strftime('%Y-%m-%d')
            
            logger.info(f"Searching for images near {target_date} (±{date_buffer_days} days)")
            
            return self.get_least_cloudy_image(start, end, roi)
            
        except Exception as e:
            logger.error(f"Failed to get image by date: {str(e)}")
            return None
    
    def get_composite_image(self,
                           start_date: str,
                           end_date: str,
                           roi: Union[List[List[float]], ee.Geometry],
                           composite_method: str = 'median',
                           max_cloud_cover: float = 30) -> Optional[ee.Image]:
        """
        Create a composite image from multiple acquisitions.
        
        Args:
            start_date: Start date in 'YYYY-MM-DD' format.
            end_date: End date in 'YYYY-MM-DD' format.
            roi: Region of interest.
            composite_method: Compositing method ('median', 'mean', 'min', 'max', 'mosaic').
            max_cloud_cover: Maximum cloud cover percentage.
            
        Returns:
            ee.Image: Composite image or None if failed.
        """
        try:
            collection = self.fetch_collection(start_date, end_date, roi, max_cloud_cover, apply_cloud_mask=True)
            
            # Apply compositing method
            if composite_method == 'median':
                composite = collection.median()
            elif composite_method == 'mean':
                composite = collection.mean()
            elif composite_method == 'min':
                composite = collection.min()
            elif composite_method == 'max':
                composite = collection.max()
            elif composite_method == 'mosaic':
                composite = collection.mosaic()
            else:
                logger.warning(f"Unknown composite method '{composite_method}', using median")
                composite = collection.median()
            
            logger.info(f"✓ Created {composite_method} composite from {collection.size().getInfo()} images")
            
            return composite
            
        except Exception as e:
            logger.error(f"Failed to create composite: {str(e)}")
            return None
    
    def get_band_names(self) -> List[str]:
        """
        Get band names for the selected satellite.
        
        Returns:
            List[str]: Band names.
        """
        if self.satellite == 'sentinel2':
            return ['B1', 'B2', 'B3', 'B4', 'B5', 'B6', 'B7', 'B8', 'B8A', 'B9', 'B11', 'B12']
        else:  # Landsat
            return ['SR_B1', 'SR_B2', 'SR_B3', 'SR_B4', 'SR_B5', 'SR_B6', 'SR_B7']


if __name__ == "__main__":
    # Test fetcher
    from ..auth import quick_setup
    
    # Setup GEE
    quick_setup()
    
    # Create fetcher
    fetcher = GEEDataFetcher('sentinel2')
    
    # Test ROI (Pakistan flood example from your reference)
    roi = [[68.1726, 27.5165], [68.2453, 27.5928]]
    
    # Fetch image
    image = fetcher.get_least_cloudy_image('2022-08-01', '2022-08-30', roi)
    
    if image:
        print("✓ Successfully fetched image!")
    else:
        print("✗ Failed to fetch image!")
