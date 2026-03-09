"""CLI for MedVoice Q&A."""

import argparse
from pathlib import Path

from .query_engine import answer_question


def main() -> None:
    parser = argparse.ArgumentParser(
        description="MedVoice: Ask questions about your medical/territory and RX data."
    )
    parser.add_argument(
        "question",
        nargs="?",
        help="Natural language question about the data (e.g. 'Total prescriptions in 2024')",
    )
    parser.add_argument(
        "-d",
        "--data-dir",
        type=Path,
        default=None,
        help="Path to folder containing CSV files (default: project data/)",
    )
    parser.add_argument(
        "-i",
        "--interactive",
        action="store_true",
        help="Run in interactive mode: type questions until you type 'quit' or 'exit'",
    )
    parser.add_argument(
        "--web",
        action="store_true",
        help="Start the web UI (Flask server)",
    )
    args = parser.parse_args()

    if args.web:
        from app import app
        print("MedVoice web UI: http://127.0.0.1:5000")
        app.run(host="127.0.0.1", port=5000, debug=True)
        return

    data_dir = str(args.data_dir) if args.data_dir else None

    if args.interactive:
        print("MedVoice — Ask questions about your data. Type 'quit' or 'exit' to stop.\n")
        while True:
            try:
                q = input("You: ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if not q:
                continue
            if q.lower() in ("quit", "exit", "q"):
                break
            print("Answer:", answer_question(q, data_dir=data_dir), "\n")
        return

    if not args.question:
        parser.print_help()
        print("\nExample: python -m medvoice \"How many GAZYVA prescriptions in Q4 2024?\"")
        return

    print(answer_question(args.question, data_dir=data_dir))


if __name__ == "__main__":
    main()
