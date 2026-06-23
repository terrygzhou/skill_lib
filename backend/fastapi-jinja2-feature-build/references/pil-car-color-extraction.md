# PIL Car Color Extraction

## Problem
Vehicle images from Google Drive lack color information in filenames. Need to programmatically detect the car's color to build `brand-model-{variant}-{color}` filenames.

## Technique

### Dominant non-background pixel sampling
```python
from PIL import Image
import collections

def get_car_color(image_path):
    img = Image.open(image_path)
    pixels = list(img.getdata())
    # Filter out background (white/light) pixels
    car_pixels = [p for p in pixels if sum(p[:3]) < 600]
    if not car_pixels:
        return "unknown"
    # Quantize colors to 64-step buckets for grouping
    color_counts = collections.Counter(
        (r // 64 * 64, g // 64 * 64, b // 64 * 64)
        for r, g, b, *_ in car_pixels
    )
    dominant = color_counts.most_common(1)[0][0]
    r, g, b = dominant
    # Map RGB to named color
    if r > 128 and g > 128 and b > 140:
        return "silver" if r < 140 else "white"
    elif r > 100 and g > 100 and b > 180:
        return "blue"
    elif r < 64 and g < 64 and b < 64:
        return "black"
    elif r > 180 and g > 180 and b < 64:
        return "yellow"
    return f"rgb-{r}{g}{b}"
```

### Pitfalls
- **Background dominates:** Menu/thumbnail images have white/light backgrounds. Sampling all pixels returns background color, not the car color. Filter with `sum(p[:3]) < 600` to isolate the vehicle.
- **Quantization:** Raw RGB values vary per pixel. Quantize to 64-step buckets to group similar colors and find the true dominant color.
- **Color mapping:** Simple thresholds work for common car colors (silver, blue, black, white, yellow). For edge cases, fall back to `rgb-RGGBB` format.

### Detected Colors (this session)
| Image | Dominant RGB | Mapped Color |
|---|---|---|
| atto-1.png | 208,208,224 | silver |
| atto-2.png | 208,208,224 | silver |
| atto-3.png | 80,80,160 | blue |
| dolphin.png | 208,208,224 | silver |
| seal.png | 80,80,160 | blue |
| seal-6.png | 208,208,224 | silver |
| seal-6-touring.png | 32,32,48 | black |
| sealion5.png | 80,80,160 | blue |
| sealion6.png | 32,32,48 | black |
| sealion7.png | 80,80,160 | blue |
| sealion8.png | 80,80,160 | blue |
| shark6.png | 32,32,48 | black |

### ATTO 1 detail images
| Image | Dominant RGB | Mapped Color |
|---|---|---|
| atto-1-hero.png | 0,0,0 | blue (car on dark background) |
| atto-1-banner.jpg | 0,0,0 | blue |
| atto-1-composite.jpg | 0,0,0 | silver |
| atto-1-feature.jpg | 0,0,0 | blue |
| atto-1-tech-specs.png | 0,0,0 | silver |
