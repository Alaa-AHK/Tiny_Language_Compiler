"""
Expression half of the TINY recursive-descent parser (Member 3).

Grammar handled here (one function per precedence level):

    exp        -> simple-exp [ comparison-op simple-exp ]      parse_exp
    simple-exp -> term { addop term }                          parse_simple_exp
    term       -> factor { mulop factor }                      parse_term
    factor     -> ( exp ) | NUMBER | IDENTIFIER                parse_factor

Every function takes the shared `Parser` instance (Member 2) and consumes
tokens from the SAME cursor, so statement parsing resumes exactly where an
expression stops.

Node shapes (must match Figure 3.9 - Members 4 and 5 rely on them):
    operator   -> EXPRESSION, label "op",    value "<" "=" "+" "-" "*" "/",
                  exactly 2 children [left, right]
    number     -> EXPRESSION, label "const", value "12", no children
    identifier -> EXPRESSION, label "id",    value "x",  no children
    parentheses produce NO node of their own.
"""

from typing import List, Optional

from src.parser.ast_nodes import NodeKind, TreeNode
from src.parser.parser import describe_token
from src.scanner.tokens import Token, TokenType

COMPARISON_OPS = (TokenType.LESSTHAN, TokenType.EQUAL)
ADD_OPS = (TokenType.PLUS, TokenType.MINUS)
MUL_OPS = (TokenType.MULT, TokenType.DIV)


def _make_op_node(op_token: Token, left: TreeNode, right: TreeNode) -> TreeNode:
    """Build an `op` oval whose position is that of the operator token."""
    return TreeNode(
        NodeKind.EXPRESSION,
        "op",
        value=op_token.value,
        children=[left, right],
        line=op_token.line,
        column=op_token.column,
    )


# ----------------------------------------------------------------------- #
# Grammar rules
# ----------------------------------------------------------------------- #
def parse_exp(parser) -> TreeNode:
    """exp -> simple-exp [ comparison-op simple-exp ]   (at most ONE comparison)."""
    left = parse_simple_exp(parser)

    # `if`, not `while`: the grammar does not allow  a < b < c.
    if parser.check(*COMPARISON_OPS):
        op_token = parser.advance()
        right = parse_simple_exp(parser)
        return _make_op_node(op_token, left, right)

    return left


def parse_simple_exp(parser) -> TreeNode:
    """simple-exp -> term { addop term }   (left-associative)."""
    left = parse_term(parser)

    while parser.check(*ADD_OPS):
        op_token = parser.advance()
        right = parse_term(parser)
        left = _make_op_node(op_token, left, right)

    return left


def parse_term(parser) -> TreeNode:
    """term -> factor { mulop factor }   (left-associative, binds tighter than + -)."""
    left = parse_factor(parser)

    while parser.check(*MUL_OPS):
        op_token = parser.advance()
        right = parse_factor(parser)
        left = _make_op_node(op_token, left, right)

    return left


def parse_factor(parser) -> TreeNode:
    """factor -> ( exp ) | NUMBER | IDENTIFIER"""
    token = parser.peek()

    if token.type is TokenType.NUMBER:
        parser.advance()
        return TreeNode(
            NodeKind.EXPRESSION, "const", value=token.value,
            line=token.line, column=token.column,
        )

    if token.type is TokenType.IDENTIFIER:
        parser.advance()
        return TreeNode(
            NodeKind.EXPRESSION, "id", value=token.value,
            line=token.line, column=token.column,
        )

    if token.type is TokenType.OPENBRACKET:
        parser.advance()  # consume '('
        inner = parse_exp(parser)
        parser.match(TokenType.CLOSEDBRACKET, "parenthesized expression")
        return inner  # no node for the parentheses themselves

    parser.error(
        f"Expected a number, identifier or '(' but found {describe_token(token)}",
        token,
    )


# ----------------------------------------------------------------------- #
# Text tree printer (debugging / "no GUI" fallback output)
# ----------------------------------------------------------------------- #
def _node_text(node: TreeNode) -> str:
    return f"{node.label} ({node.value})" if node.value is not None else node.label


def format_tree_text(root: Optional[TreeNode], indent_size: int = 2) -> str:
    """
    Render a syntax tree as indented text.

    * Children are indented one level deeper than their parent.
    * Siblings (the next statements of a sequence) are printed at the SAME
      indentation as the statement they follow.

    Example (factorial program):
        read (x)
        if
          op (<)
            const (0)
            id (x)
          assign (fact)
            const (1)
          repeat
            ...
    """
    if root is None:
        return "(empty tree)"

    lines: List[str] = []

    def emit(first: TreeNode, depth: int) -> None:
        for node in first.iter_siblings():  # walks the .sibling chain
            lines.append(" " * (indent_size * depth) + _node_text(node))
            for child in node.children:
                emit(child, depth + 1)

    emit(root, 0)
    return "\n".join(lines)


__all__ = [
    "parse_exp",
    "parse_simple_exp",
    "parse_term",
    "parse_factor",
    "format_tree_text",
]
