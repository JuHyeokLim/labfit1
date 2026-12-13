#!/usr/bin/env python3
"""Install pgvector into the project's private PostgreSQL runtime (macOS)."""
import importlib.util
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('db', ROOT / 'scripts/db.py')
db = importlib.util.module_from_spec(spec)
spec.loader.exec_module(db)


def private_directory(path):
    """Replace a runtime symlink with a directory of links, leaving Homebrew intact."""
    if path.is_symlink():
        target = path.resolve()
        path.unlink()
        path.mkdir()
        for child in target.iterdir():
            (path / child.name).symlink_to(child)
    else:
        path.mkdir(parents=True, exist_ok=True)


def main():
    db.prepare_runtime()
    base = ROOT / '.local/pgvector-src'
    base.mkdir(parents=True, exist_ok=True)
    source = base / 'pgvector-0.8.1'
    if not source.exists():
        archive = base / 'source.tar.gz'
        subprocess.run(['curl', '-fLsS', '--max-time', '60',
                        'https://codeload.github.com/pgvector/pgvector/tar.gz/refs/tags/v0.8.1',
                        '-o', str(archive)], check=True)
        subprocess.run(['tar', '-xzf', str(archive), '-C', str(base)], check=True)
    keg = Path(shutil.which('postgres')).resolve().parents[1]
    subprocess.run(['make', '-s', '-C', str(source), f'PG_CONFIG={keg}/bin/pg_config',
                    f'includedir={keg}/include',
                    f'includedir_server={keg}/include/postgresql/server',
                    'OPTFLAGS=', '-j4'], check=True)
    lib = db.RUNTIME / 'lib/postgresql@17'
    share = db.RUNTIME / 'share/postgresql@17'
    private_directory(lib)
    private_directory(share)
    private_directory(share / 'extension')
    shutil.copy2(source / 'vector.dylib', lib / 'vector.dylib')
    shutil.copy2(source / 'vector.control', share / 'extension/vector.control')
    for sql in (source / 'sql').glob('vector--*.sql'):
        shutil.copy2(sql, share / 'extension' / sql.name)
    print('pgvector installed in project-local runtime; system installation unchanged.')


if __name__ == '__main__':
    main()
