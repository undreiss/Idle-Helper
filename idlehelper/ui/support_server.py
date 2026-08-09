"""Aba Apoiar do MODO SERVIDOR — porte da seção de doação do popup.html.

Só é usada quando config.MODE=server. No modo local (o padrão) quem aparece é
o support_local.py, que só mostra endereços de carteira.

Mantém o fluxo do popup: escolher o provedor, gerar a cobrança, mostrar valor /
código copia e cola / QR, e ficar consultando o backend até ele confirmar. Quem
decide se o pagamento entrou continua sendo o servidor — o app só pergunta.

O QR chega em base64 e o Tk 8.6 desenha PNG direto de base64, então nada de
Pillow só por causa de uma imagem.
"""

import threading
import time
import tkinter as tk
from tkinter import ttk

from ..api import LicenseApi
from . import theme

POLL_SECONDS = 4


class SupportTab(ttk.Frame):
    def __init__(self, parent, api: LicenseApi, on_access_change=None):
        super().__init__(parent, padding=16)
        self.api = api
        self.on_access_change = on_access_change

        self.info = None
        self.intent = None
        self._poll_job = None
        self._countdown_job = None
        self._qr_image = None      # referência viva: o Tk descarta a imagem sem ela

        self._build()

    # ------------------------------------------------------------------ layout

    def _build(self):
        ttk.Label(self, text="Apoie o projeto", style="Title.TLabel").pack(anchor="w")
        self.subtitle = ttk.Label(self, text="Carregando formas de apoio...",
                                  style="Dim.TLabel", wraplength=460)
        self.subtitle.pack(anchor="w", pady=(0, 12))

        # --- provedores automáticos -----------------------------------------
        self.options_box = theme.section(self, "Liberação automática")
        self.options_box.pack(fill="x")
        self.options_frame = ttk.Frame(self.options_box, style="Soft.TFrame")
        self.options_frame.pack(fill="x")

        # --- cobrança gerada -------------------------------------------------
        self.intent_box = theme.section(self, "Pagamento")

        self.intent_network = ttk.Label(self.intent_box, text="", style="Soft.TLabel",
                                        foreground=theme.WARN)
        self.qr_label = ttk.Label(self.intent_box, background=theme.BG_SOFT)
        self.qr_caption = ttk.Label(self.intent_box, style="Soft.TLabel",
                                    foreground=theme.FG_DIM, wraplength=440, text="")

        self.amount_row, self.amount_value = self._copy_row(self.intent_box, "1. Valor")
        self.amount_hint = ttk.Label(self.intent_box, style="Soft.TLabel",
                                     foreground=theme.FG_DIM, wraplength=440, text="")

        self.address_row, self.address_value = self._copy_row(self.intent_box, "2. Destino")

        self.intent_warning = ttk.Label(self.intent_box, style="Soft.TLabel",
                                        foreground=theme.ERROR, wraplength=440, text="")
        self.intent_steps = ttk.Label(self.intent_box, style="Soft.TLabel",
                                      wraplength=440, justify="left", text="")

        # Comprovante: só aparece quando o provedor manda o descritor (cripto
        # manda, PIX não).
        self.proof_frame = ttk.Frame(self.intent_box, style="Soft.TFrame")
        self.proof_label = ttk.Label(self.proof_frame, style="Soft.TLabel", text="")
        self.proof_label.pack(anchor="w")
        self.proof_var = tk.StringVar()
        ttk.Entry(self.proof_frame, textvariable=self.proof_var).pack(fill="x", pady=3)
        self.proof_btn = ttk.Button(self.proof_frame, text="Confirmar pagamento",
                                    style="Primary.TButton", command=self._submit_proof)
        self.proof_btn.pack(fill="x")
        self.proof_msg = ttk.Label(self.proof_frame, style="Soft.TLabel",
                                   foreground=theme.ERROR, wraplength=440, text="")
        self.proof_msg.pack(anchor="w")

        self.intent_status = ttk.Label(self.intent_box, text="Aguardando pagamento...",
                                       style="Soft.TLabel", foreground=theme.WARN)
        self.intent_expires = ttk.Label(self.intent_box, style="Soft.TLabel",
                                        foreground=theme.FG_DIM, text="")

        ttk.Button(self.intent_box, text="Escolher outra forma",
                   command=self._cancel_intent).pack(fill="x", pady=(10, 0))

        # --- código manual ---------------------------------------------------
        self.manual_box = theme.section(self, "Já tem um código?")
        self.manual_box.pack(fill="x", pady=(10, 0))

        row = ttk.Frame(self.manual_box, style="Soft.TFrame")
        row.pack(fill="x")
        self.code_var = tk.StringVar()
        ttk.Entry(row, textvariable=self.code_var).pack(side="left", fill="x", expand=True)
        ttk.Button(row, text="Resgatar", command=self._redeem).pack(side="left", padx=(6, 0))

        self.manual_msg = ttk.Label(self.manual_box, text="", style="Soft.TLabel", wraplength=440)
        self.manual_msg.pack(anchor="w", pady=(6, 0))

        self.channels_frame = ttk.Frame(self, style="TFrame")
        self.channels_frame.pack(fill="x", pady=(12, 0))

    def _copy_row(self, parent, label_text):
        frame = ttk.Frame(parent, style="Soft.TFrame")
        ttk.Label(frame, text=label_text, style="Soft.TLabel",
                  foreground=theme.FG_DIM).pack(anchor="w")

        line = ttk.Frame(frame, style="Soft.TFrame")
        line.pack(fill="x")

        value = tk.Text(line, height=2, background="#101014", foreground=theme.FG,
                        font=theme.FONT_MONO, relief="flat", wrap="char", padx=6, pady=4,
                        highlightthickness=1, highlightbackground=theme.BORDER)
        value.configure(state="disabled")
        value.pack(side="left", fill="x", expand=True)

        ttk.Button(line, text="copiar",
                   command=lambda: self._copy(_text_of(value))).pack(side="left", padx=(6, 0))
        return frame, value

    # ---------------------------------------------------------------- helpers

    def _run_async(self, work, done):
        def runner():
            try:
                result = work()
            except Exception as err:  # noqa: BLE001
                result = {"ok": False, "error": str(err)}

            try:
                self.after(0, lambda: done(result))
            except (RuntimeError, tk.TclError):
                pass  # janela fechada durante a requisição

        threading.Thread(target=runner, daemon=True).start()

    def _copy(self, text):
        if text:
            self.clipboard_clear()
            self.clipboard_append(text)

    # ------------------------------------------------------------------ dados

    def load(self):
        """Carrega formas de apoio e retoma uma cobrança em aberto, se houver."""
        def done(res):
            if not res.get("ok"):
                self.subtitle.configure(text=res.get("error") or "Falha ao carregar.",
                                        style="Error.TLabel")
                return

            self.info = res.get("info") or {}
            self.subtitle.configure(
                text=self.info.get("message")
                or f"Cada apoio libera {self.info.get('daysPerDonation', '?')} dias de acesso.",
                style="Dim.TLabel",
            )
            self._render_options()
            self._render_channels()
            self._resume_intent()

        self._run_async(self.api.donation_info, done)

    def _resume_intent(self):
        def done(res):
            intent = res.get("intent") if res.get("ok") else None
            if intent and intent.get("status") == "pending":
                self._show_intent(intent)

        self._run_async(self.api.active_intent, done)

    def _render_options(self):
        for child in self.options_frame.winfo_children():
            child.destroy()

        providers = (self.info or {}).get("providers") or []

        if not providers:
            ttk.Label(self.options_frame,
                      text="Nenhuma forma automática disponível no momento.",
                      style="Soft.TLabel", foreground=theme.FG_DIM).pack(anchor="w")
            return

        for provider in providers:
            amount = (f"R$ {float(self.info.get('amountBRL', 0)):.2f}".replace(".", ",")
                      if provider.get("currency") == "BRL"
                      else f"{self.info.get('amountUSDT')} {provider.get('currency')}")

            row = ttk.Frame(self.options_frame, style="Soft.TFrame")
            row.pack(fill="x", pady=3)

            left = ttk.Frame(row, style="Soft.TFrame")
            left.pack(side="left", fill="x", expand=True)
            ttk.Label(left, text=provider.get("label", "—"), style="Soft.TLabel").pack(anchor="w")
            ttk.Label(left, text=f"liberação automática · {self.info.get('daysPerDonation')} dias",
                      style="Soft.TLabel", foreground=theme.FG_DIM).pack(anchor="w")

            ttk.Label(row, text=amount, style="Soft.TLabel",
                      foreground=theme.ACCENT).pack(side="left", padx=10)
            ttk.Button(row, text="Gerar cobrança",
                       command=lambda p=provider["id"]: self._create_intent(p)).pack(side="right")

    def _render_channels(self):
        for child in self.channels_frame.winfo_children():
            child.destroy()

        channels = (self.info or {}).get("channels") or []
        if not channels:
            return

        ttk.Label(self.channels_frame, text="Outras formas de apoiar",
                  style="Section.TLabel", background=theme.BG).pack(anchor="w", pady=(0, 6))

        for channel in channels:
            row = ttk.Frame(self.channels_frame)
            row.pack(fill="x", pady=2)
            ttk.Label(row, text=channel.get("label", ""), width=18).pack(side="left")
            ttk.Label(row, text=channel.get("value", ""), style="Dim.TLabel").pack(side="left")
            ttk.Button(row, text="copiar",
                       command=lambda v=channel.get("value", ""): self._copy(v)).pack(side="right")

        instructions = (self.info or {}).get("instructions")
        if instructions:
            contact = (self.info or {}).get("contact")
            ttk.Label(self.channels_frame,
                      text=instructions + (f" Contato: {contact}" if contact else ""),
                      style="Dim.TLabel", wraplength=460).pack(anchor="w", pady=(6, 0))

    # ---------------------------------------------------------------- cobrança

    def _create_intent(self, provider_id):
        def done(res):
            if not res.get("ok") or not res.get("intent"):
                self.subtitle.configure(text=res.get("error") or "Não foi possível gerar a cobrança.",
                                        style="Error.TLabel")
                return
            self._show_intent(res["intent"])

        self._run_async(lambda: self.api.create_intent(provider_id), done)

    def _show_intent(self, intent):
        self.intent = intent
        data = intent.get("instructions") or {}

        self.options_box.pack_forget()
        self.manual_box.pack_forget()
        self.intent_box.pack(fill="x")

        # A rede vem primeiro e em destaque: em cripto, mandar pela rede errada
        # perde o dinheiro.
        self._toggle(self.intent_network, data.get("networkLabel"),
                     f"Rede: {data.get('networkLabel')}")

        amount_raw = data.get("amountText") or str(intent.get("amount"))
        shown = (f"R$ {float(intent.get('amount', 0)):.2f}".replace(".", ",")
                 if intent.get("currency") == "BRL"
                 else f"{amount_raw} {intent.get('currency')}")
        # O texto copiável é o valor puro — quem cola numa carteira precisa do
        # número sem símbolo de moeda e com os decimais intactos.
        _set_text(self.amount_value, amount_raw if intent.get("currency") != "BRL" else shown)
        self.amount_row.pack(fill="x", pady=(8, 0))
        self._toggle(self.amount_hint, data.get("amountHint"), data.get("amountHint"))

        copy_value = data.get("copyPaste") or data.get("address") or ""
        if copy_value:
            _set_text(self.address_value, copy_value)
            self.address_row.pack(fill="x", pady=(8, 0))
        else:
            self.address_row.pack_forget()

        self._toggle(self.intent_warning, data.get("warning"), data.get("warning"))

        steps = [s for s in (data.get("steps") or []) if s]
        notes = [n for n in (data.get("notes") or []) if n]
        lines = [f"{i}. {s}" for i, s in enumerate(steps, 1)] + [f"• {n}" for n in notes]
        self._toggle(self.intent_steps, lines, "\n".join(lines))

        self._show_qr(data.get("qrBase64"), data.get("qrCaption"))

        proof = data.get("proof")
        if proof:
            self.proof_label.configure(text=proof.get("label") or "Cole o comprovante")
            self.proof_msg.configure(text="")
            self.proof_frame.pack(fill="x", pady=(10, 0))
        else:
            self.proof_frame.pack_forget()

        self.intent_status.pack(anchor="w", pady=(10, 0))
        self.intent_expires.pack(anchor="w")

        self._update_status(intent)
        self._start_polling()

    def _show_qr(self, qr_base64, caption):
        if not qr_base64:
            self.qr_label.pack_forget()
            self.qr_caption.pack_forget()
            self._qr_image = None
            return

        try:
            self._qr_image = tk.PhotoImage(data=qr_base64)
        except tk.TclError:
            # Formato que este Tk não desenha: o código copia e cola resolve.
            self.qr_label.pack_forget()
            return

        self.qr_label.configure(image=self._qr_image)
        self.qr_label.pack(pady=(4, 4))
        self._toggle(self.qr_caption, caption, caption)

    @staticmethod
    def _toggle(widget, condition, text):
        if condition:
            widget.configure(text=text)
            widget.pack(anchor="w", pady=(4, 0))
        else:
            widget.pack_forget()

    def _update_status(self, intent):
        status = intent.get("status")

        if status == "paid":
            self.intent_status.configure(
                text=f"Pagamento confirmado! {intent.get('days')} dias liberados 💚",
                foreground=theme.OK,
            )
            self.intent_expires.configure(text="")
            self._stop_polling()
            if callable(self.on_access_change):
                self.on_access_change()
            return

        if status in ("expired", "failed"):
            self.intent_status.configure(
                text="Cobrança expirada. Gere outra." if status == "expired"
                else "Cobrança cancelada.",
                foreground=theme.ERROR,
            )
            self.intent_expires.configure(text="")
            self._stop_polling()
            return

        self.intent_status.configure(text="Aguardando pagamento...", foreground=theme.WARN)

    def _tick_countdown(self):
        if not self.intent:
            return

        left = _millis_until(self.intent.get("expiresAt"))
        if left is None:
            self.intent_expires.configure(text="")
        elif left <= 0:
            self.intent_expires.configure(text="Cobrança expirada.")
        else:
            minutes, seconds = divmod(int(left // 1000), 60)
            self.intent_expires.configure(text=f"Válida por mais {minutes}min {seconds:02d}s")

        self._countdown_job = self.after(1000, self._tick_countdown)

    def _start_polling(self):
        self._stop_polling()
        self._tick_countdown()
        self._poll_job = self.after(POLL_SECONDS * 1000, self._poll)

    def _stop_polling(self):
        for job in (self._poll_job, self._countdown_job):
            if job:
                self.after_cancel(job)
        self._poll_job = self._countdown_job = None

    def _poll(self):
        if not self.intent:
            return

        intent_id = self.intent.get("id")

        def done(res):
            if res.get("ok") and res.get("intent"):
                self.intent = res["intent"]
                self._update_status(res["intent"])
            if self.intent and self.intent.get("status") == "pending":
                self._poll_job = self.after(POLL_SECONDS * 1000, self._poll)

        self._run_async(lambda: self.api.check_intent(intent_id), done)

    def _submit_proof(self):
        if not self.intent:
            return

        reference = self.proof_var.get().strip()
        if not reference:
            return self.proof_msg.configure(text="Cole o comprovante da transação.",
                                            foreground=theme.ERROR)

        self.proof_btn.configure(state="disabled", text="Conferindo...")
        intent_id = self.intent.get("id")

        def done(res):
            self.proof_btn.configure(state="normal", text="Confirmar pagamento")

            if not res.get("ok"):
                return self.proof_msg.configure(text=res.get("error") or "Não foi possível confirmar.",
                                                foreground=theme.ERROR)

            self.proof_var.set("")
            self.proof_msg.configure(text="")
            if res.get("intent"):
                self.intent = res["intent"]
                self._update_status(res["intent"])

        self._run_async(lambda: self.api.submit_proof(intent_id, reference), done)

    def _cancel_intent(self):
        self._stop_polling()
        intent = self.intent
        self.intent = None

        self.intent_box.pack_forget()
        self.options_box.pack(fill="x")
        self.manual_box.pack(fill="x", pady=(10, 0))

        if intent and intent.get("status") == "pending":
            self._run_async(lambda: self.api.cancel_intent(intent["id"]), lambda _res: None)

    # ------------------------------------------------------------ código manual

    def _redeem(self):
        code = self.code_var.get().strip()
        if not code:
            return self.manual_msg.configure(text="Cole o código.", foreground=theme.ERROR)

        def done(res):
            if not res.get("ok"):
                return self.manual_msg.configure(text=res.get("error") or "Código inválido.",
                                                 foreground=theme.ERROR)
            self.code_var.set("")
            self.manual_msg.configure(text=f"Acesso liberado por {res.get('days')} dias 💚",
                                      foreground=theme.OK)
            if callable(self.on_access_change):
                self.on_access_change()

        self._run_async(lambda: self.api.redeem_code(code), done)


# ---------------------------------------------------------------------------

def _set_text(widget: tk.Text, value: str):
    widget.configure(state="normal")
    widget.delete("1.0", "end")
    widget.insert("1.0", value or "")
    widget.configure(state="disabled")


def _text_of(widget: tk.Text) -> str:
    return widget.get("1.0", "end-1c")


def _millis_until(iso) -> float | None:
    if not iso:
        return None
    try:
        from datetime import datetime, timezone
        target = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
        if target.tzinfo is None:
            target = target.replace(tzinfo=timezone.utc)
        return (target.timestamp() - time.time()) * 1000
    except ValueError:
        return None
