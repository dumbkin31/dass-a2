from pathlib import Path
import sys

import pytest

CODE_DIR = Path(__file__).resolve().parents[1] / "code"
if str(CODE_DIR) not in sys.path:
	sys.path.insert(0, str(CODE_DIR))

from moneypoly.bank import Bank
from moneypoly.config import BANK_STARTING_FUNDS


class DummyPlayer:
	"""Simple test double for Bank.give_loan interactions."""

	def __init__(self, name):
		self.name = name
		self.received = []

	def add_money(self, amount):
		self.received.append(amount)


class TestBank:
	"""White-box tests for branch and state coverage in Bank."""

	def test_bank_initial_state(self):
		"""A new bank starts with configured funds and no history."""
		bank = Bank()

		assert bank.get_balance() == BANK_STARTING_FUNDS
		assert bank.loan_count() == 0
		assert bank.total_loans_issued() == 0
		assert repr(bank) == f"Bank(funds={BANK_STARTING_FUNDS})"

	@pytest.mark.parametrize("amount", [250, 0, -50])
	def test_collect_updates_funds_and_collected_for_any_amount(self, amount):
		"""Current implementation applies collect() to positive, zero, and negative amounts."""
		bank = Bank()
		start_balance = bank.get_balance()

		bank.collect(amount)

		assert bank.get_balance() == start_balance + amount
		assert bank._total_collected == amount

	@pytest.mark.parametrize("amount", [0, -10])
	def test_pay_out_non_positive_returns_zero_and_preserves_funds(self, amount):
		"""pay_out should short-circuit for non-positive values."""
		bank = Bank()
		start_balance = bank.get_balance()

		paid = bank.pay_out(amount)

		assert paid == 0
		assert bank.get_balance() == start_balance

	def test_pay_out_positive_with_sufficient_funds_deducts_balance(self):
		"""A valid payout deducts from reserves and returns the paid amount."""
		bank = Bank()
		start_balance = bank.get_balance()

		paid = bank.pay_out(500)

		assert paid == 500
		assert bank.get_balance() == start_balance - 500

	def test_pay_out_equal_to_balance_drains_bank_to_zero(self):
		"""Edge case: paying exactly current funds should leave zero reserves."""
		bank = Bank()
		all_funds = bank.get_balance()

		paid = bank.pay_out(all_funds)

		assert paid == all_funds
		assert bank.get_balance() == 0

	def test_pay_out_insufficient_funds_raises_and_keeps_balance(self):
		"""Insufficient reserves must raise ValueError and not mutate state."""
		bank = Bank()
		start_balance = bank.get_balance()

		with pytest.raises(ValueError, match=r"Bank cannot pay \$\d+; only \$\d+ available\."):
			bank.pay_out(start_balance + 1)

		assert bank.get_balance() == start_balance

	@pytest.mark.parametrize("amount", [0, -200])
	def test_give_loan_non_positive_does_nothing(self, amount, capsys):
		"""Loans with non-positive values should not affect player or bank records."""
		bank = Bank()
		player = DummyPlayer("Casey")
		start_balance = bank.get_balance()

		bank.give_loan(player, amount)

		captured = capsys.readouterr()
		assert player.received == []
		assert bank.loan_count() == 0
		assert bank.total_loans_issued() == 0
		assert bank.get_balance() == start_balance
		assert captured.out == ""

	def test_give_loan_positive_updates_player_and_loan_history(self, capsys):
		"""Positive loan should credit player, record the loan, and emit a message."""
		bank = Bank()
		player = DummyPlayer("Alex")
		start_balance = bank.get_balance()

		bank.give_loan(player, 300)

		captured = capsys.readouterr()
		assert player.received == [300]
		assert bank.loan_count() == 1
		assert bank.total_loans_issued() == 300
		assert bank.get_balance() == start_balance - 300
		assert "Bank issued a $300 emergency loan to Alex." in captured.out

	def test_loan_aggregates_track_multiple_and_large_loans(self):
		"""Loan counters should scale with repeated and large-value loans."""
		bank = Bank()
		player = DummyPlayer("Blair")
		large_amount = 10**7

		bank.give_loan(player, 100)
		bank.give_loan(player, 250)
		bank.give_loan(player, large_amount)

		assert player.received == [100, 250, large_amount]
		assert bank.loan_count() == 3
		assert bank.total_loans_issued() == 350 + large_amount

	def test_summary_reflects_current_internal_state(self, capsys):
		"""summary() should print reserves, total collected, and loan totals."""
		bank = Bank()
		player = DummyPlayer("Drew")
		start_balance = bank.get_balance()

		bank.collect(1234)
		start_balance += 1234
		bank.pay_out(234)
		start_balance -= 234
		bank.give_loan(player, 100)
		start_balance -= 100

		capsys.readouterr()  # clear prior output from give_loan message
		bank.summary()
		printed = capsys.readouterr().out

		assert f"Bank reserves  : ${start_balance:,}" in printed
		assert "Total collected: $1,234" in printed
		assert "Loans issued   : 1 ($100)" in printed
