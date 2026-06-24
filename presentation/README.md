# Demo Presentation

A self-contained, offline slide deck for demoing the platform to students.
No internet, no install, no dependencies — just a single HTML file.

## Open it

```bash
# macOS
open presentation/index.html
# Linux
xdg-open presentation/index.html
# Windows
start presentation/index.html
```

Or drag `index.html` into any browser.

## Present

| Key | Action |
|-----|--------|
| `→` `Space` `PageDown` | Next slide |
| `←` `PageUp` | Previous slide |
| `Home` / `End` | First / last slide |
| `F` | Toggle fullscreen |
| Click right/left third | Next / previous |
| Swipe (touch) | Next / previous |

There are **16 slides**: title → problem → event-driven concept → ride lifecycle →
GCP services → architecture → medallion → build phases → streaming → batch →
alerts → orchestration/CI-CD/monitoring → live demo → takeaways → close.

## Export to PDF or PowerPoint

1. Open `index.html`, press **F** for fullscreen to preview.
2. `Ctrl/Cmd + P` → **Save as PDF**.
   - Set **Layout: Landscape**, **Margins: None**, enable **Background graphics**.
3. To get a `.pptx`: import the PDF into PowerPoint/Google Slides/Keynote,
   or use the PDF directly in the demo.

> Tip: navigate to a slide and the URL hash updates (e.g. `#7`), so you can deep-link
> straight to a slide during the talk.
