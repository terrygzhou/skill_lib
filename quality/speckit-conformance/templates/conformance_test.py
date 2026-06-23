"""
Spec Conformance Test — Starter Template
=========================================
Verify that feature specs (specs/NNN-feature/spec.md) match actual code.

Usage:
  cd APP_DIR && python3 -m pytest tests/test_spec_conformance.py -v

Customize:
  1. Update BASE, APP_DIR, SPECS_DIR paths
  2. Update ROUTER_PREFIXES for your router→URL mapping
  3. Update SPEC_ENDPOINTS from your spec.md files
  4. Update MODELS, SERVICES, TEMPLATES, SCHEMAS from your specs
"""
import re
from pathlib import Path

import pytest

# ---------------------------------------------------------------------------
# Paths — customize for your project
# ---------------------------------------------------------------------------
BASE = Path(__file__).resolve().parent.parent  # project root
APP_DIR = BASE / "app"
ROUTERS_DIR = APP_DIR / "routers"
MODELS_DIR = APP_DIR / "models"
SERVICES_DIR = APP_DIR / "services"
TEMPLATES_DIR = APP_DIR / "templates"
SCHEMAS_DIR = APP_DIR / "schemas"
SPECS_DIR = BASE / "specs"


# ---------------------------------------------------------------------------
# Prefix map — each router module → its URL prefix
# ---------------------------------------------------------------------------
ROUTER_PREFIXES = {
    "auth": "/api/v1/auth",
    "vehicles": "/api/v1/vehicles",
    # Add your routers here
}


# ---------------------------------------------------------------------------
# Spec declarations — populate from your spec.md files
# ---------------------------------------------------------------------------
# Format: (METHOD, path, feature_id, implemented_bool)
# Set implemented=False for known gaps (skipped in positive checks)
SPEC_ENDPOINTS = [
    # ("GET", "/api/v1/vehicles/", "001", True),
    # ("POST", "/api/v1/auth/login", "001", True),
]

MODELS = []       # model file stems
SERVICES = []     # service file stems
TEMPLATES = []    # template file names
SCHEMAS = []      # schema file stems


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _py_files(directory):
    if not directory.is_dir():
        return set()
    return {p.stem for p in directory.glob("*.py") if not p.stem.startswith("__")}

def _html_files(directory):
    if not directory.is_dir():
        return set()
    return {p.name for p in directory.glob("*.html")}

def _normalize(path):
    """Strip trailing slash, normalize {param} → {p}."""
    path = path.rstrip("/")
    return re.sub(r"\{[\w_]+\}", "{p}", path)

def _discover_routes():
    """Parse router files + main.py for all routes."""
    routes = []
    for mod_name, prefix in ROUTER_PREFIXES.items():
        rp = ROUTERS_DIR / f"{mod_name}.py"
        if not rp.exists():
            continue
        for raw in rp.read_text().splitlines():
            raw = raw.strip()
            m = re.match(r"@router\.(get|post|put|patch|delete)\(\s*[\"']([^\"']+)", raw)
            if m:
                full = prefix + "/" + m.group(2).lstrip("/")
                routes.append((m.group(1).upper(), full))
    main_py = APP_DIR / "main.py"
    if main_py.exists():
        for raw in main_py.read_text().splitlines():
            raw = raw.strip()
            m = re.match(r"@app\.(get|post|put|patch|delete)\(\s*[\"']([^\"']+)", raw)
            if m:
                routes.append((m.group(1).upper(), m.group(2)))
    return routes


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def all_routes():
    return _discover_routes()


class TestModelExistence:
    def test_models_exist(self):
        actual = _py_files(MODELS_DIR)
        missing = set(MODELS) - actual
        assert not missing, f"Missing models: {sorted(missing)}"


class TestServiceExistence:
    def test_services_exist(self):
        actual = _py_files(SERVICES_DIR)
        missing = set(SERVICES) - actual
        assert not missing, f"Missing services: {sorted(missing)}"


class TestTemplateExistence:
    def test_templates_exist(self):
        actual = _html_files(TEMPLATES_DIR)
        missing = set(TEMPLATES) - actual
        assert not missing, f"Missing templates: {sorted(missing)}"


class TestSchemaExistence:
    def test_schemas_exist(self):
        actual = _py_files(SCHEMAS_DIR)
        missing = set(SCHEMAS) - actual
        assert not missing, f"Missing schemas: {sorted(missing)}"


class TestEndpointConformance:
    """Verify implemented spec endpoints exist in code."""

    def test_implemented_endpoints_exist(self, all_routes):
        norm_routes = set((m, _normalize(p)) for m, p in all_routes)
        missing = []
        for method, path, feature, implemented in SPEC_ENDPOINTS:
            if not implemented:
                continue
            norm = (method, _normalize(path))
            if norm not in norm_routes:
                missing.append((method, path, feature))
        if missing:
            print(f"\n❌ Missing endpoints:")
            for m, p, f in missing:
                print(f"   {m} {p} (spec {f})")
        assert not missing, f"{len(missing)} spec endpoints not found"


def test_conformance_summary():
    """Print summary."""
    print(f"\n  Models: {len(MODELS)} specs / {_py_files(MODELS_DIR)} actual")
    print(f"  Services: {len(SERVICES)} specs / {_py_files(SERVICES_DIR)} actual")
    print(f"  Templates: {len(TEMPLATES)} specs / {_html_files(TEMPLATES_DIR)} actual")
    print(f"  Schemas: {len(SCHEMAS)} specs / {_py_files(SCHEMAS_DIR)} actual")
