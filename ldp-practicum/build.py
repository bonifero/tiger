"""Build the offline desktop application for the host operating system."""
from pathlib import Path
import sys
import shutil


ROOT = Path(__file__).resolve().parent
NAME = 'LDP-Practicum'


def main():
    for deps in (ROOT / '.build-deps', ROOT.parent / 'ktz-practicum' / '.build-deps'):
        if deps.is_dir():
            sys.path.insert(0, str(deps))
            break
    import PyInstaller.__main__

    dist = ROOT / 'dist'
    work = ROOT / '.build' / sys.platform
    # A macOS app bundle already contains its runtime; Windows ships one file.
    mode = '--onedir' if sys.platform == 'darwin' else '--onefile'
    PyInstaller.__main__.run([
        '--noconfirm', '--clean', mode, '--windowed', '--name', NAME,
        '--paths', str(ROOT.parent), '--distpath', str(dist), '--workpath', str(work), '--specpath', str(work),
        str(ROOT / 'app.py'),
    ])
    suffix = {'darwin': '.app', 'win32': '.exe'}.get(sys.platform, '')
    variants = dist / (NAME + '.app') / 'Contents' / 'Resources' / 'variants' if sys.platform == 'darwin' else dist / 'variants'
    shutil.copytree(ROOT / 'variants', variants, dirs_exist_ok=True)
    if sys.platform == 'win32':
        shutil.copy2(ROOT / 'docs' / 'Инструкция преподавателя.docx', dist)
    else:
        shutil.copy2(ROOT / 'README.md', dist / 'README.md')
    print('Built:', dist / (NAME + suffix))


if __name__ == '__main__':
    main()
