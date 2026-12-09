"""Prepara Python local y abre el simulador cuando su servidor esta listo."""
from pathlib import Path
import os
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
import traceback

ROOT = Path(__file__).resolve().parent
PYTHON = ROOT / '.venv' / 'Scripts' / 'python.exe'


def prepare():
    if sys.version_info < (3, 12):
        raise RuntimeError('Se necesita Python 3.12 o posterior.')
    if not PYTHON.is_file():
        print('Primera ejecucion: preparando Python para el simulador...', flush=True)
        subprocess.run([sys.executable, '-m', 'venv', str(ROOT / '.venv')], check=True)
    check = ('from importlib.metadata import version; '
             'assert version("streamlit")=="1.64.0"; '
             'assert version("plotly")=="6.3.1"')
    result = subprocess.run([str(PYTHON), '-c', check], stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)
    if result.returncode:
        print('Instalando dependencias. La primera descarga requiere Internet...', flush=True)
        subprocess.run([str(PYTHON), '-m', 'pip', 'install', '-r', str(ROOT / 'requirements.txt')], check=True)


def free_port():
    with socket.socket() as listener:
        try:
            listener.bind(('127.0.0.1', 8501))
        except OSError:
            listener.bind(('127.0.0.1', 0))
        return listener.getsockname()[1]


def run():
    prepare()
    address_port = free_port()
    address = f'http://127.0.0.1:{address_port}'
    print(f'Iniciando el simulador: {address}', flush=True)
    print('Deja esta ventana abierta mientras usas el simulador.', flush=True)
    print('Para detenerlo, pulsa Ctrl+C en esta ventana.', flush=True)
    server = subprocess.Popen([
        str(PYTHON), '-B', '-m', 'streamlit', 'run', str(ROOT / 'app.py'),
        '--server.address', '127.0.0.1', '--server.port', str(address_port),
        '--server.headless', 'true', '--browser.gatherUsageStats', 'false',
    ], cwd=ROOT, env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'))
    try:
        http = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            if server.poll() is not None:
                raise RuntimeError('El servidor se cerro. Revisa el mensaje de esta ventana.')
            try:
                with http.open(address + '/_stcore/health', timeout=1) as response:
                    ready = response.status == 200 and response.read().strip() == b'ok'
            except OSError:
                ready = False
            if ready:
                if not webbrowser.open(address + '/'):
                    print('Abre esta direccion en tu navegador: ' + address, flush=True)
                print('Simulador listo. Pagina abierta en el navegador.', flush=True)
                break
            time.sleep(.25)
        else:
            raise RuntimeError('El simulador no respondio. Vuelve a intentarlo.')
        return server.wait()
    finally:
        if server.poll() is None:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()


if __name__ == '__main__':
    try:
        sys.exit(run())
    except KeyboardInterrupt:
        print('\nSimulador detenido.')
        sys.exit(0)
    except Exception as error:
        try:
            with (ROOT / 'inicio.log').open('a', encoding='utf-8') as log:
                log.write('\n--- ' + time.strftime('%Y-%m-%d %H:%M:%S') + ' ---\n')
                traceback.print_exc(file=log)
        except OSError:
            pass
        print(f'\nNo se pudo iniciar el simulador: {error}', flush=True)
        print('Si fallo una descarga, comprueba Internet y vuelve a abrir Iniciar.cmd.', flush=True)
        sys.exit(1)
