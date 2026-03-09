#!/usr/bin/env python3

from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:
    pass

from medvoice.cli import main

if __name__ == "__main__":
    main()
