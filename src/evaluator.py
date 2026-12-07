import operator
import sys

from expr import Binary, Grouping, Literal, Unary, Assign, Variable, Call
from stmt import ExpressionStmt, PrintStmt, BlockStmt, LetStmt, IfStmt, WhileStmt, FunctionStmt, ReturnStmt

class Environment:
    def __init__(self, outer=None):
        self.values = {}
        self.outer = outer

    def find(self, name):
        scope = self
        while scope is not None:
            if name in scope.values:
                return scope
            scope = scope.outer
        return None

class ReturnSignal(Exception):
    def __init__(self, value):
        self.value = value


class EvaluationStopped(Exception):
    pass


class GrayFunction:
    def __init__(self, declaration, closure):
        self.declaration = declaration
        self.closure = closure

    def call(self, evaluator, arguments):
        previous = evaluator.environment
        evaluator.environment = Environment(self.closure)

        for parameter, argument in zip(self.declaration.params, arguments):
            evaluator.environment.values[parameter.lexeme] = argument

        result = None
        try:
            evaluator.execute_statements(self.declaration.body)
        except ReturnSignal as signal:
            result = signal.value
        finally:
            evaluator.environment = previous

        if evaluator.had_error:
            raise EvaluationStopped()

        return result

    def arity(self):
        return len(self.declaration.params)

    def __str__(self):
        return f"<fn {self.declaration.name.lexeme}>"

class NativeFunction:
    def __init__(self, name):
        self.name = name

    def arity(self):
        return 1

    def call(self, evaluator, arguments):
        value = arguments[0]

        if self.name == "isInteger":
            return (
                type(value) is int
                or (type(value) is float and value.is_integer())
            )

        raise RuntimeError(str(value))

    def __str__(self):
        return f"<native {self.name}>"


class Evaluator:
    def __init__(self):
        self.had_error = False
        self.environment = Environment()
        self.environment.values["isInteger"] = NativeFunction("isInteger")
        self.environment.values["error"] = NativeFunction("error")


    def execute(self, statements):
        self.had_error = False
        self.execute_statements(statements)


    def execute_statements(self, statements):
        for statement in statements:
            if isinstance(statement, BlockStmt):
                outer = self.environment
                self.environment = Environment(outer)
                try:
                    self.execute_statements(statement.statements)
                finally:
                    self.environment = outer
            elif isinstance(statement, LetStmt):
                value = None
                if statement.initializer is not None:
                    value = self.evaluate(statement.initializer)
                if not self.had_error:
                    self.environment.values[statement.name.lexeme] = value

            elif isinstance(statement, IfStmt):
                condition = self.evaluate(statement.condition)
                if self.had_error:
                    return

                if self.truthy(condition):
                    self.execute_statements([statement.then_branch])
                elif statement.else_branch is not None:
                    self.execute_statements([statement.else_branch])

            elif isinstance(statement, WhileStmt):
                while True:
                    condition = self.evaluate(statement.condition)
                    if self.had_error:
                        return

                    if not self.truthy(condition):
                        break

                    self.execute_statements([statement.body])
                    if self.had_error:
                        return

            elif isinstance(statement, FunctionStmt):
                function = GrayFunction(statement, self.environment)
                self.environment.values[statement.name.lexeme] = function

            elif isinstance(statement, ReturnStmt):
                value = None
                if statement.value is not None:
                    value = self.calculate(statement.value)
                raise ReturnSignal(value)


            else:
                value = self.evaluate(statement.expression)
                if not self.had_error and isinstance(statement, PrintStmt):
                    print(self.stringify(value))
            if self.had_error:
                return

    def evaluate(self, expression):
        self.had_error = False
        try:
            return self.calculate(expression)
        except EvaluationStopped:
            self.had_error = True
            return None
        except (RuntimeError, ArithmeticError) as error:
            self.had_error = True
            print(f"Runtime error: {error}", file=sys.stderr)
            return None

    def calculate(self, expression):
        if isinstance(expression, Literal):
            return expression.value

        if isinstance(expression, Grouping):
            return self.calculate(expression.expression)

        if isinstance(expression, Unary):
            value = self.calculate(expression.right)
            if expression.operator.lexeme == "!":
                return not self.truthy(value)
            if not self.is_number(value):
                self.error(expression.operator, "Expected a number.")
            return -value

        if isinstance(expression, Binary):
            token = expression.operator
            symbol = token.lexeme
            left = self.calculate(expression.left)

            if symbol == "or":
                return left if self.truthy(left) else self.calculate(expression.right)
            if symbol == "and":
                return self.calculate(expression.right) if self.truthy(left) else left

            right = self.calculate(expression.right)

            if symbol in ("==", "!="):
                same_type = type(left) is type(right)
                both_numbers = self.is_number(left) and self.is_number(right)
                equal = (same_type or both_numbers) and left == right
                return equal if symbol == "==" else not equal

            if symbol == "+" and isinstance(left, str) and isinstance(right, str):
                return left + right

            if not (self.is_number(left) and self.is_number(right)):
                self.error(token, "Expected two numbers.")

            if symbol == "/" and right == 0:
                self.error(token, "Cannot divide by zero.")

            operations = {
                "+": operator.add,
                "-": operator.sub,
                "*": operator.mul,
                "/": operator.truediv,
                "<": operator.lt,
                "<=": operator.le,
                ">": operator.gt,
                ">=": operator.ge,
            }
            if symbol not in operations:
                self.error(token, "Unsupported operator.")
            return operations[symbol](left, right)

        if isinstance(expression, (Variable, Assign)):
            name = expression.name
            scope = self.environment.find(name.lexeme)
            if scope is None:
                self.error(name, f"Undefined variable '{name.lexeme}'.")

            if isinstance(expression, Assign):
                value = self.calculate(expression.value)
                scope.values[name.lexeme] = value
                return value

            return scope.values[name.lexeme]

        if isinstance(expression, Call):
            function = self.calculate(expression.callee)

            if not isinstance(function, (GrayFunction, NativeFunction)):
                self.error(expression.paren, "Can only call functions.")

            arguments = [
                self.calculate(argument)
                for argument in expression.arguments
            ]

            expected = function.arity()
            if len(arguments) != expected:
                self.error(
                    expression.paren,
                    f"Expected {expected} arguments but got {len(arguments)}.",
                )

            return function.call(self, arguments)


        raise RuntimeError("Unknown expression.")


    @staticmethod
    def is_number(value):
        return type(value) in (int, float)

    @staticmethod
    def truthy(value):
        return value is not None and value is not False

    @staticmethod
    def error(token, message):
        raise RuntimeError(f"[line {token.line}] at {token.lexeme!r}: {message}")

    @staticmethod
    def stringify(value):
        if value is None:
            return "null"
        if isinstance(value, bool):
            return "true" if value else "false"
        return str(value)