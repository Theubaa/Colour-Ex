
# Color Extractor App

Production-grade color extractor for brand assets (SVG, PDF, AI, EPS, PNG, JPG) with a FastAPI backend and a simple browser UI for manual testing.

## Install

```bash
cd color-app
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

You also need **Ghostscript** installed and available as `gs` in your PATH for EPS/AI rasterization.

## Run

### Backend (FastAPI)

```bash
cd color-app/backend
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend (static files)

Serve `frontend/` using any static file server (or open `index.html` directly while allowing CORS to `localhost:8000`).

Example with Python:

```bash
cd color-app/frontend
python -m http.server 5173
```

Then open `http://localhost:5173` in your browser.

## API Usage

### `GET /health`

Simple health check.

```json
{ "status": "ok" }
```

### `POST /extract`

Multipart form upload with one or more `files` fields:

```bash
curl -X POST "http://localhost:8000/extract" \
  -F "files=@sample_files/logo.svg" \
  -F "files=@sample_files/brand.pdf"
```

Response:

```json
{
  "files": [
    {
      "file_name": "logo.svg",
      "colors": [
        {
          "hex": "#1DA1F2",
          "rgb": [29, 161, 242],
          "lab": [61.9, -7.5, -42.7],
          "percentage": 78.3
        }
      ]
    }
  ]
}
```

## Frontend Screenshot

The frontend shows for each file:

- filename
- number of colors
- for each color:
  - real color swatch
  - proportional bar (width = percentage)
  - HEX, percentage, and RGB triplet

You can drag-and-drop or click to select multiple files and then click **Extract Colors**.

## Extractor Accuracy Logic

The extractor is designed to behave like a professional brand color tool:

- **Format-aware parsing**
  - **SVG**: XML parsing of `fill`, `stroke`, `stop-color` + style attributes, plus a **CairoSVG rasterization** fallback for gradients and effects.
  - **PDF / AI (PDF-based)**: vector colors from PyMuPDF drawing commands plus **high-DPI rasterization** of the first page.
  - **EPS**: rasterized via **Ghostscript** (`gs`) to a high-resolution PNG.
  - **Raster images (PNG/JPG)**: downscaled for performance, anti-aliased/transparent pixels removed, then clustered.

- **Lab-space clustering and ΔE-based merging**
  - Pixels are first grouped using **KMeans** in RGB to find coarse clusters.
  - Cluster centers are converted to **CIE Lab** using `colormath`.
  - Colors are merged when **ΔE\_CIE2000 &lt;= 2.0**, ensuring that visually indistinguishable shades are **never returned separately**.

- **Noise removal and minimum area**
  - The engine tracks a weight for each color (typically pixel counts).
  - Colors with **&lt; 0.5%** of total area are discarded as noise / anti-aliasing edges.

- **Global merging across strategies**
  - Vector and raster samples from the same file are combined and passed through a final **global ΔE merge** to avoid duplicates across pipelines.
  - Final colors are sorted by **percentage descending**, and simple logos typically resolve to **3–5 dominant shades max**.

## Testing

Tests live in `backend/tests/test_engine.py` and use `pytest`.

Run:

```bash
cd color-app/backend
pytest
```

They verify:

- **SVG**: a known two-color SVG returns exactly 2 colors.
- **PDF**: a synthetic PDF with two rectangles returns exactly 2 colors.
- **PNG**: ΔE-based merging keeps 2 colors with approximately 50/50 split.
- **No duplicate shades**: multiple slight variations of a color are merged into a single dominant shade (or very small set), preventing shade duplication.


=======
# Colour-Ex
>>>>>>> 847261b3922025ac41790989bf4048da78d76d15
