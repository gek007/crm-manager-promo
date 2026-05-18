# CRM Manager Promo

Standalone repo for the Profit Tracker / CRM Manager promo-video workflow.

## Contents

- `package.json` - npm scripts and ffmpeg dependency
- `assets/screenshots` - app screenshots used by the renderer
- `promo-video` - Python render pipeline and exported assets

## Render

```bash
npm install
npm run render:promo
npm run mux:promo
```

Final output:

```text
promo-video/output/profit-tracker-financial-pulse.mp4
```
