"""Dados fixos do bot — porte direto do backend/bundle-source/content.js."""

import copy

BALL_TYPES = [
    {"id": "pokeball", "name": "Poké Ball", "icon": "/assets/markitems/pokeball.png"},
    {"id": "greatball", "name": "Great Ball", "icon": "/assets/markitems/greatball.png"},
    {"id": "superball", "name": "Super Ball", "icon": "/assets/markitems/superball.png"},
    {"id": "ultraball", "name": "Ultra Ball", "icon": "/assets/markitems/ultraball.png"},
]

BALL_BY_ID = {ball["id"]: ball for ball in BALL_TYPES}

DEFAULT_BALL_PRIORITY = [
    {"id": "pokeball", "enabled": True},
    {"id": "greatball", "enabled": True},
    {"id": "superball", "enabled": True},
    {"id": "ultraball", "enabled": True},
]

DEFAULT_AUTO_BUY = {
    "pokeball": {"enabled": False, "min": 10, "buyQty": 20},
    "greatball": {"enabled": False, "min": 10, "buyQty": 20},
    "superball": {"enabled": False, "min": 10, "buyQty": 20},
    "ultraball": {"enabled": False, "min": 10, "buyQty": 20},
}

AUTO_HUNT_DATA = {
    "Sem Nível / Cidades / Especiais": [
        "Cerulean", "Pewter", "Viridian", "Cassino",
    ],
    "Nv 1": [
        "Caterpie", "Weedle", "Pidgey", "Rattata", "Oddish", "Paras", "Poliwag",
        "Bellsprout", "Geodude",
    ],
    "Nv 10": [
        "Metapod", "Kakuna", "Spearow", "Ekans", "Nidoranfe", "Nidoranma",
        "Zubat", "Diglett", "Mankey", "Abra", "Tentacool", "Slowpoke",
        "Magnemite", "Doduo", "Grimer", "Shellder", "Krabby", "Voltorb",
        "Exeggcute", "Koffing",
    ],
    "Nv 20": [
        "Bulbasaur", "Charmander", "Squirtle", "Pidgeotto", "Sandshrew",
        "Vulpix", "Venonat", "Meowth", "Psyduck", "Machop", "Ponyta", "Gastly",
        "Cubone", "Seel", "Staryu",
    ],
    "Nv 30": [
        "Butterfree", "Beedrill", "Raticate", "Nidorina", "Nidorino", "Gloom",
        "Primeape", "Growlithe", "Poliwhirl", "Weepinbell", "Drowzee",
        "Rhyhorn",
    ],
    "Nv 40": [
        "Ivysaur", "Charmeleon", "Wartortle", "Arbok", "Clefairy", "Jigglypuff",
        "Golbat", "Dugtrio", "Machoke", "Graveler", "Electrode",
    ],
    "Nv 50": [
        "Fearow", "Parasect", "Persian", "Kadabra", "Farfetch'D", "Haunter",
        "Marowak", "Tangela",
    ],
    "Nv 60": [
        "Pikachu", "Sandslash", "Vileplume", "Venomoth", "Victreebel",
        "Slowbro", "Dodrio", "Dewgong", "Cloyster", "Onix", "Hypno", "Kingler",
        "Hitmonlee", "Hitmonchan", "Lickitung", "Weezing", "Tauros",
    ],
    "Nv 80": [
        "Venusaur", "Charizard", "Pidgeot", "Raichu", "Nidoqueen", "Nidoking",
        "Clefable", "Wigglytuff", "Golduck", "Poliwrath", "Machamp",
        "Tentacruel", "Golem", "Rapidash", "Magneton", "Muk", "Rhydon",
        "Kangaskhan", "Starmie", "Mr. Mime",
    ],
    "Nv 100": [
        "Ninetales", "Arcanine", "Alakazam", "Gengar", "Exeggutor", "Scyther",
        "Jynx", "Electabuzz", "Magmar", "Pinsir", "Gyarados", "Lapras",
    ],
    "Nv 150": [
        "Blastoise",
    ],
}

DEFAULTS = {
    "helperEnabled": True,
    "autoHuntRunning": False,
    "autoReturnEnabled": False,
    "autoHealEnabled": False,
    "autoCatchEnabled": False,
    "autoCatchMode": "all",          # 'all' | 'custom'
    "globalBallPriority": DEFAULT_BALL_PRIORITY,
    "catchList": [],                 # [{name, maxCatches, ballPriority}]
    "autoBuy": DEFAULT_AUTO_BUY,
    "selectedLevel": "",
    "selectedHunt": "",
}


def default_settings() -> dict:
    """Cópia nova dos padrões (nada de compartilhar as listas internas)."""
    return copy.deepcopy(DEFAULTS)


def normalize_ball_priority(priority) -> list:
    """Aceita o formato antigo (lista de strings) e devolve o novo."""
    if not isinstance(priority, list):
        return copy.deepcopy(DEFAULT_BALL_PRIORITY)

    out = []
    for item in priority:
        if isinstance(item, str):
            out.append({"id": item, "enabled": True})
        elif isinstance(item, dict) and item.get("id"):
            out.append({"id": item["id"], "enabled": item.get("enabled") is not False})

    return out or copy.deepcopy(DEFAULT_BALL_PRIORITY)


def normalize_settings(raw: dict) -> dict:
    """Completa o que faltar e conserta formatos antigos."""
    settings = default_settings()
    settings.update(raw or {})

    settings["globalBallPriority"] = normalize_ball_priority(settings.get("globalBallPriority"))

    auto_buy = copy.deepcopy(DEFAULT_AUTO_BUY)
    for ball_id, cfg in (settings.get("autoBuy") or {}).items():
        if ball_id in auto_buy and isinstance(cfg, dict):
            auto_buy[ball_id].update({
                "enabled": bool(cfg.get("enabled")),
                "min": _as_int(cfg.get("min"), 10),
                "buyQty": _as_int(cfg.get("buyQty"), 20),
            })
    settings["autoBuy"] = auto_buy

    catch_list = []
    for item in settings.get("catchList") or []:
        if isinstance(item, str):
            catch_list.append({
                "name": item,
                "maxCatches": 0,
                "ballPriority": copy.deepcopy(DEFAULT_BALL_PRIORITY),
            })
        elif isinstance(item, dict) and item.get("name"):
            catch_list.append({
                "name": item["name"],
                "maxCatches": _as_int(item.get("maxCatches"), 0),
                "ballPriority": normalize_ball_priority(item.get("ballPriority")),
            })
    settings["catchList"] = catch_list

    if settings.get("autoCatchMode") not in ("all", "custom"):
        settings["autoCatchMode"] = "all"

    return settings


def _as_int(value, fallback: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return fallback
