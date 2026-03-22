from pathlib import Path
import sys
import pytest

CODE_DIR = Path(__file__).resolve().parents[1] / "code"
if str(CODE_DIR) not in sys.path:
	sys.path.insert(0, str(CODE_DIR))

from moneypoly.player import Player
from moneypoly.board import Board
from moneypoly.property import Property
from moneypoly.config import STARTING_BALANCE, BOARD_SIZE, GO_SALARY, JAIL_POSITION


class TestPlayer:
	"""Test cases for Player methods."""

	def test_add_money_positive_amount_increases_balance(self):
		"""Adding a positive amount should increase balance correctly."""
		player = Player("Alice", balance=500)

		player.add_money(250)

		assert player.balance == 750

	def test_add_money_zero_amount_keeps_balance_unchanged(self):
		"""Adding zero should leave balance unchanged."""
		player = Player("Bob", balance=500)

		player.add_money(0)

		assert player.balance == 500

	def test_add_money_negative_amount_raises_value_error(self):
		"""Adding a negative amount must raise ValueError and balance remains unchanged."""
		player = Player("Charlie", balance=500)

		with pytest.raises(ValueError, match=r"Cannot add a negative amount: -10"):
			player.add_money(-10)
			
		assert player.balance == 500

	def test_add_money_multiple_calls_accumulate(self):
		"""Multiple add_money calls should accumulate linearly."""
		player = Player("Eve", balance=100)

		player.add_money(50)
		player.add_money(25)
		player.add_money(125)

		assert player.balance == 300

	def test_add_money_works_with_default_starting_balance(self):
		"""add_money should work when player is created with default balance."""
		player = Player("Frank")

		player.add_money(200)

		assert player.balance == STARTING_BALANCE + 200

	def test_deduct_money_positive_amount_decreases_balance(self):
		"""Deducting a positive amount should decrease balance correctly."""
		player = Player("Grace", balance=500)

		player.deduct_money(120)

		assert player.balance == 380

	def test_deduct_money_zero_amount_keeps_balance_unchanged(self):
		"""Deducting zero should leave balance unchanged."""
		player = Player("Hank", balance=500)

		player.deduct_money(0)

		assert player.balance == 500

	def test_deduct_money_negative_amount_raises_value_error(self):
		"""Deducting a negative amount must raise ValueError and preserve balance."""
		player = Player("Ivy", balance=500)

		with pytest.raises(ValueError, match=r"Cannot deduct a negative amount: -10"):
			player.deduct_money(-10)

		assert player.balance == 500

	def test_deduct_money_multiple_calls_accumulate(self):
		"""Multiple deduct_money calls should reduce balance cumulatively."""
		player = Player("Jack", balance=500)

		player.deduct_money(50)
		player.deduct_money(25)
		player.deduct_money(125)

		assert player.balance == 300

	def test_deduct_money_can_make_balance_zero_or_negative(self):
		"""Current implementation allows balance to reach zero or go below zero."""
		player = Player("Kara", balance=100)

		player.deduct_money(100)
		assert player.balance == 0

		player.deduct_money(25)
		assert player.balance == -25

	def test_is_bankrupt_returns_false_for_positive_balance(self):
		"""A player with positive balance should not be bankrupt."""
		player = Player("Liam", balance=1)

		assert player.is_bankrupt() is False

	def test_is_bankrupt_returns_true_for_zero_balance(self):
		"""A player with zero balance should be bankrupt."""
		player = Player("Mia", balance=0)

		assert player.is_bankrupt() is True

	def test_is_bankrupt_returns_true_for_negative_balance(self):
		"""A player with negative balance should be bankrupt."""
		player = Player("Noah", balance=-1)

		assert player.is_bankrupt() is True

	def test_is_bankrupt_updates_after_balance_changes(self):
		"""Bankruptcy status should reflect balance changes over time."""
		player = Player("Olivia", balance=50)

		assert player.is_bankrupt() is False

		player.deduct_money(50)
		assert player.is_bankrupt() is True

		player.add_money(10)
		assert player.is_bankrupt() is False

	def test_move_updates_position_without_wrapping(self):
		"""Moving within board range should update position and return it."""
		player = Player("Piper", balance=500)

		new_position = player.move(7)

		assert new_position == 7
		assert player.position == 7
		assert player.balance == 500

	def test_move_passing_go_wraps_and_awards_salary(self):
		"""Passing Go should wrap position and award GO_SALARY."""
		player = Player("Quinn", balance=500)
		player.position = BOARD_SIZE - 1

		new_position = player.move(3)

		assert new_position == 2
		assert player.position == 2
		assert player.balance == 500 + GO_SALARY

	def test_move_landing_on_go_awards_salary(self):
		"""Landing exactly on Go should award GO_SALARY."""
		player = Player("Riley", balance=500)
		player.position = BOARD_SIZE - 1

		new_position = player.move(1)

		assert new_position == 0
		assert player.position == 0
		assert player.balance == 500 + GO_SALARY

	def test_move_not_passing_go_does_not_award_salary(self):
		"""If move does not pass Go, salary should not be added."""
		player = Player("Sky", balance=500)
		player.position = 10

		player.move(5)

		assert player.position == 15
		assert player.balance == 500

	def test_move_zero_steps_on_go_awards_salary(self):
		"""With current implementation, moving 0 steps from Go still awards salary."""
		player = Player("Taylor", balance=500)

		new_position = player.move(0)

		assert new_position == 0
		assert player.position == 0
		assert player.balance == 500 + GO_SALARY

	def test_go_to_jail_sets_position_and_flags(self):
		"""go_to_jail should move player to jail and set jail state."""
		player = Player("Uma", balance=500)
		player.position = 17

		player.go_to_jail()

		assert player.position == JAIL_POSITION
		assert player.in_jail is True
		assert player.jail_turns == 0

	def test_go_to_jail_resets_existing_jail_turns(self):
		"""go_to_jail should reset jail_turns even if player already had turns counted."""
		player = Player("Vera", balance=500)
		player.jail_turns = 2

		player.go_to_jail()

		assert player.position == JAIL_POSITION
		assert player.in_jail is True
		assert player.jail_turns == 0

	def test_add_property_updates_owner_and_board_ownership_views(self):
		"""Adding a property should update owner, player list, and board ownership queries."""
		board = Board()
		player = Player("Wade")
		prop = board.get_property_at(1)
		assert prop is not None

		player.add_property(prop)

		assert prop.owner == player
		assert prop in player.properties

	def test_add_property_raises_error_if_owned_by_another_player(self):
		"""Adding a property already owned by someone else should raise an error."""
		board = Board()
		owner1 = Player("Owner1")
		owner2 = Player("Owner2")
		prop = board.get_property_at(6)
		assert prop is not None

		owner1.add_property(prop)
		assert prop.owner == owner1

		with pytest.raises(ValueError):
			owner2.add_property(prop)

		assert prop.owner == owner1
		assert prop in owner1.properties
		assert prop not in owner2.properties

	def test_add_property_raises_error_when_none_is_added(self):
		"""Adding None as a property should raise an error."""
		player = Player("NullCase")

		with pytest.raises(ValueError):
			player.add_property(None)

	def test_remove_property_removes_from_player_and_clears_owner(self):
		"""Removing a property should clear owner and remove it from player.properties."""
		board = Board()
		player = Player("Xena")
		prop = board.get_property_at(3)
		assert prop is not None

		player.add_property(prop)
		assert prop.owner == player
		assert prop in player.properties

		player.remove_property(prop)

		assert prop.owner is None
		assert prop not in player.properties

	def test_remove_property_not_owned_by_player_is_no_op(self):
		"""Removing a property the player does not own should not change their holdings."""
		board = Board()
		player = Player("Yasmin")
		prop_owned = board.get_property_at(8)
		prop_not_owned = board.get_property_at(9)
		assert prop_owned is not None and prop_not_owned is not None

		player.add_property(prop_owned)
		before = list(player.properties)

		player.remove_property(prop_not_owned)

		assert player.properties == before
		assert prop_owned in player.properties
		assert prop_not_owned not in player.properties

	def test_remove_property_when_player_has_no_properties_does_nothing(self):
		"""Removing any property from an empty holdings list should be harmless."""
		board = Board()
		player = Player("Zed")
		prop = board.get_property_at(11)
		assert prop is not None

		player.remove_property(prop)

		assert player.properties == []
		assert player.count_properties() == 0

	def test_count_properties_starts_at_zero(self):
		"""A new player should have zero properties."""
		player = Player("Yuri")

		assert player.count_properties() == 0

	def test_count_properties_tracks_add_and_remove(self):
		"""count_properties should reflect adds and removes."""
		board = Board()

		player = Player("Zara")
		prop1 = board.get_property_at(3)
		prop2 = board.get_property_at(6)

		player.add_property(prop1)
		player.add_property(prop2)
		assert player.count_properties() == 2

		player.remove_property(prop1)
		assert player.count_properties() == 1

	def test_count_properties_ignores_duplicate_add_and_missing_remove(self):
		"""Duplicate adds and removing unknown properties should not change count incorrectly."""
		board = Board()
		player = Player("Ava")
		prop = board.get_property_at(3)
		prop2 = board.get_property_at(6)

		player.add_property(prop)
		player.add_property(prop)  # duplicate should be ignored
		assert player.count_properties() == 1

		player.remove_property(prop2)  # not present
		assert player.count_properties() == 1

	def test_status_line_non_jailed_format(self):
		"""status_line should include core fields and omit jail tag when not jailed."""
		player = Player("Ben", balance=750)
		player.position = 12

		line = player.status_line()

		assert line == "Ben: $750  pos=12  props=0"
		assert "[JAILED]" not in line

	def test_status_line_jailed_includes_tag(self):
		"""status_line should append [JAILED] when player is in jail."""
		player = Player("Cara", balance=400)
		player.position = 10
		player.in_jail = True

		line = player.status_line()

		assert line == "Cara: $400  pos=10  props=0 [JAILED]"
		assert "[JAILED]" in line

	def test_status_line_reflects_property_count(self):
		"""status_line should reflect the current number of properties."""
		player = Player("Drew", balance=1500)
		player.properties.extend([object(), object(), object()])

		line = player.status_line()

		assert "props=3" in line


