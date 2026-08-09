"""Widget do Auto Loot: lista de itens com raridade mínima e teto de quantidade.

A busca é um campo de texto livre, não um combo fechado. O catálogo em items.py
serve pra autocompletar e evitar erro de digitação, mas o jogo ganha itens a cada
atualização — travar a escolha no que eu catalaguei impediria de mirar um item
novo até alguém editar o código.
"""

import tkinter as tk
from tkinter import ttk

from ...ui import theme
from . import items


class AutoLootBox(ttk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, style="Soft.TFrame")
        self.controller = controller
        self.settings = controller.settings

        self._build()
        self.render()

    # ------------------------------------------------------------------ layout

    def _build(self):
        self.var_search = tk.StringVar()

        row = ttk.Frame(self, style="Soft.TFrame")
        row.pack(fill="x")

        entry = ttk.Entry(row, textvariable=self.var_search)
        entry.pack(side="left", fill="x", expand=True)
        entry.bind("<KeyRelease>", self._on_type)
        entry.bind("<Return>", lambda _e: self._add(self.var_search.get()))

        ttk.Button(row, text="+", width=3,
                   command=lambda: self._add(self.var_search.get())).pack(side="left",
                                                                          padx=(4, 0))

        ttk.Label(self, text="Digite parte do nome; clique duas vezes no resultado.",
                  style="Soft.TLabel", foreground=theme.FG_DIM).pack(anchor="w", pady=(2, 0))

        # Resultados da busca — só aparece enquanto há o que escolher.
        self.results = tk.Listbox(
            self, height=5, background=theme.BG_INPUT, foreground=theme.FG,
            selectbackground=theme.OK, selectforeground=theme.BG, relief="flat",
            highlightthickness=1, highlightbackground=theme.BORDER,
            activestyle="none", font=theme.FONT, borderwidth=0,
        )
        self.results.bind("<Double-Button-1>", lambda _e: self._add_selected())
        self.results.bind("<Return>", lambda _e: self._add_selected())

        self.list_frame = ttk.Frame(self, style="Soft.TFrame")
        self.list_frame.pack(fill="x", pady=(8, 0))

    # ------------------------------------------------------------------- busca

    def _on_type(self, _event=None):
        term = self.var_search.get().strip()

        if not term:
            self.results.pack_forget()
            return

        matches = items.search(term, limit=40)
        self.results.delete(0, "end")
        for name in matches:
            self.results.insert("end", name)

        if matches:
            self.results.configure(height=min(6, len(matches)))
            self.results.pack(fill="x", pady=(4, 0), before=self.list_frame)
        else:
            self.results.pack_forget()

    def _add_selected(self):
        selection = self.results.curselection()
        if selection:
            self._add(self.results.get(selection[0]))

    def _add(self, name):
        name = (name or "").strip()
        if not name:
            return

        # Sem duplicata: duas entradas do mesmo item teriam tetos concorrentes e
        # o resultado dependeria da ordem da lista.
        existing = {i["name"].lower() for i in self.settings["autoLootList"]}
        if name.lower() in existing:
            self.controller.emit(f'"{name}" já está na lista do Auto Loot.')
            return

        self.settings["autoLootList"].append({"name": name, "minTier": 0, "maxQty": 0})
        self.controller.save_settings()

        self.var_search.set("")
        self.results.pack_forget()
        self.render()

    # ------------------------------------------------------------------- lista

    def render(self):
        for child in self.list_frame.winfo_children():
            child.destroy()

        loot = self.settings.get("autoLootList") or []

        if not loot:
            ttk.Label(self.list_frame,
                      text="Nenhum item na lista — vale só a regra de raridade abaixo.",
                      style="Soft.TLabel", foreground=theme.FG_DIM,
                      wraplength=360).pack(anchor="w")
            return

        for index, entry in enumerate(loot):
            self._card(index, entry)

    def _card(self, index, entry):
        card = ttk.Frame(self.list_frame, style="Card.TFrame", padding=(8, 6))
        card.pack(fill="x", pady=2)

        head = ttk.Frame(card, style="Card.TFrame")
        head.pack(fill="x")
        tier = entry.get("minTier", 0)
        tk.Frame(head, background=items.TIER_COLORS.get(tier, theme.FG_MUTE),
                 width=3, height=12).pack(side="left", padx=(0, 7))

        ttk.Label(head, text=entry["name"], style="Card.TLabel",
                  font=theme.FONT_BOLD).pack(side="left")
        ttk.Button(head, text="✕", width=2, style="Arrow.TButton",
                   command=lambda i=index: self._remove(i)).pack(side="right")

        controls = ttk.Frame(card, style="Card.TFrame")
        controls.pack(fill="x", pady=(5, 0))

        ttk.Label(controls, text="mín.", style="Card.TLabel",
                  foreground=theme.FG_DIM).pack(side="left")

        tier_var = tk.StringVar(
            value=items.TIER_NAMES.get(entry.get("minTier", 0), "Common"))
        combo = ttk.Combobox(controls, textvariable=tier_var, state="readonly", width=10,
                             values=[name for _t, name in items.RARITY_TIERS])
        combo.pack(side="left", padx=(4, 12))
        combo.bind("<<ComboboxSelected>>",
                   lambda _e, i=index, v=tier_var: self._save_tier(i, v))

        ttk.Label(controls, text="máx.", style="Card.TLabel",
                  foreground=theme.FG_DIM).pack(side="left")

        qty = entry.get("maxQty", 0)
        qty_var = tk.StringVar(value="" if not qty else str(qty))
        qty_entry = ttk.Entry(controls, textvariable=qty_var, width=6)
        qty_entry.pack(side="left", padx=(4, 6))
        qty_entry.bind("<FocusOut>", lambda _e, i=index, v=qty_var: self._save_qty(i, v))
        qty_entry.bind("<Return>", lambda _e, i=index, v=qty_var: self._save_qty(i, v))

        ttk.Label(controls, text="vazio = sem limite", style="Card.TLabel",
                  foreground=theme.FG_DIM).pack(side="left")

    # ---------------------------------------------------------------- gravação

    def _save_tier(self, index, var):
        self.settings["autoLootList"][index]["minTier"] = items.TIER_BY_NAME.get(var.get(), 0)
        self.controller.save_settings()
        self.render()  # a barrinha de cor do cartão acompanha a raridade

    def _save_qty(self, index, var):
        raw = var.get().strip()
        try:
            value = max(0, int(raw)) if raw else 0
        except ValueError:
            value = 0

        self.settings["autoLootList"][index]["maxQty"] = value
        var.set("" if not value else str(value))
        self.controller.save_settings()

    def _remove(self, index):
        del self.settings["autoLootList"][index]
        self.controller.save_settings()
        self.render()
