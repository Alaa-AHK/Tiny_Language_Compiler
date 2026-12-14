"""
===================================================================================
FILE: main.py
ASSIGNED TO: Subteam 3 (Integration, QA & Build - 1 Member)
===================================================================================

[OBJECTIVE]
Application entry point and execution mode dispatcher (CLI only).

[RULES & SPECIFICATIONS]
1. Mode Dispatching Rules:
   - CLI Mode: If provided with `-i <input_file>` and `-o <output_file>`,
     run headless scanning and generate the output file.
   - Test Mode: If passed `--test`, execute the automated test suite.
   - Default Mode: If launched with no arguments, print usage help and exit
     with a non-zero status.

2. Exit Rules:
   - Return status 0 on clean execution.
   - Return non-zero on file or scanning errors.
===================================================================================
"""

import sys
import argparse
import unittest
from pathlib import Path
from src.utils.helpers import print_banner, format_lexical_error
from src.io.file_handler import process_file
from src.scanner.tokens import TokenType



from src.io.token_loader import load_tokens_from_text, scan_tiny_source
from src.parser.ast_nodes import ParserError
from src.parser.expressions import format_tree_text
from src.parser.parser import Parser

SAMPLES = {
    "Factorial (Figure 3.9) - should be ACCEPTED": """
{ Sample program in TINY language - computes factorial }
read x;
if 0 < x then
  fact := 1;
  repeat
    fact := fact * x;
    x := x - 1
  until x = 0;
  write fact
end
""",
    "Precedence 1 + 2 * 3 - should be ACCEPTED": "write 1 + 2 * 3",
    "Left-assoc 10 - 3 - 2 - should be ACCEPTED": "write 10 - 3 - 2",
    "Parentheses (1 + 2) * 3 - should be ACCEPTED": "write (1 + 2) * 3",
    "Missing 'end' - should be REJECTED": "if x then write x",
    "Missing ';' - should be REJECTED": "read x write x",
    "Unmatched '(' - should be REJECTED": "write (1 + 2",
}


def run(title: str, tokens) -> None:
    print("=" * 60)
    print(title)
    print("-" * 60)
    try:
        tree = Parser(tokens).parse()
    except ParserError as error:
        print("REJECTED:", error)
    else:
        print("ACCEPTED")
        print(format_tree_text(tree))
    print()



def run_tests() -> int:
    """Executes the automated test suite."""
    print_banner(mode="TEST SUITE")
    loader = unittest.TestLoader()
    suite = loader.discover("tests")
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    return 0 if result.wasSuccessful() else 1


def run_cli(input_path: str, output_path: str) -> int:
    """Runs headless scanning and outputs tokens to the specified file."""
    print_banner(mode="CLI")
    print(f"Reading input file:  '{input_path}'")
    print(f"Destination output: '{output_path}'")

    try:
        tokens = process_file(input_path, output_path)
        errors = [t for t in tokens if t.type == TokenType.ERROR]

        print(f"\n[+] Scan completed: {len(tokens)} tokens scanned.")
        if errors:
            print(f"[!] Warning: {len(errors)} lexical error(s) detected:")
            for err in errors:
                print("    " + format_lexical_error(err.line, err.column, "Unrecognized symbol", err.value))
            print(f"[+] Output written with flagged errors to: '{output_path}'")
            return 1
        else:
            print(f"[+] Success: No lexical errors detected.")
            print(f"[+] Output written to: '{output_path}'")
            return 0
    except Exception as ex:
        print(f"\n[-] Error: {ex}", file=sys.stderr)
        return 2

def scan_existing_files() -> None:
    """Scans every .tiny file in the 'samples' folder and next to the program."""
    files = sorted(set(Path("samples").glob("*.tiny")) | set(Path(".").glob("*.tiny")))
    if not files:
        print("No .tiny files found in the 'samples' folder or next to the program.")
        return
    for f in files:
        out = f.with_name(f.stem + "_tokens.txt")
        run_cli(str(f), str(out))
        print()


def interactive_menu(parser) -> int:
    while True:
        print("\n1) Scan the sample files already present")
        print("2) Scan another file (you type the names)")
        print("3) Parse the built-in samples (syntax trees)")
        print("4) Show help")
        print("5) Exit")
        try:
            choice = input("Choose 1-4: ").strip()
        except EOFError:
            return 1
        if choice == "1":
            scan_existing_files()
        elif choice == "2":
            in_path = input("Input file: ").strip().strip('"')
            out_path = input("Output file: ").strip().strip('"')
            if in_path and not out_path:
                out_path = Path(in_path).stem + "_tokens.txt"
            if in_path and out_path:
                run_cli(in_path, out_path)
            else:
                print("Input sample required.")
        elif choice == "3":
            for title, source in SAMPLES.items():
                run(title, scan_tiny_source(source))        
        elif choice == "4":
            parser.print_help()
        elif choice == "5":
            return 0
        else:
            print("Please enter 1, 2, 3, 4 or 5.")

def main() -> int:
    parser = argparse.ArgumentParser(
        description="TINY Language Lexical Analyzer (Scanner)"
    )
    parser.add_argument(
        "-i", "--input",
        help="Path to input TINY source file (.tiny or .txt)"
    )
    parser.add_argument(
        "-o", "--output",
        help="Path to output file for tokens list"
    )
    # parser.add_argument(
    #     "--test",
    #     action="store_true",
    #     help="Run automated test suite"
    # )
    parser.add_argument("--demo", action="store_true",
                        help="Parse the built-in samples and print their syntax trees")
    parser.add_argument("--gui", action="store_true",
                        help="Launch the Desktop GUI (default when no arguments are passed)")
    parser.add_argument("--cli", action="store_true",
                        help="Launch the interactive terminal menu")

    args = parser.parse_args()          # must come first

    if args.demo:
        for title, source in SAMPLES.items():
            run(title, scan_tiny_source(source))
        return 0

    if args.cli:
        return interactive_menu(parser)

    # if args.test:
    #     return run_tests()

    if args.input and args.output:
        return run_cli(args.input, args.output)

    # Default mode (no arguments or --gui): launch the Desktop GUI
    from src.gui.app import launch_gui
    launch_gui()
    return 0



if __name__ == "__main__":
    sys.exit(main())

