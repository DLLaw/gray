[Dorian Lawton](mailto:drummerlaw414@gmail.com)  
12/1/2026

# Setup

Gray uses python and does not need any additional packages. Run these commands from the repository root:

python src/gray.py test/lab6/control\_flow.gray  
python src/[gray.py](http://gray.py)

The first command runs the successful examples. The second starts interactive mode. The error tests can be run the same way by replacing “control\_flow.gray” with a filename from the error table below.

# If and While Statements 

An “if” statement checks its condition and runs the matching branch. A “while” statement checks its condition before every iteration and stops when it is false. 

These examples are in “test/lab6/control\_flow.gray”:

if (true) print "yes"; else print "no";  
if (false) print "wrong"; else print "else works";

let count \= 0;  
while (count \< 3\) {  
    print count;  
    count \= count \+ 1;  
}

**Actual output:**  
yes  
else works  
0  
1  
2

# Declarations Without Braces

Gray requires braces around a variable declaration used as the body of an “if”. The parser expects a statement after the condition, and declarations are only accepted at the program level or inside blocks.

This input is rejected:  
if (true) let x \= 1;

**Actual error:**  
\[line 1\] Error at ‘let’: Expected an expression (literal, unary operator, or ‘(‘)

The version with braces works:

if (true) {  
    let message \= “block works”;  
    print message;  
}

**Actual output:**

block works

# Dangling Else

An “else” belongs to the nearest “if” that does not already have an “else”. The parser finishes parsing the inner “if”, including its optional “else”, before returning to the outer one. 

if (true)  
    if (false) print “wrong”;  
    else print “inner else”;

**Actual output:**

inner else

The outer condition is true, so execution reaches the inner “if”. Its condition is false, so its “else” branch runs.

# For Statements and Desugaring

Gray supports for loops using “let” instead of Lox’s “var”.

for (let i \= 0; i \< 3; i \= i \+ 1\) print i;

**Actual output:**

0  
1  
2

Screenshot to show result with other successful control flow tests is in the report directory under report/lab6control\_flow.png

Desugaring is translating a language feature into simpler features that already exist. My parser turns a for loop into a block containing its initializer and a “while” loop. The increment runs after the body every time.

That example basically becomes this:

{  
    let i \= 0;  
    while (i \< 3\) {  
        print i;  
        i \= i \+ 1;  
    }  
}

The outer block keeps the declared loop variable local. If the condition is omitted, the parser uses true. The initializer and increment can also be left out.

This is my parsing code for for statements:

def for\_statement(self):  
    self.consume(TokenType.LEFT\_PAREN, "Expected '(' after 'for'.")

    if self.match(TokenType.SEMICOLON):  
        initializer \= None

    elif self.match(TokenType.LET):  
        name \= self.consume(  
            TokenType.IDENTIFIER,  
            "Expected a variable name after 'let'.",  
        )  
        value \= None  
        if self.match(TokenType.EQUAL):  
            value \= self.expression()

        self.consume(  
            TokenType.SEMICOLON,  
            "Expected ';' after for initializer.",  
        )  
        initializer \= LetStmt(name, value)

    else:  
        value \= self.expression()  
        self.consume(  
            TokenType.SEMICOLON,  
            "Expected ';' after for initializer.",  
        )  
        initializer \= ExpressionStmt(value)

    condition \= Literal(True)  
    if not self.check(TokenType.SEMICOLON):  
        condition \= self.expression()

    self.consume(  
        TokenType.SEMICOLON,  
        "Expected ';' after for condition.",  
    )

    increment \= None  
    if not self.check(TokenType.RIGHT\_PAREN):  
        increment \= self.expression()

    self.consume(  
        TokenType.RIGHT\_PAREN,  
        "Expected ')' after for clauses.",  
    )

    body \= self.statement()

    if increment is not None:  
        body \= BlockStmt(\[body, ExpressionStmt(increment)\])

    body \= WhileStmt(condition, body)

    if initializer is not None:  
        body \= BlockStmt(\[initializer, body\])

    return body

# Logical Operators

Gray supports “and” and “or”, with “and” having higher precedence. Both short-circuit, meaning the right side is skipped when the left side already determines the result.

print true or false and false;  
print false and (1 / 0);  
print true or (1 / 0);

**Actual output:**

true   
false  
true  
The last two statements do not cause division-by-zero errors because their right sides are skipped.

# Syntax Errors

Each input below is saved in a separate file under ‘test/lab6/. All tests reported the expected errors and produced no normal output. 

| File | Input | Actual Output |
| :---- | :---- | :---- |
| if\_missing\_open.gray | if true) print 1; | \[line 1\] Error at ‘true’: expected ‘(’ after ‘if’. |
| if\_missing\_close.gray | if (true print 1; | \[line 1\] Error at ‘print’: Expected ‘)’ after condition. |
| while\_missing\_open.gray | while false) print 1; | \[line 1\] Error at ‘false’: Expected ‘(‘ after ‘while’. |
| while\_missing\_close.gray | while (false print 1; | \[line 1\] Error at ‘print’: Expected ‘)’ after condition. |
| for\_missing\_open.gray | for let i \= 0; i \< 1; i \= i \+ 1\) print i; | \[line 1\] Error at ‘let’: Expected ‘(‘ after ‘for’. \[line 1\] Error at ‘)’: Expected ‘;’ after expression. |
| for\_missing\_close.gray | for (let i \= 0; i \< 1; i \= i \+ 1 print i; | \[line 1\] Error at ‘print’: Expected ‘)’ after for clauses. |
| declaration\_without\_braces.gray | if (true) let x \= 1; | \[line 1\] Error at ‘let’: Expected an expression (literal, unary operator, or ‘(‘). |

