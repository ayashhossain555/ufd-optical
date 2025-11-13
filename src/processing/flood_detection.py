"""
Main Flood Detection Module

Orchestrates the entire urban flood detection workflow combining
image retrieval, spectral index calculation, and classification.
"""

import ee
import numpy as np
from typing import Dict, List, Tuple, Optional, Union
from pathlib import Path
from datetime import datetime
from loguru import logger

from ..auth import GEEAuthenticator
from ..data import GEEDataFetcher
from .indices import SpectralIndices
from .gpu_utils import GPUManager
from ..utils import ConfigLoader


class UrbanFloodDetector:
    """
    Main class for urban flood detection using optical imagery.
    
    Combines multiple spectral indices (MNDWI, NDWI, NDVI) optimized
    for urban areas to accurately detect flooded regions.
    """
    
    def __init__(self, config_path: Optional[str] = None, use_gpu: bool = True):
        """
        Initialize the flood detector.
        
        Args:
            config_path: Path to configuration file.
            use_gpu: Whether to use GPU if available.
        """
        # Load configuration
        self.config = ConfigLoader(config_path)
        if not self.config.validate_config():
            raise ValueError("Invalid configuration")
        
        # Initialize components
        self.authenticator = None
        self.fetcher = None
        self.indices_calculator = None
        self.gpu_manager = None
        
        # GPU setup
        if use_gpu and self.config.get('processing.use_gpu', True):
            self.gpu_manager = GPUManager(
                memory_fraction=self.config.get('gpu.memory_fraction', 0.8)
            )
            logger.info(f"Using device: {self.gpu_manager.get_device()}")
        
        logger.info("Urban Flood Detector initialized")
    
    def setup(self, force_reauth: bool = False) -> bool:
        """
        Setup Google Earth Engine and initialize components.
        
        Args:
            force_reauth: Whether to force re-authentication.
            
        Returns:
            bool: True if setup successful.
        """
        try:
            # Authenticate with GEE
            self.authenticator = GEEAuthenticator()
            if not self.authenticator.setup(force_reauth=force_reauth):
                logger.error("Failed to setup GEE authentication")
                return False
            
            # Initialize data fetcher
            satellite = self.config.get('gee.satellite', 'sentinel2')
            self.fetcher = GEEDataFetcher(satellite=satellite)
            
            # Initialize indices calculator
            self.indices_calculator = SpectralIndices(satellite=satellite)
            
            logger.success("✓ All components initialized successfully")
            return True
            
        except Exception as e:
            logger.error(f"Setup failed: {str(e)}")
            return False
    
    def fetch_images(self,
                     start_date: Optional[str] = None,
                     end_date: Optional[str] = None,
                     roi: Optional[List] = None,
                     get_single: bool = False) -> Union[ee.Image, ee.ImageCollection]:
        """
        Fetch satellite images from GEE.
        
        Args:
            start_date: Start date (YYYY-MM-DD). Uses config if None.
            end_date: End date (YYYY-MM-DD). Uses config if None.
            roi: Region of interest coordinates. Uses config if None.
            get_single: Whether to get single least cloudy image.
            
        Returns:
            ee.Image or ee.ImageCollection: Fetched imagery.
        """
        # Use config values if not provided
        start_date = start_date or self.config.get('dates.start_date')
        end_date = end_date or self.config.get('dates.end_date')
        roi = roi or self.config.get('roi.coordinates')
        
        max_cloud = self.config.get('gee.max_cloud_cover', 30)
        
        logger.info(f"Fetching images from {start_date} to {end_date}")
        
        if get_single:
            image = self.fetcher.get_least_cloudy_image(start_date, end_date, roi, max_cloud)
            if image is None:
                raise RuntimeError("Failed to fetch image")
            return image
        else:
            collection = self.fetcher.fetch_collection(start_date, end_date, roi, max_cloud, apply_cloud_mask=True)
            return collection
    
    def detect_floods(self,
                     image: Optional[ee.Image] = None,
                     start_date: Optional[str] = None,
                     end_date: Optional[str] = None,
                     roi: Optional[List] = None,
                     method: Optional[str] = None,
                     validate: bool = True) -> Dict:
        """
        Detect floods in the specified image or date range.
        
        Args:
            image: Pre-fetched image. If None, fetches automatically.
            start_date: Start date if image is None.
            end_date: End date if image is None.
            roi: Region of interest.
            method: Detection method ('mndwi', 'ndwi', 'awei', 'multi_index', 'hybrid').
            validate: Whether to perform validation checks.
            
        Returns:
            dict: Detection results including flood mask, statistics, and validation.
        """
        try:
            # Fetch image if not provided
            if image is None:
                image = self.fetch_images(start_date, end_date, roi, get_single=True)
            
            # Get ROI geometry
            roi = roi or self.config.get('roi.coordinates')
            roi_geom = self.fetcher.create_roi(roi)
            
            # Get image date and cloud cover for validation
            image_date = ee.Date(image.get('system:time_start')).format('YYYY-MM-dd').getInfo()
            cloud_cover = image.get('CLOUDY_PIXEL_PERCENTAGE').getInfo() if self.fetcher.satellite == 'sentinel2' else None
            
            # Get detection method and thresholds
            method = method or self.config.get('flood_detection.method', 'hybrid')
            mndwi_thresh = self.config.get('thresholds.mndwi', 0.1)
            ndwi_thresh = self.config.get('thresholds.ndwi', 0.2)
            ndvi_max = self.config.get('thresholds.ndvi_max', 0.1)
            awei_thresh = self.config.get('thresholds.awei', 0.0)
            ndbi_thresh = self.config.get('thresholds.ndbi', -0.1)
            combination = self.config.get('flood_detection.combination_method', 'majority')
            
            # Calculate spectral indices
            image_with_indices = self.indices_calculator.calculate_all_indices(image)
            
            # Create flood mask based on method
            confidence_map = None
            
            if method == 'mndwi':
                flood_mask = self.indices_calculator.create_water_mask_mndwi(image, mndwi_thresh)
            elif method == 'ndwi':
                flood_mask = self.indices_calculator.create_water_mask_ndwi(image, ndwi_thresh)
            elif method == 'awei':
                flood_mask = self.indices_calculator.create_water_mask_awei(image, awei_thresh)
            elif method == 'multi_index':
                flood_mask = self.indices_calculator.create_combined_water_mask(
                    image, mndwi_thresh, ndwi_thresh, ndvi_max, combination
                )
            elif method == 'hybrid':
                # NEW: Advanced hybrid detection with confidence scoring
                # Get weights from config
                weights = {
                    'mndwi': self.config.get('thresholds.weights.mndwi', 0.65),
                    'ndwi': self.config.get('thresholds.weights.ndwi', 0.15),
                    'awei': self.config.get('thresholds.weights.awei', 0.10),
                    'ndvi': self.config.get('thresholds.weights.ndvi', 0.07),
                    'ndbi': self.config.get('thresholds.weights.ndbi', 0.03)
                }
                
                # Get confidence threshold from config
                confidence_thresh = self.config.get('thresholds.confidence_threshold', 0.25)
                
                flood_mask, confidence_map = self.indices_calculator.create_hybrid_water_mask(
                    image, 
                    mndwi_threshold=mndwi_thresh,
                    ndwi_threshold=ndwi_thresh,
                    awei_threshold=awei_thresh,
                    ndvi_max=ndvi_max,
                    ndbi_min=ndbi_thresh,
                    use_ensemble=True,
                    weights=weights,
                    confidence_threshold=confidence_thresh
                )
                logger.info(f"✓ Using MNDWI-dominant hybrid detection (MNDWI weight: {weights['mndwi']}, confidence: {confidence_thresh})")
            else:
                raise ValueError(f"Unknown detection method: {method}")
            
            # Apply enhanced morphological operations to reduce graininess
            if self.config.get('flood_detection.apply_morphology', True):
                kernel_size = self.config.get('flood_detection.morphology_kernel', 5)
                iterations = self.config.get('flood_detection.morphology_iterations', 3)
                
                logger.info(f"Applying advanced morphological processing (kernel={kernel_size}px, iterations={iterations})")
                
                # Apply multiple iterations for smoother results
                for i in range(iterations):
                    flood_mask = self.indices_calculator.apply_morphological_operations(
                        flood_mask, kernel_size=kernel_size, operation='close'
                    )
                    logger.debug(f"  Iteration {i+1}/{iterations} complete")
                
                logger.info(f"✓ Applied {iterations} iterations of advanced morphological processing (total smoothing radius ≈ {kernel_size * iterations * 10}m)")
            
            
            # Apply urban mask if enabled
            if self.config.get('flood_detection.urban_focus', True):
                urban_mask = self.indices_calculator.create_urban_mask(image, ndbi_thresh)
                flood_mask = flood_mask.And(urban_mask)
                logger.info("✓ Applied urban area focus")
            
            # Clip to ROI
            flood_mask_clipped = flood_mask.clip(roi_geom)
            
            # Calculate flood statistics
            scale = self.config.get('processing.scale', 10)
            stats = self._calculate_flood_statistics(flood_mask_clipped, roi_geom, scale)
            
            # Add confidence statistics if available
            if confidence_map is not None:
                confidence_stats = confidence_map.clip(roi_geom).reduceRegion(
                    reducer=ee.Reducer.mean().combine(ee.Reducer.stdDev(), '', True),
                    geometry=roi_geom,
                    scale=scale,
                    maxPixels=self.config.get('processing.max_pixels', 1e9)
                ).getInfo()
                stats['confidence_mean'] = confidence_stats.get('confidence_mean', 0)
                stats['confidence_stdDev'] = confidence_stats.get('confidence_stdDev', 0)
            
            # Validation checks
            validation_results = {}
            if validate:
                validation_results = self._validate_detection(
                    image_with_indices, flood_mask_clipped, roi_geom, image_date, cloud_cover, stats
                )
            
            # Prepare results
            results = {
                'flood_mask': flood_mask_clipped,
                'confidence_map': confidence_map.clip(roi_geom) if confidence_map else None,
                'image': image,
                'image_with_indices': image_with_indices,
                'roi': roi_geom,
                'method': method,
                'statistics': stats,
                'validation': validation_results,
                'image_date': image_date,
                'cloud_cover': cloud_cover,
                'timestamp': datetime.now().isoformat()
            }
            
            logger.success(f"✓ Flood detection complete using {method} method")
            logger.info(f"  - Image date: {image_date}")
            logger.info(f"  - Detected flood area: {stats.get('flood_area_sqkm', 0):.2f} km²")
            if confidence_map is not None:
                logger.info(f"  - Average confidence: {stats.get('confidence_mean', 0):.2%}")
            
            return results
            
        except Exception as e:
            logger.error(f"Flood detection failed: {str(e)}")
            raise
    
    def _calculate_flood_statistics(self, 
                                    flood_mask: ee.Image, 
                                    roi: ee.Geometry, 
                                    scale: int = 10) -> Dict:
        """
        Calculate statistics for detected flood areas.
        
        Args:
            flood_mask: Binary flood mask.
            roi: Region of interest.
            scale: Pixel scale in meters.
            
        Returns:
            dict: Flood statistics.
        """
        try:
            # Calculate flood area
            pixel_area = flood_mask.multiply(ee.Image.pixelArea())
            
            stats = pixel_area.reduceRegion(
                reducer=ee.Reducer.sum(),
                geometry=roi,
                scale=scale,
                maxPixels=self.config.get('processing.max_pixels', 1e9)
            )
            
            flood_area_sqm = stats.getInfo().get('water_combined', 0) or stats.getInfo().get('water_mndwi', 0) or stats.getInfo().get('water_hybrid', 0)
            flood_area_sqkm = flood_area_sqm / 1e6
            
            # Calculate total ROI area
            roi_area_sqm = roi.area().getInfo()
            roi_area_sqkm = roi_area_sqm / 1e6
            
            # Calculate percentage
            flood_percentage = (flood_area_sqm / roi_area_sqm) * 100 if roi_area_sqm > 0 else 0
            
            return {
                'flood_area_sqm': flood_area_sqm,
                'flood_area_sqkm': flood_area_sqkm,
                'roi_area_sqkm': roi_area_sqkm,
                'flood_percentage': flood_percentage,
                'pixel_count': flood_area_sqm / (scale * scale)
            }
            
        except Exception as e:
            logger.error(f"Failed to calculate statistics: {str(e)}")
            return {}
    
    def _validate_detection(self,
                           image: ee.Image,
                           flood_mask: ee.Image,
                           roi: ee.Geometry,
                           image_date: str,
                           cloud_cover: Optional[float],
                           stats: Dict) -> Dict:
        """
        Validate flood detection results.
        
        Performs multiple validation checks:
        1. Cloud cover assessment
        2. Date range verification
        3. Flood extent plausibility
        4. Spectral index coherence
        
        Args:
            image: Source image.
            flood_mask: Detected flood mask.
            roi: Region of interest.
            image_date: Image acquisition date.
            cloud_cover: Cloud cover percentage.
            stats: Flood statistics.
            
        Returns:
            dict: Validation results with warnings and confidence score.
        """
        validation = {
            'passed': True,
            'warnings': [],
            'info': [],
            'confidence_score': 1.0
        }
        
        try:
            # Check 1: Cloud cover
            if cloud_cover is not None:
                if cloud_cover > 20:
                    validation['warnings'].append(f"High cloud cover ({cloud_cover:.1f}%) may affect accuracy")
                    validation['confidence_score'] *= 0.8
                elif cloud_cover > 10:
                    validation['warnings'].append(f"Moderate cloud cover ({cloud_cover:.1f}%)")
                    validation['confidence_score'] *= 0.9
                else:
                    validation['info'].append(f"✓ Low cloud cover ({cloud_cover:.1f}%)")
            
            # Check 2: Date verification (Pakistan floods: peak was Aug 17-31, 2022)
            from datetime import datetime as dt
            try:
                img_dt = dt.strptime(image_date, '%Y-%m-%d')
                peak_start = dt.strptime('2022-08-17', '%Y-%m-%d')
                peak_end = dt.strptime('2022-08-31', '%Y-%m-%d')
                
                if peak_start <= img_dt <= peak_end:
                    validation['info'].append(f"✓ Image date {image_date} is within 2022 Pakistan flood PEAK period (Aug 17-31)")
                elif img_dt >= dt.strptime('2022-06-14', '%Y-%m-%d') and img_dt <= dt.strptime('2022-10-31', '%Y-%m-%d'):
                    validation['warnings'].append(f"Image date {image_date} is during flood period but NOT peak (Aug 17-31 was peak)")
                    validation['confidence_score'] *= 0.85
                else:
                    validation['warnings'].append(f"Image date {image_date} is OUTSIDE known 2022 flood period (Jun-Oct 2022)")
                    validation['confidence_score'] *= 0.7
            except:
                validation['info'].append(f"Using image from: {image_date}")
            
            # Check 3: Flood extent plausibility
            flood_pct = stats.get('flood_percentage', 0)
            if flood_pct == 0:
                validation['warnings'].append("No flood detected - check thresholds or date range")
                validation['passed'] = False
                validation['confidence_score'] = 0.0
            elif flood_pct < 0.05:
                validation['warnings'].append(f"Very small flood extent ({flood_pct:.3f}%) - may be false positives")
                validation['confidence_score'] *= 0.7
            elif flood_pct > 50:
                validation['warnings'].append(f"Very large flood extent ({flood_pct:.1f}%) - verify results")
                validation['confidence_score'] *= 0.8
            else:
                validation['info'].append(f"✓ Plausible flood extent: {flood_pct:.2f}% of ROI")
            
            # Check 4: Spectral coherence (calculate index statistics)
            scale = self.config.get('processing.scale', 10)
            
            # Use image_with_indices if available, otherwise calculate indices
            try:
                # Try to get indices from the results (they should be there)
                image_for_stats = results.get('image_with_indices', image)
                indices_stats = image_for_stats.select(['MNDWI', 'NDWI', 'NDVI']).reduceRegion(
                    reducer=ee.Reducer.mean(),
                    geometry=roi,
                    scale=scale,
                    maxPixels=1e9
                ).getInfo()
            except:
                # If indices not available, calculate them
                image_for_stats = self.indices_calculator.calculate_all_indices(image)
                indices_stats = image_for_stats.select(['MNDWI', 'NDWI', 'NDVI']).reduceRegion(
                    reducer=ee.Reducer.mean(),
                    geometry=roi,
                    scale=scale,
                    maxPixels=1e9
                ).getInfo()
            
            mndwi_mean = indices_stats.get('MNDWI', 0)
            ndwi_mean = indices_stats.get('NDWI', 0)
            ndvi_mean = indices_stats.get('NDVI', 0)
            
            # Water typically has positive MNDWI/NDWI and low NDVI
            if mndwi_mean > 0 or ndwi_mean > 0:
                validation['info'].append(f"✓ Positive water indices (MNDWI: {mndwi_mean:.2f}, NDWI: {ndwi_mean:.2f})")
            else:
                validation['warnings'].append(f"Negative water indices suggest limited water (MNDWI: {mndwi_mean:.2f}, NDWI: {ndwi_mean:.2f})")
                validation['confidence_score'] *= 0.85
            
            if ndvi_mean < 0.3:
                validation['info'].append(f"✓ Low vegetation (NDVI: {ndvi_mean:.2f}) consistent with urban area")
            else:
                validation['warnings'].append(f"High vegetation (NDVI: {ndvi_mean:.2f}) may indicate non-urban area")
                validation['confidence_score'] *= 0.9
            
            # Final confidence assessment
            if validation['confidence_score'] >= 0.8:
                validation['info'].append(f"✓ HIGH confidence detection (score: {validation['confidence_score']:.2f})")
            elif validation['confidence_score'] >= 0.6:
                validation['info'].append(f"⚠ MEDIUM confidence detection (score: {validation['confidence_score']:.2f})")
            else:
                validation['warnings'].append(f"⚠ LOW confidence detection (score: {validation['confidence_score']:.2f})")
                validation['passed'] = False
            
            logger.info(f"Validation complete: {'PASSED' if validation['passed'] else 'FAILED'} (confidence: {validation['confidence_score']:.2%})")
            
        except Exception as e:
            logger.error(f"Validation error: {str(e)}")
            validation['warnings'].append(f"Validation error: {str(e)}")
            validation['confidence_score'] = 0.5
        
        return validation
    
    def detect_flood_timeseries(self,
                               start_date: Optional[str] = None,
                               end_date: Optional[str] = None,
                               roi: Optional[List] = None) -> List[Dict]:
        """
        Detect floods over a time series.
        
        Args:
            start_date: Start date (YYYY-MM-DD).
            end_date: End date (YYYY-MM-DD).
            roi: Region of interest.
            
        Returns:
            list: List of detection results for each image.
        """
        # Fetch image collection
        collection = self.fetch_images(start_date, end_date, roi, get_single=False)
        
        # Get collection size
        size = collection.size().getInfo()
        logger.info(f"Processing {size} images in time series")
        
        # Process each image
        results = []
        image_list = collection.toList(size)
        
        for i in range(size):
            try:
                image = ee.Image(image_list.get(i))
                date = ee.Date(image.get('system:time_start')).format('YYYY-MM-dd').getInfo()
                
                logger.info(f"Processing image {i+1}/{size} ({date})")
                
                result = self.detect_floods(image=image, roi=roi)
                result['date'] = date
                results.append(result)
                
            except Exception as e:
                logger.error(f"Failed to process image {i+1}: {str(e)}")
                continue
        
        logger.success(f"✓ Time series processing complete: {len(results)}/{size} images processed")
        return results
    
    def export_results(self, results: Dict, output_dir: Optional[str] = None):
        """
        Export detection results to files.
        
        Args:
            results: Detection results dictionary.
            output_dir: Output directory. Uses config if None.
        """
        try:
            from ..visualization import FloodVisualizer
            
            # Setup output directory
            if output_dir is None:
                base_dir = self.config.get('output.base_dir', 'outputs')
                if self.config.get('output.create_timestamp_folder', True):
                    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                    output_dir = Path(base_dir) / timestamp
                else:
                    output_dir = Path(base_dir)
            
            output_dir = Path(output_dir)
            output_dir.mkdir(parents=True, exist_ok=True)
            
            logger.info(f"Exporting results to: {output_dir}")
            
            # Create visualizer
            visualizer = FloodVisualizer(self.config)
            
            # Export flood map HTML
            if self.config.get('visualization.create_maps', True):
                map_path = output_dir / 'flood_map.html'
                visualizer.create_flood_map(results, str(map_path))
            
            # Export GeoTIFF (NEW: local download + Google Drive)
            roi = results['roi']
            flood_mask = results['flood_mask']
            scale = self.config.get('processing.scale', 10)
            
            geotiff_path = output_dir / 'flood_mask.tif'
            logger.info(f"Exporting GeoTIFF to: {geotiff_path}")
            visualizer.export_geotiff(
                flood_mask, roi, str(geotiff_path), scale=scale,
                export_to_drive=True,  # Still create Drive task as backup
                download_local=True     # NEW: Download directly to local folder
            )
            
            # Export PNG preview
            png_path = output_dir / 'flood_mask_preview.png'
            logger.info(f"Exporting PNG preview to: {png_path}")
            visualizer.export_png_preview(results, str(png_path))
            
            # Export confidence map if available (NEW)
            if results.get('confidence_map') is not None:
                confidence_png = output_dir / 'confidence_map.png'
                logger.info(f"Exporting confidence map to: {confidence_png}")
                try:
                    confidence_results = {
                        'roi': roi,
                        'image': results['image'],
                        'flood_mask': results['confidence_map']  # Use confidence as "flood mask"
                    }
                    visualizer.export_png_preview(confidence_results, str(confidence_png))
                except Exception as e:
                    logger.warning(f"Could not export confidence map: {e}")
            
            # Save metadata JSON (ENHANCED with validation results)
            import json
            metadata = {
                'method': results['method'],
                'timestamp': results['timestamp'],
                'image_date': results.get('image_date'),
                'cloud_cover': results.get('cloud_cover'),
                'statistics': results['statistics'],
                'validation': results.get('validation', {}),
                'roi': results['roi'].getInfo()['coordinates'] if hasattr(results['roi'], 'getInfo') else None,
                'config': {
                    'start_date': self.config.get('dates.start_date'),
                    'end_date': self.config.get('dates.end_date'),
                    'thresholds': self.config.get('thresholds')
                }
            }
            
            json_path = output_dir / 'metadata.json'
            with open(json_path, 'w') as f:
                json.dump(metadata, f, indent=2)
            logger.info(f"✓ Metadata saved to: {json_path}")
            
            # Create validation report (NEW)
            if results.get('validation'):
                self._create_validation_report(results['validation'], output_dir)
            
            logger.success(f"✓ Results exported to {output_dir}")
            
        except Exception as e:
            logger.error(f"Failed to export results: {str(e)}")
            raise
    
    def _create_validation_report(self, validation: Dict, output_dir: Path):
        """
        Create a human-readable validation report.
        
        Args:
            validation: Validation results dictionary.
            output_dir: Output directory.
        """
        try:
            report_path = output_dir / 'validation_report.txt'
            
            # Use UTF-8 encoding to support Unicode characters on Windows
            with open(report_path, 'w', encoding='utf-8') as f:
                f.write("="*60 + "\n")
                f.write("FLOOD DETECTION VALIDATION REPORT\n")
                f.write("="*60 + "\n\n")
                
                # Use ASCII-safe check/cross marks
                status_symbol = "[PASS]" if validation['passed'] else "[FAIL]"
                f.write(f"Status: {status_symbol}\n")
                f.write(f"Confidence Score: {validation['confidence_score']:.2%}\n\n")
                
                if validation['info']:
                    f.write("Information:\n")
                    for info in validation['info']:
                        # Replace Unicode checkmarks with [OK]
                        info_clean = info.replace('✓', '[OK]').replace('⚠', '[!]')
                        f.write(f"  * {info_clean}\n")
                    f.write("\n")
                
                if validation['warnings']:
                    f.write("Warnings:\n")
                    for warning in validation['warnings']:
                        # Replace Unicode warning symbols with [!]
                        warning_clean = warning.replace('⚠', '[!]').replace('✓', '[OK]')
                        f.write(f"  [!] {warning_clean}\n")
                    f.write("\n")
                
                f.write("="*60 + "\n")
                f.write("Recommendations:\n")
                f.write("="*60 + "\n")
                
                if not validation['passed']:
                    f.write("* Review detection parameters and thresholds\n")
                    f.write("* Check if selected date range covers flood event\n")
                    f.write("* Verify ROI coordinates are correct\n")
                    f.write("* Consider using hybrid method for better accuracy\n")
                elif validation['confidence_score'] < 0.8:
                    f.write("* Results acceptable but could be improved\n")
                    f.write("* Consider using images with lower cloud cover\n")
                    f.write("* Try hybrid method for higher confidence\n")
                else:
                    f.write("* Results look good! High confidence detection.\n")
                    f.write("* For peak Pakistan floods, use Aug 17-31, 2022\n")
            
            logger.info(f"Validation report saved to: {report_path}")
            
        except Exception as e:
            logger.warning(f"Could not create validation report: {e}")


if __name__ == "__main__":
    # Test flood detector
    detector = UrbanFloodDetector()
    
    if detector.setup():
        print("✓ Flood detector setup successful")
        
        # Run detection
        results = detector.detect_floods()
        print(f"✓ Detection complete! Flood area: {results['statistics']['flood_area_sqkm']:.2f} km²")
    else:
        print("✗ Failed to setup flood detector")
