"""Model files used by the workbench and the original LDPTechs."""
import configparser
import io
import itertools
import json
import os
import re
import tempfile
from math import prod
from pathlib import Path

from model import Problem

SIGNS = {-2: '<', -1: '<=', 0: '=', 1: '>=', 2: '>'}
SIGN_CODES = {sign: str(code) for code, sign in SIGNS.items()}


def as_dict(p):
    return dict(version=1, name=p.name, c=list(map(str, p.c)),
                A=[list(map(str, row)) for row in p.A], b=list(map(str, p.b)),
                signs=p.signs, sense=p.sense, variable_names=p.names, description=p.description)


def from_dict(d):
    if not isinstance(d, dict) or not all(key in d for key in ('c', 'A', 'b', 'signs')):
        raise ValueError('В файле нужны коэффициенты цели c, матрица A, границы b и знаки signs.')
    if not all(isinstance(d[key], (list, tuple)) for key in ('c', 'A', 'b', 'signs')):
        raise ValueError('Поля c, A, b и signs должны быть массивами.')
    if not all(isinstance(row, (list, tuple)) for row in d['A']):
        raise ValueError('Матрица A должна содержать строки коэффициентов.')
    names = d.get('variable_names', ())
    if not isinstance(names, (list, tuple)) or not all(isinstance(v, str) and v.strip() for v in names):
        raise ValueError('Имена переменных задаются массивом непустых строк.')
    if not isinstance(d.get('name', ''), str):
        raise ValueError('Название задачи должно быть строкой.')
    try:
        return Problem(d['c'], d['A'], d['b'], d['signs'], d.get('sense', 'max'),
                       d.get('name', 'Задача'), names, d.get('description', ''))
    except TypeError as exc:
        raise ValueError('Коэффициенты модели должны быть заданы массивами чисел.') from exc


def index_names(sizes):
    indices = itertools.product(*(range(1, size + 1) for size in sizes))
    return tuple('x' + ','.join(map(str, idx)) for idx in indices)


def _index_sizes(names):
    # LDPTechs numbers variables in lexicographic order over a rectangular grid.
    last = re.fullmatch(r'x(\d+(?:,\d+){0,2})', names[-1])
    if last:
        sizes = tuple(map(int, last[1].split(',')))
        if prod(sizes) == len(names) and index_names(sizes) == names:
            return sizes
    return (len(names),)


def _ini_enum(conf, section, key, values, default):
    value = conf.get(section, key, fallback=default)
    if value not in values:
        raise ValueError(f'Некорректное значение {key} в INI: {value}.')
    return values[value]


def _read_ini(path):
    conf = configparser.ConfigParser(interpolation=None)
    try:
        text = path.read_text(encoding='utf-8-sig')
    except UnicodeDecodeError:
        text = path.read_text(encoding='cp1251')
    try:
        conf.read_string(text)
    except configparser.Error as exc:
        raise ValueError('Нарушена структура INI-файла.') from exc

    for section in ('Task parameters', 'Aim function', 'Limit vector', 'Condition array'):
        if not conf.has_section(section):
            raise ValueError(f'В INI отсутствует раздел [{section}].')
    task = conf['Task parameters']
    try:
        n, m = int(task['Variables']), int(task['Conditions'])
    except (ValueError, KeyError) as exc:
        raise ValueError('Укажите целые Variables и Conditions в разделе [Task parameters].') from exc
    if not 1 <= n <= 100 or not 1 <= m <= 200:
        raise ValueError('Недопустимые размеры таблицы в INI.')
    try:
        count = conf.getint('Variable index', 'Count', fallback=1)
        if not 1 <= count <= 3:
            raise ValueError('Допустимо 1–3 индекса.')
        sizes = tuple(conf.getint('Variable index', str(i), fallback=n if count == 1 else 1)
                      for i in range(1, count + 1))
    except ValueError as exc:
        raise ValueError('В разделе [Variable index] ожидается от 1 до 3 целых диапазонов.') from exc
    if any(v < 1 for v in sizes) or prod(sizes) != n:
        raise ValueError('Число переменных не совпадает с произведением диапазонов индексов.')

    sense = _ini_enum(conf, 'Task parameters', 'Optimum', {'optMin': 'min', 'optMax': 'max'}, 'optMin')
    integer = _ini_enum(conf, 'Task parameters', 'Method', {'omdSimplex': False, 'omdCutting': True}, 'omdSimplex')
    goal = _ini_enum(conf, 'Variable kinds', '0', {'vkdInt': True, 'vkdReal': False}, 'vkdInt')
    signs = {str(code): sign for code, sign in SIGNS.items()}
    default_sign = task.get('Default Sign', '0')
    if default_sign not in signs:
        raise ValueError('Неизвестный знак ограничения в поле Default Sign.')
    try:
        description = json.loads(conf.get('Description', 'Text', fallback='""'))
    except json.JSONDecodeError as error:
        raise ValueError('Не удалось прочитать описание задачи в INI.') from error
    matrix = conf['Condition array']
    p = Problem(
        [conf['Aim function'].get(str(j), '0') for j in range(1, n + 1)],
        [[matrix.get(f'{i}, {j}', matrix.get(f'{i},{j}', '0')) for j in range(1, n + 1)]
         for i in range(1, m + 1)],
        [conf['Limit vector'].get(str(i), '0') for i in range(1, m + 1)],
        [_ini_enum(conf, 'Limit signs', str(i), signs, default_sign) for i in range(1, m + 1)],
        sense, path.stem, index_names(sizes), description,
    )
    number_format = _ini_enum(conf, 'Task parameters', 'NumKind',
                              {'frkReal': 'Десятичные', 'frkFrac': 'Дроби'}, 'frkFrac')
    if number_format == 'Дроби' and conf.getboolean('Display', 'Mixed fractions', fallback=False):
        number_format = 'Смешанные'
    by_step = conf.getboolean('Debug and Log', 'By Step', fallback=False)
    return p, integer, goal, number_format, by_step


def load_workbench(path):
    path = Path(path)
    if path.suffix.lower() == '.ini':
        return _read_ini(path)
    try:
        data = json.loads(path.read_text(encoding='utf-8-sig'), parse_float=str)
    except json.JSONDecodeError as exc:
        raise ValueError(f'Ошибка JSON, строка {exc.lineno}, столбец {exc.colno}.') from exc
    p = from_dict(data)
    flags = (data.get('integer', False), data.get('integer_goal', False))
    if not all(isinstance(value, bool) for value in flags):
        raise ValueError('Параметры целочисленности JSON должны иметь значения true или false.')
    form = data.get('number_format', 'Дроби')
    by_step = data.get('by_step', False)
    if form not in ('Дроби', 'Смешанные', 'Десятичные') or not isinstance(by_step, bool):
        raise ValueError('Некорректный формат чисел или пошаговый режим.')
    return p, *flags, form, by_step


def load_task(path):
    return load_workbench(path)[:3]


def load(path):
    return load_task(path)[0]


def settings(path):
    return load_task(path)[1:]


def _write_ini(p, integer, integer_goal, number_format, by_step):
    if len(p.c) > 20 or len(p.b) > 20:
        raise ValueError('Старый LDPTechs принимает до 20 переменных и 20 ограничений. Сохраните большую задачу в JSON.')
    conf = configparser.ConfigParser(interpolation=None)
    conf.optionxform = str
    conf['Task parameters'] = {
        'Method': 'omdCutting' if integer else 'omdSimplex',
        'Optimum': 'optMax' if p.sense == 'max' else 'optMin',
        'NumKind': 'frkReal' if number_format == 'Десятичные' else 'frkFrac', 'Variables': str(len(p.c)), 'Conditions': str(len(p.b)), 'Default Sign': '0',
    }
    conf['Debug and Log'] = {'By Step': str(by_step)}
    conf['Description'] = {'Text': json.dumps(p.description, ensure_ascii=False)}
    if number_format == 'Смешанные':
        conf['Display'] = {'Mixed fractions': 'True'}
    conf['Variable kinds'] = {'0': 'vkdInt' if integer_goal else 'vkdReal'}
    sizes = _index_sizes(p.names)
    conf['Variable index'] = {'Count': str(len(sizes)), **{str(i): str(v) for i, v in enumerate(sizes, 1)}}
    conf['Aim function'] = {str(j): str(v) for j, v in enumerate(p.c, 1)}
    conf['Limit vector'] = {str(i): str(v) for i, v in enumerate(p.b, 1)}
    conf['Limit signs'] = {str(i): SIGN_CODES[s] for i, s in enumerate(p.signs, 1)}
    conf['Condition array'] = {f'{i}, {j}': str(v) for i, row in enumerate(p.A, 1) for j, v in enumerate(row, 1)}
    stream = io.StringIO()
    conf.write(stream)
    return stream.getvalue()


def save(path, p, integer=False, integer_goal=False, *, number_format='Дроби', by_step=False):
    path = Path(path)
    if path.suffix.lower() == '.ini':
        text = _write_ini(p, integer, integer_goal, number_format, by_step)
    else:
        text = json.dumps({**as_dict(p), 'integer': integer, 'integer_goal': integer_goal,
                           'number_format': number_format, 'by_step': by_step},
                          ensure_ascii=False, indent=2)
    fd, tmp = tempfile.mkstemp(prefix=path.name + '.', dir=path.resolve().parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8', newline='') as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
