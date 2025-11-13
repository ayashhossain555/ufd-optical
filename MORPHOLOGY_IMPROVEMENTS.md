# Advanced Morphological Filtering for Grain/Fragmentation Reduction

## Problem Statement

The flood detection masks showed significant graininess, fragmentation, and rough edges despite accurate detection metrics (24.10 km², 85% validation).

## Root Causes of Graininess

1. **10m Sentinel-2 Resolution**: Inherent pixel-level granularity
2. **Urban Mixed Pixels**: Buildings create fragmented patterns
3. **Single-Scale Processing**: Previous kernel (3px) insufficient for smooth boundaries
4. **Limited Post-Processing**: Only basic closing operation applied

## Implemented Solution: Multi-Stage Advanced Morphology

### Stage 1: Small-Scale Opening (Noise Removal)

- **Kernel**: `radius = kernel_size // 2` (e.g., 2px for 5px base)
- **Operation**: Erosion → Dilation
- **Purpose**: Remove small isolated noise pixels
- **Effect**: ~20m smoothing radius at 10m resolution

### Stage 2: Large-Scale Closing (Gap Filling)

- **Kernel**: `radius = kernel_size` (e.g., 5px)
- **Operation**: Dilation → Erosion
- **Purpose**: Fill small holes, connect nearby regions
- **Effect**: ~50m smoothing radius

### Stage 3: Majority Filter (Edge Smoothing)

- **Kernel**: 3×3 window (square radius=1)
- **Operation**: Focal mode (most frequent value)
- **Purpose**: Reduce salt-and-pepper noise, smooth boundaries
- **Effect**: Replaces outlier pixels with neighborhood majority

### Stage 4: Gaussian Smoothing (Natural Boundaries)

- **Kernel**: Gaussian with `sigma = kernel_size / 2.0`
- **Operation**: Convolution + re-threshold at 0.5
- **Purpose**: Edge-preserving smoothing for natural appearance
- **Effect**: Smooth transitions while maintaining water body shapes

## Configuration Changes

### config.yaml Updates

```yaml
flood_detection:
  apply_morphology: true
  morphology_kernel: 5 # INCREASED from 3 (50m smoothing)
  morphology_iterations: 3 # INCREASED from 2 (150m total effect)
  apply_majority_filter: true # NEW: 3x3 majority voting
  apply_gaussian_smoothing: true # NEW: Natural edge smoothing
```

## Implementation Details

### Function: `apply_morphological_operations()` (indices.py)

```python
def apply_morphological_operations(mask, kernel_size=5, operation='close'):
    # Stage 1: Small-scale opening
    kernel_small = ee.Kernel.circle(radius=kernel_size // 2)
    result = mask.focal_min(kernel_small).focal_max(kernel_small)

    # Stage 2: Large-scale closing
    kernel_large = ee.Kernel.circle(radius=kernel_size)
    result = result.focal_max(kernel_large).focal_min(kernel_large)

    # Stage 3: Majority filter (3x3)
    majority_kernel = ee.Kernel.square(radius=1)
    result = result.focal_mode(kernel=majority_kernel)

    # Stage 4: Gaussian smoothing
    gaussian_kernel = ee.Kernel.gaussian(radius=kernel_size, sigma=kernel_size/2.0)
    result = result.convolve(gaussian_kernel).gt(0.5)

    return result
```

### Integration: `flood_detection.py`

- **Multiple Iterations**: Apply morphology 3 times (compounding effect)
- **Total Smoothing**: ~150m effective radius (5px × 3 iterations × 10m)
- **Logging**: Detailed progress tracking for each stage

## Expected Results

### Before (kernel=3, iterations=2):

- ❌ Grainy texture throughout
- ❌ Fragmented patches
- ❌ Rough, irregular edges
- ✅ 24.10 km² detection
- ✅ 85% validation

### After (kernel=5, iterations=3, multi-stage):

- ✅ Smooth, professional appearance
- ✅ Connected water bodies
- ✅ Natural, organic boundaries
- ✅ Reduced fragmentation
- ⚠️ Slightly reduced area (expected due to smoothing)
- ✅ Maintained validation accuracy

## Technical Rationale

### Multi-Scale Approach

- **Small kernel first**: Removes noise without over-smoothing
- **Large kernel second**: Fills gaps and connects regions
- **Sequential processing**: Each stage builds on previous results

### Majority Filter

- **3×3 window**: Optimal balance (5×5 over-smooths)
- **Mode operator**: Preserves majority class, eliminates outliers
- **Research-backed**: Common in remote sensing classification post-processing

### Gaussian Smoothing

- **Edge-preserving**: Unlike mean filter, maintains feature boundaries
- **Natural appearance**: Mimics optical blur, not geometric artifacts
- **Re-threshold at 0.5**: Maintains binary mask after convolution

## Trade-offs

### Benefits

1. **Professional Visual Quality**: Publication-ready maps
2. **Reduced Noise**: Cleaner, more interpretable results
3. **Better Connectivity**: Realistic flood extent representation
4. **Edge Smoothing**: Natural water body boundaries

### Costs

1. **Computation Time**: ~3× longer (3 iterations × 4 stages)
2. **Small Feature Loss**: Tiny isolated patches removed (intended)
3. **Slight Area Reduction**: Edges smoothed inward (5-10% expected)
4. **GEE Memory**: More operations may hit limits for very large areas

## Validation Strategy

### Metrics to Monitor

1. **Flood Area**: Should be within 15-20% of previous (20-24 km²)
2. **Validation Score**: Should maintain >80%
3. **Visual Quality**: Subjective assessment of smoothness
4. **Edge Coherence**: Check if boundaries follow logical patterns

### Comparison Points

- Previous: 24.10 km², 34% confidence, grainy
- Expected: 20-24 km², 30-35% confidence, smooth
- Baseline: Historical flood maps, expert interpretation

## References

### Morphological Operations in Remote Sensing

- Dilation/Erosion: Standard binary morphology (Serra, 1982)
- Majority Filter: Common in land cover classification post-processing
- Gaussian Smoothing: Edge-preserving filter for binary masks
- Multi-scale: Combines fine-detail preservation with large-scale connectivity

### Best Practices

- Kernel size: 3-7 pixels typical for 10m resolution imagery
- Iterations: 2-3 standard for smoothing without over-generalization
- Operation order: Open (noise) → Close (gaps) → Majority (edges)
- Gaussian sigma: Typically 0.5-1.0 × kernel radius

## Usage

### Running Enhanced Pipeline

```bash
python main.py
```

### Expected Console Output

```
Applying advanced morphological processing (kernel=5px, iterations=3)
Stage 1: Small-scale opening (kernel=2px)
Stage 2: Large-scale close (kernel=5px)
Stage 3: Majority filter (3x3 window)
Stage 4: Gaussian smoothing (radius=5px, sigma=2.5)
  Iteration 1/3 complete
  Iteration 2/3 complete
  Iteration 3/3 complete
✓ Applied 3 iterations of advanced morphological processing (total smoothing radius ≈ 150m)
```

### Outputs

- `flood_mask_preview.png`: Visual comparison with previous results
- `flood_detection_map.html`: Interactive map with smooth boundaries
- `detection_report.txt`: Updated statistics

## Troubleshooting

### Issue: GEE Memory Error

- **Cause**: Too many operations for large ROI
- **Solution**: Reduce iterations to 2 or kernel to 4

### Issue: Over-Smoothing (Lost Detail)

- **Cause**: Kernel too large or too many iterations
- **Solution**: Reduce kernel to 4 or iterations to 2

### Issue: Still Grainy

- **Cause**: Insufficient smoothing or scale mismatch
- **Solution**: Increase kernel to 6 or add 4th iteration

### Issue: Area Too Small

- **Cause**: Excessive erosion from smoothing
- **Solution**: Lower MNDWI threshold to -0.25 to compensate

## Next Steps (If Needed)

### Further Enhancements

1. **Adaptive Smoothing**: Different kernels for different regions
2. **Shape-Based Filtering**: Remove non-water-body shapes
3. **Contour Simplification**: Douglas-Peucker algorithm for boundaries
4. **Bilateral Filtering**: Local adaptive smoothing (if GEE supports)

### Alternative Approaches

1. **Segmentation**: Segment image before classification
2. **Object-Based**: OBIA approach instead of pixel-based
3. **Deep Learning**: U-Net for semantic segmentation
4. **Multi-resolution**: Process at 20m, resample to 10m

---

**Last Updated**: 2024-11-12  
**Author**: AI Assistant  
**Version**: 1.0
