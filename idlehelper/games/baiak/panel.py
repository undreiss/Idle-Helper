"""Painel do Baiak Idle — porte do painel que o content.js desenhava na página.

Todo controle escreve direto no dicionário `controller.settings`, que é o mesmo
objeto lido pelo bot a cada tique. Marcar um checkbox durante a caçada vale no
tique seguinte, igual ao painel antigo.
"""

import tkinter as tk
from tkinter import ttk

from ...ui import theme
from . import data
from .loot_panel import AutoLootBox


class BaiakPanel(ttk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, style="TFrame")
        self.controller = controller
        self.settings = controller.settings

        self._build()
        self.sync()

    # ------------------------------------------------------------------ layout

    def _build(self):
        self._build_hunt()
        self._build_boss()
        # Logo abaixo do Auto Boss porque é continuação dele: só existe pra
        # recolher o que os bosses deixaram. Lá no fim da coluna ninguém achava.
        self._build_collect()
        self._build_return()
        self._build_transfer()
        self._build_loot()

    def _build_hunt(self):
        box = theme.section(self, "Auto Hunt", accent=theme.ACCENT)
        box.pack(fill="x", pady=(0, 8))

        self.var_hunt_on = self._check(box, "Auto Hunt (reentrar ao cair na cidade)",
                                       "autoHuntEnabled")

        self.var_hunt = tk.StringVar(value=self.settings.get("selectedHunt", ""))
        self.select_hunt = self._search(box, "Hunt alvo:", self.var_hunt,
                                        data.HUNT_CATALOG, self._on_hunt_change)

        ttk.Separator(box).pack(fill="x", pady=8)

        self.var_daily = self._check(box, "Auto Collect Daily Reward", "autoDailyReward")
        ttk.Label(box, text="Coleta o resumo da hunt offline ao conectar e resgata a "
                            "recompensa diária assim que o aviso aparecer na tela.",
                  style="Soft.TLabel", foreground=theme.FG_DIM,
                  wraplength=380).pack(anchor="w", pady=(2, 0))

    def _build_boss(self):
        box = theme.section(self, "Auto Boss — por prioridade", accent="#c084fc")
        box.pack(fill="x", pady=(0, 8))

        self.var_boss = self._check(box, "Ativar Auto Boss", "autoBossEnabled",
                                    command=self._on_boss_toggle)
        self.var_boss_return = self._check(box, "Voltar p/ hunt ao finalizar",
                                           "returnToHuntAfterBoss")

        picker = ttk.Frame(box, style="Soft.TFrame")
        picker.pack(fill="x", pady=(6, 0))

        self.var_diff = tk.StringVar(value=next(iter(data.BOSS_CATALOG)))
        combo_diff = ttk.Combobox(picker, textvariable=self.var_diff, state="readonly",
                                  values=list(data.BOSS_CATALOG.keys()))
        combo_diff.pack(fill="x")
        combo_diff.bind("<<ComboboxSelected>>", lambda _e: self._on_diff_change())

        row = ttk.Frame(box, style="Soft.TFrame")
        row.pack(fill="x", pady=(4, 0))

        self.var_boss_name = tk.StringVar()
        # Sem on_change: escolher só preenche o campo. Quem adiciona à lista de
        # prioridade é o "+ Add" — escolher e já adicionar surpreenderia quem
        # só está olhando as opções.
        self.combo_boss = theme.SearchSelect(
            row, self.var_boss_name, data.BOSS_CATALOG[self.var_diff.get()])
        self.combo_boss.pack(side="left", fill="x", expand=True)
        ttk.Button(row, text="＋ Add", command=self._add_boss).pack(side="left", padx=(4, 0))

        self.boss_list_frame = ttk.Frame(box, style="Soft.TFrame")
        self.boss_list_frame.pack(fill="x", pady=(6, 0))

    def _build_return(self):
        box = theme.section(self, "Auto Return — cidade", accent=theme.BLUE)
        box.pack(fill="x", pady=(0, 8))

        self.var_return = self._check(box, "Ativar Auto Return", "autoReturnEnabled",
                                      command=self.sync)
        self.var_reenter = self._check(box, "Retornar automático p/ hunt",
                                       "autoReenterHuntEnabled")

        row = ttk.Frame(box, style="Soft.TFrame")
        row.pack(fill="x", pady=(4, 0))
        ttk.Label(row, text="Mín. chars vivos:", style="Soft.TLabel",
                  foreground=theme.FG_DIM).pack(side="left")

        self.var_min_chars = tk.StringVar(value=str(self.settings.get("minAliveChars", 1)))
        self.spin_chars = ttk.Spinbox(row, from_=1, to=3, width=5,
                                      textvariable=self.var_min_chars,
                                      command=self._save_thresholds)
        self.spin_chars.pack(side="right")
        self.spin_chars.bind("<FocusOut>", lambda _e: self._save_thresholds())

        row2 = ttk.Frame(box, style="Soft.TFrame")
        row2.pack(fill="x", pady=(4, 0))
        ttk.Label(row2, text="Vida limite (%):", style="Soft.TLabel",
                  foreground=theme.FG_DIM).pack(side="left")

        self.var_hp = tk.StringVar(value=str(self.settings.get("autoReturnHpPercent", 30)))
        self.spin_hp = ttk.Spinbox(row2, from_=1, to=100, width=5, textvariable=self.var_hp,
                                   command=self._save_thresholds)
        self.spin_hp.pack(side="right")
        self.spin_hp.bind("<FocusOut>", lambda _e: self._save_thresholds())

        ttk.Label(box, text="Volta se houver menos sobreviventes que o mínimo, "
                            "ou se o último sobrevivente estiver com HP crítico.",
                  style="Soft.TLabel", foreground=theme.FG_DIM,
                  wraplength=380).pack(anchor="w", pady=(6, 0))

    def _build_transfer(self):
        box = theme.section(self, "Auto Transfer & Sell", accent=theme.OK)
        box.pack(fill="x", pady=(0, 8))

        self.var_transfer = self._check(box, "Auto Transfer (backpack)",
                                        "autoTransferEnabled", command=self.sync)

        self.rarity_rows = []
        for rarity in data.RARITIES:
            var = tk.BooleanVar(value=bool(self.settings.get(rarity["key"])))

            def save(key=rarity["key"], v=var):
                self.settings[key] = v.get()
                self.controller.save_settings()

            check = ttk.Checkbutton(box, text=rarity["label"], variable=var,
                                    style="Soft.TCheckbutton", command=save)
            check.pack(anchor="w", padx=(14, 0), pady=1)

            self.rarity_rows.append((check, var, rarity["key"]))

        ttk.Separator(box).pack(fill="x", pady=8)
        self.var_sell = self._check(box, "Auto Sell (loot pouch)", "autoSellEnabled")

    def _build_loot(self):
        box = theme.section(self, "Auto Loot — por item", accent="#f472b6")
        box.pack(fill="x")

        self.var_loot = self._check(box, "Ativar Auto Loot", "autoLootEnabled",
                                    command=self.sync)

        ttk.Label(box, text="Itens da lista têm prioridade sobre a raridade acima: só "
                            "sobem pra backpack se atingirem a raridade mínima e enquanto "
                            "a backpack tiver menos que o máximo.",
                  style="Soft.TLabel", foreground=theme.FG_DIM,
                  wraplength=380).pack(anchor="w", pady=(2, 8))

        self.loot_box = AutoLootBox(box, self.controller)
        self.loot_box.pack(fill="x")

    def _build_collect(self):
        box = theme.section(self, "Auto Collect — loot de boss", accent=theme.WARN)
        box.pack(fill="x", pady=(0, 8))

        self.var_collect = self._check(box, "Ativar Auto Collect - Boss",
                                       "autoCollectBossEnabled", command=self.sync)

        ttk.Label(box, text="Ao terminar os bosses, abre o Armazém → Reward Chest e "
                            "coleta as bags. Se a Loot Pouch encher, ele libera a "
                            "proteção do loot, espera o Auto Sell abrir espaço e "
                            "continua sozinho — a caçada não para nesse meio-tempo.",
                  style="Soft.TLabel", foreground=theme.FG_DIM,
                  wraplength=380).pack(anchor="w", pady=(2, 8))

        # O aviso não é decorativo: liberar a proteção é justamente o que permite
        # o jogo vender o loot de boss, e quem não ler isso perde item raro.
        self.warn_collect = ttk.Frame(box, style="Card.TFrame", padding=(9, 8))

        head = ttk.Frame(self.warn_collect, style="Card.TFrame")
        head.pack(fill="x")
        tk.Frame(head, background=theme.ERROR, width=3, height=12).pack(side="left",
                                                                       padx=(0, 7))
        ttk.Label(head, text="ATENÇÃO", style="Card.TLabel",
                  foreground=theme.ERROR, font=theme.FONT_BOLD).pack(side="left")

        ttk.Label(self.warn_collect,
                  text="Para esvaziar as bags, a proteção do loot de boss é desligada — "
                       "e aí TUDO que for coletado será VENDIDO pelo Auto Sell.\n\n"
                       "O que estiver na lista do Auto Loot (com o Auto Loot ligado) "
                       "sobe para a backpack antes da venda e se salva. O resto, não.",
                  style="Card.TLabel", foreground=theme.FG,
                  wraplength=360, justify="left").pack(anchor="w", pady=(6, 0))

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

    def _search(self, parent, label, var, values, callback):
        """Campo com busca. Ver theme.SearchSelect."""
        wrapper = ttk.Frame(parent, style="Soft.TFrame")
        wrapper.pack(fill="x", pady=(6, 0))
        ttk.Label(wrapper, text=label, style="Soft.TLabel",
                  foreground=theme.FG_DIM).pack(anchor="w")

        select = theme.SearchSelect(wrapper, var, values, on_change=callback)
        select.pack(fill="x")
        return select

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

    def _on_hunt_change(self):
        self.settings["selectedHunt"] = self.var_hunt.get()
        self.controller.save_settings()
        self.controller.emit(f'Hunt alterada para: "{self.var_hunt.get()}"')

    def _on_diff_change(self):
        bosses = data.BOSS_CATALOG.get(self.var_diff.get(), [])
        self.combo_boss.set_values(bosses)

    def _on_boss_toggle(self):
        """Ligar o Auto Boss suspende Auto Return e Auto Hunt.

        Mesma regra do content.js: durante a luta a party fica machucada e a
        cidade é o destino natural — deixar o Auto Return ligado faria ele
        cancelar o boss no meio.
        """
        if self.settings["autoBossEnabled"]:
            self.settings["wasReturnEnabledBeforeBoss"] = self.settings["autoReturnEnabled"]
            self.settings["wasReenterEnabledBeforeBoss"] = self.settings["autoReenterHuntEnabled"]

            self.settings["autoReturnEnabled"] = False
            self.settings["autoReenterHuntEnabled"] = False

            if self.settings["returnToHuntAfterBoss"]:
                self.settings["autoHuntEnabled"] = False

            self.controller.emit("Auto Boss ativado (Auto Return suspenso).")
        else:
            if self.settings["wasReturnEnabledBeforeBoss"]:
                self.settings["autoReturnEnabled"] = True
            if self.settings["wasReenterEnabledBeforeBoss"]:
                self.settings["autoReenterHuntEnabled"] = True

            self.controller.emit("Auto Boss desativado.")

        self.controller.save_settings()
        self.sync()

    def _add_boss(self):
        name = self.var_boss_name.get()
        if not name or name in self.settings["bossPriorityList"]:
            return

        self.settings["bossPriorityList"].append(name)
        self.controller.save_settings()
        self._render_boss_list()
        self.controller.emit(f'Boss "{name}" adicionado à prioridade.')

    def _move_boss(self, index, delta):
        priority = self.settings["bossPriorityList"]
        target = index + delta
        if 0 <= target < len(priority):
            priority[index], priority[target] = priority[target], priority[index]
            self.controller.save_settings()
            self._render_boss_list()

    def _remove_boss(self, index):
        del self.settings["bossPriorityList"][index]
        self.controller.save_settings()
        self._render_boss_list()

    def _save_thresholds(self):
        self.settings["minAliveChars"] = _clamp(self.var_min_chars.get(), 1, 1, 3)
        self.settings["autoReturnHpPercent"] = _clamp(self.var_hp.get(), 30, 1, 100)

        self.var_min_chars.set(str(self.settings["minAliveChars"]))
        self.var_hp.set(str(self.settings["autoReturnHpPercent"]))
        self.controller.save_settings()

    # -------------------------------------------------------------------- sync

    def _render_boss_list(self):
        for child in self.boss_list_frame.winfo_children():
            child.destroy()

        priority = self.settings.get("bossPriorityList") or []

        if not priority:
            ttk.Label(self.boss_list_frame, text="Nenhum boss na lista.",
                      style="Soft.TLabel", foreground=theme.FG_DIM).pack(anchor="w")
            return

        for index, name in enumerate(priority):
            row = ttk.Frame(self.boss_list_frame, style="Soft.TFrame")
            row.pack(fill="x", pady=1)

            ttk.Label(row, text=f"{index + 1}. {name}", style="Soft.TLabel").pack(side="left")

            ttk.Button(row, text="✕", width=2, style="Arrow.TButton",
                       command=lambda i=index: self._remove_boss(i)).pack(side="right")
            ttk.Button(row, text="▼", width=2, style="Arrow.TButton",
                       state="normal" if index < len(priority) - 1 else "disabled",
                       command=lambda i=index: self._move_boss(i, 1)).pack(side="right")
            ttk.Button(row, text="▲", width=2, style="Arrow.TButton",
                       state="normal" if index > 0 else "disabled",
                       command=lambda i=index: self._move_boss(i, -1)).pack(side="right")

    def sync(self):
        """Reflete o estado atual — inclusive o que o bot mudou sozinho."""
        self.var_hunt_on.set(bool(self.settings.get("autoHuntEnabled")))
        self.var_hunt.set(self.settings.get("selectedHunt", ""))
        self.var_boss.set(bool(self.settings.get("autoBossEnabled")))
        self.var_boss_return.set(bool(self.settings.get("returnToHuntAfterBoss")))
        self.var_daily.set(bool(self.settings.get("autoDailyReward")))
        self.var_return.set(bool(self.settings.get("autoReturnEnabled")))
        self.var_reenter.set(bool(self.settings.get("autoReenterHuntEnabled")))
        self.var_transfer.set(bool(self.settings.get("autoTransferEnabled")))
        self.var_sell.set(bool(self.settings.get("autoSellEnabled")))
        self.var_loot.set(bool(self.settings.get("autoLootEnabled")))
        self.var_collect.set(bool(self.settings.get("autoCollectBossEnabled")))

        if self.settings.get("autoCollectBossEnabled"):
            self.warn_collect.pack(fill="x")
        else:
            self.warn_collect.pack_forget()

        self.var_min_chars.set(str(self.settings.get("minAliveChars", 1)))
        self.var_hp.set(str(self.settings.get("autoReturnHpPercent", 30)))

        for check, var, key in self.rarity_rows:
            var.set(bool(self.settings.get(key)))
            check.configure(state="normal" if self.settings.get("autoTransferEnabled")
                            else "disabled")

        self._render_boss_list()

    def on_event(self, _event):
        """O bot religa rotinas sozinho ao terminar os bosses; a UI acompanha."""
        if self.var_boss.get() != bool(self.settings.get("autoBossEnabled")):
            self.sync()


def _clamp(value, fallback, low, high):
    try:
        return max(low, min(high, int(str(value).strip())))
    except (TypeError, ValueError):
        return fallback
