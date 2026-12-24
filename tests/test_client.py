"""Prove dei comandi per chi usa il servizio, contro un servizio locale con chiave di prova."""
import json
import os
import subprocess
import sys
import threading
import io
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

CLIENT = Path(__file__).resolve().parent.parent / "client"
CHIAVE = "chiave-di-prova-123"


def _zip(nome):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr(nome, b"ciao")
    return b.getvalue()


@pytest.fixture
def ambiente(tmp_path):
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            ok = self.headers.get("X-GPverse-Chiave") == CHIAVE
            corpo = {"/v1/lavori/buono.zip": _zip("buono/sprite.png"), "/v1/lavori/cattivo.zip": _zip("../fuori.txt")}.get(self.path)
            self.send_response(401 if not ok else 200 if corpo else 404); self.end_headers()
            self.wfile.write(corpo if ok and corpo else b"")

        def log_message(self, *a): pass
    s = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield {**os.environ, "GPVERSE_SERVIZIO": f"http://127.0.0.1:{s.server_port}", "GPVERSE_FILE_CHIAVE": str(tmp_path / "conf" / "chiave")}
    s.shutdown()


def _esegui(env, nome, *arg, testo=None):
    # nuova sessione senza terminale: getpass legge da stdin
    return subprocess.run([sys.executable, str(CLIENT / nome), *arg], env=env, input=testo, capture_output=True, text=True, timeout=30, start_new_session=True)


def test_salva_chiave_solo_se_giusta(ambiente):
    f = Path(ambiente["GPVERSE_FILE_CHIAVE"])
    assert _esegui(ambiente, "intestazione.py").returncode == 1
    r = _esegui(ambiente, "salva_chiave.py", testo="sbagliata\n")
    assert r.returncode == 1 and "sbagliata" in r.stderr and not f.exists()
    r = _esegui(ambiente, "salva_chiave.py", testo=f'GPVERSE_CHIAVE="{CHIAVE}"\n')
    assert r.returncode == 0, r.stderr
    assert CHIAVE not in r.stdout + r.stderr, "la chiave non si mostra mai"
    assert f.stat().st_mode & 0o777 == 0o600 and f.parent.stat().st_mode & 0o077 == 0
    assert json.loads(_esegui(ambiente, "intestazione.py").stdout) == {"X-GPverse-Chiave": CHIAVE}


def test_scarica(ambiente, tmp_path):
    assert "salva_chiave" in _esegui(ambiente, "scarica.py", "buono", str(tmp_path / "a")).stderr
    _esegui(ambiente, "salva_chiave.py", testo=CHIAVE + "\n")
    assert _esegui(ambiente, "scarica.py", "buono", str(tmp_path / "a")).returncode == 0
    assert (tmp_path / "a" / "buono" / "sprite.png").read_bytes() == b"ciao"
    assert "non c'è più" in _esegui(ambiente, "scarica.py", "sparito", str(tmp_path / "a")).stderr
    assert _esegui(ambiente, "scarica.py", "../x", str(tmp_path / "a")).returncode == 1
    assert _esegui(ambiente, "scarica.py", "cattivo", str(tmp_path / "a")).returncode == 1 and not (tmp_path / "fuori.txt").exists()
