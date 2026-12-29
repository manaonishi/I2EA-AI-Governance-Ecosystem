"""Integrated reference demonstration for Project Sakura."""

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile

from pathlib import Path

import yaml


BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parent

BINDING = ROOT / "02-policy-binding"
VIGILANCE = ROOT / "03-machine-vigilance"
BOUNDARY = ROOT / "04-execution-boundary"
DATA_MODEL = ROOT / "05-data-model"
REPORTING = ROOT / "06-reporting-aidoa"

for component in (BOUNDARY, DATA_MODEL, REPORTING):
    sys.path.insert(0, str(component / "src"))

from execution_pipeline import run_execution_pipeline
from simulated_execution import SimulatedExecution
from dse_assembly import assemble_dse_transaction
from dse_assessment import assess_dse_transaction
from dse_persistence import (
    persist_dse_transaction,
    persist_dse_assessment,
    load_dse_transaction,
    load_dse_history,
    verify_dse_store,
