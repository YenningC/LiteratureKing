"""Local backend for the macOS window and the optional command line tools."""
import contextlib
import fcntl
import json
import os
from pathlib import Path
import secrets
import sqlite3
import sys
import tempfile
import threading


def command(*args):
    return [sys.executable, *([] if getattr(sys, 'frozen', False) else [str(Path(__file__).resolve())]), *args]


def initialize(root):
    import library as lib
    import bundle
    bundle.root = root
    lib.init()
    key = root / 'Database/answer.key'
    if not key.exists():
        with key.open('xb') as f:
            f.write(secrets.token_bytes(32))
    with contextlib.closing(sqlite3.connect(root/'Database/journal-editions.sqlite3')) as db:
        bundle.create_catalog(db)


def migrate(source, root):
    import version_backup
    if os.path.lexists(root) or root.is_relative_to(source):
        raise ValueError('目标目录必须不存在且在旧库以外。请先退出旧程序。')
    root.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root.parent) as temp:
        stage = Path(temp) / 'library'
        stage.mkdir()
        version_backup.import_install(source, stage)
        import subprocess
        subprocess.run(command('--finish-upgrade'), env={**os.environ, 'LITERATUREKING_HOME':str(stage)}, check=True)
        if os.path.lexists(root):
            raise FileExistsError(root)
        stage.rename(root)


def serve(root):
    import king
    from http.server import ThreadingHTTPServer
    root.mkdir(parents=True, exist_ok=True)
    with (root / '.window.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError('文献库已在其他窗口打开，请先退出该窗口。') from None
        initialize(root)
        with ThreadingHTTPServer(('127.0.0.1',0),king.Handler) as server:
            server.daemon_threads = False  # Flush outstanding replies before stopping.
            king.server = server
            king.origin = 'http://127.0.0.1:' + str(server.server_port)
            # Only the parent window receives the temporary URL. Nothing goes into browser history.
            print(king.origin + '/' + king.KEY + '/', flush=True)
            threading.Thread(target=king.worker, daemon=True).start()
            def monitor():
                # The launcher owns stdin and closes the pipe when it exits.
                while os.read(0, 4096):
                    pass
                server.shutdown()
            threading.Thread(target=monitor, daemon=True).start()
            server.serve_forever(poll_interval=.15)


def main():
    os.umask(0o077)
    root = Path(os.getenv('LITERATUREKING_HOME') or Path.home()/'Library/Application Support/LiteratureKing').expanduser().resolve()
    os.environ['LITERATUREKING_HOME'] = str(root)
    option = sys.argv[1] if len(sys.argv)>1 else '--serve'
    if option == '--engine':
        import engine240
        with contextlib.redirect_stdout(sys.stderr):
            result = engine240.run(sys.argv[2], json.load(sys.stdin))
        print(json.dumps(result))
    elif option == '--serve':
        serve(root)
    elif option == '--import' and len(sys.argv) == 3:
        migrate(Path(sys.argv[2]).expanduser().resolve(), root)
    elif option == '--finish-upgrade':
        import library
        if not library.DB.is_file() or (root/'Database/app-version.txt').exists():
            raise ValueError('未找到待迁移的副本')
        library.init(staged=True)
    elif option in ('--config','--mcp','--audit'):
        import bundle
        bundle.root = root
        bundle.run()
    else:
        raise SystemExit('Usage: KingServer [--serve | --import OLD_INSTALL | --config | --mcp ID]')


if __name__ == '__main__':
    main()
