"""Generate typed SIS using named inputs and function notation. No source is evaluated."""

from formula import lower

SYSTEM = """Compile an editable worksheet. Fields have an in_ identifier, exact requested label, kind and typed default. Outputs have an out_ identifier, exact label and formula made from field identifiers. Write formulas as calls to add, subtract, multiply, divide, min, max, equals, concat or select. Refer to editable values by their field identifiers. Return null if unsupported."""
LIST_INSTRUCTIONS = " Put numeric lists in one number_list field. Functions also include sum, mean, count, scale and filter_at_least."

PREFIX = r'''
binary ::= "add" | "subtract" | "multiply" | "divide" | "min" | "max" | "equals" | "concat"
fixed ::= number | binary "(" ws fixed comma fixed ws ")" | "select(" ws fixed comma fixed comma fixed ws ")"
'''
# A live argument contains a source port. A fixed argument contains only literals.
# Splitting the argument lists at their first live operand covers every argument
# position in subtractions, divisions, conditionals and arbitrarily nested calls.
EXPRESSIONS = r'''
value-N ::= ref-N | number | binary "(" ws value-N comma value-N ws ")" | "select(" ws value-N comma value-N comma value-N ws ")"
live-N ::= ref-N | call-N
call-N ::= binary "(" ws two-N ws ")" | "select(" ws three-N ws ")"
two-N ::= live-N comma value-N | fixed comma live-N
three-N ::= live-N comma value-N comma value-N | fixed comma two-N
'''


def grammar(whole, *, collections=False):
    prefix, expressions = PREFIX, EXPRESSIONS
    if collections:
        prefix = prefix.replace("binary ::= ", 'binary ::= "scale" | "filter_at_least" | ')
        prefix = prefix.replace("fixed ::= ", 'fixed ::= unary "(" ws fixed ws ")" | ')
        prefix += 'unary ::= "sum" | "mean" | "count"\n'
        expressions = expressions.replace("value-N ::= ", 'value-N ::= unary "(" ws value-N ws ")" | ')
        expressions = expressions.replace("call-N ::= ", 'call-N ::= unary "(" ws live-N ws ")" | ')
    # Keep the existing serializer and visible program labels. Only the sampled
    # formula language changes. The compiler accepts stand-alone infix sources as usual.
    outer = whole[:whole.index("calc ::=")]
    outer = outer.replace("output (comma output)", "initial-output (comma output)")
    output_rule = next(line for line in outer.splitlines() if line.startswith("output ::="))
    outer = outer.replace(output_rule, output_rule.replace(" calc ", " call-later ") + "\n"
                          + output_rule.replace("output ::=", "initial-output ::=").replace(" calc ", " call-first "))
    rules = [outer, prefix]
    for phase in ("first", "later"):
        rules.append(expressions.replace("-N", "-" + phase))
        refs = '"in_" [a-z] [a-z0-9_]{0,27}'
        if phase == "later":
            refs += ' | "out_" [a-z] [a-z0-9_]{0,26}'
        rules.append(f"ref-{phase} ::= {refs}\n")
    lexical = whole[whole.index("input-id ::="):].splitlines()
    rules.extend(line + "\n" for line in lexical if not line.startswith("list-call ::="))
    return "".join(rules)


def compile_sheet(data, *, collections=False):
    return lower(data, collections=collections)
