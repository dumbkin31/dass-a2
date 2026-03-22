from pathlib import Path
import sys
import pytest

CODE_DIR = Path(__file__).resolve().parents[1] / "code"
if str(CODE_DIR) not in sys.path:
	sys.path.insert(0, str(CODE_DIR))

from moneypoly.player import Player
from moneypoly.config import STARTING_BALANCE, BOARD_SIZE, GO_SALARY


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
