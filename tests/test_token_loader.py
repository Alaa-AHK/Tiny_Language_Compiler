import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from src.scanner.tokens import TokenType, Token
from src.io.token_loader import (
    TokenInputError,
    load_tokens_from_text,
    load_tokens_from_file,
    scan_tiny_source,
)


class TestTokenLoader(unittest.TestCase):
    def test_valid_token_list(self):
        text = "x,IDENTIFIER\n:=,ASSIGN\n5,NUMBER"
        tokens = load_tokens_from_text(text)
        expected = [
            Token(TokenType.IDENTIFIER, "x", 1, 1),
            Token(TokenType.ASSIGN, ":=", 2, 1),
            Token(TokenType.NUMBER, "5", 3, 1),
            Token(TokenType.ENDFILE, "", 4, 1),
        ]
        self.assertEqual(tokens, expected)

    def test_whitespace_and_blank_lines(self):
        text = "  x , IDENTIFIER  \n\n 5 , NUMBER "
        tokens = load_tokens_from_text(text)
        self.assertEqual(tokens[0].value, "x")
        self.assertEqual(tokens[1].value, "5")
        self.assertEqual(tokens[-1].type, TokenType.ENDFILE)

    def test_empty_input(self):
        with self.assertRaises(TokenInputError):
            load_tokens_from_text("")

    def test_whitespace_only(self):
        with self.assertRaises(TokenInputError):
            load_tokens_from_text("   \n\t")

    def test_missing_comma(self):
        with self.assertRaises(TokenInputError):
            load_tokens_from_text("x IDENTIFIER")

    def test_extra_comma(self):
        with self.assertRaises(TokenInputError):
            load_tokens_from_text("x,IDENTIFIER,extra")

    def test_missing_value(self):
        with self.assertRaises(TokenInputError):
            load_tokens_from_text(",IDENTIFIER")

    def test_missing_type(self):
        with self.assertRaises(TokenInputError):
            load_tokens_from_text("x,")

    def test_unknown_token_type(self):
        with self.assertRaises(TokenInputError):
            load_tokens_from_text("x,VARIABLE")

    def test_strict_uppercase(self):
        with self.assertRaises(TokenInputError):
            load_tokens_from_text("x,Identifier")

    def test_non_strict_uppercase(self):
        tokens = load_tokens_from_text(
            "x,Identifier",
            strict_uppercase=False
        )
        self.assertEqual(tokens[0].type, TokenType.IDENTIFIER)

    def test_invalid_control_tokens(self):
        for text in ["@,ERROR", "end,ENDFILE"]:
            with self.subTest(text=text):
                with self.assertRaises(TokenInputError):
                    load_tokens_from_text(text)

    def test_valid_token_file(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "tokens.txt"
            path.write_text("x,IDENTIFIER\n:=,ASSIGN\n5,NUMBER",
                            encoding="utf-8")
            tokens = load_tokens_from_file(str(path))
            self.assertEqual(len(tokens), 4)
            self.assertEqual(tokens[-1].type, TokenType.ENDFILE)

    def test_empty_file(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "empty.txt"
            path.write_text("", encoding="utf-8")
            with self.assertRaises(TokenInputError):
                load_tokens_from_file(str(path))

    def test_missing_file(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "missing.txt"
            with self.assertRaises(TokenInputError):
                load_tokens_from_file(str(path))

    def test_empty_file_path(self):
        with self.assertRaises(TokenInputError):
            load_tokens_from_file("")

    def test_scanner_integration(self):
        tokens = scan_tiny_source("x := 5")
        expected = [
            Token(TokenType.IDENTIFIER, "x", 1, 1),
            Token(TokenType.ASSIGN, ":=", 1, 3),
            Token(TokenType.NUMBER, "5", 1, 6),
            Token(TokenType.ENDFILE, "", 1, 7),
        ]
        self.assertEqual(tokens, expected)

    def test_scanner_error(self):
        with self.assertRaises(TokenInputError):
            scan_tiny_source("x := @")

    def test_empty_source_code(self):
        with self.assertRaises(TokenInputError):
            scan_tiny_source("")

    def test_comments_only(self):
        with self.assertRaises(TokenInputError):
            scan_tiny_source("{ comment }")

    def test_unterminated_comment(self):
        with self.assertRaises(TokenInputError):
            scan_tiny_source("{ comment")

    def test_error_line_number(self):
        with self.assertRaises(TokenInputError) as context:
            load_tokens_from_text("x,IDENTIFIER\n5,INVALID")
        self.assertEqual(context.exception.line, 2)

    def test_else_token_loader(self):
        tokens = load_tokens_from_text("else,ELSE")
        self.assertEqual(tokens[0].type, TokenType.ELSE)
        self.assertEqual(tokens[0].value, "else")
        self.assertEqual(tokens[-1].type, TokenType.ENDFILE)

    def test_else_scanner_integration(self):
        tokens = scan_tiny_source("else")
        self.assertEqual(tokens[0].type, TokenType.ELSE)
        self.assertEqual(tokens[0].value, "else")
        self.assertEqual(tokens[-1].type, TokenType.ENDFILE)


if __name__ == "__main__":
    unittest.main()
