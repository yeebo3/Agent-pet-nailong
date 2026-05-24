# Nailong Beliya Desktop Pet Assets

This package contains transparent PNG frames extracted from the uploaded video and organized for a desktop pet project.

## Structure

- `frames_all/`: all processed frames, 256x256 transparent PNG.
- `animations/idle_nailong/`: original Nailong idle / pre-transform frames.
- `animations/transform/`: transformation sequence.
- `animations/idle_beliya/`: Beliya idle frames.
- `key_forms/`: selected key forms for direct use.
- `spritesheets/`: fixed-cell 256x256 sprite sheets.
- `manifest.json`: animation metadata for Codex or a desktop-pet renderer.

## Suggested renderer settings

- CSS: `image-rendering: pixelated;`
- Anchor: bottom center.
- Recommended FPS: 8.
- Use `transform` once, then switch to `idle_beliya`.

## Minimal JS loading idea

```js
const manifest = await fetch('/pet/manifest.json').then(r => r.json());
const anim = manifest.animations.idle_beliya;
// render anim.frames from `/pet/${anim.dir}/${frameName}`
```
