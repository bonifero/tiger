"""Load the editable variant catalogue from JSON beside the source or executable."""
from pathlib import Path
import sys

from formats import load, save

if not getattr(sys, 'frozen', False):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from practicum_common.catalog import Catalog


def catalog(directory=None):
    return Catalog(variants_directory() if directory is None else directory,
                   load, save, lambda problem: problem.name)


def variants_directory():
    base = Path(sys.executable) if getattr(sys, 'frozen', False) else Path(__file__)
    return base.resolve().parent / 'variants'


def load_variants(directory, *, allow_empty=False):
    """Validate the entire catalogue before replacing the UI's current list."""
    directory = Path(directory)
    if not directory.is_dir():
        raise ValueError(f'Папка вариантов не найдена: {directory}')
    try:
        paths = sorted((p for p in directory.iterdir()
                        if p.is_file() and p.suffix.lower() == '.json'),
                       key=lambda p: (p.name.casefold(), p.name))
    except OSError as error:
        raise ValueError(f'Не удалось прочитать папку: {directory}') from error
    if not paths and not allow_empty:
        raise ValueError(f'В папке нет JSON-файлов вариантов: {directory}')
    variants = {}
    for path in paths:
        try:
            problem = load(path)
        except (OSError, ValueError, TypeError) as error:
            raise ValueError(f'{path.name}: {error}') from error
        label, suffix = problem.name, 2
        while label in variants:
            label = f'{problem.name} ({suffix})'
            suffix += 1
        variants[label] = problem
    return variants
