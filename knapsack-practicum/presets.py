"""Compatibility catalogue for tests and scripts; all task data lives in JSON."""
from variant_files import load_variants, variants_directory

PRESETS = list(load_variants(variants_directory()).values())
