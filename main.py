"""
Main Execution Script for Urban Flood Detection System

Run flood detection with customizable parameters via command line or config file.
"""

import argparse
import sys
from pathlib import Path
from datetime import datetime
from loguru import logger

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.utils import setup_logger, ConfigLoader
from src.processing.flood_detection import UrbanFloodDetector


def parse_arguments():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description='Urban Flood Detection System - Detect floods using optical satellite imagery',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Run with default config
  python main.py

  # Run with custom config
  python main.py --config custom_config.yaml

  # Run with custom date range
  python main.py --start-date 2022-08-01 --end-date 2022-08-30

  # Run with specific ROI coordinates
  python main.py --roi 68.1726 27.5165 68.2453 27.5928

  # Run time series analysis
  python main.py --timeseries --start-date 2022-08-01 --end-date 2022-09-30

  # Disable GPU
  python main.py --no-gpu

  # Enable debug mode
  python main.py --debug
        """
    )
    
    # Configuration
    parser.add_argument(
        '--config', '-c',
        type=str,
        help='Path to configuration YAML file (default: config/config.yaml)'
    )
    
    # Date parameters
    parser.add_argument(
        '--start-date', '-s',
        type=str,
        help='Start date in YYYY-MM-DD format'
    )
    
    parser.add_argument(
        '--end-date', '-e',
        type=str,
        help='End date in YYYY-MM-DD format'
    )
    
    # ROI parameters
    parser.add_argument(
        '--roi', '-r',
        nargs=4,
        type=float,
        metavar=('MIN_LON', 'MIN_LAT', 'MAX_LON', 'MAX_LAT'),
        help='Region of interest coordinates'
    )
    
    # Processing options
    parser.add_argument(
        '--method', '-m',
        type=str,
        choices=['mndwi', 'ndwi', 'awei', 'multi_index', 'hybrid'],
        help='Flood detection method (hybrid=advanced ensemble, recommended)'
    )
    
    parser.add_argument(
        '--timeseries', '-t',
        action='store_true',
        help='Run time series analysis'
    )
    
    parser.add_argument(
        '--no-gpu',
        action='store_true',
        help='Disable GPU acceleration'
    )
    
    # Output options
    parser.add_argument(
        '--output', '-o',
        type=str,
        help='Output directory path'
    )
    
    parser.add_argument(
        '--no-viz',
        action='store_true',
        help='Skip visualization creation'
    )
    
    # Authentication
    parser.add_argument(
        '--reauth',
        action='store_true',
        help='Force re-authentication with Google Earth Engine'
    )
    
    # Logging
    parser.add_argument(
        '--debug',
        action='store_true',
        help='Enable debug logging'
    )
    
    parser.add_argument(
        '--quiet', '-q',
        action='store_true',
        help='Minimal output (errors only)'
    )
    
    return parser.parse_args()


def print_banner():
    """Print application banner."""
    banner = """
    ╔═══════════════════════════════════════════════════════════╗
    ║                                                           ║
    ║         URBAN FLOOD DETECTION SYSTEM v1.0.0              ║
    ║                                                           ║
    ║     Automated flood detection using optical imagery      ║
    ║           from Google Earth Engine (GEE)                 ║
    ║                                                           ║
    ╚═══════════════════════════════════════════════════════════╝
    """
    print(banner)


def main():
    """Main execution function."""
    # Print banner
    print_banner()
    
    # Parse arguments
    args = parse_arguments()
    
    # Setup logging
    log_level = "DEBUG" if args.debug else ("ERROR" if args.quiet else "INFO")
    setup_logger(log_level=log_level)
    
    logger.info("=" * 60)
    logger.info("URBAN FLOOD DETECTION SYSTEM")
    logger.info("=" * 60)
    
    try:
        # Load configuration
        logger.info("Loading configuration...")
        config_path = args.config if args.config else None
        detector = UrbanFloodDetector(config_path=config_path, use_gpu=not args.no_gpu)
        
        # Override config with command line arguments
        if args.start_date:
            detector.config.set('dates.start_date', args.start_date)
            logger.info(f"Start date set to: {args.start_date}")
        
        if args.end_date:
            detector.config.set('dates.end_date', args.end_date)
            logger.info(f"End date set to: {args.end_date}")
        
        if args.roi:
            roi = [[args.roi[0], args.roi[1]], [args.roi[2], args.roi[3]]]
            detector.config.set('roi.coordinates', roi)
            logger.info(f"ROI set to: {roi}")
        
        if args.method:
            detector.config.set('flood_detection.method', args.method)
            logger.info(f"Detection method set to: {args.method}")
        
        if args.no_viz:
            detector.config.set('visualization.create_maps', False)
        
        # Setup detector
        logger.info("\n" + "=" * 60)
        logger.info("Setting up Google Earth Engine...")
        logger.info("=" * 60)
        
        if not detector.setup(force_reauth=args.reauth):
            logger.error("Failed to setup detector")
            return 1
        
        # Run detection
        logger.info("\n" + "=" * 60)
        logger.info("Running flood detection...")
        logger.info("=" * 60)
        
        if args.timeseries:
            logger.info("Running time series analysis...")
            results_list = detector.detect_flood_timeseries()
            
            logger.info("\n" + "=" * 60)
            logger.info("TIME SERIES RESULTS")
            logger.info("=" * 60)
            
            for i, result in enumerate(results_list, 1):
                stats = result['statistics']
                logger.info(f"\nImage {i} - Date: {result.get('date', 'Unknown')}")
                logger.info(f"  Flood Area: {stats.get('flood_area_sqkm', 0):.2f} km²")
                logger.info(f"  Percentage: {stats.get('flood_percentage', 0):.2f}%")
        else:
            logger.info("Running single detection...")
            results = detector.detect_floods()
            
            # Print results
            logger.info("\n" + "=" * 60)
            logger.info("DETECTION RESULTS")
            logger.info("=" * 60)
            
            stats = results['statistics']
            logger.info(f"\nMethod: {results['method']}")
            logger.info(f"Flood Area: {stats.get('flood_area_sqkm', 0):.2f} km²")
            logger.info(f"ROI Area: {stats.get('roi_area_sqkm', 0):.2f} km²")
            logger.info(f"Flood Percentage: {stats.get('flood_percentage', 0):.2f}%")
            logger.info(f"Pixel Count: {stats.get('pixel_count', 0):.0f}")
            
            # Export results
            if not args.no_viz:
                logger.info("\n" + "=" * 60)
                logger.info("Exporting results...")
                logger.info("=" * 60)
                
                output_dir = args.output if args.output else None
                detector.export_results(results, output_dir=output_dir)
        
        # Success
        logger.info("\n" + "=" * 60)
        logger.success("✓ PROCESSING COMPLETE!")
        logger.info("=" * 60)
        
        return 0
        
    except KeyboardInterrupt:
        logger.warning("\n\nInterrupted by user")
        return 130
    
    except Exception as e:
        logger.error("\n" + "=" * 60)
        logger.error("❌ ERROR OCCURRED")
        logger.error("=" * 60)
        logger.exception(f"Error: {str(e)}")
        
        if args.debug:
            raise
        
        return 1


if __name__ == "__main__":
    sys.exit(main())
