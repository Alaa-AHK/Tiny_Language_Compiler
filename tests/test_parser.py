"""
Tests for the TINY parser (Member 3).

Run from the PROJECT ROOT:   python -m pytest tests/test_parser.py -v

Tokens are built by a tiny local helper (`tokens_from`) so these tests do not
depend on Member 1's loader. One integration test at the bottom does use the
real scanner and is skipped automatically if it is unavailable.
"""

import pytest

from src.parser.ast_nodes import NodeKind, ParserError, TreeNode
from src.parser.expressions import format_tree_text
from src.parser.parser import ALLOW_ELSE, Parser
from src.scanner.tokens import Token, TokenType

# ----------------------------------------------------------------------- #
# Helpers
# ----------------------------------------------------------------------- #
KEYWORDS = {
    "if": TokenType.IF, "then": TokenType.THEN, "else": TokenType.ELSE,
    "end": TokenType.END, "repeat": TokenType.REPEAT, "until": TokenType.UNTIL,
    "read": TokenType.READ, "write": TokenType.WRITE,
}
SYMBOLS = {
    ";": TokenType.SEMICOLON, ":=": TokenType.ASSIGN, "<": TokenType.LESSTHAN,
    "=": TokenType.EQUAL, "+": TokenType.PLUS, "-": TokenType.MINUS,
    "*": TokenType.MULT, "/": TokenType.DIV,
    "(": TokenType.OPENBRACKET, ")": TokenType.CLOSEDBRACKET,
}


def tokens_from(source: str):
    """Turn SPACE-SEPARATED lexemes into a token list ending with ENDFILE."""
    result = []
    for index, lexeme in enumerate(source.split(), start=1):
        if lexeme in KEYWORDS:
            kind = KEYWORDS[lexeme]
        elif lexeme in SYMBOLS:
            kind = SYMBOLS[lexeme]
        elif lexeme.isdigit():
            kind = TokenType.NUMBER
        else:
            kind = TokenType.IDENTIFIER
        result.append(Token(kind, lexeme, 1, index))
    result.append(Token(TokenType.ENDFILE, "", 1, len(result) + 1))
    return result


def parse(source: str) -> TreeNode:
    return Parser(tokens_from(source)).parse()


def parse_expr(expression: str) -> TreeNode:
    """Parse an expression by wrapping it in `write ...` and unwrapping."""
    return parse("write " + expression).children[0]


def infix(node: TreeNode) -> str:
    """Fully parenthesised infix rendering, e.g. '(1 + (2 * 3))'."""
    if node.label == "op":
        return f"({infix(node.children[0])} {node.value} {infix(node.children[1])})"
    return node.value


def labels(first: TreeNode):
    """Labels along a sibling chain."""
    return [n.label for n in first.iter_siblings()]


# ----------------------------------------------------------------------- #
# Expressions
# ----------------------------------------------------------------------- #
def test_factor_node_shapes():
    const = parse_expr("12")
    assert (const.kind, const.label, const.value, const.children) == (
        NodeKind.EXPRESSION, "const", "12", [])
    ident = parse_expr("abc")
    assert (ident.kind, ident.label, ident.value, ident.children) == (
        NodeKind.EXPRESSION, "id", "abc", [])


def test_operator_precedence():
    # '*' binds tighter than '+'  ->  1 + (2 * 3)
    assert infix(parse_expr("1 + 2 * 3")) == "(1 + (2 * 3))"
    assert infix(parse_expr("1 * 2 + 3")) == "((1 * 2) + 3)"


def test_left_associativity_minus():
    tree = parse_expr("10 - 3 - 2")
    assert infix(tree) == "((10 - 3) - 2)"
    assert tree.children[0].value == "-"   # left child is (10 - 3)
    assert tree.children[1].value == "2"   # right child is the 2


def test_left_associativity_division():
    assert infix(parse_expr("8 / 4 / 2")) == "((8 / 4) / 2)"


def test_parentheses_override_precedence_and_make_no_node():
    tree = parse_expr("( 1 + 2 ) * 3")
    assert infix(tree) == "((1 + 2) * 3)"
    assert all(n.label in ("op", "const", "id") for n in tree.walk())


def test_comparison_is_lowest_precedence():
    assert infix(parse_expr("a + 1 < b * 2")) == "((a + 1) < (b * 2))"
    assert infix(parse_expr("x = 0")) == "(x = 0)"


def test_chained_comparison_rejected():
    with pytest.raises(ParserError):
        parse_expr("a < b < c")


def test_operator_nodes_carry_position():
    tree = parse_expr("1 + 2")          # tokens: write(1) 1(2) +(3) 2(4)
    assert (tree.line, tree.column) == (1, 3)


# ----------------------------------------------------------------------- #
# Whole programs
# ----------------------------------------------------------------------- #
FACTORIAL = (
    "read x ; "
    "if 0 < x then "
    "  fact := 1 ; "
    "  repeat fact := fact * x ; x := x - 1 until x = 0 ; "
    "  write fact "
    "end"
)


def test_factorial_matches_figure_3_9():
    root = parse(FACTORIAL)

    # top level: read -> if
    assert labels(root) == ["read", "if"]
    assert (root.kind, root.value) == (NodeKind.STATEMENT, "x")

    if_node = root.sibling
    assert if_node.sibling is None
    assert len(if_node.children) == 2            # condition + then-body
    cond, then_body = if_node.children
    assert infix(cond) == "(0 < x)"

    # then-body: assign -> repeat -> write   (siblings, same row)
    assert labels(then_body) == ["assign", "repeat", "write"]
    assign, repeat, write = list(then_body.iter_siblings())
    assert assign.value == "fact" and infix(assign.children[0]) == "1"

    # repeat: [body, until-condition]
    body, until_cond = repeat.children
    assert labels(body) == ["assign", "assign"]
    first, second = list(body.iter_siblings())
    assert (first.value, infix(first.children[0])) == ("fact", "(fact * x)")
    assert (second.value, infix(second.children[0])) == ("x", "(x - 1)")
    assert infix(until_cond) == "(x = 0)"

    # write fact
    assert infix(write.children[0]) == "fact"


def test_if_inside_repeat():
    root = parse("repeat read x ; if x < 0 then write x end until x = 0")
    assert root.label == "repeat"
    body, until_cond = root.children
    assert labels(body) == ["read", "if"]
    assert infix(until_cond) == "(x = 0)"


def test_repeat_inside_if():
    root = parse("if x < 5 then repeat x := x + 1 until x = 5 end")
    cond, then_body = root.children
    assert then_body.label == "repeat"
    assert infix(then_body.children[1]) == "(x = 5)"


@pytest.mark.skipif(not ALLOW_ELSE, reason="else disabled by ALLOW_ELSE")
def test_if_with_else_has_three_children():
    root = parse("if x then write x else write y end")
    assert len(root.children) == 3


# ----------------------------------------------------------------------- #
# Rejected programs
# ----------------------------------------------------------------------- #
@pytest.mark.parametrize(
    "source",
    [
        "read x write x",                  # missing ';'
        "if x then write x",               # missing 'end'
        "if x write x end",                # missing 'then'
        "repeat x := 1",                   # missing 'until'
        "write ( 1 + 2",                   # unmatched '('
        "write 1 + 2 )",                   # stray ')'
        "read x end",                      # trailing tokens
        "read x ;",                        # dangling ';'
        "x := 1 +",                        # operator without right operand
        "x := * 2",                        # operator without left operand
        "x := ",                           # missing expression
        "read 5",                          # read needs an identifier
        "",                                # empty input
    ],
)
def test_syntax_errors_are_rejected(source):
    with pytest.raises(ParserError):
        parse(source)


def test_error_reports_position_and_message():
    with pytest.raises(ParserError) as info:
        parse("write ( 1 + 2")
    assert info.value.line == 1
    assert "Syntax Error at line 1" in str(info.value)


# ----------------------------------------------------------------------- #
# Text printer
# ----------------------------------------------------------------------- #
def test_format_tree_text_factorial():
    expected = "\n".join([
        "read (x)",
        "if",
        "  op (<)",
        "    const (0)",
        "    id (x)",
        "  assign (fact)",
        "    const (1)",
        "  repeat",
        "    assign (fact)",
        "      op (*)",
        "        id (fact)",
        "        id (x)",
        "    assign (x)",
        "      op (-)",
        "        id (x)",
        "        const (1)",
        "    op (=)",
        "      id (x)",
        "      const (0)",
        "  write",
        "    id (fact)",
    ])
    assert format_tree_text(parse(FACTORIAL)) == expected


def test_format_tree_text_empty():
    assert format_tree_text(None) == "(empty tree)"


# ----------------------------------------------------------------------- #
# Integration with Part 1 scanner (skipped if the bridge is unavailable)
# ----------------------------------------------------------------------- #
def test_scanner_to_parser_pipeline():
    token_loader = pytest.importorskip("src.io.token_loader")
    source = "read x; { comment } if 0 < x then write x end"
    root = Parser(token_loader.scan_tiny_source(source)).parse()
    assert labels(root) == ["read", "if"]
