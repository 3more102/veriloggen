"""Regression for importing arithmetic-left shifts in Pyverilog ASTs."""
import tempfile

from pyverilog.vparser import ast as vast
from pyverilog.vparser.parser import VerilogParser

from veriloggen.verilog.from_verilog import VerilogReadVisitor


CODE = """
module shift_import(
    input signed [7:0] a,
    input [7:0] u,
    input [3:0] sh,
    output signed [7:0] signed_result,
    output [15:0] wide_result,
    output [7:0] logical_result,
    output [7:0] nested_result,
    output reg [7:0] procedural_result
);
    assign signed_result = a <<< sh;
    assign wide_result = u <<< sh;
    assign logical_result = u << sh;
    assign nested_result = (u <<< 2) ^ a;
    always @* begin
        procedural_result = a <<< sh;
    end
endmodule
"""


def descendants(node):
    yield node
    for child in node.children():
        yield from descendants(child)


def import_source(parser, source):
    ast = parser.parse(source)
    definitions = {item.name: item for item in ast.description.definitions}
    result = VerilogReadVisitor(definitions).visit(definitions["shift_import"])
    return parser.parse(result.to_verilog())


def shifts(ast):
    return [(type(node).__name__, node.left.name,
             getattr(node.right, "name", getattr(node.right, "value", None)))
            for node in descendants(ast) if isinstance(node, (vast.Sla, vast.Sll))]


def test_arithmetic_left_shift_import():
    # Run the actual parser and generator without external preprocessing (the
    # fixture contains no directives). Reparse the emitted HDL and inspect the
    # shifts so a lost operand cannot accidentally pass a textual assertion.
    with tempfile.TemporaryDirectory() as temp:
        parser = VerilogParser(outputdir=temp, debug=False)
        before = parser.parse(CODE)
        assert shifts(before) == [
            ("Sla", "a", "sh"), ("Sla", "u", "sh"), ("Sll", "u", "sh"),
            ("Sla", "u", "2"), ("Sla", "a", "sh"),
        ]
        after = import_source(parser, CODE)
        assert shifts(after) == [
            ("Sll", "a", "sh"), ("Sll", "u", "sh"), ("Sll", "u", "sh"),
            ("Sll", "u", "2"), ("Sll", "a", "sh"),
        ]
        ports = after.description.definitions[0].portlist.ports
        assert ports[0].first.signed
        assert not ports[1].first.signed


def test_ordinary_logical_left_shift_unchanged():
    source = """module shift_import(input [7:0] u, input [3:0] sh,
                output [7:0] y); assign y = u << sh; endmodule"""
    with tempfile.TemporaryDirectory() as temp:
        parser = VerilogParser(outputdir=temp, debug=False)
        assert shifts(import_source(parser, source)) == [("Sll", "u", "sh")]
