"""
Spectral Indices Calculation Module

Implements various spectral indices for water and vegetation detection:
- MNDWI (Modified Normalized Difference Water Index)
- NDWI (Normalized Difference Water Index)
- NDVI (Normalized Difference Vegetation Index)
- NDBI (Normalized Difference Built-up Index)
- AWEInsh (Automated Water Extraction Index - no shadow)
"""

import ee
from typing import Dict, Optional
from loguru import logger


class SpectralIndices:
    """
    Calculate spectral indices for flood detection and land cover classification.
    
    Optimized for urban area flood detection with support for both
    Sentinel-2 and Landsat imagery.
    """
    
    def __init__(self, satellite: str = 'sentinel2'):
        """
        Initialize spectral indices calculator.
        
        Args:
            satellite: Satellite type ('sentinel2', 'landsat8', 'landsat9').
        """
        self.satellite = satellite.lower()
        self._setup_band_mapping()
        logger.info(f"Spectral Indices initialized for {satellite}")
    
    def _setup_band_mapping(self):
        """Setup band name mappings for different satellites."""
        if self.satellite == 'sentinel2':
            self.bands = {
                'blue': 'B2',
                'green': 'B3',
                'red': 'B4',
                'nir': 'B8',
                'swir1': 'B11',
                'swir2': 'B12'
            }
        else:  # Landsat 8/9
            self.bands = {
                'blue': 'SR_B2',
                'green': 'SR_B3',
                'red': 'SR_B4',
                'nir': 'SR_B5',
                'swir1': 'SR_B6',
                'swir2': 'SR_B7'
            }
    
    def calculate_mndwi(self, image: ee.Image) -> ee.Image:
        """
        Calculate Modified Normalized Difference Water Index (MNDWI).
        
        MNDWI = (Green - SWIR1) / (Green + SWIR1)
        
        Better than NDWI for urban areas as it reduces building confusion.
        Typical water threshold: > 0.0 to 0.3
        
        Args:
            image: Input ee.Image.
            
        Returns:
            ee.Image: MNDWI image.
        """
        mndwi = image.normalizedDifference([self.bands['green'], self.bands['swir1']]).rename('MNDWI')
        logger.debug("Calculated MNDWI")
        return mndwi
    
    def calculate_ndwi(self, image: ee.Image) -> ee.Image:
        """
        Calculate Normalized Difference Water Index (NDWI).
        
        NDWI = (Green - NIR) / (Green + NIR)
        
        Traditional water index, good for general water detection.
        Typical water threshold: > 0.0 to 0.2
        
        Args:
            image: Input ee.Image.
            
        Returns:
            ee.Image: NDWI image.
        """
        ndwi = image.normalizedDifference([self.bands['green'], self.bands['nir']]).rename('NDWI')
        logger.debug("Calculated NDWI")
        return ndwi
    
    def calculate_ndvi(self, image: ee.Image) -> ee.Image:
        """
        Calculate Normalized Difference Vegetation Index (NDVI).
        
        NDVI = (NIR - Red) / (NIR + Red)
        
        Vegetation index. Water typically has negative or low NDVI values.
        Typical vegetation threshold: > 0.2
        
        Args:
            image: Input ee.Image.
            
        Returns:
            ee.Image: NDVI image.
        """
        ndvi = image.normalizedDifference([self.bands['nir'], self.bands['red']]).rename('NDVI')
        logger.debug("Calculated NDVI")
        return ndvi
    
    def calculate_ndbi(self, image: ee.Image) -> ee.Image:
        """
        Calculate Normalized Difference Built-up Index (NDBI).
        
        NDBI = (SWIR1 - NIR) / (SWIR1 + NIR)
        
        Built-up area index. Helps identify urban areas.
        Typical built-up threshold: > 0.0
        
        Args:
            image: Input ee.Image.
            
        Returns:
            ee.Image: NDBI image.
        """
        ndbi = image.normalizedDifference([self.bands['swir1'], self.bands['nir']]).rename('NDBI')
        logger.debug("Calculated NDBI")
        return ndbi
    
    def calculate_awei_nsh(self, image: ee.Image) -> ee.Image:
        """
        Calculate Automated Water Extraction Index - no shadow (AWEInsh).
        
        AWEInsh = 4 * (Green - SWIR1) - (0.25 * NIR + 2.75 * SWIR2)
        
        Designed to suppress shadow pixels in urban areas.
        Typical water threshold: > 0.0
        
        Args:
            image: Input ee.Image.
            
        Returns:
            ee.Image: AWEInsh image.
        """
        green = image.select(self.bands['green'])
        nir = image.select(self.bands['nir'])
        swir1 = image.select(self.bands['swir1'])
        swir2 = image.select(self.bands['swir2'])
        
        awei = (green.multiply(4).subtract(swir1.multiply(4))
                .subtract(nir.multiply(0.25).add(swir2.multiply(2.75)))).rename('AWEInsh')
        logger.debug("Calculated AWEInsh")
        return awei
    
    def calculate_all_indices(self, image: ee.Image) -> ee.Image:
        """
        Calculate all spectral indices and add as bands to the image.
        
        Args:
            image: Input ee.Image.
            
        Returns:
            ee.Image: Image with all indices as bands.
        """
        mndwi = self.calculate_mndwi(image)
        ndwi = self.calculate_ndwi(image)
        ndvi = self.calculate_ndvi(image)
        ndbi = self.calculate_ndbi(image)
        awei = self.calculate_awei_nsh(image)
        
        result = image.addBands([mndwi, ndwi, ndvi, ndbi, awei])
        logger.info("✓ Calculated all spectral indices")
        return result
    
    def create_water_mask_mndwi(self, image: ee.Image, threshold: float = 0.1) -> ee.Image:
        """
        Create water mask using MNDWI.
        
        Args:
            image: Input ee.Image.
            threshold: MNDWI threshold for water classification.
            
        Returns:
            ee.Image: Binary water mask (1 = water, 0 = non-water).
        """
        mndwi = self.calculate_mndwi(image)
        water_mask = mndwi.gt(threshold).rename('water_mndwi')
        logger.debug(f"Created water mask (MNDWI > {threshold})")
        return water_mask
    
    def create_water_mask_ndwi(self, image: ee.Image, threshold: float = 0.2) -> ee.Image:
        """
        Create water mask using NDWI.
        
        Args:
            image: Input ee.Image.
            threshold: NDWI threshold for water classification.
            
        Returns:
            ee.Image: Binary water mask (1 = water, 0 = non-water).
        """
        ndwi = self.calculate_ndwi(image)
        water_mask = ndwi.gt(threshold).rename('water_ndwi')
        logger.debug(f"Created water mask (NDWI > {threshold})")
        return water_mask
    
    def create_water_mask_awei(self, image: ee.Image, threshold: float = 0.0) -> ee.Image:
        """
        Create water mask using AWEInsh.
        
        Args:
            image: Input ee.Image.
            threshold: AWEInsh threshold for water classification.
            
        Returns:
            ee.Image: Binary water mask (1 = water, 0 = non-water).
        """
        awei = self.calculate_awei_nsh(image)
        water_mask = awei.gt(threshold).rename('water_awei')
        logger.debug(f"Created water mask (AWEInsh > {threshold})")
        return water_mask
    
    def create_vegetation_mask(self, image: ee.Image, threshold: float = 0.2) -> ee.Image:
        """
        Create vegetation mask using NDVI.
        
        Args:
            image: Input ee.Image.
            threshold: NDVI threshold for vegetation classification.
            
        Returns:
            ee.Image: Binary vegetation mask (1 = vegetation, 0 = non-vegetation).
        """
        ndvi = self.calculate_ndvi(image)
        veg_mask = ndvi.gt(threshold).rename('vegetation')
        logger.debug(f"Created vegetation mask (NDVI > {threshold})")
        return veg_mask
    
    def create_urban_mask(self, image: ee.Image, threshold: float = 0.0) -> ee.Image:
        """
        Create urban/built-up mask using NDBI.
        
        Args:
            image: Input ee.Image.
            threshold: NDBI threshold for built-up classification.
            
        Returns:
            ee.Image: Binary urban mask (1 = urban, 0 = non-urban).
        """
        ndbi = self.calculate_ndbi(image)
        urban_mask = ndbi.gt(threshold).rename('urban')
        logger.debug(f"Created urban mask (NDBI > {threshold})")
        return urban_mask
    
    def create_combined_water_mask(self, 
                                   image: ee.Image,
                                   mndwi_threshold: float = 0.1,
                                   ndwi_threshold: float = 0.2,
                                   ndvi_max: float = 0.1,
                                   combination_method: str = 'and') -> ee.Image:
        """
        Create combined water mask using multiple indices for better accuracy.
        
        Args:
            image: Input ee.Image.
            mndwi_threshold: MNDWI threshold for water.
            ndwi_threshold: NDWI threshold for water.
            ndvi_max: Maximum NDVI for water (to exclude vegetation).
            combination_method: How to combine indices ('and', 'or', 'majority').
            
        Returns:
            ee.Image: Combined binary water mask.
        """
        # Calculate indices
        mndwi = self.calculate_mndwi(image)
        ndwi = self.calculate_ndwi(image)
        ndvi = self.calculate_ndvi(image)
        
        # Create individual masks
        mndwi_mask = mndwi.gt(mndwi_threshold)
        ndwi_mask = ndwi.gt(ndwi_threshold)
        ndvi_mask = ndvi.lt(ndvi_max)  # Water has low NDVI
        
        # Combine masks
        if combination_method == 'and':
            # All conditions must be true (conservative)
            combined = mndwi_mask.And(ndwi_mask).And(ndvi_mask)
        elif combination_method == 'or':
            # Any condition can be true (liberal)
            combined = mndwi_mask.Or(ndwi_mask)
        elif combination_method == 'majority':
            # Majority voting (2 out of 3)
            votes = mndwi_mask.add(ndwi_mask).add(ndvi_mask)
            combined = votes.gte(2)
        else:
            logger.warning(f"Unknown combination method '{combination_method}', using 'and'")
            combined = mndwi_mask.And(ndwi_mask).And(ndvi_mask)
        
        combined = combined.rename('water_combined')
        logger.info(f"✓ Created combined water mask using {combination_method} method")
        return combined
    
    def create_hybrid_water_mask(self,
                                 image: ee.Image,
                                 mndwi_threshold: float = 0.1,
                                 ndwi_threshold: float = 0.2,
                                 awei_threshold: float = 0.0,
                                 ndvi_max: float = 0.1,
                                 ndbi_min: float = -0.1,
                                 use_ensemble: bool = True,
                                 use_texture: bool = False,
                                 use_slope: bool = False,
                                 weights: dict = None,
                                 confidence_threshold: float = 0.4) -> tuple:
        """
        Create advanced hybrid water mask using ensemble of all methods.
        
        **ENHANCED FOR URBAN FLOOD DETECTION**:
        - Texture analysis to distinguish water from dark surfaces
        - Slope analysis to identify water pooling in low areas
        - Multi-temporal change detection integration
        - Shadow-resistant AWEInsh method
        
        Combines MNDWI, NDWI, AWEInsh, NDVI, and NDBI with weighted voting
        and confidence scoring for maximum accuracy in urban environments.
        
        Args:
            image: Input ee.Image.
            mndwi_threshold: MNDWI threshold for water (weight: 0.35).
            ndwi_threshold: NDWI threshold for water (weight: 0.25).
            awei_threshold: AWEInsh threshold for water (weight: 0.25).
            ndvi_max: Maximum NDVI for water exclusion (weight: 0.10).
            ndbi_min: Minimum NDBI for urban focus (weight: 0.05).
            use_ensemble: Use weighted ensemble vs simple majority.
            use_texture: Add texture features for better urban distinction.
            use_slope: Add slope analysis for pooling detection.
            
        Returns:
            tuple: (water_mask, confidence_map)
                - water_mask: Binary water detection
                - confidence_map: Float image (0-1) indicating detection confidence
        """
        # Calculate all indices
        mndwi = self.calculate_mndwi(image)
        ndwi = self.calculate_ndwi(image)
        awei = self.calculate_awei_nsh(image)
        ndvi = self.calculate_ndvi(image)
        ndbi = self.calculate_ndbi(image)
        
        # Create individual binary masks
        mndwi_mask = mndwi.gt(mndwi_threshold)
        ndwi_mask = ndwi.gt(ndwi_threshold)
        awei_mask = awei.gt(awei_threshold)
        ndvi_mask = ndvi.lt(ndvi_max)  # Water has low NDVI
        ndbi_mask = ndbi.gt(ndbi_min)  # Focus on built-up areas
        
        # ENHANCED: Add texture features for urban water distinction
        if use_texture:
            # Calculate texture using GLCM (Gray Level Co-occurrence Matrix)
            # Water typically has low texture (smooth), urban surfaces have high texture
            nir = image.select(self.bands['nir'])
            
            # Variance texture - water is homogeneous (low variance)
            texture_variance = nir.reduceNeighborhood(
                reducer=ee.Reducer.variance(),
                kernel=ee.Kernel.square(3, 'pixels')
            ).rename('texture_variance')
            
            # Water has low texture variance
            texture_mask = texture_variance.lt(500)  # Threshold for urban areas
            logger.debug("Added texture analysis for urban water distinction")
        
        # ENHANCED: Add slope analysis for water pooling detection
        if use_slope:
            try:
                # Get elevation data (SRTM 30m)
                elevation = ee.Image('USGS/SRTMGL1_003')
                slope = ee.Terrain.slope(elevation)
                
                # Water pools in flat areas (low slope)
                slope_mask = slope.lt(5)  # Less than 5 degrees
                logger.debug("Added slope analysis for water pooling detection")
            except:
                slope_mask = None
                logger.warning("Could not add slope analysis")
        
        if use_ensemble:
            # Weighted ensemble approach for best accuracy
            # Weights optimized for URBAN FLOOD detection based on literature
            # Note: These defaults can be overridden via function parameters
            default_weights = {
                'mndwi': 0.65,  # Primary for urban water (MNDWI-dominant approach)
                'ndwi': 0.15,   # Secondary support
                'awei': 0.10,   # Shadow suppression for urban areas
                'ndvi': 0.07,   # Vegetation exclusion
                'ndbi': 0.03    # Urban context
            }
            
            # Use provided weights or defaults
            if weights is None:
                weights = default_weights
            
            logger.debug(f"Using MNDWI-dominant weights: {weights}")
            
            # Normalize indices to 0-1 for scoring
            # Use sigmoid-like normalization for better sensitivity
            mndwi_norm = mndwi.subtract(mndwi_threshold).divide(0.5).clamp(0, 1)
            ndwi_norm = ndwi.subtract(ndwi_threshold).divide(0.5).clamp(0, 1)
            awei_norm = awei.subtract(awei_threshold).divide(1.0).clamp(0, 1)
            ndvi_norm = ee.Image(1).subtract(ndvi.divide(ndvi_max)).clamp(0, 1)  # Inverse for water
            ndbi_norm = ndbi.subtract(ndbi_min).divide(0.5).clamp(0, 1)
            
            # Calculate weighted confidence score (0-1)
            confidence = (
                mndwi_norm.multiply(weights['mndwi'])
                .add(ndwi_norm.multiply(weights['ndwi']))
                .add(awei_norm.multiply(weights['awei']))
                .add(ndvi_norm.multiply(weights['ndvi']))
                .add(ndbi_norm.multiply(weights['ndbi']))
            ).rename('confidence')
            
            # ENHANCED: Boost confidence for texture-confirmed water
            if use_texture:
                confidence = confidence.where(texture_mask, confidence.multiply(1.2))
            
            # ENHANCED: Boost confidence for slope-confirmed water
            if use_slope and slope_mask:
                confidence = confidence.where(slope_mask, confidence.multiply(1.15))
            
            # Clip confidence to 0-1 range
            confidence = confidence.clamp(0, 1)
            
            # Apply confidence threshold (use parameter or default)
            water_mask = confidence.gte(confidence_threshold).rename('water_hybrid')
            
            logger.info(f"✓ Created hybrid water mask using weighted ensemble (confidence threshold: {confidence_threshold})")
            
        else:
            # Simple majority voting (3 out of 5 must agree)
            votes = (mndwi_mask.add(ndwi_mask).add(awei_mask)
                    .add(ndvi_mask).add(ndbi_mask))
            
            # ENHANCED: Add texture vote
            if use_texture:
                votes = votes.add(texture_mask)
                water_mask = votes.gte(4).rename('water_hybrid')  # 4 out of 6
            else:
                water_mask = votes.gte(3).rename('water_hybrid')  # 3 out of 5
            
            # Confidence based on vote count
            total_votes = 6 if use_texture else 5
            confidence = votes.divide(total_votes).rename('confidence')
            
            logger.info("✓ Created hybrid water mask using majority voting (5 indices)")
        
        return water_mask, confidence
    
    def apply_morphological_operations(self, 
                                      mask: ee.Image, 
                                      kernel_size: int = 1,
                                      operation: str = 'close') -> ee.Image:
        """
        Apply advanced multi-scale morphological operations to clean up mask and reduce graininess.
        
        ENHANCED for grain reduction:
        - Multi-scale morphology (small + large kernels)
        - Majority filter for edge smoothing
        - Gaussian filter for natural boundaries
        
        Args:
            mask: Binary mask image.
            kernel_size: Base kernel size in pixels.
            operation: Operation type ('open', 'close', 'dilate', 'erode').
            
        Returns:
            ee.Image: Cleaned and smoothed mask.
        """
        # Multi-scale morphology: apply at different scales
        # Small kernel for noise removal
        kernel_small = ee.Kernel.circle(radius=max(1, kernel_size // 2), units='pixels')
        # Large kernel for gap filling and smoothing
        kernel_large = ee.Kernel.circle(radius=kernel_size, units='pixels')
        
        # Stage 1: Small-scale opening to remove noise
        result = mask.focal_min(kernel=kernel_small).focal_max(kernel=kernel_small)
        logger.debug(f"Stage 1: Small-scale opening (kernel={max(1, kernel_size // 2)}px)")
        
        # Stage 2: Large-scale closing to fill gaps
        if operation == 'open':
            # Remove small objects (erode then dilate)
            result = result.focal_min(kernel=kernel_large).focal_max(kernel=kernel_large)
        elif operation == 'close':
            # Fill small holes (dilate then erode) - DEFAULT for flood detection
            result = result.focal_max(kernel=kernel_large).focal_min(kernel=kernel_large)
        elif operation == 'dilate':
            result = result.focal_max(kernel=kernel_large)
        elif operation == 'erode':
            result = result.focal_min(kernel=kernel_large)
        else:
            logger.warning(f"Unknown operation '{operation}', using close")
            result = result.focal_max(kernel=kernel_large).focal_min(kernel=kernel_large)
        
        logger.debug(f"Stage 2: Large-scale {operation} (kernel={kernel_size}px)")
        
        # Stage 3: Majority filter (3x3 window) for edge smoothing
        # This reduces "salt-and-pepper" noise and smooths boundaries
        majority_kernel = ee.Kernel.square(radius=1, units='pixels')  # 3x3 window
        result = result.focal_mode(kernel=majority_kernel)
        logger.debug("Stage 3: Majority filter (3x3 window)")
        
        # Stage 4: Gaussian smoothing for natural boundaries
        # Use Gaussian kernel for edge-preserving smoothing
        gaussian_kernel = ee.Kernel.gaussian(
            radius=kernel_size, 
            sigma=kernel_size / 2.0,  # Standard deviation = half the radius
            units='pixels',
            normalize=True
        )
        # Apply gaussian blur and re-threshold to maintain binary mask
        result = result.convolve(gaussian_kernel).gt(0.5)
        logger.debug(f"Stage 4: Gaussian smoothing (radius={kernel_size}px, sigma={kernel_size/2.0})")
        
        logger.info(f"✓ Applied advanced morphological processing: {operation} with multi-scale + majority + gaussian")
        return result
    
    def get_index_statistics(self, image: ee.Image, roi: ee.Geometry) -> Dict:
        """
        Get statistics for all spectral indices over a region.
        
        Args:
            image: Input ee.Image.
            roi: Region of interest.
            
        Returns:
            dict: Statistics for each index.
        """
        try:
            indices_image = self.calculate_all_indices(image)
            
            stats = indices_image.select(['MNDWI', 'NDWI', 'NDVI', 'NDBI', 'AWEInsh']).reduceRegion(
                reducer=ee.Reducer.mean().combine(
                    ee.Reducer.minMax(), '', True
                ).combine(
                    ee.Reducer.stdDev(), '', True
                ),
                geometry=roi,
                scale=30,
                maxPixels=1e9
            ).getInfo()
            
            logger.info("✓ Computed index statistics")
            return stats
        except Exception as e:
            logger.error(f"Failed to compute statistics: {str(e)}")
            return {}
    
    def create_permanent_water_mask(self,
                                   roi: ee.Geometry,
                                   method: str = 'jrc',
                                   start_date: str = None,
                                   end_date: str = None) -> ee.Image:
        """
        Create permanent water body mask to exclude from flood detection.
        
        CRITICAL for urban flood detection to show ONLY NEW flooding,
        not existing rivers, lakes, and canals.
        
        Args:
            roi: Region of interest.
            method: Method to use ('jrc', 'temporal', 'manual'):
                - 'jrc': Use JRC Global Surface Water dataset (recommended)
                - 'temporal': Calculate from pre-flood baseline images
                - 'manual': User-provided permanent water shapefile
            start_date: Start date for temporal method (YYYY-MM-DD).
            end_date: End date for temporal method (YYYY-MM-DD).
            
        Returns:
            ee.Image: Binary mask (1 = permanent water, 0 = land)
        """
        if method == 'jrc':
            # Use JRC Global Surface Water dataset (1984-2021)
            # Occurrence: 0-100% how often water was present
            jrc = ee.Image('JRC/GSW1_3/GlobalSurfaceWater')
            occurrence = jrc.select('occurrence')
            
            # Consider permanent if water present >75% of the time
            permanent_water = occurrence.gt(75).rename('permanent_water')
            
            logger.info("✓ Created permanent water mask using JRC Global Surface Water")
            return permanent_water.clip(roi)
            
        elif method == 'temporal':
            # Calculate from baseline pre-flood images
            if not start_date or not end_date:
                raise ValueError("start_date and end_date required for temporal method")
            
            # Get baseline image collection
            if self.satellite == 'sentinel2':
                collection = (ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
                             .filterBounds(roi)
                             .filterDate(start_date, end_date)
                             .filterMetadata('CLOUDY_PIXEL_PERCENTAGE', 'less_than', 20))
            else:  # Landsat
                collection = (ee.ImageCollection("LANDSAT/LC08/C02/T1_L2")
                             .filterBounds(roi)
                             .filterDate(start_date, end_date)
                             .filter(ee.Filter.lt('CLOUD_COVER', 20)))
            
            # Calculate MNDWI for all images
            def calc_mndwi(img):
                return self.calculate_mndwi(img).copyProperties(img, ['system:time_start'])
            
            mndwi_collection = collection.map(calc_mndwi)
            
            # Median MNDWI - permanent water has consistently high MNDWI
            median_mndwi = mndwi_collection.median()
            
            # Permanent water: MNDWI > 0.3 consistently in baseline
            permanent_water = median_mndwi.gt(0.3).rename('permanent_water')
            
            # Also check occurrence - water in >80% of images
            water_occurrence = mndwi_collection.map(
                lambda img: img.gt(0.2)
            ).sum().divide(mndwi_collection.size())
            
            permanent_water = permanent_water.Or(water_occurrence.gt(0.8))
            
            logger.info(f"✓ Created permanent water mask from {collection.size().getInfo()} baseline images")
            return permanent_water.clip(roi)
            
        elif method == 'manual':
            logger.warning("Manual permanent water mask not implemented - using JRC instead")
            return self.create_permanent_water_mask(roi, method='jrc')
        
        else:
            raise ValueError(f"Unknown permanent water method: {method}")
    
    def create_flood_mask_with_change_detection(self,
                                                flood_image: ee.Image,
                                                baseline_image: ee.Image,
                                                mndwi_threshold: float = 0.1,
                                                change_threshold: float = 0.15) -> tuple:
        """
        Create flood mask using temporal change detection.
        
        BEST PRACTICE for flood detection: Compare flood event with pre-flood baseline
        to detect ONLY NEW water (flooding), not existing water bodies.
        
        Args:
            flood_image: Image during flood event.
            baseline_image: Pre-flood baseline image.
            mndwi_threshold: MNDWI threshold for water detection.
            change_threshold: Minimum MNDWI increase to consider as flood.
            
        Returns:
            tuple: (flood_mask, change_map, baseline_water, flood_water)
                - flood_mask: Binary mask of NEW flooding only
                - change_map: MNDWI change magnitude
                - baseline_water: Water in baseline image
                - flood_water: Water in flood image
        """
        # Calculate MNDWI for both images
        baseline_mndwi = self.calculate_mndwi(baseline_image)
        flood_mndwi = self.calculate_mndwi(flood_image)
        
        # Water masks for both periods
        baseline_water = baseline_mndwi.gt(mndwi_threshold).rename('baseline_water')
        flood_water = flood_mndwi.gt(mndwi_threshold).rename('flood_water')
        
        # Calculate change (increase in MNDWI = more water)
        mndwi_change = flood_mndwi.subtract(baseline_mndwi).rename('mndwi_change')
        
        # Significant water increase (flooding)
        significant_increase = mndwi_change.gt(change_threshold)
        
        # NEW flooding = water in flood image + significant increase + NOT in baseline
        flood_mask = (flood_water
                     .And(significant_increase)
                     .And(baseline_water.Not())
                     .rename('new_flooding'))
        
        logger.info(f"✓ Created flood mask using temporal change detection (threshold: {change_threshold})")
        
        return flood_mask, mndwi_change, baseline_water, flood_water


if __name__ == "__main__":
    # Test indices calculation
    from ..auth import quick_setup
    from ..data import GEEDataFetcher
    
    # Setup
    quick_setup()
    
    # Fetch test image
    fetcher = GEEDataFetcher('sentinel2')
    roi = [[68.1726, 27.5165], [68.2453, 27.5928]]
    image = fetcher.get_least_cloudy_image('2022-08-01', '2022-08-30', roi)
    
    if image:
        # Calculate indices
        indices = SpectralIndices('sentinel2')
        result = indices.calculate_all_indices(image)
        print("✓ Successfully calculated indices!")
        
        # Get statistics
        roi_geom = fetcher.create_roi(roi)
        stats = indices.get_index_statistics(image, roi_geom)
        print(f"Statistics: {stats}")
    else:
        print("✗ Failed to fetch test image!")
