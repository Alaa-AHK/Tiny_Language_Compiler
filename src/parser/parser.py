"""
Recursive-descent parser for the TINY language: turns a `list[Token]` into a
syntax tree of `TreeNode` objects, or raises `ParserError` when the input is
rejected.
"""

from typing import List, Optional

from src.scanner import tokens as token_module
from src.scanner.tokens import SPEC_DISPLAY_NAMES, Token, TokenType

from src.parser.ast_nodes import NodeKind, ParserError, TreeNode

# ------------------------------------------------------------------------- #
# Configuration
# ------------------------------------------------------------------------- #
# `ELSE` support is still pending TA confirmation. Member 1 owns tokens.py, so
# the flag is read defensively: if `ALLOW_ELSE` is ever defined there it wins,
# otherwise `else` stays enabled (the scanner already produces TokenType.ELSE).
ALLOW_ELSE: bool = bool(getattr(token_module, "ALLOW_ELSE", True))

# Token types that legally terminate a stmt-sequence.
STMT_SEQUENCE_FOLLOW = frozenset(
    {TokenType.END, TokenType.ELSE, TokenType.UNTIL, TokenType.ENDFILE}
)

# Token types that can legally start a statement.
STATEMENT_FIRST = frozenset(
    {
        TokenType.IF,
        TokenType.REPEAT,
        TokenType.IDENTIFIER,
        TokenType.READ,
        TokenType.WRITE,
    }
)


def describe_token(token: Token) -> str:
    """Human-readable description of a token, used inside error messages."""
    if token.type is TokenType.ENDFILE:
        return "end of input"
    display = SPEC_DISPLAY_NAMES.get(token.type, token.type.name)
    if token.value:
        return f"'{token.value}' ({display})"
    return display


class Parser:
    """
    Recursive-descent parser for TINY.

    Usage:
        tokens = load_tokens_from_text(text)
        root = Parser(tokens).parse()          # raises ParserError on failure
    """

    def __init__(self, tokens: List[Token]):
        self.tokens: List[Token] = list(tokens or [])
        self.position: int = 0

        # Guarantee a sentinel so `peek()` is always safe, even if the caller
        # handed us a list without a trailing ENDFILE token.
        if not self.tokens or self.tokens[-1].type is not TokenType.ENDFILE:
            last = self.tokens[-1] if self.tokens else None
            line = last.line if last else 1
            column = (last.column + len(last.value)) if last else 1
            self.tokens.append(Token(TokenType.ENDFILE, "", line, column))

    # ===================================================================== #
    # 1. Core utilities
    # ===================================================================== #
    def peek(self, offset: int = 0) -> Token:
        """Current token (or the one `offset` positions ahead) without consuming."""
        index = self.position + offset
        if index >= len(self.tokens):
            return self.tokens[-1]  # ENDFILE sentinel
        return self.tokens[index]

    def advance(self) -> Token:
        """Consume and return the current token (never moves past ENDFILE)."""
        current = self.peek()
        if current.type is not TokenType.ENDFILE:
            self.position += 1
        return current

    def check(self, *expected_types: TokenType) -> bool:
        """True when the current token is one of `expected_types`."""
        return self.peek().type in expected_types

    def accept(self, expected_type: TokenType) -> Optional[Token]:
        """Consume and return the current token if it matches, else return None."""
        if self.peek().type is expected_type:
            return self.advance()
        return None

    def match(self, expected_type: TokenType, context: str = "") -> Token:
        """
        Consume the current token, asserting it is `expected_type`.

        Raises:
            ParserError: when the current token does not match.
        """
        current = self.peek()
        if current.type is not expected_type:
            expected = SPEC_DISPLAY_NAMES.get(expected_type, expected_type.name)
            where = f" in {context}" if context else ""
            self.error(
                f"Expected {expected}{where} but found {describe_token(current)}",
                current,
            )
        return self.advance()

    def at_end(self) -> bool:
        """True when the whole token stream has been consumed."""
        return self.peek().type is TokenType.ENDFILE

    def error(self, message: str, token: Optional[Token] = None) -> None:
        """Raise a `ParserError` positioned at `token` (defaults to current)."""
        token = token or self.peek()
        raise ParserError(message, token.line, token.column)

    # ===================================================================== #
    # 2. Entry point
    # ===================================================================== #
    def parse(self) -> TreeNode:
        """
        Parse the whole token stream.

        Returns:
            TreeNode: root of the syntax tree (first statement of the program;
                      following statements are reachable through `.sibling`).

        Raises:
            ParserError: on any syntax violation, including trailing tokens.
        """
        if self.at_end():
            self.error("Empty program: expected at least one statement")

        root = self.program()

        # Reject anything left over after a complete program.
        if not self.at_end():
            leftover = self.peek()
            if leftover.type is TokenType.SEMICOLON:
                self.error(
                    "Unexpected ';' - a statement is required after each ';'",
                    leftover,
                )
            self.error(
                f"Unexpected {describe_token(leftover)} after end of program",
                leftover,
            )
        return root

    # ===================================================================== #
    # 3. Grammar rules - statements
    # ===================================================================== #
    def program(self) -> TreeNode:
        """program -> stmt-sequence"""
        return self.stmt_sequence()

    def stmt_sequence(self) -> TreeNode:
        """
        stmt-sequence -> statement { ; statement }

        Statements are chained horizontally through `.sibling`.
        """
        first = self.statement()
        last = first

        while self.check(TokenType.SEMICOLON):
            self.advance()  # consume ';'

            # A ';' must be followed by another statement.
            current = self.peek()
            if current.type not in STATEMENT_FIRST:
                self.error(
                    f"Expected a statement after ';' but found "
                    f"{describe_token(current)}",
                    current,
                )

            next_statement = self.statement()
            last.sibling = next_statement
            last = next_statement

        return first

    def statement(self) -> TreeNode:
        """statement -> if-stmt | repeat-stmt | assign-stmt | read-stmt | write-stmt"""
        current = self.peek()

        if current.type is TokenType.IF:
            return self.if_stmt()
        if current.type is TokenType.REPEAT:
            return self.repeat_stmt()
        if current.type is TokenType.IDENTIFIER:
            return self.assign_stmt()
        if current.type is TokenType.READ:
            return self.read_stmt()
        if current.type is TokenType.WRITE:
            return self.write_stmt()

        self.error(
            f"Expected a statement (if, repeat, assignment, read or write) "
            f"but found {describe_token(current)}",
            current,
        )

    def if_stmt(self) -> TreeNode:
        """if-stmt -> if exp then stmt-sequence [ else stmt-sequence ] end"""
        if_token = self.match(TokenType.IF, "if-statement")
        node = TreeNode(
            NodeKind.STATEMENT, "if", None, line=if_token.line, column=if_token.column
        )

        node.add_child(self.parse_expression())  # condition
        self.match(TokenType.THEN, "if-statement")
        node.add_child(self.stmt_sequence())  # then-body

        if self.check(TokenType.ELSE):
            else_token = self.peek()
            if not ALLOW_ELSE:
                self.error(
                    "'else' is not supported by this build of the TINY grammar",
                    else_token,
                )
            self.advance()  # consume 'else'
            node.add_child(self.stmt_sequence())  # else-body

        self.match(TokenType.END, "if-statement")
        return node

    def repeat_stmt(self) -> TreeNode:
        """repeat-stmt -> repeat stmt-sequence until exp"""
        repeat_token = self.match(TokenType.REPEAT, "repeat-statement")
        node = TreeNode(
            NodeKind.STATEMENT,
            "repeat",
            None,
            line=repeat_token.line,
            column=repeat_token.column,
        )

        node.add_child(self.stmt_sequence())  # body
        self.match(TokenType.UNTIL, "repeat-statement")
        node.add_child(self.parse_expression())  # until-condition
        return node

    def assign_stmt(self) -> TreeNode:
        """assign-stmt -> IDENTIFIER := exp"""
        id_token = self.match(TokenType.IDENTIFIER, "assignment")
        node = TreeNode(
            NodeKind.STATEMENT,
            "assign",
            id_token.value,
            line=id_token.line,
            column=id_token.column,
        )

        self.match(TokenType.ASSIGN, "assignment")
        node.add_child(self.parse_expression())
        return node

    def read_stmt(self) -> TreeNode:
        """read-stmt -> read IDENTIFIER"""
        read_token = self.match(TokenType.READ, "read-statement")
        id_token = self.match(TokenType.IDENTIFIER, "read-statement")
        return TreeNode(
            NodeKind.STATEMENT,
            "read",
            id_token.value,
            line=read_token.line,
            column=read_token.column,
        )

    def write_stmt(self) -> TreeNode:
        """write-stmt -> write exp"""
        write_token = self.match(TokenType.WRITE, "write-statement")
        node = TreeNode(
            NodeKind.STATEMENT,
            "write",
            None,
            line=write_token.line,
            column=write_token.column,
        )
        node.add_child(self.parse_expression())
        return node

    # ===================================================================== #
    # 4. Bridge to Member 3's expression parser
    # ===================================================================== #
    def parse_expression(self) -> TreeNode:
        """
        exp -> simple-exp [ comparison-op simple-exp ]

        Delegates to `src.parser.expressions.parse_exp(self)`. The import is
        deferred to call time so this module stays importable before Member 3's
        file is merged.
        """
        try:
            from src.parser.expressions import parse_exp
        except ImportError as error:  # pragma: no cover - integration guard
            raise ImportError(
                "src/parser/expressions.py (Member 3) is required to parse "
                "expressions. Merge the expression parser before running "
                "the full parser."
            ) from error

        return parse_exp(self)

    # Alias kept so Member 3 can call either name from `expressions.py`.
    exp = parse_expression


def parse_tokens(tokens: List[Token]) -> TreeNode:
    """Convenience wrapper: build a `Parser` and parse in one call."""
    return Parser(tokens).parse()


__all__ = ["Parser", "parse_tokens", "describe_token", "ALLOW_ELSE"]
