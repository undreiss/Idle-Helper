"""Armazenamento local em JSON.

Substitui o chrome.storage.local da extensão (e a ponte MAIN world <-> isolated
world do loader.js, que aqui deixa de existir: tudo roda no mesmo processo).

A gravação é atômica (arquivo temporário + os.replace) porque a UI e a thread do
bot escrevem no mesmo arquivo; um Ctrl+C no meio de um write não pode deixar o
settings.json truncado.
"""

import json
import os
import threading
from pathlib import Path


class JsonStore:
    """Dicionário persistido em disco, seguro pra uso entre threads."""

    def __init__(self, path: Path, private: bool = False):
        self.path = Path(path)
        self._private = private
        self._lock = threading.RLock()
        self._data = self._read()

    # -- leitura ------------------------------------------------------------

    def _read(self) -> dict:
        try:
            with self.path.open("r", encoding="utf-8") as fh:
                data = json.load(fh)
            return data if isinstance(data, dict) else {}
        except (FileNotFoundError, ValueError, OSError):
            return {}

    def get(self, key, default=None):
        with self._lock:
            return self._data.get(key, default)

    def all(self) -> dict:
        with self._lock:
            return json.loads(json.dumps(self._data))

    # -- escrita ------------------------------------------------------------

    def set(self, **pairs):
        with self._lock:
            self._data.update(pairs)
            self._flush()

    def update(self, mapping: dict):
        with self._lock:
            self._data.update(mapping)
            self._flush()

    def remove(self, *keys):
        with self._lock:
            for key in keys:
                self._data.pop(key, None)
            self._flush()

    def clear(self):
        with self._lock:
            self._data = {}
            self._flush()

    def _flush(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")

        with tmp.open("w", encoding="utf-8") as fh:
            json.dump(self._data, fh, ensure_ascii=False, indent=2)

        os.replace(tmp, self.path)

        # Tokens e senha do jogo não precisam ficar legíveis pro resto da
        # máquina. No Windows o chmod é praticamente inócuo, mas não custa.
        if self._private:
            try:
                os.chmod(self.path, 0o600)
            except OSError:
                pass
