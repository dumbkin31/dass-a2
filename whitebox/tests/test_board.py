from pathlib import Path
import sys
import pytest

CODE_DIR = Path(__file__).resolve().parents[1] / "code"
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

from moneypoly.board import Board, SPECIAL_TILES
from moneypoly.config import FREE_PARKING_POSITION, INCOME_TAX_POSITION
from moneypoly.player import Player


@pytest.fixture(scope="class")
def readonly_board():
    """Shared board for read-only tests."""
    return Board()


@pytest.fixture
def fresh_board():
    """Fresh board for tests that mutate board state."""
    return Board()


class TestBoard:
    """Test cases for Board class."""

    def test_get_property_at_position_1_mediterranean_avenue(self, readonly_board):
        """Test retrieving property at position 1 (Mediterranean Avenue)."""
        prop = readonly_board.get_property_at(1)
        
        assert prop is not None
        assert prop.name == "Mediterranean Avenue"
        assert prop.position == 1

    def test_get_property_at_position_39_boardwalk_boundary(self, readonly_board):
        """Test retrieving property at position 39 (Boardwalk) - upper boundary."""
        prop = readonly_board.get_property_at(39)
        
        assert prop is not None
        assert prop.name == "Boardwalk"
        assert prop.position == 39

    def test_get_property_at_position_0_go_returns_none(self, readonly_board):
        """Test that position 0 (Go) returns None - special tile, not a property."""
        prop = readonly_board.get_property_at(0)
        
        assert prop is None

    def test_get_property_at_position_10_jail_returns_none(self, readonly_board):
        """Test that position 10 (Jail) returns None - special tile."""
        prop = readonly_board.get_property_at(10)
        
        assert prop is None

    def test_get_property_at_position_20_go_to_jail_returns_none(self, readonly_board):
        """Test that position 20 (Go to Jail) returns None - special tile."""
        prop = readonly_board.get_property_at(20)
        
        assert prop is None

    def test_get_property_at_position_40_out_of_bounds(self, readonly_board):
        """Test that position 40 (out of bounds) returns None."""
        prop = readonly_board.get_property_at(40)
        
        assert prop is None

    def test_get_property_at_position_negative_1_out_of_bounds(self, readonly_board):
        """Test that position -1 (out of bounds) returns None."""
        prop = readonly_board.get_property_at(-1)
        
        assert prop is None

    def test_get_property_at_all_22_properties_exist(self, readonly_board):
        """Test that all 22 properties are retrievable by position."""
        expected_positions = [1, 3, 6, 8, 9, 11, 13, 14, 16, 18, 19, 21, 23, 24, 26, 27, 29, 31, 32, 34, 37, 39]
        
        for pos in expected_positions:
            prop = readonly_board.get_property_at(pos)
            assert prop is not None, f"Property at position {pos} should not be None"
            assert prop.position == pos, f"Property position mismatch at {pos}"

    def test_get_property_at_blank_positions_return_none(self, readonly_board):
        """Test that blank positions (non-special, non-property) return None."""
        blank_positions = [4, 12, 30, 38]  # Sample of blank positions
        
        for pos in blank_positions:
            prop = readonly_board.get_property_at(pos)
            assert prop is None, f"Position {pos} should return None"

    def test_get_property_at_returns_same_object_on_multiple_calls(self, readonly_board):
        """Test that multiple calls for same position return the same object."""
        prop1 = readonly_board.get_property_at(1)
        prop2 = readonly_board.get_property_at(1)
        
        assert prop1 is prop2  # Same object reference

    def test_get_tile_type_go_at_position_0(self, readonly_board):
        """Test that position 0 returns 'go'."""
        assert readonly_board.get_tile_type(0) == "go"

    def test_get_tile_type_all_special_tiles(self, readonly_board):
        """Test all special tile types return correct values."""
        for pos, expected_type in SPECIAL_TILES.items():
            tile_type = readonly_board.get_tile_type(pos)
            assert tile_type == expected_type, f"Position {pos} should be '{expected_type}', got '{tile_type}'"

    def test_get_tile_type_free_parking_and_income_tax(self, readonly_board):
        """Test free parking and income tax special tiles."""
        free_parking_type = readonly_board.get_tile_type(FREE_PARKING_POSITION)
        income_tax_type = readonly_board.get_tile_type(INCOME_TAX_POSITION)
        
        assert free_parking_type == "free_parking"
        assert isinstance(free_parking_type, str)
        
        assert income_tax_type == "income_tax"
        assert isinstance(income_tax_type, str)

    def test_get_tile_type_property_positions(self, readonly_board):
        """Test that property positions return 'property'."""
        property_positions = [1, 3, 6, 8, 9, 11, 13, 14, 16, 18, 19, 21, 23, 24, 26, 27, 29, 31, 32, 34, 37, 39]
        
        for pos in property_positions:
            tile_type = readonly_board.get_tile_type(pos)
            assert tile_type == "property", f"Position {pos} should be 'property', got '{tile_type}'"

    def test_get_tile_type_blank_positions(self, readonly_board):
        """Test that blank positions return 'blank'."""
        property_positions = {1, 3, 6, 8, 9, 11, 13, 14, 16, 18, 19, 21, 23, 24, 26, 27, 29, 31, 32, 34, 37, 39}
        blank_positions = [
            pos for pos in range(40)
            if pos not in SPECIAL_TILES and pos not in property_positions
        ]
        assert blank_positions, "Expected at least one blank position on the board"
        
        for pos in blank_positions:
            tile_type = readonly_board.get_tile_type(pos)
            assert tile_type == "blank", f"Position {pos} should be 'blank', got '{tile_type}'"

    def test_get_tile_type_out_of_bounds_returns_blank(self, readonly_board):
        """Test that out of bounds positions return 'blank'."""
        assert readonly_board.get_tile_type(-1) == "blank"
        assert readonly_board.get_tile_type(40) == "blank"

    def test_is_purchasable_non_property_positions_return_false(self, readonly_board):
        """Non-property tiles should never be purchasable."""
        for pos in SPECIAL_TILES:
            assert readonly_board.is_purchasable(pos) is False

        for pos in [12, 30, -1, 40]:
            assert readonly_board.is_purchasable(pos) is False

    def test_is_purchasable_unowned_non_mortgaged_property_returns_true(self, readonly_board):
        """An unowned and unmortgaged property should be purchasable."""
        assert readonly_board.is_purchasable(1) is True
        assert readonly_board.is_purchasable(39) is True

    def test_is_purchasable_owned_non_mortgaged_property_returns_false(self, fresh_board):
        """A property with an owner should not be purchasable."""
        prop = fresh_board.get_property_at(1)
        assert prop is not None

        prop.owner = object()

        assert fresh_board.is_purchasable(1) is False

    def test_is_purchasable_mortgaged_property_returns_false(self, fresh_board):
        """A mortgaged property should not be purchasable."""
        prop = fresh_board.get_property_at(3)
        assert prop is not None

        prop.is_mortgaged = True

        assert fresh_board.is_purchasable(3) is False

    def test_is_special_tile_returns_true_for_all_special_positions(self, readonly_board):
        """All keys in SPECIAL_TILES should be recognized as special tiles."""
        for pos in SPECIAL_TILES:
            assert readonly_board.is_special_tile(pos) is True

    def test_is_special_tile_returns_false_for_non_special_positions(self, readonly_board):
        """Property, blank, and out-of-range positions should not be special tiles."""
        for pos in [1, 39, 12, 28, -1, 40]:
            assert readonly_board.is_special_tile(pos) is False

    def test_properties_owned_by_returns_empty_when_player_owns_nothing(self, fresh_board):
        """If a player owns no properties, the result should be an empty list."""
        player = Player("Alice")

        owned = fresh_board.properties_owned_by(player)

        assert owned == []

    def test_properties_owned_by_returns_only_matching_player_properties(self, fresh_board):
        """With two players owning properties, only requested player's tiles are returned."""
        player1 = Player("Alice")
        player2 = Player("Bob")

        p1_a = fresh_board.get_property_at(1)
        p1_b = fresh_board.get_property_at(3)
        p2_a = fresh_board.get_property_at(39)
        assert p1_a is not None and p1_b is not None and p2_a is not None

        p1_a.owner = player1
        p1_b.owner = player1
        p2_a.owner = player2

        owned_by_player1 = fresh_board.properties_owned_by(player1)
        owned_by_player2 = fresh_board.properties_owned_by(player2)

        assert owned_by_player1 == [p1_a, p1_b]
        assert owned_by_player2 == [p2_a]
        assert p2_a not in owned_by_player1
        assert p1_a not in owned_by_player2

    def test_properties_owned_by_ignores_unowned_properties(self, fresh_board):
        """Unowned properties must not appear in a player's owned list."""
        player = Player("Charlie")

        owned_prop = fresh_board.get_property_at(21)
        unowned_prop = fresh_board.get_property_at(23)
        assert owned_prop is not None and unowned_prop is not None

        owned_prop.owner = player

        owned = fresh_board.properties_owned_by(player)

        assert owned_prop in owned
        assert unowned_prop not in owned

    def test_properties_owned_by_uses_player_identity_not_name(self, fresh_board):
        """Different Player objects with the same name should be treated as different owners."""
        owner = Player("Dana")
        same_name_different_object = Player("Dana")

        prop = fresh_board.get_property_at(24)
        assert prop is not None
        prop.owner = owner

        assert fresh_board.properties_owned_by(owner) == [prop]
        assert fresh_board.properties_owned_by(same_name_different_object) == []

    def test_unowned_properties_initially_returns_all_properties(self, fresh_board):
        """At board creation, every property should be unowned."""
        unowned = fresh_board.unowned_properties()

        assert len(unowned) == len(fresh_board.properties) == 22
        assert set(unowned) == set(fresh_board.properties)

    def test_unowned_properties_excludes_owned_properties(self, fresh_board):
        """Owned properties should be excluded from the unowned list."""
        owner = Player("Evan")
        owned_a = fresh_board.get_property_at(1)
        owned_b = fresh_board.get_property_at(39)
        assert owned_a is not None and owned_b is not None

        owned_a.owner = owner
        owned_b.owner = owner

        unowned = fresh_board.unowned_properties()

        assert len(unowned) == 20
        assert owned_a not in unowned
        assert owned_b not in unowned

    def test_unowned_properties_empty_when_all_properties_owned(self, fresh_board):
        """When all properties have owners, unowned_properties should be empty."""
        owner = Player("FullOwner")
        for prop in fresh_board.properties:
            prop.owner = owner

        assert fresh_board.unowned_properties() == []

    def test_unowned_properties_treats_mortgaged_owned_as_owned(self, fresh_board):
        """Mortgaged properties with an owner should not be listed as unowned."""
        owner = Player("MortgageOwner")
        prop = fresh_board.get_property_at(3)
        assert prop is not None

        prop.owner = owner
        prop.is_mortgaged = True

        unowned = fresh_board.unowned_properties()

        assert prop not in unowned