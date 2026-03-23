"""
This is the main entry point for the Moneypoly game.

It defines and calls function:
- `get_player_names()`: Prompts the user to enter player names and returns a list of names.
- `main()`: Orchestrates the game setup and execution, handling user input and exceptions.
"""

from moneypoly.game import Game


def get_player_names():
    """Prompt the user to enter player names and return a list of names."""
    print("Enter player names separated by commas (minimum 2 players):")
    raw = input("> ").strip()
    names = [n.strip() for n in raw.split(",") if n.strip()]
    return names


def main():
    """Main function to set up and run the Moneypoly game."""
    try:
        names = get_player_names()
        game = Game(names)
        game.run()
    except KeyboardInterrupt:
        print("\n\n  Game interrupted. Goodbye!")
    except ValueError as exc:
        print(f"Setup error: {exc}")


if __name__ == "__main__":
    main()
