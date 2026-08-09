"""Perfil do jogo Poke Idle World (poke.idleworld.online)."""

from ..base import GameProfile
from . import data, login
from .bot import PokeBot
from .panel import PokePanel


class PokeGame(GameProfile):
    id = "poke"
    label = "Poke Idle World"
    site_base = "https://poke.idleworld.online"
    login_url = "https://poke.idleworld.online/login"
    play_url = "https://poke.idleworld.online/play"

    def in_game(self, driver) -> bool:
        return login.in_game(driver)

    def ensure_game(self, driver, email, password, log, should_stop):
        return login.ensure_game(driver, self.site_base, self.play_url,
                                 email, password, log, should_stop)

    def make_bot(self, driver, settings, emit, should_stop):
        return PokeBot(driver, settings, emit, should_stop)

    def make_panel(self, parent, controller):
        return PokePanel(parent, controller)

    def default_settings(self) -> dict:
        return data.default_settings()

    def normalize_settings(self, raw: dict) -> dict:
        return data.normalize_settings(raw)
