"""Load the editable variant catalogue from JSON beside the source or executable."""
from pathlib import Path
import sys

from formats import load


def variants_directory():
    base = Path(sys.executable) if getattr(sys, 'frozen', False) else Path(__file__)
    return base.resolve().parent / 'variants'


def load_variants(directory):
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
    if not paths:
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
