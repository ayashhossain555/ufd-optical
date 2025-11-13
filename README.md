# 🌊 Urban Flood Detection System

**Automated flood detection using optical satellite imagery and Google Earth Engine**

[![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![CUDA](https://img.shields.io/badge/CUDA-12.1-green.svg)](https://developer.nvidia.com/cuda-toolkit)
[![GEE](https://img.shields.io/badge/GEE-API-orange.svg)](https://earthengine.google.com/)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

## 📋 Overview

A production-ready system for detecting urban flooding from Sentinel-2 optical imagery using **hybrid multi-index detection** with confidence scoring, automatic validation, and GPU acceleration. Designed for rapid flood mapping in urban areas with challenging spectral conditions (shadows, buildings, mixed pixels).

### ✨ Key Capabilities

- **🎯 Hybrid Detection**: 5-index weighted ensemble (MNDWI, NDWI, AWEInsh, NDVI, NDBI) with per-pixel confidence
- **🌍 Global Coverage**: Works anywhere with Sentinel-2 data (2015-present)
- **⚡ GPU Accelerated**: NVIDIA CUDA support for fast processing
- **✅ Auto-Validation**: Built-in quality checks (cloud cover, date context, plausibility)
- **📊 Multiple Outputs**: Interactive maps, GeoTIFF (local + Drive), PNG previews, confidence maps
- **🔧 Fully Configurable**: Easy parameter tuning for different regions and flood types

---

## 🏗️ System Architecture

### High-Level Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                     USER INTERFACE                              │
│  main.py [CLI with argparse] + config/config.yaml              │
└────────────────────────┬────────────────────────────────────────┘
                         │
         ┌───────────────┴────────────────┐
         │                                │
┌────────▼─────────┐           ┌─────────▼──────────┐
│  AUTHENTICATION  │           │   CONFIGURATION    │
│  src/auth/       │           │   src/utils/       │
│  - gee_auth.py   │           │   - config_loader  │
│  OAuth2 + Init   │           │   - logger         │
└────────┬─────────┘           └─────────┬──────────┘
         │                               │
         └───────────────┬───────────────┘
                         │
                ┌────────▼─────────┐
                │  DATA FETCHING   │
                │  src/data/       │
                │  - gee_fetcher   │
                │  Sentinel-2 API  │
                └────────┬─────────┘
                         │
                ┌────────▼─────────────────────────────┐
                │  SPECTRAL PROCESSING                 │
                │  src/processing/                     │
                │  ┌──────────────────────────────┐   │
                │  │ indices.py                   │   │
                │  │ - MNDWI, NDWI, AWEInsh      │   │
                │  │ - NDVI, NDBI                │   │
                │  │ - Hybrid ensemble           │   │
                │  │ - Confidence scoring        │   │
                │  └──────────┬───────────────────┘   │
                │             │                        │
                │  ┌──────────▼───────────────────┐   │
                │  │ flood_detection.py           │   │
                │  │ - Multi-method detection     │   │
                │  │ - Morphological operations   │   │
                │  │ - Urban filtering            │   │
                │  │ - Statistics calculation     │   │
                │  │ - Validation checks          │   │
                │  └──────────┬───────────────────┘   │
                │             │                        │
                │  ┌──────────▼───────────────────┐   │
                │  │ gpu_utils.py                 │   │
                │  │ - CUDA acceleration          │   │
                │  │ - Memory management          │   │
                │  └──────────────────────────────┘   │
                └────────┬─────────────────────────────┘
                         │
         ┌───────────────┴──────────────┐
         │                              │
┌────────▼──────────┐          ┌───────▼────────────┐
│  VISUALIZATION    │          │  VALIDATION        │
│  src/visualization│          │  (built-in)        │
│  - maps.py        │          │  - Cloud checks    │
│  Folium + GeoTIFF │          │  - Date context    │
│  PNG exports      │          │  - Plausibility    │
└────────┬──────────┘          └───────┬────────────┘
         │                             │
         └──────────────┬──────────────┘
                        │
               ┌────────▼─────────┐
               │  OUTPUT FILES    │
               │  outputs/        │
               │  - HTML maps     │
               │  - GeoTIFF       │
               │  - PNG previews  │
               │  - Confidence    │
               │  - Metadata JSON │
               └──────────────────┘
```

### Data Flow

```
Satellite Data → Authentication → Image Fetch → Index Calculation
     ↓                                              ↓
Sentinel-2         GEE OAuth2        Spectral Processing
10m/20m res        Project ID        5 indices computed
     ↓                                              ↓
Cloud Filter → Best Image Selection → Hybrid Ensemble Detection
  <30% clouds    Lowest cloud cover    Weighted voting
     ↓                                              ↓
Morphology → Urban Context → Confidence Scoring → Validation
Noise removal   Optional filter   Per-pixel (0-1)   Auto-checks
     ↓                                              ↓
Statistics → Visualization → Export → Local Files
Area/% calc   Interactive maps   Multi-format   Immediate access
```

### Core Components

| Component             | Purpose                     | Key Files                           |
| --------------------- | --------------------------- | ----------------------------------- |
| **Authentication**    | GEE OAuth2 + initialization | `src/auth/gee_auth.py`              |
| **Data Acquisition**  | Sentinel-2 image fetching   | `src/data/gee_fetcher.py`           |
| **Index Calculation** | Spectral water indices      | `src/processing/indices.py`         |
| **Flood Detection**   | Multi-method detection      | `src/processing/flood_detection.py` |
| **Visualization**     | Maps & exports              | `src/visualization/maps.py`         |
| **Configuration**     | Parameter management        | `src/utils/config_loader.py`        |
| **GPU Acceleration**  | CUDA operations             | `src/processing/gpu_utils.py`       |

---

## 🚀 Quick Start

### Prerequisites

- **Python**: 3.8 or higher
- **GPU** (optional): NVIDIA CUDA-capable GPU (RTX 3060+, 8GB+ VRAM)
- **Google Account**: With Earth Engine access ([signup](https://earthengine.google.com/signup/))
- **GEE Project**: Cloud project with Earth Engine API enabled

### Installation (5 minutes)

```powershell
# 1. Clone repository
git clone https://github.com/yourusername/ufd-optical.git
cd ufd-optical

# 2. Create virtual environment
python -m venv venv
venv\Scripts\activate  # Windows
# source venv/bin/activate  # Linux/Mac

# 3. Install dependencies
pip install -r requirements.txt

# 4. Authenticate with Google Earth Engine
python -c "import ee; ee.Authenticate()"
# Follow browser prompts to authorize

# 5. Configure project ID
# Edit .env file:
GEE_PROJECT_ID=your-gee-project-id

# 6. Test installation
python main.py --help
```

### Basic Usage

#### Example 1: Quick Flood Detection (Default Settings)

```powershell
# Detects floods in Larkana, Pakistan (2022-08-31)
python main.py
```

**Output:**

- `outputs/TIMESTAMP/flood_map.html` - Interactive map
- `outputs/TIMESTAMP/flood_mask.tif` - GeoTIFF (local file)
- `outputs/TIMESTAMP/flood_mask_preview.png` - Quick-look image
- `outputs/TIMESTAMP/confidence_map.png` - Reliability heatmap
- `outputs/TIMESTAMP/metadata.json` - Statistics & validation

#### Example 2: Custom Location & Date

```powershell
# Detect floods in Dhaka, Bangladesh (Aug 2024)
python main.py --roi 90.3 23.7 90.5 23.9 --start-date 2024-08-15 --end-date 2024-08-20
```

#### Example 3: Time Series Analysis

```powershell
# Track flood progression over 2 months
python main.py --timeseries --start-date 2022-08-01 --end-date 2022-09-30
```

#### Example 4: Compare Detection Methods

```powershell
# Single index (fast but less accurate)
python main.py --method mndwi --output results/mndwi_only

# Hybrid ensemble (slower but most accurate) - RECOMMENDED
python main.py --method hybrid --output results/hybrid_best
```

### Input Parameters

#### Command Line Arguments

| Argument       | Description                                          | Example                                          |
| -------------- | ---------------------------------------------------- | ------------------------------------------------ |
| `--roi`        | Region of Interest (min_lon min_lat max_lon max_lat) | `68.17 27.52 68.25 27.59`                        |
| `--start-date` | Start date (YYYY-MM-DD)                              | `2022-08-01`                                     |
| `--end-date`   | End date (YYYY-MM-DD)                                | `2022-08-31`                                     |
| `--method`     | Detection method                                     | `hybrid`, `mndwi`, `ndwi`, `awei`, `multi_index` |
| `--output`     | Custom output directory                              | `results/my_analysis`                            |
| `--timeseries` | Process all images in date range                     | flag                                             |
| `--no-viz`     | Skip visualization (faster)                          | flag                                             |
| `--debug`      | Verbose logging                                      | flag                                             |

#### Configuration File (`config/config.yaml`)

```yaml
# Study Area
roi:
  coordinates: [[68.1726, 27.5165], [68.2453, 27.5928]]
  name: "My Study Area"

# Time Period
dates:
  start_date: "2022-08-17" # Start of analysis
  end_date: "2022-08-31" # End of analysis

# Detection Settings
flood_detection:
  method: "hybrid" # Options: hybrid, mndwi, ndwi, awei, multi_index
  urban_focus: false # Filter urban areas (disable for urban flooding)
  apply_morphology: true # Noise removal

# Thresholds (adjust for your region)
thresholds:
  mndwi: 0.0 # Lower = more liberal (detects more water)
  ndwi: 0.1 # Higher = more conservative
  awei: -0.1 # Automated Water Extraction Index
  ndvi_max: 0.1 # Maximum NDVI for water

# Processing
processing:
  scale: 20 # Pixel resolution (10m=fine, 20m=balanced, 30m=coarse)
  use_gpu: true # Enable NVIDIA GPU acceleration
```

### Finding Coordinates for Your Study Area

**Method 1: Google Maps**

1. Right-click location → "What's here?"
2. Copy latitude, longitude
3. Pick 2 corners for ROI: `[min_lon, min_lat, max_lon, max_lat]`

**Method 2: Google Earth Engine**

1. Visit [code.earthengine.google.com](https://code.earthengine.google.com)
2. Draw rectangle on map
3. Copy coordinates from Geometry

**Example Cities:**

```powershell
# Karachi, Pakistan
python main.py --roi 66.9 24.8 67.2 25.0

# Dhaka, Bangladesh
python main.py --roi 90.3 23.7 90.5 23.9

# Mumbai, India
python main.py --roi 72.8 18.9 73.0 19.2

# Jakarta, Indonesia
python main.py --roi 106.7 -6.3 106.9 -6.1
```

---

## 📊 Understanding Results

### Key Statistics (in metadata.json)

```json
{
  "method": "hybrid",
  "image_date": "2022-08-31",
  "cloud_cover": 2.3,
  "statistics": {
    "flood_area_sqkm": 13.07, // Total flood extent
    "flood_percentage": 21.49, // % of study area flooded
    "confidence_mean": 0.19, // Average detection confidence
    "confidence_stdDev": 0.27 // Confidence variability
  },
  "validation": {
    "passed": true, // Quality checks passed
    "warnings": [], // Any concerns
    "info": [
      "✓ Low cloud cover (2.3%)",
      "✓ Image date within flood period",
      "✓ Plausible flood extent"
    ]
  }
}
```

### Interpreting Confidence Scores

| Confidence | Interpretation    | Action           |
| ---------- | ----------------- | ---------------- |
| **>50%**   | High reliability  | Trust detection  |
| **30-50%** | Medium confidence | Review visually  |
| **<30%**   | Low confidence    | Verify carefully |

### Validation Warnings

- ⚠️ **High cloud cover** (>30%): May affect accuracy
- ⚠️ **Outside flood period**: Date may not match event
- ⚠️ **Unusual extent**: Very high/low flooding detected

---

## 📁 Project Structure

```
ufd-optical/
├── config/
│   └── config.yaml              # Main configuration file
├── src/
│   ├── auth/
│   │   └── gee_auth.py         # Google Earth Engine authentication
│   ├── data/
│   │   └── gee_fetcher.py      # Sentinel-2 image retrieval
│   ├── processing/
│   │   ├── indices.py          # Spectral index calculations
│   │   ├── flood_detection.py  # Core detection algorithms
│   │   └── gpu_utils.py        # CUDA acceleration
│   ├── visualization/
│   │   └── maps.py             # Map generation & exports
│   └── utils/
│       ├── config_loader.py    # Configuration management
│       └── logger.py           # Logging system
├── outputs/                     # Generated results (timestamped)
├── logs/                        # System logs
├── main.py                      # Main entry point
├── requirements.txt             # Python dependencies
├── .env                         # Environment variables
├── README.md                    # This file (quick start)
├── USER_GUIDE.md               # Detailed methodology & theory
└── TECHNICAL_NOTES.md          # Advanced topics & troubleshooting
```

---

## �️ Troubleshooting

### Common Issues

**❌ Authentication Failed**

```powershell
# Re-authenticate
python -c "import ee; ee.Authenticate(force=True)"
```

**❌ GPU Not Detected**

```powershell
# Check CUDA
python -c "import torch; print('CUDA:', torch.cuda.is_available())"

# Run without GPU
python main.py --no-gpu
```

**❌ No Images Found**

- Check date range (Sentinel-2 started 2015)
- Increase `max_cloud_cover` in config (try 50%)
- Verify ROI coordinates are correct

**❌ Detection Shows No Flooding**

- Lower thresholds in config: `mndwi: -0.1, ndwi: 0.0`
- Disable `urban_focus` if studying urban areas
- Check if flood actually occurred on selected dates

---

## � Further Reading

- **USER_GUIDE.md**: Detailed methodology, theory, and best practices
- **TECHNICAL_NOTES.md**: Advanced configuration, API reference, optimization tips
- **Config file**: `config/config.yaml` - Well-commented parameter explanations

---

## 🎓 Citation

If you use this system in your research, please cite:

```bibtex
@software{urban_flood_detection,
  title = {Urban Flood Detection System},
  author = {Your Name},
  year = {2025},
  url = {https://github.com/yourusername/ufd-optical}
}
```

---

## 📝 License

MIT License - See LICENSE file for details

---

## 🤝 Contributing

Contributions welcome! Please:

1. Fork the repository
2. Create feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit changes (`git commit -m 'Add AmazingFeature'`)
4. Push to branch (`git push origin feature/AmazingFeature`)
5. Open Pull Request

---

## ⭐ Acknowledgments

- **Google Earth Engine** - Cloud-based satellite imagery platform
- **ESA Sentinel-2** - Free, open-access multispectral imagery
- **Research Community** - Papers on spectral indices and flood mapping

---

**📧 Support**: Open an issue on GitHub for questions or bug reports

**⚡ Status**: Production-ready | Active development | v1.0.0

---

_Built for rapid urban flood mapping using open satellite data_ 🌊🛰️
