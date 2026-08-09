"""Catálogos e padrões do Baiak Idle — porte direto do content.js v1.0.8."""

import copy

HUNT_CATALOG = [
    "Corym Skirmisher", "Troll Cave", "Elf", "Amazon", "Minotaur", "Kongra",
    "Cyclopolis", "Stone Refiner", "Giant Spider", "Crawler", "Glooth Bandit",
    "Hero", "Cult", "Dragon Lair", "Werebadge", "Hydra", "Behemoth", "Orclops",
    "Grim Reaper", "Wyrm", "Werehyaena", "Asuras", "Dark Torturer", "Wereliones",
    "Draken", "Mitmah Seer", "Cobras", "Undead Dragon", "Cliff Strider",
    "Hideous Fungus", "Magma Crawler", "Dread Intruder", "Falcon", "Vexclaw",
    "Grimeleech", "Choking Fear", "Crazed Elf's", "Guzzlemaw", "Raubritter",
    "Catacomb", "Prison", "Lion Knight", "Mega Dragon", "Naga Lair",
    "True Azura", "Freakish Lost Soul", "Bulltaur", "Gazer", "Bashmu",
    "Inferniarch", "girtablilu warrior", "Livraria ICE",
]

BOSS_CATALOG = {
    "Archfoe": [
        "Shadowpelt", "The Blazing Rose", "Darkfang", "Bloodback", "The Lily of Night",
        "The Diamond Blossom", "Black Vixen", "Sharpclaw", "Utua Stone Sting", "Brokul",
        "Amenef the Burning", "Ahau", "Irgix The Flimsy", "Unaz the Mean", "Vok the Freakish",
        "Kusuma", "Brain Head", "Neferi the Spy", "Sister Hetai", "The Time Guardian",
        "Lloyd", "Sir Nictros", "Urmahlullu the Weakened", "Megasylvan Yselda", "Drume",
        "Vladrukh", "Timira the Many-Headed", "Grand Master Oberon", "Ratmiral Blackwhiskers",
        "Faceless Bane", "Lady Tenebris", "Duke Krule", "Rupture", "Anomaly", "Ghulosh",
        "Lokathmor", "Mazzinor", "The Dread Maiden", "Count Vlarkorth", "The Brainstealer",
        "Earl Osam", "Lord Azaram", "Shulgrax", "Dragon Pack", "Court Warlock", "Outburst",
        "Razzagorn", "Tarbaz", "Arbaziloth", "Gorzindel", "The Monster", "Prince Drazzak",
        "Lord Retro", "Magma Bubble", "Ragiaz", "Plagirath", "Urmahlullu the Immaculate",
        "The Fear Feaster", "The Unwelcome", "The Primal Menace", "The Pale Worm",
        "The Rootkraken", "Eradicator", "King Zelos", "The Scourge of Oblivion",
        "Goshnar's Cruelty", "Goshnar's Greed", "Mitmah Vanguard", "Ichgahal",
        "Goshnar's Hatred", "Goshnar's Malice", "Goshnar's Spite", "The Gravedigger",
        "Ice Horror", "Eldritch Dragon Lord", "Chagorz", "Murcion", "Vemiath",
    ],
    "Bane": [
        "Tanjis", "Scarlett Etzel", "Obujos", "Jaul",
    ],
    "Nemesis": [
        "Leiden", "Solid Frozen Horror", "Dragonking Zyrtarch", "Mounted Thorn Knight",
        "Foreshock", "Alptramun", "World Devourer", "The Last Lore Keeper",
        "The Nightmare Beast", "Bonelord's Phylactery", "Ferumbras Mortal Shell",
        "Fatal Bug", "Goshnar's Megalomania", "Bakragore",
    ],
}

# Raridades transferíveis. `tier` é o atributo data-tier da célula do inventário;
# as palavras são o fallback pro data-tiphtml, como no content.js.
RARITIES = [
    {"key": "transferRare", "label": "Rare", "tier": "2", "color": "#0099ff"},
    {"key": "transferEpic", "label": "Epic", "tier": "3", "color": "#a335ee"},
    {"key": "transferLegendary", "label": "Legendary", "tier": "4", "color": "#ffb100"},
    {"key": "transferMythical", "label": "Mythical", "tier": "5", "color": "#ff3333"},
]

# Tempos do content.js, em segundos.
DELAY_BEFORE_REENTER = 2.0
DELAY_AFTER_HUNT_CLICK = 2.0
DELAY_BETWEEN_ITEM_TRANSFER = 0.25

# Espera antes de tentar o Auto Boss de novo depois de uma tentativa frustrada.
# O tique é de 300 ms: sem isto, uma tela que não coopera vira três cliques por
# segundo no título da onda.
BOSS_RETRY_COOLDOWN = 5.0

# Quanto esperar depois de um F5 antes de voltar a olhar a tela. O jogo é uma
# SPA: recarregar derruba tudo e ele leva alguns segundos pra remontar o HUD.
RELOAD_SETTLE = 8.0

# Quanto esperar a aba "Proteção" do Loot config trocar de conteúdo. A modal
# abre na aba "Geral"; clicar na Proteção re-renderiza o painel, e medir logo
# em seguida chegava antes da troca.
PROTECTION_TAB_TIMEOUT = 5.0
TRANSFER_LOOP_INTERVAL = 5.0

DEFAULTS = {
    "helperEnabled": True,
    "autoReturnEnabled": False,
    "autoReenterHuntEnabled": False,
    "minAliveChars": 1,
    "autoReturnHpPercent": 30,
    "autoHuntEnabled": False,
    "selectedHunt": "Corym Skirmisher",
    "autoSellEnabled": False,
    "autoTransferEnabled": True,
    "transferRare": False,
    "transferEpic": True,
    "transferLegendary": True,
    "transferMythical": True,
    "autoBossEnabled": False,
    "returnToHuntAfterBoss": True,
    # Coleta o Daily Reward assim que o aviso aparece, a qualquer momento.
    "autoDailyReward": True,
    # Auto Loot: lista de itens com raridade mínima e teto de quantidade.
    # [{name, minTier, maxQty}] — maxQty 0 significa "sem limite".
    "autoLootEnabled": False,
    # Auto Collect - Boss: recolhe as bags do Reward Chest depois da luta.
    "autoCollectBossEnabled": False,
    "autoLootList": [],
    # Último valor visto do contador de iscas do site. Serve pra distinguir um
    # número herdado (versão antiga do helper, outro script) de um clique novo,
    # que seria bug daqui. Ver BaiakBot.check_honeypot_counter.
    "honeypotSeen": 0,
    # Guardam o que estava ligado antes do Auto Boss, pra restaurar depois.
    "wasReenterEnabledBeforeBoss": False,
    "wasReturnEnabledBeforeBoss": False,
    "bossPriorityList": [],
}


def default_settings() -> dict:
    return copy.deepcopy(DEFAULTS)


def normalize_settings(raw: dict) -> dict:
    settings = default_settings()
    settings.update(raw or {})

    bosses = settings.get("bossPriorityList")
    settings["bossPriorityList"] = [b for b in bosses if isinstance(b, str)] \
        if isinstance(bosses, list) else []

    settings["autoLootList"] = _clean_loot(settings.get("autoLootList"))

    settings["honeypotSeen"] = _clamp(settings.get("honeypotSeen"), 0, 0, 10 ** 9)
    settings["minAliveChars"] = _clamp(settings.get("minAliveChars"), 1, 1, 3)
    settings["autoReturnHpPercent"] = _clamp(settings.get("autoReturnHpPercent"), 30, 1, 100)

    if settings.get("selectedHunt") not in HUNT_CATALOG:
        settings["selectedHunt"] = DEFAULTS["selectedHunt"]

    for key in ("helperEnabled", "autoReturnEnabled", "autoReenterHuntEnabled",
                "autoHuntEnabled", "autoSellEnabled", "autoTransferEnabled",
                "transferRare", "transferEpic", "transferLegendary", "transferMythical",
                "autoBossEnabled", "returnToHuntAfterBoss", "autoDailyReward",
                "autoLootEnabled", "autoCollectBossEnabled",
                "wasReenterEnabledBeforeBoss", "wasReturnEnabledBeforeBoss"):
        settings[key] = bool(settings.get(key))

    return settings


def _clean_loot(raw) -> list:
    """Normaliza a lista do Auto Loot, descartando entrada malformada."""
    if not isinstance(raw, list):
        return []

    out, seen = [], set()
    for item in raw:
        if not isinstance(item, dict):
            continue

        name = str(item.get("name") or "").strip()
        key = name.lower()
        if not name or key in seen:
            continue

        seen.add(key)
        out.append({
            "name": name,
            "minTier": _clamp(item.get("minTier"), 0, 0, 5),
            # 0 = sem limite. É o "campo em branco" do painel.
            "maxQty": max(0, _clamp(item.get("maxQty"), 0, 0, 999999)),
        })

    return out


def _clamp(value, fallback: int, low: int, high: int) -> int:
    try:
        return max(low, min(high, int(value)))
    except (TypeError, ValueError):
        return fallback
