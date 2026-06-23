# BYD Chinese-Market Models Without Images

## Session: 2026-06-08

## Context

The EV Dealer Group AU site (`evdealergroup-byd.com.au`) only carries Australian-market BYD models. 18 unique Chinese-market models lack images.

## Models Without Images (27 vehicle records, 18 unique models)

| Model | Variants | Notes |
|---|---|---|
| Dazzle | 1 | Compact sedan (Chinese market) |
| Dolphin Mini | 1 | Smaller variant of Dolphin |
| Fang Cheng Bao | 1 | Chinese market SUV |
| Han | 3 | Flagship sedan (Chinese market) |
| Jing | 2 | MPV (Chinese market) |
| Kang | 2 | Large MPV (Chinese market) |
| Qin Plus | 1 | Plug-in hybrid sedan |
| Qin Pro | 1 | PHEV variant |
| Seagull | 3 | Entry-level hatchback |
| Seal U | 2 | Compact SUV variant |
| Song L | 1 | Extended SUV |
| Song Plus | 1 | PHEV SUV |
| Song Pro | 1 | PHEV variant |
| Tang | 2 | Flagship SUV |
| Yangwang U7 | 1 | Premium SUV (Yangwang sub-brand) |
| Yangwang U8 | 1 | Premium SUV |
| Yangwang U9 | 1 | Premium SUV |
| Yuan Plus | 1 | Compact SUV |
| e2 | 1 | Entry EV |

## Sourcing Options

1. **BYD China website** — `byd.com` has model pages with images, but may require JS rendering or API calls
2. **Wikimedia Commons** — rate-limited (429), needs retry with exponential backoff
3. **Manufacturer press kits** — BYD global press releases often include high-res images
4. **Placeholder SVG** — generate model-name placeholders for models without images

## Current State

- **16 vehicles** have valid image URLs (`vehicles/byd-*.{ext}`)
- **27 vehicles** have `null` image_url
- Flat directory structure adopted for flexibility and multi-brand support
- Dealer site (`evdealergroup-byd.com.au`) source exhausted for AU models

## Recommendation

For production, source Chinese-market model images from BYD China's website or press kits. Until then, `null` image_url is acceptable — the frontend should handle missing images gracefully (placeholder or default icon).
