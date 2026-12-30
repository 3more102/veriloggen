import re
import tempfile
import pytest
from pyverilog.vparser.parser import VerilogParser
from veriloggen.verilog.from_verilog import VerilogReadVisitor

@pytest.fixture(scope="module")
def parser():
    with tempfile.TemporaryDirectory() as directory:
        yield VerilogParser(outputdir=directory, debug=False)


@pytest.mark.parametrize("spec", ["", "[7:0]", "signed [3:6]"])
def test_tri_import_and_regenerate(parser, spec):
    source = "module top(input a, output y); tri %s t; assign t=a; assign y=t; endmodule" % spec
    ast = parser.parse(source).description.definitions[0]
    mod = VerilogReadVisitor({'top': ast}).visit(ast)
    assert type(mod.variable['t']).__name__ == "Tri"
    out = mod.to_verilog()
    new_ast = parser.parse(out).description.definitions[0]
    obj = VerilogReadVisitor({'top': new_ast}).visit(new_ast).variable['t']
    assert type(obj).__name__ == "Tri"
    assert obj.signed == ("signed" in spec)
    assert re.search(r"assign\s+y\s*=\s*t",out)
    assert re.search(r"assign\s+t\s*=\s*a",out)
    assert spec.replace(" ","") in re.sub(r'\s+', '', out)
