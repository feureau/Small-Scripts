"""Compatibility launcher for the live thumbnail pipeline."""
import runpy
import sys
from pathlib import Path

if __name__ == "__main__":
    folder = Path(__file__).resolve().parent / "Pipeline"
    sys.path.insert(0, str(folder))
    runpy.run_path(str(folder / "thumbnail_pipeline.py"), run_name="__main__")
