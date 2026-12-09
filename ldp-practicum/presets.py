"""Compatibility list for scripts; the actual variants live in editable JSON."""
from variant_files import load_variants

PRESETS = [item.problem for item in load_variants().values()]
