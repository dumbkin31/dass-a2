from pathlib import Path
import sys

import pytest

CODE_DIR = Path(__file__).resolve().parents[1] / "code"
if str(CODE_DIR) not in sys.path:
	sys.path.insert(0, str(CODE_DIR))

from moneypoly.property import Property, PropertyGroup


class DummyPlayer:
	"""Lightweight player double used for ownership and repr checks."""

	def __init__(self, name):
		self.name = name


class TestProperty:
	"""White-box tests for Property decision paths and state transitions."""

	def test_initial_state_and_repr_unowned(self):
		"""A newly created property starts unowned and unmortgaged."""
		prop = Property("Park Place", position=37, price=350, base_rent=35)

		assert prop.name == "Park Place"
		assert prop.position == 37
		assert prop.price == 350
		assert prop.base_rent == 35
		assert prop.owner is None
		assert prop.is_mortgaged is False
		assert prop.group is None
		assert repr(prop) == "Property('Park Place', pos=37, owner='unowned')"

	def test_mortgage_value_uses_floor_division(self):
		"""Odd prices should be floored when halved for mortgage value."""
		prop = Property("Baltic Avenue", position=3, price=121, base_rent=4)

		assert prop.mortgage_value == 60

	def test_get_rent_returns_zero_when_mortgaged(self):
		"""Mortgaged properties always charge zero rent."""
		prop = Property("Ventnor Avenue", position=27, price=260, base_rent=22)
		prop.is_mortgaged = True

		assert prop.get_rent() == 0

	def test_get_rent_returns_base_when_no_group_or_not_fully_owned(self):
		"""Without qualifying group ownership, rent stays at base value."""
		prop = Property("Reading Railroad", position=5, price=200, base_rent=25)
		prop2 = Property("X Railroad", position=6, price=200, base_rent=25)
		owner = DummyPlayer("Avery")
		other = DummyPlayer("Blake")

		assert prop.get_rent() == 25

		group = PropertyGroup("Railroads", "black")
		group.add_property(prop)
		group.add_property(prop2)
		prop.owner = owner
		prop2.owner = other

		assert prop.get_rent() == 25

	def test_get_rent_doubles_when_group_reports_owned(self):
		"""Rent doubles when group membership and ownership condition is satisfied."""
		owner = DummyPlayer("Chris")
		p1 = Property("Light Blue 1", position=6, price=100, base_rent=6)
		p2 = Property("Light Blue 2", position=8, price=100, base_rent=6)
		group = PropertyGroup("Light Blue", "lightblue")
		group.add_property(p1)
		group.add_property(p2)

		p1.owner = owner
		p2.owner = owner

		assert p1.get_rent() == 12

	def test_mortgage_first_time_sets_state_and_returns_value(self):
		"""First mortgage should toggle state and pay mortgage value."""
		prop = Property("Kentucky Avenue", position=21, price=220, base_rent=18)

		payout = prop.mortgage()

		assert payout == 110
		assert prop.is_mortgaged is True

	def test_mortgage_when_already_mortgaged_returns_zero(self):
		"""Repeated mortgage attempts should no-op with zero payout."""
		prop = Property("Indiana Avenue", position=23, price=220, base_rent=18)
		prop.is_mortgaged = True

		payout = prop.mortgage()

		assert payout == 0
		assert prop.is_mortgaged is True

	def test_unmortgage_when_not_mortgaged_returns_zero(self):
		"""unmortgage should no-op if property is already active."""
		prop = Property("Illinois Avenue", position=24, price=240, base_rent=20)

		cost = prop.unmortgage()

		assert cost == 0
		assert prop.is_mortgaged is False

	def test_unmortgage_when_mortgaged_returns_cost_and_clears_flag(self):
		"""unmortgage should charge 110% and restore active state."""
		prop = Property("Boardwalk", position=39, price=401, base_rent=50)
		prop.is_mortgaged = True

		cost = prop.unmortgage()

		assert cost == int((401 // 2) * 1.1)
		assert cost == 220
		assert prop.is_mortgaged is False

	@pytest.mark.parametrize(
		"has_owner,is_mortgaged,expected",
		[
			(False, False, True),
			(True, False, False),
			(False, True, False),
			(True, True, False),
		],
	)
	def test_is_available_all_owner_mortgage_state_combinations(self, has_owner, is_mortgaged, expected):
		"""Availability depends on both ownership and mortgage flags."""
		prop = Property("States Avenue", position=13, price=140, base_rent=10)
		prop.owner = DummyPlayer("Dev") if has_owner else None
		prop.is_mortgaged = is_mortgaged

		assert prop.is_available() is expected

	def test_repr_uses_owner_name_when_owned(self):
		"""repr should include player name when property has an owner."""
		prop = Property("Tennessee Avenue", position=18, price=180, base_rent=14)
		prop.owner = DummyPlayer("Elliot")

		assert repr(prop) == "Property('Tennessee Avenue', pos=18, owner='Elliot')"


class TestPropertyGroup:
	"""White-box tests for PropertyGroup branches and aggregation logic."""

	def test_add_property_adds_once_and_backlinks_group(self):
		"""add_property should avoid duplicates and maintain group back-reference."""
		group = PropertyGroup("Orange", "orange")
		prop = Property("New York Avenue", position=19, price=200, base_rent=16)

		group.add_property(prop)
		group.add_property(prop)

		assert group.properties == [prop]
		assert prop.group == group

	def test_all_owned_by_none_player_returns_false(self):
		"""None owner check should short-circuit to False."""
		group = PropertyGroup("Red", "red")
		group.add_property(Property("Kentucky Avenue", position=21, price=220, base_rent=18))
        

		assert group.all_owned_by(None) is False

	def test_all_owned_by_returns_false_if_multiple_owners(self):
		"""Check that function returns False when multiple owners own properties of the group"""
		group = PropertyGroup("Yellow", "yellow")
		owner = DummyPlayer("Frankie")
		other = DummyPlayer("Gray")

		p1 = Property("Atlantic Avenue", position=26, price=260, base_rent=22)
		p2 = Property("Ventnor Avenue", position=27, price=260, base_rent=22)
		group.add_property(p1)
		group.add_property(p2)

		p1.owner = owner
		p2.owner = other

		assert group.all_owned_by(owner) is False
		assert group.all_owned_by(other) is False
		
	def test_all_owned_by_returns_true_if_same_owner(self):
		"""Check that function returns True when all properties share the same non-None owner."""
		group = PropertyGroup("Yellow", "yellow")
		owner = DummyPlayer("Frankie")

		p1 = Property("Atlantic Avenue", position=26, price=260, base_rent=22)
		p2 = Property("Ventnor Avenue", position=27, price=260, base_rent=22)
		group.add_property(p1)
		group.add_property(p2)

		p1.owner = owner
		p2.owner = owner

		assert group.all_owned_by(owner) is True
		assert group.all_owned_by(DummyPlayer("Harper")) is False

	def test_get_owner_counts_ignores_unowned_and_accumulates(self):
		"""Counts should include only owned properties and aggregate per owner."""
		group = PropertyGroup("Green", "green")
		p1 = Property("Pacific Avenue", position=31, price=300, base_rent=26)
		p2 = Property("North Carolina Avenue", position=32, price=300, base_rent=26)
		p3 = Property("Pennsylvania Avenue", position=34, price=320, base_rent=28)

		owner_a = DummyPlayer("Indigo")
		owner_b = DummyPlayer("Jules")

		group.add_property(p1)
		group.add_property(p2)
		group.add_property(p3)

		p1.owner = owner_a
		p2.owner = owner_a
		p3.owner = owner_b

		counts = group.get_owner_counts()

		assert counts[owner_a] == 2
		assert counts[owner_b] == 1

		p2.owner = None
		counts = group.get_owner_counts()
		assert counts[owner_a] == 1
		assert counts[owner_b] == 1

	def test_size_and_repr_reflect_group_contents(self):
		"""size and repr should report current number of grouped properties."""
		group = PropertyGroup("Railroads", "black")
		assert group.size() == 0
		assert repr(group) == "PropertyGroup('Railroads', 0 properties)"

		group.add_property(Property("Reading Railroad", position=5, price=200, base_rent=25))
		group.add_property(Property("B&O Railroad", position=15, price=200, base_rent=25))

		assert group.size() == 2
		assert repr(group) == "PropertyGroup('Railroads', 2 properties)"
