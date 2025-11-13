"""
Visualization Module

Creates interactive maps and visualizations of flood detection results.
"""

import ee
import folium
import requests
from typing import Dict, Optional, List
from pathlib import Path
from loguru import logger


class FloodVisualizer:
    """
    Create visualizations for flood detection results.
    
    Generates interactive maps, comparison views, and export visualizations.
    """
    
    def __init__(self, config=None):
        """
        Initialize the visualizer.
        
        Args:
            config: Configuration object.
        """
        self.config = config
        logger.info("Flood Visualizer initialized")
    
    def create_flood_map(self, 
                        results: Dict, 
                        output_path: Optional[str] = None,
                        zoom: int = 12) -> folium.Map:
        """
        Create an interactive flood map.
        
        Args:
            results: Detection results dictionary.
            output_path: Path to save HTML map.
            zoom: Initial zoom level.
            
        Returns:
            folium.Map: Interactive map object.
        """
        try:
            # Get center coordinates
            roi = results['roi']
            center = roi.centroid().getInfo()['coordinates']
            center_lat, center_lon = center[1], center[0]
            
            # Create base map
            tile_layer = self.config.get('visualization.tile_layer', 'cartodbpositron') if self.config else 'cartodbpositron'
            m = folium.Map(
                location=[center_lat, center_lon],
                zoom_start=zoom,
                tiles=tile_layer
            )
            
            # Add RGB layer
            rgb_vis = self.config.get('visualization.rgb_vis') if self.config else {
                'bands': ['B4', 'B3', 'B2'],
                'min': 0,
                'max': 3000,
                'gamma': 1.4
            }
            
            image = results['image'].clip(roi)
            rgb_tiles = image.getMapId(rgb_vis)
            
            folium.TileLayer(
                tiles=rgb_tiles['tile_fetcher'].url_format,
                attr='Google Earth Engine',
                name='RGB Image',
                overlay=True,
                control=True
            ).add_to(m)
            
            # Add flood layer
            flood_vis = {'palette': ['0000FF']}
            flood_mask = results['flood_mask']
            flood_tiles = flood_mask.getMapId(flood_vis)
            
            folium.TileLayer(
                tiles=flood_tiles['tile_fetcher'].url_format,
                attr='Google Earth Engine',
                name='Flood Detection',
                overlay=True,
                control=True
            ).add_to(m)
            
            # Add layer control
            folium.LayerControl().add_to(m)
            
            # Add statistics as popup
            stats = results['statistics']
            stats_html = f"""
            <div style="font-family: Arial; font-size: 12px;">
                <h4>Flood Detection Results</h4>
                <b>Method:</b> {results['method']}<br>
                <b>Flood Area:</b> {stats.get('flood_area_sqkm', 0):.2f} km²<br>
                <b>ROI Area:</b> {stats.get('roi_area_sqkm', 0):.2f} km²<br>
                <b>Flood Percentage:</b> {stats.get('flood_percentage', 0):.2f}%<br>
                <b>Timestamp:</b> {results['timestamp']}<br>
            </div>
            """
            
            folium.Marker(
                location=[center_lat, center_lon],
                popup=folium.Popup(stats_html, max_width=300),
                icon=folium.Icon(color='blue', icon='info-sign')
            ).add_to(m)
            
            # Save to file if path provided
            if output_path:
                m.save(str(output_path))
                logger.info(f"✓ Map saved to: {output_path}")
            
            logger.success("✓ Flood map created successfully")
            return m
            
        except Exception as e:
            logger.error(f"Failed to create flood map: {str(e)}")
            raise
    
    def create_comparison_map(self,
                             results_before: Dict,
                             results_after: Dict,
                             output_path: Optional[str] = None) -> folium.Map:
        """
        Create before/after comparison map.
        
        Args:
            results_before: Detection results before flood.
            results_after: Detection results after flood.
            output_path: Path to save HTML map.
            
        Returns:
            folium.Map: Comparison map.
        """
        # Implementation for comparison visualization
        logger.info("Creating comparison map...")
        # TODO: Implement side-by-side comparison
        pass
    
    def export_geotiff(self,
                      flood_mask: ee.Image,
                      roi: ee.Geometry,
                      output_path: str,
                      scale: int = 10,
                      export_to_drive: bool = True,
                      download_local: bool = True):
        """
        Export flood mask as GeoTIFF (local download and/or Google Drive).
        
        Args:
            flood_mask: Flood mask image.
            roi: Region of interest.
            output_path: Output file path for local download.
            scale: Export scale in meters.
            export_to_drive: Whether to create Drive export task.
            download_local: Whether to download directly to local folder.
        """
        try:
            # Prepare image for export
            export_image = flood_mask.unmask(0).toByte().clip(roi)
            
            # Local download (preferred for small to medium regions)
            if download_local:
                try:
                    logger.info("Attempting local GeoTIFF download...")
                    
                    # Method 1: Try getThumbURL for smaller regions (faster)
                    try:
                        url = export_image.getThumbURL({
                            'region': roi,
                            'scale': scale,
                            'crs': 'EPSG:4326',
                            'format': 'GEO_TIFF',
                            'filePerBand': False
                        })
                        
                        # Download the file
                        response = requests.get(url, timeout=120)
                        response.raise_for_status()
                        
                        with open(output_path, 'wb') as f:
                            f.write(response.content)
                        
                        file_size = len(response.content) / (1024 * 1024)  # MB
                        logger.success(f"✓ GeoTIFF downloaded locally: {output_path} ({file_size:.2f} MB)")
                        
                    except Exception as thumb_error:
                        # Method 2: Try direct download URL (for larger regions)
                        logger.debug(f"Thumbnail method failed, trying direct download: {thumb_error}")
                        
                        url = export_image.getDownloadURL({
                            'region': roi,
                            'scale': scale,
                            'crs': 'EPSG:4326',
                            'format': 'GEO_TIFF'
                        })
                        
                        response = requests.get(url, timeout=180)
                        response.raise_for_status()
                        
                        # Handle zip file if GEE returns compressed format
                        if 'zip' in response.headers.get('content-type', '').lower():
                            import zipfile
                            import io
                            
                            zip_data = io.BytesIO(response.content)
                            with zipfile.ZipFile(zip_data, 'r') as zip_ref:
                                # Extract first .tif file
                                tif_files = [f for f in zip_ref.namelist() if f.endswith('.tif')]
                                if tif_files:
                                    with zip_ref.open(tif_files[0]) as tif_file:
                                        with open(output_path, 'wb') as f:
                                            f.write(tif_file.read())
                                    logger.success(f"✓ GeoTIFF extracted from zip: {output_path}")
                                else:
                                    raise ValueError("No .tif file found in downloaded zip")
                        else:
                            with open(output_path, 'wb') as f:
                                f.write(response.content)
                            logger.success(f"✓ GeoTIFF downloaded locally: {output_path}")
                        
                except Exception as local_error:
                    logger.warning(f"Local download failed: {local_error}")
                    if not export_to_drive:
                        logger.error("Both local download and Drive export disabled - no export performed")
                        raise
                    logger.info("Falling back to Google Drive export only...")
            
            # Google Drive export (backup or alternative method)
            if export_to_drive:
                task = ee.batch.Export.image.toDrive(
                    image=export_image,
                    description='flood_mask_export',
                    fileNamePrefix=Path(output_path).stem,
                    region=roi,
                    scale=scale,
                    crs='EPSG:4326',
                    maxPixels=1e9,
                    fileFormat='GeoTIFF'
                )
                
                task.start()
                logger.info(f"✓ GeoTIFF export task started to Google Drive")
                logger.info(f"  Check status at: https://code.earthengine.google.com/tasks")
            
        except Exception as e:
            logger.error(f"Failed to export GeoTIFF: {str(e)}")
            raise
    
    def export_png_preview(self,
                          results: Dict,
                          output_path: str,
                          width: int = 1024,
                          height: int = 768):
        """
        Export flood visualization as PNG for quick preview.
        
        Args:
            results: Detection results dictionary.
            output_path: Output PNG file path.
            width: Image width in pixels.
            height: Image height in pixels.
        """
        try:
            roi = results['roi']
            image = results['image']
            flood_mask = results['flood_mask']
            
            # Create RGB visualization
            rgb_vis = {
                'bands': ['B4', 'B3', 'B2'],
                'min': 0,
                'max': 3000,
                'gamma': 1.4
            }
            
            # Create flood overlay (blue)
            flood_viz = flood_mask.updateMask(flood_mask).visualize(**{
                'palette': ['0000FF'],
                'opacity': 0.7
            })
            
            # Blend RGB with flood overlay
            rgb_image = image.visualize(**rgb_vis)
            composite = rgb_image.blend(flood_viz)
            
            # Get thumbnail URL
            thumbnail_url = composite.getThumbURL({
                'region': roi,
                'dimensions': [width, height],
                'format': 'png'
            })
            
            # Download and save (increased timeout for large images)
            import requests
            response = requests.get(thumbnail_url, timeout=120)  # Increased from 30 to 120 seconds
            response.raise_for_status()
            
            with open(output_path, 'wb') as f:
                f.write(response.content)
            
            logger.success(f"✓ PNG preview saved to: {output_path}")
            
        except Exception as e:
            logger.error(f"Failed to export PNG preview: {str(e)}")
            # Don't raise - this is optional
            logger.warning("Continuing without PNG preview")


if __name__ == "__main__":
    print("Visualization module - use via FloodVisualizer class")
