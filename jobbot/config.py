"""Loads criteria.yaml and resume.json from the repo root."""

import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CRITERIA_PATH = ROOT / "config" / "criteria.yaml"
COMPANIES_PATH = ROOT / "config" / "companies.yaml"
RESUME_PATH = ROOT / "data" / "resume.json"
DB_PATH = ROOT / "data" / "applications.db"


def load_criteria() -> dict:
    with open(CRITERIA_PATH) as f:
        return yaml.safe_load(f)


def load_companies() -> dict:
    if not COMPANIES_PATH.exists():
        return {"greenhouse": [], "lever": [], "ashby": [], "remotive_searches": []}
    with open(COMPANIES_PATH) as f:
        data = yaml.safe_load(f) or {}
    return {
        "greenhouse": data.get("greenhouse") or [],
        "lever": data.get("lever") or [],
        "ashby": data.get("ashby") or [],
        "remotive_searches": data.get("remotive_searches") or [],
    }


def load_resume() -> dict:
    with open(RESUME_PATH) as f:
        return json.load(f)
