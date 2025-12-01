from fastapi import FastAPI, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Dict, Any

from extractor.engine import ColorExtractionEngine

# Global NumPy compatibility shim for older colormath, which still calls numpy.asscalar.
# NumPy 2.x removed numpy.asscalar, so we provide it here as a thin wrapper around .item().
try:
    import numpy as _np

    if not hasattr(_np, "asscalar"):
        def _asscalar(a):
            return a.item()

        _np.asscalar = _asscalar  # type: ignore[attr-defined]
except Exception:
    # If NumPy isn't available for some reason, we silently skip;
    # the import error will surface elsewhere in a clearer way.
    pass

app = FastAPI(title="Color Extraction API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

engine = ColorExtractionEngine()


@app.get("/health")
async def health() -> Dict[str, str]:
    """
    Simple health check endpoint.
    """
    return {"status": "ok"}


@app.post("/extract")
async def extract_colors(files: List[UploadFile] = File(...)) -> Dict[str, Any]:
    """
    Accept multiple files and return extracted color palettes.
    """
    results = []
    for f in files:
        content = await f.read()
        colors = engine.extract_from_bytes(content, filename=f.filename)
        results.append(
            {
                "file_name": f.filename,
                "colors": [
                    {
                        "hex": c["hex"],
                        "rgb": c["rgb"],
                        "lab": c["lab"],
                        "percentage": c["percentage"],
                    }
                    for c in colors
                ],
            }
        )

    return {"files": results}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)


