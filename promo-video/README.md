# Profit Tracker Promo Video

Programmatic 25-second teaser based on the script "The Financial Pulse".

## Render

```bash
npm install
npm run render:promo
npm run render:soundtrack
npm run mux:promo
```

Output:

```text
promo-video/output/profit-tracker-financial-pulse.mp4
```

## Format

- 720 x 1280
- 30 FPS
- 25 seconds
- MP4/H.264
- Audio is muxed into the delivered MP4. The current preferred source is `promo-video/output/lauren-duski-allabout.mp3`.

## Source Assets

The renderer uses screenshots from `assets/screenshots`:

- `img1.jpeg` - dashboard / revenue trend
- `img5.jpeg` - cost structure
- `img4.jpeg` - projects
- `img3.jpeg` - safety / local database
