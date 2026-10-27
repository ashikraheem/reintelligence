"""Preflight for Vercel Hobby static + Python layout."""
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
config = json.loads((ROOT / "vercel.json").read_text())
assert config["outputDirectory"] == "public", "Vercel output must be public"
assert {"source": "/", "destination": "/index.html"} in config["rewrites"], "Missing homepage rewrite"
assert (ROOT / "public" / "index.html").is_file(), "Missing dashboard homepage"
for route in ("health", "status", "data", "validation"):
    assert (ROOT / "api" / f"{route}.py").is_file(), f"Missing API route {route}"
assert (ROOT / "data" / "master.xlsx").is_file(), "Missing workbook"
print("PASS: frontend, API routes, workbook and Vercel configuration present")
