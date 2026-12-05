"""File-backed variant CRUD shared by the two teacher editors."""
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4


@dataclass(frozen=True)
class Entry:
    path: Path
    name: str
    data: object
    revision: tuple
    error: str = ''


def revision(path):
    info = path.stat()
    return info.st_mtime_ns, info.st_size


class Catalog:
    def __init__(self, directory, load, save, name):
        self.directory = Path(directory)
        self.load, self.save, self.name = load, save, name

    def entries(self):
        if not self.directory.exists():
            return []
        paths = sorted((p for p in self.directory.iterdir() if p.is_file() and p.suffix.lower() == '.json'),
                       key=lambda p: (p.name.casefold(), p.name))
        return [self.read(path) for path in paths]

    def read(self, path):
        stamp = revision(path)
        try:
            data = self.load(path)
            if revision(path) != stamp:
                raise ValueError('Файл изменился во время чтения. Обновите список.')
            return Entry(path, self.name(data), data, stamp)
        except (OSError, ValueError, TypeError, KeyError) as error:
            return Entry(path, path.stem, None, stamp, str(error))

    def _check(self, entry):
        path = entry.path
        if path.parent.resolve() != self.directory.resolve() or path.is_symlink():
            raise ValueError('Изменять можно только файлы в папке вариантов, не ссылки на другие файлы.')
        if not path.exists() or revision(path) != entry.revision:
            raise ValueError('Вариант изменён или удалён вне редактора. Обновите список перед сохранением.')
        return path

    def write(self, data, entry=None):
        if entry is None:
            self.directory.mkdir(parents=True, exist_ok=True)
            path = self.directory / f'variant-custom-{uuid4().hex}.json'
        else:
            path = self._check(entry)
        self.save(path, data)
        return self.read(path)

    def delete(self, entry):
        self._check(entry).unlink()
