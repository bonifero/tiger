"""Capture only this process's Tk windows on macOS, with a temporary catalogue.

Usage from the repo root: python qa/labs-2-3-teacher-2026-12-06/capture.py ldp-practicum
"""
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = Path(__file__).resolve().parent
lab = sys.argv[1]
if lab not in ('ldp-practicum', 'knapsack-practicum'):
    raise SystemExit('Choose ldp-practicum or knapsack-practicum')
if sys.platform != 'darwin':
    raise SystemExit('Native snapshots require macOS')
sys.path.insert(0, str(ROOT / lab))
sys.path.insert(0, str(ROOT / 'qa' / 'lab3-2026-11-23'))
from app import App
from native_snapshot import snapshot

with tempfile.TemporaryDirectory() as folder:
    variants = Path(folder) / 'variants'
    shutil.copytree(ROOT / lab / 'variants', variants)
    app = App(variants_dir=variants)
    app.geometry('1100x740')

    def capture_teacher():
        snapshot(OUTPUT / f'{lab}-teacher.png', title=app.teacher_window.title())
        print(f'Captured description and teacher views: {lab}', flush=True)
        app.destroy()

    def capture_reader(reader):
        snapshot(OUTPUT / f'{lab}-description.png', title=reader.title())
        reader.request_close()
        app.open_teacher()
        app.teacher_window.geometry('1180x780')
        app.after(400, capture_teacher)

    def capture_main():
        snapshot(OUTPUT / f'{lab}-main.png', title=app.title())
        reader = app.description_block.open()
        app.after(400, lambda: capture_reader(reader))

    app.after(500, capture_main)
    app.mainloop()
