from pathlib import Path
import sys

CODE_DIR = Path(__file__).resolve().parents[1] / "code"
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

from moneypoly.dice import Dice


class TestDice:
    def test_reset(self):
        dice = Dice()

        # Put object into a non-default state
        dice.die1 = 4
        dice.die2 = 2
        dice.doubles_streak = 3

        dice.reset()

        assert dice.die1 == 0
        assert dice.die2 == 0
        assert dice.doubles_streak == 0

    
    def test_is_doubles_true_normal_case(self):
        dice = Dice()
        dice.die1 = 4
        dice.die2 = 4
        assert dice.is_doubles() is True


    def test_is_doubles_false_normal_case(self):
        dice = Dice()
        dice.die1 = 2
        dice.die2 = 5
        assert dice.is_doubles() is False


    def test_is_doubles_boundary_min_face(self):
        dice = Dice()
        dice.die1 = 1
        dice.die2 = 1
        assert dice.is_doubles() is True


    def test_is_doubles_boundary_max_face(self):
        dice = Dice()
        dice.die1 = 6
        dice.die2 = 6
        assert dice.is_doubles() is True


    def test_total_normal_case(self):
        dice = Dice()
        dice.die1 = 3
        dice.die2 = 5
        assert dice.total() == 8


    def test_total_boundary_min_sum(self):
        dice = Dice()
        dice.die1 = 1
        dice.die2 = 1
        assert dice.total() == 2


    def test_total_boundary_max_sum(self):
        dice = Dice()
        dice.die1 = 6
        dice.die2 = 6
        assert dice.total() == 12


    def test_total_boundary_mixed_extremes(self):
        dice = Dice()
        dice.die1 = 1
        dice.die2 = 6
        assert dice.total() == 7

    def test_roll_uses_1_to_6_inclusive_for_both_dice(self, monkeypatch):
        calls = []

        def fake_randint(a, b):
            calls.append((a, b))
            return 3

        monkeypatch.setattr("moneypoly.dice.random.randint", fake_randint)

        dice = Dice()
        dice.roll()

        # Called once per die, and both calls must be inclusive 1..6
        assert calls == [(1, 6), (1, 6)]


    def test_roll_allows_face_value_6(self, monkeypatch):
        # If 6 is excluded in randint bounds, this test should fail.
        values = iter([6, 6])
        monkeypatch.setattr("moneypoly.dice.random.randint", lambda a, b: next(values))

        dice = Dice()
        total = dice.roll()

        assert dice.die1 == 6
        assert dice.die2 == 6
        assert total == 12


    def test_roll_increments_doubles_streak_on_double(self, monkeypatch):
        values = iter([4, 4])
        monkeypatch.setattr("moneypoly.dice.random.randint", lambda a, b: next(values))

        dice = Dice()
        dice.doubles_streak = 2

        dice.roll()

        assert dice.doubles_streak == 3


    def test_roll_resets_doubles_streak_on_non_double(self, monkeypatch):
        values = iter([2, 5])
        monkeypatch.setattr("moneypoly.dice.random.randint", lambda a, b: next(values))

        dice = Dice()
        dice.doubles_streak = 3

        dice.roll()

        assert dice.doubles_streak == 0

    def test_describe_includes_doubles_tag_when_doubles(self):
        dice = Dice()
        dice.die1 = 4
        dice.die2 = 4

        assert dice.describe() == "4 + 4 = 8 (DOUBLES)"


    def test_describe_omits_doubles_tag_when_not_doubles(self):
        dice = Dice()
        dice.die1 = 2
        dice.die2 = 5

        assert dice.describe() == "2 + 5 = 7"


    def test_describe_boundary_min_faces(self):
        dice = Dice()
        dice.die1 = 1
        dice.die2 = 1

        assert dice.describe() == "1 + 1 = 2 (DOUBLES)"


    def test_describe_boundary_max_faces(self):
        dice = Dice()
        dice.die1 = 6
        dice.die2 = 6

        assert dice.describe() == "6 + 6 = 12 (DOUBLES)"

    