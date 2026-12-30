from pyverilog.vparser.parser import VerilogParser
from veriloggen.verilog.from_verilog import VerilogReadVisitor, to_width, to_dims
from veriloggen.core import vtypes


def import_module(code, tmp_path):
    parser = VerilogParser(outputdir=str(tmp_path), debug=False)
    ast = parser.parse(code)
    node = ast.description.definitions[0]
    visitor = VerilogReadVisitor({node.name: node})
    visitor.visit(node)
    return visitor.converted_modules[node.name]


def test_ascending_packed_ranges(tmp_path):
    module = import_module(
        "module m(input [0:7] x, output [7:0] y); "
        "wire [2:4] w; reg [3:12] r; assign y=x; endmodule", tmp_path)
    assert module.get_ports()["x"].get_width() == 8
    assert module.get_ports()["y"].get_width() == 8
    assert module.get_vars()["w"].get_width() == 3
    assert module.get_vars()["r"].get_width() == 10
    code = module.to_verilog()
    for expected in ("[0:7] x", "[7:0] y", "[2:4] w", "[3:12] r"):
        assert expected in code


def test_single_and_descending_ranges():
    for a, b in [(0, 0), (7, 7), (15, 8), (7, 0)]:
        assert to_width((vtypes.Int(a), vtypes.Int(b))) == a - b + 1


def test_integer_helpers_either_direction():
    for a, b in [(0, 7), (3, 12), (-4, 5), (9, -3), (7, 7)]:
        expected = len(range(min(a, b), max(a, b) + 1))
        assert to_width((a, b)) == expected
        assert to_dims(((a, b),)) == (expected,)
