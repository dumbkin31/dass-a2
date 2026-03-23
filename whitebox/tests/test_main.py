from pathlib import Path
import sys

import pytest

CODE_DIR = Path(__file__).resolve().parents[1] / "code"
if str(CODE_DIR) not in sys.path:
	sys.path.insert(0, str(CODE_DIR))

import main as app_main


class TestGetPlayerNames:
	"""White-box tests for parsing behavior in get_player_names()."""

	def test_get_player_names_strips_whitespace_and_discards_empty_entries(self, monkeypatch, capsys):
		monkeypatch.setattr("builtins.input", lambda _: "  Alice, Bob , , Charlie  ")

		names = app_main.get_player_names()
		out = capsys.readouterr().out

		assert names == ["Alice", "Bob", "Charlie"]
		assert "minimum 2 players" in out

	def test_get_player_names_empty_input_returns_empty_list(self, monkeypatch):
		monkeypatch.setattr("builtins.input", lambda _: "   ")

		names = app_main.get_player_names()

		assert names == []

	def test_get_player_names_handles_large_number_of_names(self, monkeypatch):
		many = [f"P{i}" for i in range(1, 51)]
		monkeypatch.setattr("builtins.input", lambda _: ",".join(many))

		names = app_main.get_player_names()

		assert names == many


class TestMain:
	"""Branch tests for main() normal and exception-handling flows."""

	def test_main_happy_path_constructs_game_and_runs(self, monkeypatch):
		calls = {"init_names": None, "run_called": 0}

		class DummyGame:
			def __init__(self, names):
				calls["init_names"] = names

			def run(self):
				calls["run_called"] += 1

		monkeypatch.setattr(app_main, "get_player_names", lambda: ["A", "B"])
		monkeypatch.setattr(app_main, "Game", DummyGame)

		app_main.main()

		assert calls["init_names"] == ["A", "B"]
		assert calls["run_called"] == 1

	def test_main_handles_keyboard_interrupt_from_game_run(self, monkeypatch, capsys):
		class DummyGame:
			def __init__(self, names):
				self.names = names

			def run(self):
				raise KeyboardInterrupt()

		monkeypatch.setattr(app_main, "get_player_names", lambda: ["A", "B"])
		monkeypatch.setattr(app_main, "Game", DummyGame)

		app_main.main()
		out = capsys.readouterr().out

		assert "Game interrupted. Goodbye!" in out

	def test_main_handles_value_error_from_setup_or_run(self, monkeypatch, capsys):
		class DummyGame:
			def __init__(self, names):
				raise ValueError("need at least two players")

		monkeypatch.setattr(app_main, "get_player_names", lambda: ["Solo"])
		monkeypatch.setattr(app_main, "Game", DummyGame)

		app_main.main()
		out = capsys.readouterr().out

		assert "Setup error: need at least two players" in out

	def test_main_should_handle_keyboard_interrupt_during_input_per_docstring(self, monkeypatch, capsys):
		"""Docstring says main handles user input and exceptions; input interrupt should be handled."""
		monkeypatch.setattr(app_main, "get_player_names", lambda: (_ for _ in ()).throw(KeyboardInterrupt()))

		app_main.main()
		out = capsys.readouterr().out

		assert "Game interrupted. Goodbye!" in out
