from pathlib import Path
import sys

import pytest

CODE_DIR = Path(__file__).resolve().parents[1] / "code"
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

from moneypoly.config import INCOME_TAX_AMOUNT, JAIL_FINE, LUXURY_TAX_AMOUNT
from moneypoly.game import Game, Turn


class TestTurn:
    """Branch tests for Turn helper logic."""

    def test_current_player_returns_indexed_player(self):
        turn = Turn()
        players = ["A", "B", "C"]

        turn.current_index = 1

        assert turn.current_player(players) == "B"

    def test_advance_wraps_and_increments_turn_count(self):
        turn = Turn()
        turn.current_index = 1
        turn.turn_number = 5

        turn.advance(2)

        assert turn.current_index == 0
        assert turn.turn_number == 6

    def test_normalize_index_handles_empty_players(self):
        turn = Turn()
        turn.current_index = 3

        turn.normalize_index(0)

        assert turn.current_index == 0

    def test_normalize_index_resets_out_of_bounds_index(self):
        turn = Turn()
        turn.current_index = 5

        turn.normalize_index(2)

        assert turn.current_index == 0


class TestGameUsingRealModules:
    """White-box tests using real module interactions, minimal boundary patching."""

    def test_play_turn_jailed_player_uses_real_jail_flow_and_advances(self, monkeypatch):
        game = Game(["P1", "P2"])
        player = game.current_player()
        player.in_jail = True
        player.position = 10

        # Decline card/fine so jailed turn consumes one turn and advances.
        monkeypatch.setattr("moneypoly.ui.confirm", lambda _: False)

        game.play_turn()

        assert game.turn.current_index == 1
        assert player.jail_turns == 1

    def test_play_turn_three_doubles_sends_player_to_jail(self, monkeypatch):
        game = Game(["P1", "P2"])
        player = game.current_player()

        # Keep the streak at/above 3 after roll so jail branch triggers.
        seq = iter([4, 4])
        monkeypatch.setattr("moneypoly.dice.random.randint", lambda a, b: next(seq))
        game.dice.doubles_streak = 3

        game.play_turn()

        assert player.in_jail is True
        assert game.turn.current_index == 1

    def test_play_turn_doubles_grants_extra_turn(self, monkeypatch):
        game = Game(["P1", "P2"])

        # Land on Community Chest (position 2) to avoid property input prompts.
        seq = iter([1, 1])
        monkeypatch.setattr("moneypoly.dice.random.randint", lambda a, b: next(seq))

        game.play_turn()

        assert game.turn.current_index == 0

    def test_play_turn_non_doubles_advances(self, monkeypatch):
        game = Game(["P1", "P2"])

        seq = iter([2, 3])
        monkeypatch.setattr("moneypoly.dice.random.randint", lambda a, b: next(seq))

        game.play_turn()

        assert game.turn.current_index == 1

    def test_move_and_resolve_income_tax_uses_real_board_bank_player(self):
        game = Game(["P1", "P2"])
        player = game.current_player()
        start_player = player.balance
        start_bank = game.bank.get_balance()

        game._move_and_resolve(player, 4)

        assert player.position == 4
        assert player.balance == start_player - INCOME_TAX_AMOUNT
        assert game.bank.get_balance() == start_bank + INCOME_TAX_AMOUNT

    def test_move_and_resolve_luxury_tax_uses_real_board_bank_player(self):
        game = Game(["P1", "P2"])
        player = game.current_player()
        start_player = player.balance
        start_bank = game.bank.get_balance()

        game._move_and_resolve(player, 38)

        assert player.position == 38
        assert player.balance == start_player - LUXURY_TAX_AMOUNT
        assert game.bank.get_balance() == start_bank + LUXURY_TAX_AMOUNT

    def test_move_and_resolve_go_to_jail_tile(self):
        game = Game(["P1", "P2"])
        player = game.current_player()

        game._move_and_resolve(player, 30)

        assert player.in_jail is True
        assert player.position == 10

    def test_move_and_resolve_property_tile_buy_path_uses_real_buy(self, monkeypatch):
        game = Game(["P1", "P2"])
        player = game.current_player()
        monkeypatch.setattr("builtins.input", lambda _: "b")
        prop = game.board.get_property_at(1)
        assert prop is not None

        game._move_and_resolve(player, 1)

        assert player.position == 1
        assert prop.owner == player
        assert prop in player.properties

    def test_move_and_resolve_property_tile_auction_path_uses_real_auction(self, monkeypatch):
        game = Game(["P1", "P2"])
        player = game.current_player()
        monkeypatch.setattr("builtins.input", lambda _: "a")

        # Player1 bids 100, Player2 passes.
        bids = iter([100, 0])
        monkeypatch.setattr("moneypoly.ui.safe_int_input", lambda *args, **kwargs: next(bids))

        prop = game.board.get_property_at(1)
        assert prop is not None
        game._move_and_resolve(player, 1)

        assert prop.owner == player
        assert prop in player.properties

    def test_handle_property_tile_owned_by_self_and_other(self):
        game = Game(["P1", "P2"])
        p1, p2 = game.players
        prop = game.board.properties[0]

        prop.owner = p1
        p1.add_property(prop)
        before = p1.balance
        game._handle_property_tile(p1, prop)
        assert p1.balance == before

        prop.owner = p2
        before = p1.balance
        game._handle_property_tile(p1, prop)
        assert p1.balance < before

    def test_buy_property_with_sufficient_funds_succeeds(self):
        game = Game(["P1", "P2"])
        player = game.current_player()
        prop = game.board.properties[0]
        player.balance = prop.price + 10

        result = game.buy_property(player, prop)

        assert result is True
        assert prop.owner == player
        assert prop in player.properties

    def test_buy_property_exact_price_should_succeed(self):
        """Docstring says fail only when player cannot afford; exact price is affordable."""
        game = Game(["P1", "P2"])
        player = game.current_player()
        prop = game.board.properties[0]
        player.balance = prop.price

        result = game.buy_property(player, prop)

        assert result is True

    def test_pay_rent_mortgaged_or_unowned_short_circuits(self):
        game = Game(["P1", "P2"])
        player = game.current_player()
        prop = game.board.properties[0]

        start = player.balance

        prop.is_mortgaged = True
        prop.owner = game.players[1]
        game.pay_rent(player, prop)

        prop.is_mortgaged = False
        prop.owner = None
        game.pay_rent(player, prop)

        assert player.balance == start

    def test_pay_rent_should_transfer_to_owner(self):
        """Docstring says rent is transferred to owner; owner balance should increase."""
        game = Game(["P1", "P2"])
        tenant = game.players[0]
        owner = game.players[1]
        prop = game.board.properties[0]

        prop.owner = owner
        owner_start = owner.balance
        tenant_start = tenant.balance
        rent = prop.get_rent()

        game.pay_rent(tenant, prop)

        assert tenant.balance == tenant_start - rent
        assert owner.balance == owner_start + rent

    def test_mortgage_property_owner_check_and_success(self):
        game = Game(["P1", "P2"])
        p1, p2 = game.players
        prop = game.board.properties[0]

        prop.owner = p2
        assert game.mortgage_property(p1, prop) is False

        prop.owner = p1
        p1.add_property(prop)
        assert game.mortgage_property(p1, prop) is True
        assert prop.is_mortgaged is True
        assert game.mortgage_property(p1, prop) is False

    def test_unmortgage_property_branches(self):
        game = Game(["P1", "P2"])
        p1, p2 = game.players
        prop = game.board.properties[0]

        prop.owner = p2
        assert game.unmortgage_property(p1, prop) is False

        prop.owner = p1
        p1.add_property(prop)
        assert game.unmortgage_property(p1, prop) is False

        prop.mortgage()
        p1.balance = 0
        assert game.unmortgage_property(p1, prop) is False

        if not prop.is_mortgaged:
            prop.mortgage()
        p1.balance = 10**6
        assert game.unmortgage_property(p1, prop) is True

    def test_trade_success_should_credit_seller(self):
        """Docstring says buyer pays seller cash in exchange for property."""
        game = Game(["Seller", "Buyer"])
        seller, buyer = game.players
        prop = game.board.properties[0]

        prop.owner = seller
        seller.add_property(prop)
        buyer.balance = 500
        seller_start = seller.balance
        buyer_start = buyer.balance

        result = game.trade(seller, buyer, prop, 200)

        assert result is True
        assert prop.owner == buyer
        assert buyer.balance == buyer_start - 200
        assert seller.balance == seller_start + 200

    def test_trade_fails_for_wrong_owner_or_low_buyer_balance(self):
        game = Game(["Seller", "Buyer"])
        seller, buyer = game.players
        prop = game.board.properties[0]

        prop.owner = buyer
        assert game.trade(seller, buyer, prop, 50) is False

        prop.owner = seller
        seller.add_property(prop)
        buyer.balance = 10
        assert game.trade(seller, buyer, prop, 100) is False

    def test_auction_property_no_bids_path(self, monkeypatch):
        game = Game(["A", "B"])
        prop = game.board.properties[0]
        bids = iter([0, -5])
        monkeypatch.setattr("moneypoly.ui.safe_int_input", lambda *args, **kwargs: next(bids))

        game.auction_property(prop)

        assert prop.owner is None

    def test_auction_property_bid_filters_and_winner(self, monkeypatch):
        game = Game(["A", "B", "C"])
        prop = game.board.properties[0]
        game.players[0].balance = 1000
        game.players[1].balance = 50
        game.players[2].balance = 1000

        # A valid bid, B cannot afford, C outbids and wins.
        bids = iter([100, 500, 120])
        monkeypatch.setattr("moneypoly.ui.safe_int_input", lambda *args, **kwargs: next(bids))

        game.auction_property(prop)

        assert prop.owner == game.players[2]
        assert prop in game.players[2].properties

    def test_handle_jail_turn_use_card_branch(self, monkeypatch):
        game = Game(["P1", "P2"])
        player = game.current_player()
        player.in_jail = True
        player.position = 10
        player.jail_turns = 1
        player.get_out_of_jail_cards = 1

        monkeypatch.setattr("moneypoly.ui.confirm", lambda _: True)
        seq = iter([5, 5])
        monkeypatch.setattr("moneypoly.dice.random.randint", lambda a, b: next(seq))

        game._handle_jail_turn(player)

        assert player.in_jail is False
        assert player.jail_turns == 0
        assert player.get_out_of_jail_cards == 0

    def test_handle_jail_turn_optional_fine_should_deduct_player(self, monkeypatch):
        """Docstring says player can pay a fine; player balance should decrease by fine."""
        game = Game(["P1", "P2"])
        player = game.current_player()
        player.in_jail = True
        player.position = 10
        player.get_out_of_jail_cards = 0
        start_balance = player.balance

        monkeypatch.setattr("moneypoly.ui.confirm", lambda _: True)
        seq = iter([5, 5])
        monkeypatch.setattr("moneypoly.dice.random.randint", lambda a, b: next(seq))

        game._handle_jail_turn(player)

        assert player.balance == start_balance - JAIL_FINE

    def test_handle_jail_turn_no_action_and_mandatory_release(self, monkeypatch):
        game = Game(["P1", "P2"])
        player = game.current_player()
        player.in_jail = True
        player.position = 10
        player.jail_turns = 2
        player.get_out_of_jail_cards = 0

        answers = iter([False, False])
        monkeypatch.setattr("moneypoly.ui.confirm", lambda _: next(answers))
        seq = iter([5, 5])
        monkeypatch.setattr("moneypoly.dice.random.randint", lambda a, b: next(seq))

        game._handle_jail_turn(player)

        assert player.in_jail is False
        assert player.jail_turns == 0

    def test_apply_card_all_actions_real(self):
        game = Game(["A", "B", "C"])
        player = game.players[0]

        game._apply_card(player, None)

        start = player.balance
        game._apply_card(player, {"description": "collect", "action": "collect", "value": 50})
        assert player.balance == start + 50

        start = player.balance
        game._apply_card(player, {"description": "pay", "action": "pay", "value": 15})
        assert player.balance == start - 15

        game._apply_card(player, {"description": "jail", "action": "jail", "value": 0})
        assert player.in_jail is True

        player.in_jail = False
        cards_before = player.get_out_of_jail_cards
        game._apply_card(player, {"description": "free", "action": "jail_free", "value": 0})
        assert player.get_out_of_jail_cards == cards_before + 1

        player.position = 39
        game._apply_card(player, {"description": "go", "action": "move_to", "value": 0})
        assert player.position == 0

        player.balance = 0
        game.players[1].balance = 100
        game.players[2].balance = 0
        game._apply_card(player, {"description": "birthday", "action": "birthday", "value": 10})
        assert player.balance == 10

        player.balance = 0
        game.players[1].balance = 100
        game.players[2].balance = 100
        game._apply_card(player, {"description": "collect all", "action": "collect_from_all", "value": 25})
        assert player.balance == 50

    def test_check_bankruptcy_removes_player_and_releases_properties(self):
        game = Game(["A", "B"])
        player = game.players[0]
        player.balance = 0
        prop = game.board.properties[0]
        prop.owner = player
        prop.is_mortgaged = True
        player.properties.append(prop)

        game._check_bankruptcy(player)

        assert player not in game.players
        assert prop.owner is None
        assert prop.is_mortgaged is False
        assert player.properties == []

    def test_find_winner_should_return_highest_net_worth(self):
        """Docstring says winner has highest net worth."""
        game = Game(["A", "B", "C"])
        game.players[0].balance = 100
        game.players[1].balance = 200
        game.players[2].balance = 300

        winner = game.find_winner()

        assert winner == game.players[2]
