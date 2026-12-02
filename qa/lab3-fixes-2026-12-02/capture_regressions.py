"""Exercise the two fixes through Tk and capture only this process's window."""
from dataclasses import replace
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'knapsack-practicum'))
sys.path.insert(0, str(ROOT / 'qa/lab3-2026-11-23'))
from test_acceptance import AcceptanceTests
from formats import save
from model import Problem
from native_snapshot import snapshot

OUT = Path(__file__).resolve().parent
case = AcceptanceTests()
case.setUp()
app = case.app


def capture(name):
    app.update()
    snapshot(OUT / name)


try:
    app.geometry('1100x740')
    app.update()
    app._apply_compact_layout()
    problem = Problem('Равные максимумы', 2, (1, 1, 1), ((0, 1, 2),) * 3)
    app.set_problem(problem)
    app.begin()
    case.complete_tables(problem, plan=(0, 0, 2))
    case.paste(app.answer_grid, [(0, 0, 1), (0, 1, 1)])
    app.check_button.invoke()
    assert app.lesson.phase == 'restore'
    assert app.answer_grid.invalid == {(1, 2)}
    assert app.lesson.errors == 1
    capture('01-inconsistent-optimum.png')
    case.finish(problem, (0, 0, 2))
    assert app.final_plan == (0, 0, 2)
    capture('02-corrected-plan.png')
    print('PASS: optimal but inconsistent x rejected; corrected policy accepted.')

    with tempfile.TemporaryDirectory() as folder:
        app.return_to_editor()
        app.variants_dir = Path(folder)
        problem = Problem('Вариант преподавателя', 4, (1, 2), ((0, 4, 9), (0, 6, 14)),
                          ('Груз 1', 'Груз 2'))
        path = save(Path(folder) / 'variant-1.json', problem)
        assert app.refresh_presets()
        app.preset_box.current(0)
        app.preset_box.event_generate('<<ComboboxSelected>>')
        edited = replace(problem, capacity=6, weights=(2, 3), values=((0, 10, 25), (0, 20, 45)),
                         description='Условие изменено в JSON после запуска приложения: B=6, веса 2 и 3.')
        save(path, edited)
        app.tk.call(app.preset_box.cget('postcommand'))
        app.preset_box.current(0)
        app.preset_box.event_generate('<<ComboboxSelected>>')
        assert app.read_problem() == edited
        capture('03-updated-json.png')
        path.write_text('{')
        app.preset_box.event_generate('<<ComboboxSelected>>')
        assert app.problem == edited
        assert 'variant-1.json' in app.message_var.get()
        capture('04-invalid-json-preserved.png')
        print('PASS: changed JSON applied through dropdown without restart; invalid JSON preserves condition.')
finally:
    case.tearDown()
