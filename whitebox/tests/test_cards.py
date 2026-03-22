from pathlib import Path
import sys

CODE_DIR = Path(__file__).resolve().parents[1] / "code"
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

from moneypoly.cards import CardDeck, CHANCE_CARDS, COMMUNITY_CHEST_CARDS

class TestCardDeck:
    def test_draw_returns_first_card_and_advances_index(self):
        deck = CardDeck(CHANCE_CARDS)
        
        first_card = deck.draw()
        
        assert first_card == CHANCE_CARDS[0]
        assert deck.index == 1

    def test_draw_returns_correct_card_sequence(self):
        deck = CardDeck(COMMUNITY_CHEST_CARDS)
        
        card1 = deck.draw()
        card2 = deck.draw()
        card3 = deck.draw()
        
        assert card1 == COMMUNITY_CHEST_CARDS[0]
        assert card2 == COMMUNITY_CHEST_CARDS[1]
        assert card3 == COMMUNITY_CHEST_CARDS[2]
        assert deck.index == 3

    def test_draw_cycles_back_to_start_after_exhaustion(self):
        small_deck = [
            {"description": "Card A", "action": "test", "value": 1},
            {"description": "Card B", "action": "test", "value": 2},
        ]
        deck = CardDeck(small_deck)
        
        card1 = deck.draw()
        card2 = deck.draw()
        card3 = deck.draw()  # Should cycle back to first
        
        assert card1 == small_deck[0]
        assert card2 == small_deck[1]
        assert card3 == small_deck[0]
        assert deck.index == 3

    def test_draw_with_single_card_loops(self):
        single_card_deck = [{"description": "Only Card", "action": "test", "value": 0}]
        deck = CardDeck(single_card_deck)
        
        card1 = deck.draw()
        card2 = deck.draw()
        card3 = deck.draw()
        
        assert card1 == single_card_deck[0]
        assert card2 == single_card_deck[0]
        assert card3 == single_card_deck[0]

    def test_draw_empty_deck_returns_none(self):
        deck = CardDeck([])
        
        card = deck.draw()
        
        assert card is None

    def test_index_advances_through_full_deck(self):
        deck = CardDeck(CHANCE_CARDS)
        deck_size = len(CHANCE_CARDS)
        
        for i in range(deck_size):
            deck.draw()
        
        assert deck.index == deck_size
        
        # Next draw should cycle
        next_card = deck.draw()
        assert next_card == CHANCE_CARDS[0]
        assert deck.index == deck_size + 1

    def test_peek_returns_correct_card_without_advancing(self):
        deck = CardDeck(CHANCE_CARDS)
        
        peeked_card = deck.peek()
        assert peeked_card == CHANCE_CARDS[0]
        assert deck.index == 0
        
        # Draw the card and peek should now show the next one
        drawn_card = deck.draw()
        assert drawn_card == peeked_card
        
        peeked_card2 = deck.peek()
        assert peeked_card2 == CHANCE_CARDS[1]
        assert deck.index == 1

    def test_peek_with_cycled_index(self):
        small_deck = [
            {"description": "Card A", "action": "test", "value": 1},
            {"description": "Card B", "action": "test", "value": 2},
        ]
        deck = CardDeck(small_deck)
        
        # Draw both cards to cycle back
        deck.draw()
        deck.draw()
        assert deck.index == 2
        
        # Peek should show the first card again (2 % 2 = 0)
        peeked = deck.peek()
        assert peeked == small_deck[0]
        assert deck.index == 2

    def test_peek_empty_deck_returns_none(self):
        deck = CardDeck([])
        
        peeked = deck.peek()
        
        assert peeked is None

    def test_reshuffle_resets_index(self):
        deck = CardDeck(COMMUNITY_CHEST_CARDS)
        
        # Draw some cards
        deck.draw()
        deck.draw()
        assert deck.index == 2
        
        # Reshuffle should reset index
        deck.reshuffle()
        assert deck.index == 0

    def test_reshuffle_shuffles_cards(self):
        small_deck = [
            {"description": "Card A", "action": "test", "value": 1},
            {"description": "Card B", "action": "test", "value": 2},
            {"description": "Card C", "action": "test", "value": 3},
        ]
        deck = CardDeck(small_deck)
        original_order = [card["description"] for card in deck.cards]
        
        # Reshuffle should shuffle the cards (not guaranteed to be different, but index resets)
        deck.draw()
        deck.reshuffle()
        
        # Index should be reset
        assert deck.index == 0
        
        # Cards should still all be there (even if order changed)
        assert len(deck.cards) == 3
        descriptions = [card["description"] for card in deck.cards]
        assert sorted(descriptions) == sorted(original_order)

    def test_cards_remaining_before_cycling(self):
        small_deck = [
            {"description": "Card A", "action": "test", "value": 1},
            {"description": "Card B", "action": "test", "value": 2},
            {"description": "Card C", "action": "test", "value": 3},
        ]
        deck = CardDeck(small_deck)
        
        assert deck.cards_remaining() == 3  # All 3 cards remain
        
        deck.draw()
        assert deck.cards_remaining() == 2  # 2 cards remain before cycling
        
        deck.draw()
        assert deck.cards_remaining() == 1  # 1 card remains
        
        deck.draw()
        assert deck.cards_remaining() == 3  # Cycled back, all 3 remain

    def test_cards_remaining_with_large_deck(self):
        deck = CardDeck(CHANCE_CARDS)
        initial_remaining = deck.cards_remaining()
        
        assert initial_remaining == len(CHANCE_CARDS)
        
        # Draw all cards
        for _ in range(len(CHANCE_CARDS)):
            deck.draw()
        
        # After cycling, all cards are available again
        assert deck.cards_remaining() == len(CHANCE_CARDS)

    def test_correct_card_retrieved_by_modulo_index(self):
        small_deck = [
            {"description": "Card 0", "action": "test", "value": 0},
            {"description": "Card 1", "action": "test", "value": 1},
            {"description": "Card 2", "action": "test", "value": 2},
        ]
        deck = CardDeck(small_deck)
        
        # Draw 5 cards and verify modulo calculation
        for i in range(5):
            card = deck.draw()
            expected_index = i % 3
            assert card == small_deck[expected_index]
        
        assert deck.index == 5