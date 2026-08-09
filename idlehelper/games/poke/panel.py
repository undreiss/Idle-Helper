"""Painel do Poke Idle World — porte do painel que o content.js desenhava.

Todo controle escreve direto no dicionário `controller.settings`, que é o mesmo
objeto lido pelo bot a cada tique. Marcar um checkbox durante a caçada vale no
tique seguinte, igual ao painel antigo.
"""

import copy
import tkinter as tk
from tkinter import ttk

from ...ui import theme
from .data import AUTO_HUNT_DATA, BALL_BY_ID, BALL_TYPES, DEFAULT_BALL_PRIORITY


class PokePanel(ttk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, style="TFrame")
        self.controller = controller
        self.settings = controller.settings

        self._build()
        self.sync()

    # ------------------------------------------------------------------ layout

    def _build(self):
        self._build_hunt()
        self._build_catch()
        self._build_autobuy()

    def _build_hunt(self):
        box = theme.section(self, "Auto Hunt", accent=theme.ACCENT)
        box.pack(fill="x", pady=(0, 8))

        self.var_heal = self._check(box, "Auto curar pokémons", "autoHealEnabled")
        self.var_return = self._check(box, "Auto return (voltar após morrer)",
                                      "autoReturnEnabled")

        self.var_level = tk.StringVar()
        self._combo(box, "Nível da hunt:", self.var_level,
                    list(AUTO_HUNT_DATA.keys()), self._on_level_change)

        self.var_hunt = tk.StringVar()
        self.combo_hunt = self._combo(box, "Hunt:", self.var_hunt, [], self._on_hunt_change)

    def _build_catch(self):
        box = theme.section(self, "Auto Catch", accent="#f472b6")
        box.pack(fill="x", pady=(0, 8))

        self.var_catch = self._check(box, "Ativar auto-catch", "autoCatchEnabled",
                                     command=self._on_catch_toggle)

        modes = ttk.Frame(box, style="Soft.TFrame")
        modes.pack(fill="x", pady=(4, 6))
        self.btn_mode_all = ttk.Button(modes, text="Todos",
                                       command=lambda: self._set_mode("all"))
        self.btn_mode_all.pack(side="left", fill="x", expand=True)
        self.btn_mode_custom = ttk.Button(modes, text="Individual",
                                          command=lambda: self._set_mode("custom"))
        self.btn_mode_custom.pack(side="left", fill="x", expand=True, padx=(4, 0))

        # Modo "todos": uma prioridade global de bolas.
        self.global_frame = ttk.Frame(box, style="Soft.TFrame")
        ttk.Label(self.global_frame, text="Prioridade de pokébolas:", style="Soft.TLabel",
                  foreground=theme.FG_DIM).pack(anchor="w")
        self.global_priority = BallPriorityWidget(
            self.global_frame,
            lambda: self.settings["globalBallPriority"],
            self._save_priority_global,
        )
        self.global_priority.pack(fill="x", pady=(2, 0))

        # Modo "individual": lista de pokémons, cada um com limite e prioridade.
        self.custom_frame = ttk.Frame(box, style="Soft.TFrame")

        self.var_catch_level = tk.StringVar()
        self._combo(self.custom_frame, "Nível do pokémon:", self.var_catch_level,
                    list(AUTO_HUNT_DATA.keys()), self._on_catch_level_change)

        self.var_catch_poke = tk.StringVar()
        self.combo_catch_poke = self._combo(self.custom_frame, "Adicionar pokémon:",
                                            self.var_catch_poke, [], self._on_add_catch)

        self.catch_list_frame = ttk.Frame(self.custom_frame, style="Soft.TFrame")
        self.catch_list_frame.pack(fill="x", pady=(6, 0))

    def _build_autobuy(self):
        box = theme.section(self, "Auto compra de pokébolas", accent=theme.OK)
        box.pack(fill="x")

        self.autobuy_vars = {}

        header = ttk.Frame(box, style="Soft.TFrame")
        header.pack(fill="x")
        ttk.Label(header, text="", width=14, style="Soft.TLabel").pack(side="left")
        ttk.Label(header, text="mín.", width=8, style="Soft.TLabel",
                  foreground=theme.FG_DIM).pack(side="left")
        ttk.Label(header, text="comprar", width=8, style="Soft.TLabel",
                  foreground=theme.FG_DIM).pack(side="left")

        for ball in BALL_TYPES:
            row = ttk.Frame(box, style="Soft.TFrame")
            row.pack(fill="x", pady=2)

            enabled = tk.BooleanVar()
            minimum = tk.StringVar()
            quantity = tk.StringVar()
            self.autobuy_vars[ball["id"]] = (enabled, minimum, quantity)

            ttk.Checkbutton(row, text=ball["name"], variable=enabled, width=14,
                            style="Soft.TCheckbutton",
                            command=lambda b=ball["id"]: self._save_autobuy(b)).pack(side="left")

            for var in (minimum, quantity):
                spin = ttk.Spinbox(row, from_=0, to=9999, increment=10, width=6,
                                   textvariable=var,
                                   command=lambda b=ball["id"]: self._save_autobuy(b))
                spin.pack(side="left", padx=(0, 6))
                spin.bind("<FocusOut>", lambda _e, b=ball["id"]: self._save_autobuy(b))

    # ------------------------------------------------------------- construtores

    def _check(self, parent, label, key, command=None):
        var = tk.BooleanVar(value=bool(self.settings.get(key)))

        def on_change():
            self.settings[key] = var.get()
            self.controller.save_settings()
            if command:
                command()

        ttk.Checkbutton(parent, text=label, variable=var, style="Soft.TCheckbutton",
                        command=on_change).pack(anchor="w", pady=2)
        return var

    def _combo(self, parent, label, var, values, callback):
        wrapper = ttk.Frame(parent, style="Soft.TFrame")
        wrapper.pack(fill="x", pady=(6, 0))
        ttk.Label(wrapper, text=label, style="Soft.TLabel",
                  foreground=theme.FG_DIM).pack(anchor="w")

        combo = ttk.Combobox(wrapper, textvariable=var, values=values, state="readonly")
        combo.pack(fill="x")
        combo.bind("<<ComboboxSelected>>", lambda _e: callback())
        return combo

    # ------------------------------------------------------------------ eventos

    def _on_catch_toggle(self):
        if self.settings["autoCatchEnabled"]:
            self.controller.reset_catch_counts()
        self._sync_catch_mode()

    def _on_level_change(self):
        self.settings["selectedLevel"] = self.var_level.get()
        self.settings["selectedHunt"] = ""
        self.controller.save_settings()

        self.combo_hunt.configure(values=AUTO_HUNT_DATA.get(self.var_level.get(), []))
        self.var_hunt.set("")
        self.controller.notify_run_state()

    def _on_hunt_change(self):
        self.settings["selectedHunt"] = self.var_hunt.get()
        self.controller.save_settings()
        self.controller.emit(f"Hunt selecionada: {self.var_hunt.get()}")
        self.controller.notify_run_state()

    def _on_catch_level_change(self):
        self.combo_catch_poke.configure(
            values=AUTO_HUNT_DATA.get(self.var_catch_level.get(), []))
        self.var_catch_poke.set("")

    def _on_add_catch(self):
        name = self.var_catch_poke.get()
        self.var_catch_poke.set("")

        if not name:
            return
        if any(item["name"] == name for item in self.settings["catchList"]):
            return

        self.settings["catchList"].append({
            "name": name,
            "maxCatches": 0,
            "ballPriority": copy.deepcopy(DEFAULT_BALL_PRIORITY),
        })
        self.controller.save_settings()
        self._render_catch_list()

    def _set_mode(self, mode):
        self.settings["autoCatchMode"] = mode
        self.controller.save_settings()
        self._sync_catch_mode()

    def _save_autobuy(self, ball_id):
        enabled, minimum, quantity = self.autobuy_vars[ball_id]
        self.settings["autoBuy"][ball_id] = {
            "enabled": enabled.get(),
            "min": _as_int(minimum.get(), 10),
            "buyQty": _as_int(quantity.get(), 20),
        }
        self.controller.save_settings()

    def _save_priority_global(self, new_priority):
        self.settings["globalBallPriority"] = new_priority
        self.controller.save_settings()

    def _remove_catch(self, index):
        del self.settings["catchList"][index]
        self.controller.save_settings()
        self._render_catch_list()

    def _save_limit(self, index, var):
        self.settings["catchList"][index]["maxCatches"] = _as_int(var.get(), 0)
        self.controller.save_settings()

    def _save_catch_priority(self, index, new_priority):
        self.settings["catchList"][index]["ballPriority"] = new_priority
        self.controller.save_settings()

    # -------------------------------------------------------------------- sync

    def sync(self):
        self.var_heal.set(bool(self.settings.get("autoHealEnabled")))
        self.var_return.set(bool(self.settings.get("autoReturnEnabled")))
        self.var_catch.set(bool(self.settings.get("autoCatchEnabled")))

        self.var_level.set(self.settings.get("selectedLevel", ""))
        self.combo_hunt.configure(
            values=AUTO_HUNT_DATA.get(self.settings.get("selectedLevel"), []))
        self.var_hunt.set(self.settings.get("selectedHunt", ""))

        for ball_id, (enabled, minimum, quantity) in self.autobuy_vars.items():
            cfg = self.settings["autoBuy"].get(ball_id, {})
            enabled.set(bool(cfg.get("enabled")))
            minimum.set(str(cfg.get("min", 10)))
            quantity.set(str(cfg.get("buyQty", 20)))

        self._sync_catch_mode()

    def _sync_catch_mode(self):
        is_all = self.settings.get("autoCatchMode") == "all"

        self.btn_mode_all.configure(style="Primary.TButton" if is_all else "TButton")
        self.btn_mode_custom.configure(style="TButton" if is_all else "Primary.TButton")

        if is_all:
            self.custom_frame.pack_forget()
            self.global_frame.pack(fill="x")
            self.global_priority.render()
        else:
            self.global_frame.pack_forget()
            self.custom_frame.pack(fill="x")
            self._render_catch_list()

    def _render_catch_list(self):
        for child in self.catch_list_frame.winfo_children():
            child.destroy()

        catch_list = self.settings.get("catchList") or []
        if not catch_list:
            ttk.Label(self.catch_list_frame, text="Nenhum pokémon selecionado.",
                      style="Soft.TLabel", foreground=theme.FG_DIM).pack(anchor="w")
            return

        counts = self.controller.caught_counts()

        for index, item in enumerate(catch_list):
            card = ttk.Frame(self.catch_list_frame, style="Soft.TFrame", padding=6)
            card.pack(fill="x", pady=3)

            head = ttk.Frame(card, style="Soft.TFrame")
            head.pack(fill="x")

            caught = counts.get(item["name"].lower(), 0)
            limit = item.get("maxCatches") or 0
            ttk.Label(head, text=f"{item['name']}  ({caught}/{limit or '∞'})",
                      style="Soft.TLabel", foreground=theme.ACCENT).pack(side="left")
            ttk.Button(head, text="✕", width=3,
                       command=lambda i=index: self._remove_catch(i)).pack(side="right")

            limit_row = ttk.Frame(card, style="Soft.TFrame")
            limit_row.pack(fill="x", pady=(4, 2))
            ttk.Label(limit_row, text="Máx. capturas (0 = ∞):", style="Soft.TLabel",
                      foreground=theme.FG_DIM).pack(side="left")

            var = tk.StringVar(value=str(limit))
            spin = ttk.Spinbox(limit_row, from_=0, to=9999, width=6, textvariable=var)
            spin.pack(side="right")
            spin.configure(command=lambda i=index, v=var: self._save_limit(i, v))
            spin.bind("<FocusOut>", lambda _e, i=index, v=var: self._save_limit(i, v))

            BallPriorityWidget(
                card,
                lambda i=index: self.settings["catchList"][i]["ballPriority"],
                lambda new, i=index: self._save_catch_priority(i, new),
            ).pack(fill="x", pady=(4, 0))

    def on_event(self, event):
        # O contador (x/y) de cada pokémon da lista individual vive no bot. Sem
        # isto os cartões ficam congelados em 0 enquanto a caçada acontece.
        message = event.get("message", "")
        if "capturado" in message and self.settings.get("autoCatchMode") == "custom":
            self._render_catch_list()


# ---------------------------------------------------------------------------
# Prioridade de pokébolas
# ---------------------------------------------------------------------------

class BallPriorityWidget(ttk.Frame):
    """Ordem e liga/desliga das bolas — mesmo comportamento do painel antigo.

    ‹ e › movem a bola na fila; o botão do meio liga e desliga. A ordem é a
    ordem em que o bot tenta cada bola; a desligada é pulada.
    """

    def __init__(self, parent, getter, on_change):
        super().__init__(parent, style="Soft.TFrame")
        self.getter = getter
        self.on_change = on_change
        self.render()

    def render(self):
        for child in self.winfo_children():
            child.destroy()

        priority = self.getter()

        for index, entry in enumerate(priority):
            ball = BALL_BY_ID.get(entry["id"], {"name": entry["id"]})
            enabled = entry.get("enabled") is not False

            cell = ttk.Frame(self, style="Soft.TFrame")
            cell.pack(side="left", padx=(0, 2))

            ttk.Button(cell, text="‹", width=1, style="Arrow.TButton",
                       command=lambda i=index: self._move(i, -1),
                       state="normal" if index > 0 else "disabled").pack(side="left")

            # "Poké Ball" -> "Poke": o nome inteiro não cabe em quatro células
            # lado a lado, e o prefixo já identifica a bola.
            label = ball["name"].split(" ")[0].replace("Poké", "Poke")
            ttk.Button(cell, text=label if enabled else f"✕{label}", width=6,
                       style="BallOn.TButton" if enabled else "Ball.TButton",
                       command=lambda i=index: self._toggle(i)).pack(side="left")

            ttk.Button(cell, text="›", width=1, style="Arrow.TButton",
                       command=lambda i=index: self._move(i, 1),
                       state="normal" if index < len(priority) - 1 else "disabled").pack(side="left")

    def _move(self, index, delta):
        priority = copy.deepcopy(self.getter())
        target = index + delta
        if 0 <= target < len(priority):
            priority[index], priority[target] = priority[target], priority[index]
            self.on_change(priority)
            self.render()

    def _toggle(self, index):
        priority = copy.deepcopy(self.getter())
        priority[index]["enabled"] = priority[index].get("enabled") is False
        self.on_change(priority)
        self.render()


def _as_int(value, fallback):
    try:
        return max(0, int(str(value).strip()))
    except (TypeError, ValueError):
        return fallback
