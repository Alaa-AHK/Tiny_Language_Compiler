from src.scanner.tokens import Token, TokenType
from src.scanner.scanner import Scanner
from src.io.file_handler import read_source_file


class TokenInputError(Exception):
    def __init__(self, message: str, line: int = 1):
        super().__init__(f"Token Input Error at line {line}: {message}")
        self.message = message
        self.line = line


def load_tokens_from_text(
        text: str,
        strict_uppercase: bool = True
) -> list[Token]:
    if not text.strip():
        raise TokenInputError("Empty input")

    tokens = []
    lines = text.splitlines()

    for line_number, line in enumerate(lines, start=1):
        if not line.strip():
            continue

        if line.count(",") != 1:
            raise TokenInputError(
                "Expected format: tokenvalue, tokentype",
                line_number
            )

        value, type_name = line.split(",", 1)
        value = value.strip()
        type_name = type_name.strip()

        if not value or not type_name:
            raise TokenInputError(
                "Missing token value or type",
                line_number
            )

        if not strict_uppercase:
            type_name = type_name.upper()

        try:
            token_type = TokenType[type_name]
        except KeyError:
            raise TokenInputError(
                f"Invalid token type: '{type_name}'",
                line_number
            )

        if token_type in (TokenType.ERROR, TokenType.ENDFILE):
            raise TokenInputError(
                f"Unexpected token type: '{type_name}'",
                line_number
            )

        tokens.append(Token(token_type, value, line_number, 1))

    tokens.append(Token(TokenType.ENDFILE, "", len(lines) + 1, 1))
    return tokens


def load_tokens_from_file(
        file_path: str,
        strict_uppercase: bool = True
) -> list[Token]:
    try:
        text = read_source_file(file_path)
    except (OSError, ValueError) as error:
        raise TokenInputError(str(error)) from error

    return load_tokens_from_text(text, strict_uppercase)


def scan_tiny_source(source_code: str) -> list[Token]:
    if not source_code.strip():
        raise TokenInputError("Empty source code")

    scanner = Scanner(source_code)
    tokens = []

    while True:
        token = scanner.getToken()

        if token.type == TokenType.ERROR:
            raise TokenInputError(
                f"Lexical error: '{token.value}'",
                token.line
            )

        if token.type == TokenType.ENDFILE:
            if not tokens:
                raise TokenInputError("No tokens found")
            tokens.append(token)
            break

        tokens.append(token)

    return tokens
