import sys

from expr import Binary, Grouping, Literal, Unary, Assign, Variable, Call
from token_type import TokenType
from stmt import ExpressionStmt, PrintStmt, BlockStmt, LetStmt, IfStmt, WhileStmt, FunctionStmt, ReturnStmt


class ParseError(Exception):
    pass


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.current = 0
        self.had_error = False
        self.function_depth = 0

    def parse(self):
        statements = []

        while not self.is_at_end():
            statement = self.declaration()
            if statement is not None:
                statements.append(statement)
        return statements

    def declaration(self, in_block=False):
        try:
            if self.match(TokenType.FN):
                return self.function_declaration()

            if self.match(TokenType.LET):
                name = self.consume(
                    TokenType.IDENTIFIER, "Expected a variable name after 'let'."
                )
                initializer = None
                if self.match(TokenType.EQUAL):
                    initializer = self.expression()
                self.consume(
                    TokenType.SEMICOLON, "Expected ';' after declaration."
                )
                return LetStmt(name, initializer)

            return self.statement()
        except ParseError:
            self.synchronize(in_block)
        except RecursionError:
            self.error(self.peek(), "Code is nested too deeply.")
            self.synchronize(in_block)

    def block(self):
        statements = []
        while not self.check(TokenType.RIGHT_BRACE) and not self.is_at_end():
            statement = self.declaration(in_block=True)
            if statement is not None:
                statements.append(statement)

        self.consume(TokenType.RIGHT_BRACE, "Expected '}' to close block.")
        return BlockStmt(statements)

    def statement(self):
        if self.match(TokenType.RETURN):
            keyword = self.previous()

            if self.function_depth == 0:
                raise self.error(keyword, "Cannot return outside a function.")

            value = None
            if not self.check(TokenType.SEMICOLON):
                value = self.expression()

            self.consume(TokenType.SEMICOLON, "Expected ';' after return.")
            return ReturnStmt(keyword, value)

        if self.match(TokenType.IF):
            return self.if_statement()

        if self.match(TokenType.WHILE):
            return self.while_statement()

        if self.match(TokenType.FOR):
            return self.for_statement()

        if self.match(TokenType.LEFT_BRACE):
            return self.block()

        if self.check(TokenType.RIGHT_BRACE):
            raise self.error(self.peek(), "Unmatched '}'.")

        if self.match(TokenType.PRINT):
            expression = self.expression()
            self.consume(
                TokenType.SEMICOLON,
                "Expected ';' after print statement.",
            )
            return PrintStmt(expression)

        expression = self.expression()
        self.consume(
            TokenType.SEMICOLON,
            "Expected ';' after expression.",
        )
        return ExpressionStmt(expression)

    def synchronize(self, in_block=False):
        while not self.is_at_end():

            if in_block and self.check(TokenType.RIGHT_BRACE):
                return

            if self.peek().type in (
                TokenType.LET, TokenType.PRINT, TokenType.LEFT_BRACE,
                TokenType.IF, TokenType.WHILE, TokenType.FOR,
                TokenType.FN, TokenType.RETURN,
            ):
                return

            if self.advance().type == TokenType.SEMICOLON:
                return

    def expression(self):
        left = self.logical_or()

        if self.match(TokenType.EQUAL):
            equals = self.previous()
            value = self.expression()

            if not isinstance(left, Variable):
                raise self.error(equals, "Invalid assignment target")

            return Assign(left.name, value)
        return left


    def logical_or(self):
        return self.binary_chain(
            self.logical_and,
            TokenType.OR,
        )

    def logical_and(self):
        return self.binary_chain(
            self.equality,
            TokenType.AND,
        )

    def equality(self):
        return self.binary_chain(
            self.comparison,
            TokenType.EQUAL_EQUAL,
            TokenType.BANG_EQUAL,
        )

    def comparison(self):
        return self.binary_chain(
            self.term,
            TokenType.GREATER,
            TokenType.GREATER_EQUAL,
            TokenType.LESS,
            TokenType.LESS_EQUAL,
        )

    def term(self):
        return self.binary_chain(
            self.factor,
            TokenType.PLUS,
            TokenType.MINUS,
        )

    def factor(self):
        return self.binary_chain(
            self.unary,
            TokenType.MUL,
            TokenType.DIV,
        )

    def if_statement(self):
        self.consume(TokenType.LEFT_PAREN, "Expected '(' after 'if'.")
        condition = self.expression()
        self.consume(TokenType.RIGHT_PAREN, "Expected ')' after condition.")

        then_branch = self.statement()
        else_branch = None

        if self.match(TokenType.ELSE):
            else_branch = self.statement()

        return IfStmt(condition, then_branch, else_branch)

    def while_statement(self):
        self.consume(TokenType.LEFT_PAREN, "Expected '(' after 'while'.")
        condition = self.expression()
        self.consume(TokenType.RIGHT_PAREN, "Expected ')' after condition.")
        body = self.statement()

        return WhileStmt(condition, body)

    def for_statement(self):
        self.consume(TokenType.LEFT_PAREN, "Expected '(' after 'for'.")

        if self.match(TokenType.SEMICOLON):
            initializer = None

        elif self.match(TokenType.LET):
            name = self.consume(
                TokenType.IDENTIFIER,
                "Expected a variable name after 'let'.",
            )
            value = None
            if self.match(TokenType.EQUAL):
                value = self.expression()

            self.consume(
                TokenType.SEMICOLON,
                "Expected ';' after for initializer.",
            )
            initializer = LetStmt(name, value)

        else:
            value = self.expression()
            self.consume(
                TokenType.SEMICOLON,
                "Expected ';' after for initializer.",
            )
            initializer = ExpressionStmt(value)

        condition = Literal(True)
        if not self.check(TokenType.SEMICOLON):
            condition = self.expression()

        self.consume(
            TokenType.SEMICOLON,
            "Expected ';' after for condition.",
        )

        increment = None
        if not self.check(TokenType.RIGHT_PAREN):
            increment = self.expression()

        self.consume(
            TokenType.RIGHT_PAREN,
            "Expected ')' after for clauses.",
        )

        body = self.statement()

        if increment is not None:
            body = BlockStmt([body, ExpressionStmt(increment)])

        body = WhileStmt(condition, body)

        if initializer is not None:
            body = BlockStmt([initializer, body])

        return body

    def function_declaration(self):
        name = self.consume(
            TokenType.IDENTIFIER, "Expected a function name after 'fn'."
        )
        self.consume(TokenType.LEFT_PAREN, "Expected '(' after function name.")

        params = []
        if not self.check(TokenType.RIGHT_PAREN):
            while True:
                parameter = self.consume(
                    TokenType.IDENTIFIER, "Expected a parameter name."
                )
                if any(existing.lexeme == parameter.lexeme for existing in params):
                    raise self.error(parameter, "Duplicate parameter name.")
                params.append(parameter)

                if not self.match(TokenType.COMMA):
                    break

        self.consume(TokenType.RIGHT_PAREN, "Expected ')' after parameters.")
        self.consume(TokenType.LEFT_BRACE, "Expected '{' before function body.")

        self.function_depth += 1
        try:
            body = self.block()
        finally:
            self.function_depth -= 1

        return FunctionStmt(name, params, body.statements)


    def binary_chain(self, operand_rule, *operator_types):
        expression = operand_rule()

        while self.match(*operator_types):
            operator = self.previous()
            right = operand_rule()
            expression = Binary(expression, operator, right)

        return expression

    def unary(self):
        if self.match(TokenType.BANG, TokenType.MINUS):
            operator = self.previous()
            right = self.unary()
            return Unary(operator, right)

        return self.call()

    def call(self):
        expression = self.primary()

        while self.match(TokenType.LEFT_PAREN):
            arguments = []

            if not self.check(TokenType.RIGHT_PAREN):
                while True:
                    arguments.append(self.expression())
                    if not self.match(TokenType.COMMA):
                        break

            paren = self.consume(
                TokenType.RIGHT_PAREN, "Expected ')' after arguments."
            )
            expression = Call(expression, paren, arguments)

        return expression

    def primary(self):
        if self.match(TokenType.FALSE):
            return Literal(False)

        if self.match(TokenType.TRUE):
            return Literal(True)

        if self.match(TokenType.NULL):
            return Literal(None)

        if self.match(TokenType.NUMBER, TokenType.STRING):
            return Literal(self.previous().literal)

        if self.match(TokenType.LEFT_PAREN):
            opening = self.previous()
            expression = self.expression()

            self.consume(
                TokenType.RIGHT_PAREN,
                f"Expected ')' to close '(' from line {opening.line}.",
            )

            return Grouping(expression)
        if self.match(TokenType.IDENTIFIER):
            return Variable(self.previous())

        raise self.error(
            self.peek(),
            "Expected an expression (literal, unary operator, or '(').",
        )

    def match(self, *token_types):
        for token_type in token_types:
            if self.check(token_type):
                self.advance()
                return True

        return False

    def consume(self, token_type, message):
        if self.check(token_type):
            return self.advance()

        raise self.error(self.peek(), message)

    def check(self, token_type):
        return self.peek().type == token_type

    def advance(self):
        if not self.is_at_end():
            self.current += 1

        return self.previous()

    def is_at_end(self):
        return self.peek().type == TokenType.EOF

    def peek(self):
        return self.tokens[self.current]

    def previous(self):
        return self.tokens[self.current - 1]

    def error(self, token, message):
        self.had_error = True

        if token.type == TokenType.EOF:
            location = "at end"
        else:
            location = f"at {token.lexeme!r}"

        print(
            f"[line {token.line}] Error {location}: {message}",
            file=sys.stderr,
        )

        return ParseError()
