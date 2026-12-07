"""Compatibility entry point for existing Windows shortcuts."""
from pathlib import Path
from runpy import run_path

run_path(str(Path(__file__).with_name("MarkIt.pyw")), run_name="__main__")
