# WhileAgent brand

| File | Use |
|---|---|
| `icon-static.svg` | app icon, favicon, website logo, social images |
| `icon-animated.svg` | the same kite with blinking eyes and a gentle float (CSS animation, respects Reduce motion); shown in the window while an agent works and at the top of the README |
| `menubar-animated.svg` | single-colour version (`currentColor`) for the menu bar or a tray. The macOS menu bar can't play SVG animations, so `tools/brand/menubar-frames.mjs` renders it into `plugin/app/icons/menubar*.png` frames |

Copies used by the app live in `plugin/app/web/shell/icons/`; rerun the frames script after changing the menu-bar icon.
