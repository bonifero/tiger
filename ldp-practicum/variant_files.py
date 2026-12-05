"""Editable LP catalogue, including the integer and display settings of each task."""
from dataclasses import dataclass
from pathlib import Path
import sys

if not getattr(sys, 'frozen', False):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from practicum_common.catalog import Catalog
from formats import load_workbench, save


@dataclass(frozen=True)
class Variant:
    problem: object
    integer: bool = False
    integer_goal: bool = False
    number_format: str = 'Дроби'
    by_step: bool = False


def variants_directory():
    if getattr(sys, 'frozen', False):
        executable = Path(sys.executable).resolve()
        if sys.platform == 'darwin' and executable.parent.name == 'MacOS':
            return executable.parent.parent / 'Resources' / 'variants'
        return executable.parent / 'variants'
    return Path(__file__).resolve().parent / 'variants'


def read_variant(path):
    data = Variant(*load_workbench(path))
    if not data.problem.name.strip():
        raise ValueError('Укажите название варианта.')
    return data


def save_variant(path, variant):
    save(path, variant.problem, variant.integer, variant.integer_goal,
         number_format=variant.number_format, by_step=variant.by_step)


def catalog(directory=None):
    return Catalog(variants_directory() if directory is None else directory,
                   read_variant, save_variant, lambda item: item.problem.name)


def load_variants(directory=None):
    result = {}
    for entry in catalog(directory).entries():
        if entry.error:
            raise ValueError(f'{entry.path.name}: {entry.error}')
        label, suffix = entry.name, 2
        while label in result:
            label = f'{entry.name} ({suffix})'
            suffix += 1
        result[label] = entry.data
    return result
