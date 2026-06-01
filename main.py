from __future__ import annotations

from dotenv import load_dotenv

from src.cli.commands import app


def main() -> None:
    load_dotenv()
    app()


if __name__ == "__main__":
    main()

