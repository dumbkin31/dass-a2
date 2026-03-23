from pathlib import Path
import sys

import pytest

CODE_DIR = Path(__file__).resolve().parents[1] / "code"
if str(CODE_DIR) not in sys.path:
	sys.path.insert(0, str(CODE_DIR))

from moneypoly.ui import (
	confirm,
	format_currency,
	print_banner,
	print_board_ownership,
	print_player_card,
	print_standings,
	safe_int_input,
)


class DummyProperty:
	"""Minimal property double for UI rendering tests."""

	def __init__(self, name, position, price, rent, owner=None, is_mortgaged=False):
		self.name = name
		self.position = position
		self.price = price
		self._rent = rent
		self.owner = owner
		self.is_mortgaged = is_mortgaged

	def get_rent(self):
		return self._rent


class DummyPlayer:
	"""Minimal player double exposing fields/methods expected by UI."""

	def __init__(
		self,
		name,
		balance,
		net,
		position,
		in_jail=False,
		jail_turns=0,
		cards=0,
		properties=None,
	):
		self.name = name
		self.balance = balance
		self._net = net
		self.position = position
		self.in_jail = in_jail
		self.jail_turns = jail_turns
		self.get_out_of_jail_cards = cards
		self.properties = properties or []

	def net_worth(self):
		return self._net

	def count_properties(self):
		return len(self.properties)


class DummyBoard:
	"""Small wrapper holding properties for ownership table tests."""

	def __init__(self, properties):
		self.properties = properties


class TestUIPrinting:
	"""White-box tests for all output branches in ui printing functions."""

	def test_print_banner_renders_fixed_width_decoration(self, capsys):
		print_banner("Round 1")

		out = capsys.readouterr().out
		assert "\n" + "=" * 52 in out
		assert "  Round 1" in out
		assert out.strip().endswith("=" * 52)

	def test_print_player_card_no_jail_no_cards_no_properties(self, capsys):
		player = DummyPlayer("Ava", balance=1500, net=1600, position=0)

		print_player_card(player)
		out = capsys.readouterr().out

		assert "Player  : Ava" in out
		assert "Balance : $1,500" in out
		assert "Worth   : $1,600" in out
		assert "Position: 0" in out
		assert "IN JAIL" not in out
		assert "Jail cards:" not in out
		assert "Properties: none" in out

	def test_print_player_card_with_jail_cards_and_mortgaged_property(self, capsys):
		p1 = DummyProperty("Alpha", position=1, price=60, rent=2, is_mortgaged=False)
		p2 = DummyProperty("Beta", position=3, price=60, rent=0, is_mortgaged=True)
		player = DummyPlayer(
			"Ben",
			balance=1200,
			net=1400,
			position=10,
			in_jail=True,
			jail_turns=2,
			cards=1,
			properties=[p1, p2],
		)

		print_player_card(player)
		out = capsys.readouterr().out

		assert "Status  : IN JAIL (turn 2/3)" in out
		assert "Jail cards: 1" in out
		assert "Properties:" in out
		assert "Alpha" in out and "rent $2" in out
		assert "Beta" in out and "rent $0 [MORTGAGED]" in out

	def test_print_standings_sorts_by_net_worth_and_marks_jail(self, capsys):
		p1 = DummyPlayer("Low", balance=100, net=100, position=1, properties=[])
		p2 = DummyPlayer("High", balance=300, net=900, position=2, in_jail=True, properties=[1])
		p3 = DummyPlayer("Mid", balance=200, net=500, position=3, properties=[1, 2])

		print_standings([p1, p2, p3])
		out = capsys.readouterr().out

		assert "[ Standings ]" in out
		assert out.index("1. High") < out.index("2. Mid") < out.index("3. Low")
		assert "(1 props)" in out
		assert "(2 props)" in out
		assert " [JAILED]" in out

	def test_print_board_ownership_handles_owner_and_mortgage_variants(self, capsys):
		owner = DummyPlayer("Cara", balance=0, net=0, position=0)
		prop_owned = DummyProperty("Gamma", position=9, price=180, rent=14, owner=owner)
		prop_mort = DummyProperty("Delta", position=11, price=140, rent=0, owner=owner, is_mortgaged=True)
		prop_free = DummyProperty("Epsilon", position=13, price=140, rent=10)
		board = DummyBoard([prop_owned, prop_mort, prop_free])

		print_board_ownership(board)
		out = capsys.readouterr().out

		assert "[ Property Register ]" in out
		assert "(* = mortgaged)" in out
		assert "Gamma" in out and " Cara" in out
		assert "Delta" in out and "*Cara" in out
		assert "Epsilon" in out and " ---" in out


class TestUIUtilities:
	"""White-box tests for input helpers and formatting utility branches."""

	@pytest.mark.parametrize(
		"amount,expected",
		[
			(0, "$0"),
			(1500, "$1,500"),
			(-1200000, "$-1,200,000"),
		],
	)
	def test_format_currency_zero_positive_negative(self, amount, expected):
		assert format_currency(amount) == expected

	def test_safe_int_input_valid_integer(self, monkeypatch):
		monkeypatch.setattr("builtins.input", lambda _: " 42 ")

		assert safe_int_input("Enter number: ") == 42

	def test_safe_int_input_invalid_returns_default(self, monkeypatch):
		monkeypatch.setattr("builtins.input", lambda _: "not-an-int")

		assert safe_int_input("Enter number: ", default=7) == 7

	def test_safe_int_input_large_number(self, monkeypatch):
		monkeypatch.setattr("builtins.input", lambda _: str(10**30))

		assert safe_int_input("Enter number: ") == 10**30

	def test_safe_int_input_eof_should_return_default_per_docstring(self, monkeypatch):
		"""Docstring says invalid input returns default; EOF input should also fall back."""

		def raise_eof(_):
			raise EOFError()

		monkeypatch.setattr("builtins.input", raise_eof)

		assert safe_int_input("Enter number: ", default=5) == 5

	@pytest.mark.parametrize(
		"raw,expected",
		[
			("y", True),
			(" Y ", True),
			("yes", False),
			("n", False),
			("", False),
		],
	)
	def test_confirm_exact_y_only(self, monkeypatch, raw, expected):
		monkeypatch.setattr("builtins.input", lambda _: raw)

		assert confirm("Proceed? ") is expected
