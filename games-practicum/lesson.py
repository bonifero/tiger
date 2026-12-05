"""Teaching state machine for the matrix-game mixed-strategy lab. Wrong
answers never reveal the correct value in the error text; use Lesson.hint()."""
from math import lcm

from number_format import answer_text, calculation_text, editable_number, rounded_answer, vector_text
from solver import prepare_lp_matrix, saddle_point, solve_mixed


PHASE_TITLES = {
    'alpha': 'Нижняя цена игры α',
    'beta': 'Верхняя цена игры β',
    'saddle': 'Седловая точка',
    'pure': 'Оптимальные чистые стратегии',
    'solve': 'Вспомогательные задачи ЛП',
    'value': 'Цена матрицы для ЛП',
    'prob_a': 'Вероятности игрока А',
    'prob_b': 'Вероятности игрока B',
    'done': 'Решение завершено',
}

# Sidebar step index; setup page (matrix entry) is step 0.
_STEP_INDEX = {'alpha': 1, 'beta': 1, 'saddle': 2, 'pure': 3, 'solve': 3,
               'value': 4, 'prob_a': 5, 'prob_b': 5, 'done': 6}


def matches_answer(answer, expected):
    return answer == expected or answer == rounded_answer(expected)


def matches_vector(answer, expected):
    return len(answer) == len(expected) and all(matches_answer(a, b) for a, b in zip(answer, expected))


class Lesson:
    def __init__(self, game):
        self.game = game
        self.matrix = game.matrix
        self.multiplier = lcm(*(value.denominator for row in self.matrix for value in row))
        self.working_matrix = tuple(tuple(value * self.multiplier for value in row) for row in self.matrix)
        self.shift, self.lp_matrix = prepare_lp_matrix(self.working_matrix)
        self.m = len(self.matrix)
        self.n = len(self.matrix[0])
        self.saddle = saddle_point(self.matrix)
        self.pure_choice = None
        self.solution = None
        self.value = None
        self.phase = 'alpha'
        self.errors = 0
        self.hints = 0
        self.history = []

    @property
    def step(self):
        return _STEP_INDEX[self.phase]

    def check(self, answer=None):
        """Returns (accepted, feedback); only accepted answers advance the lesson."""
        previous_phase = self.phase
        try:
            self._answer(answer)
        except (ValueError, TypeError):
            self.errors += 1
            return False, 'Ошибка ответа.'
        self.history.append({
            'alpha': 'Нижняя цена игры α принята.',
            'beta': 'Верхняя цена игры β принята.',
            'saddle': 'Ответ о седловой точке принят.',
            'pure': 'Чистые стратегии приняты.',
            'solve': 'Вспомогательные задачи линейного программирования решены.',
            'value': 'Цена матрицы для ЛП принята.',
            'prob_a': 'Вероятности игрока А приняты.',
            'prob_b': 'Вероятности игрока B приняты.',
        }.get(previous_phase, 'Ответ принят.'))
        return True, ''

    def _answer(self, answer):
        if self.phase == 'alpha':
            if not matches_answer(answer, self.saddle.alpha):
                raise ValueError('α — это максимум из минимумов по строкам матрицы.')
            self.phase = 'beta'
            return
        if self.phase == 'beta':
            if not matches_answer(answer, self.saddle.beta):
                raise ValueError('β — это минимум из максимумов по столбцам матрицы.')
            self.phase = 'saddle'
            return
        if self.phase == 'saddle':
            if type(answer) is not bool or answer != self.saddle.exists:
                raise ValueError('Седловая точка существует, только если α = β. Сравните свои значения α и β.')
            self.phase = 'pure' if answer else 'solve'
            return
        if self.phase == 'pure':
            if (not isinstance(answer, tuple) or len(answer) != 2
                    or answer[0] not in self.saddle.rows or answer[1] not in self.saddle.cols):
                raise ValueError('Нужна строка с минимумом, равным α, и столбец с максимумом, равным β.')
            self.pure_choice = answer
            self.value = self.saddle.alpha
            self.phase = 'done'
            return
        if self.phase == 'solve':
            self.solution = solve_mixed(self.working_matrix)
            self.phase = 'value'
            return
        if self.phase == 'value':
            if not matches_vector(answer, (self.solution.lp_value,) * 2):
                raise ValueError('Цена матрицы для ЛП равна 1/Lmin = 1/Lmax.')
            self.phase = 'prob_a'
            return
        if self.phase == 'prob_a':
            if not matches_vector(answer, self.solution.p):
                raise ValueError('pᵢ = xᵢ·ν*. Вероятности неотрицательны и в сумме равны 1.')
            self.phase = 'prob_b'
            return
        if self.phase == 'prob_b':
            if not matches_vector(answer, self.solution.q):
                raise ValueError('qⱼ = yⱼ·ν*. Вероятности неотрицательны и в сумме равны 1.')
            self.value = self.solution.value / self.multiplier
            self.phase = 'done'
            return
        raise ValueError('Решение уже завершено.')

    def hint(self):
        self.hints += 1
        if self.phase == 'alpha':
            mins = tuple(min(row) for row in self.matrix)
            return f'Минимумы строк: {vector_text(mins)}. α = максимум из них = {answer_text(self.saddle.alpha)}.'
        if self.phase == 'beta':
            maxs = tuple(max(self.matrix[i][j] for i in range(self.m)) for j in range(self.n))
            return f'Максимумы столбцов: {vector_text(maxs)}. β = минимум из них = {answer_text(self.saddle.beta)}.'
        if self.phase == 'saddle':
            relation = '=' if self.saddle.exists else '≠'
            state = 'есть' if self.saddle.exists else 'отсутствует'
            return f'α {relation} β ({calculation_text(self.saddle.alpha)} и {calculation_text(self.saddle.beta)}), значит седловая точка {state}.'
        if self.phase == 'pure':
            rows = ', '.join(str(i + 1) for i in self.saddle.rows)
            cols = ', '.join(str(j + 1) for j in self.saddle.cols)
            return f'Подходят строки № {rows} и столбцы № {cols}. Цена игры равна α = β = {answer_text(self.saddle.alpha)}.'
        if self.phase == 'value':
            s = self.solution
            x_sum = ' + '.join(editable_number(x) for x in s.x)
            y_sum = ' + '.join(editable_number(y) for y in s.y)
            total = editable_number(s.lmin)
            divisor = f'({total})' if '/' in total else total
            lp_price = editable_number(s.lp_value)
            if s.shift:
                minimum = min(min(row) for row in self.working_matrix)
                shift = editable_number(s.shift)
                shift_note = (f'Перед решением к каждой клетке прибавили c = {shift}, '
                              f'чтобы наименьший выигрыш вырос с {editable_number(minimum)} до 1. '
                              f'Шаг 05 спрашивает цену с этой прибавкой. Сдвиг вычитается на шаге 07.')
            else:
                shift_note = 'Все выигрыши уже положительны, поэтому сдвиг c = 0.'
            return (f'1. Сложите точные значения x для игрока А и y для игрока B.\n'
                    f'Lmin = Σxᵢ = {x_sum} = {total}.\n'
                    f'Lmax = Σyⱼ = {y_sum} = {editable_number(s.lmax)}.\n\n'
                    f'2. Найдите цену матрицы для ЛП.\n'
                    f'ν* = 1/Lmin = 1/Lmax = 1 ÷ {divisor} = {lp_price}.\n\n'
                    f'{shift_note}\n\nВ оба поля введите {answer_text(s.lp_value)}.')
        if self.phase == 'prob_a':
            return (f'pᵢ = xᵢ × ν*. Умножьте каждое xᵢ на цену с шага 05 '
                    f'(ν* = {editable_number(self.solution.lp_value)}). p = {vector_text(self.solution.p)}.')
        if self.phase == 'prob_b':
            return (f'qⱼ = yⱼ × ν*. Умножьте каждое yⱼ на цену с шага 05 '
                    f'(ν* = {editable_number(self.solution.lp_value)}). q = {vector_text(self.solution.q)}.')
        return 'Следуйте инструкции текущего этапа.'
