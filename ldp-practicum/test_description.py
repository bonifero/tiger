"""Description persistence, including legacy files and multiline INI text."""
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest

from formats import as_dict, from_dict, load, save
from model import Problem


class DescriptionTests(unittest.TestCase):
    def setUp(self):
        self.problem = Problem([1, 2], [[1, 1]], [3], ['<='],
                               description='Условие: 100%\n\n# Не комментарий\n; Тоже текст\n[Раздел]\n"Цитата"')

    def test_description_roundtrip_json_and_ini(self):
        with tempfile.TemporaryDirectory() as folder:
            for extension in ('json', 'ini'):
                with self.subTest(extension=extension):
                    path = Path(folder) / ('task.' + extension)
                    save(path, self.problem)
                    restored = load(path)
                    self.assertEqual(restored.description, self.problem.description)
                    self.assertEqual(restored.c, self.problem.c)
                    self.assertEqual(restored.A, self.problem.A)

    def test_legacy_json_without_description(self):
        data = as_dict(self.problem)
        del data['description']
        self.assertEqual(from_dict(data).description, '')

    def test_legacy_ini_without_description(self):
        import configparser
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'task.ini'
            save(path, self.problem)
            config = configparser.ConfigParser(interpolation=None)
            config.read(path, encoding='utf-8')
            config.remove_section('Description')
            with path.open('w', encoding='utf-8') as stream:
                config.write(stream)
            self.assertEqual(load(path).description, '')

    def test_invalid_description_is_rejected(self):
        for value in (None, 42, [], {}):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, 'Описание'):
                replace(self.problem, description=value)


if __name__ == '__main__':
    unittest.main()
