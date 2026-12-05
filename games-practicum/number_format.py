"""Russian decimal notation for the matrix editor and the student worksheet."""
from fractions import Fraction


def rounded_answer(value):
    """Round to four decimal places, with ties away from zero."""
    scaled = abs(value) * 10000 + Fraction(1, 2)
    rounded = Fraction(scaled.numerator // scaled.denominator, 10000)
    return -rounded if value < 0 else rounded


def editable_number(value):
    """Return an exact, parseable decimal, or a fraction for a recurring decimal."""
    denominator = value.denominator
    places = 0
    for prime in (2, 5):
        count = 0
        while denominator % prime == 0:
            denominator //= prime
            count += 1
        places = max(places, count)
    if denominator != 1 or places == 0:
        return str(value)
    numerator = abs(value.numerator) * 10**places // value.denominator
    digits = str(numerator).zfill(places + 1)
    sign = '-' if value < 0 else ''
    return f'{sign}{digits[:-places]},{digits[-places:]}'


def answer_text(value):
    return editable_number(rounded_answer(value))


def calculation_text(value):
    exact = editable_number(value)
    if '/' in exact:
        return f'{answer_text(value)} ({exact})'
    return exact


def vector_text(values, formatter=answer_text):
    return '(' + '; '.join(formatter(value) for value in values) + ')'
