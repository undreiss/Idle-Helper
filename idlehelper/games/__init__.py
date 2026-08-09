"""Registro dos jogos atendidos pelo app.

Acrescentar um jogo é criar um pacote aqui com um GameProfile e registrá-lo
nesta lista — nada no resto do app precisa saber que ele existe.
"""

from .baiak import BaiakGame
from .base import BaseBot, GameProfile
from .poke import PokeGame

GAMES = [BaiakGame(), PokeGame()]

BY_ID = {game.id: game for game in GAMES}

DEFAULT_GAME_ID = GAMES[0].id


def get(game_id: str) -> GameProfile:
    return BY_ID.get(game_id) or BY_ID[DEFAULT_GAME_ID]


def labels() -> list:
    return [game.label for game in GAMES]


def by_label(label: str) -> GameProfile:
    for game in GAMES:
        if game.label == label:
            return game
    return BY_ID[DEFAULT_GAME_ID]


__all__ = ["GAMES", "BY_ID", "DEFAULT_GAME_ID", "get", "labels", "by_label",
           "GameProfile", "BaseBot"]
