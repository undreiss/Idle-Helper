#!/usr/bin/env python3
"""Ponto de entrada do Idle Helper Desktop.

    python run.py

Rode a partir da pasta desktop/ (ou com ela no PYTHONPATH).
"""

import sys
from pathlib import Path

# Quando empacotado pelo PyInstaller, __file__ aponta pra pasta temporária que o
# bootloader extraiu; o sys.path já vem certo e este insert é inofensivo.
sys.path.insert(0, str(Path(__file__).resolve().parent))

# No .exe (e via pythonw.exe) não existe console: um print em stderr some sem
# deixar rastro, e a pessoa fica com um app que "não abre" e nenhuma pista.
WINDOWED = getattr(sys, "frozen", False) or sys.stderr is None


def fail(title: str, message: str) -> int:
    """Mostra o erro onde a pessoa consegue ver."""
    if WINDOWED:
        try:
            import tkinter as tk
            from tkinter import messagebox

            root = tk.Tk()
            root.withdraw()
            messagebox.showerror(title, message)
            root.destroy()
            return 1
        except Exception:  # noqa: BLE001 — sem Tk, resta o stderr
            pass

    print(f"{title}\n\n{message}", file=sys.stderr)
    return 1


def main() -> int:
    try:
        import tkinter  # noqa: F401
    except ImportError:
        # Sem Tkinter não dá nem pra mostrar a caixa de erro — só resta o texto.
        print(
            "Tkinter não está disponível nesta instalação do Python.\n"
            "No Windows, reinstale o Python marcando 'tcl/tk and IDLE'.\n"
            "No Linux: sudo apt install python3-tk",
            file=sys.stderr,
        )
        return 1

    try:
        import selenium  # noqa: F401
        import undetected_chromedriver  # noqa: F401
    except ImportError as err:
        return fail(
            "Falta uma dependência",
            f"O módulo '{err.name}' não está instalado.\n\n"
            "Rode INSTALAR.bat (Windows) ou:\n"
            "    pip install -r requirements.txt",
        )

    try:
        from idlehelper.ui.app import main as run_app
    except Exception as err:  # noqa: BLE001
        return fail("Não foi possível iniciar", str(err))

    run_app()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
