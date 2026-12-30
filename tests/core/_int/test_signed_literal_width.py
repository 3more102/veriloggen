import pytest

from veriloggen import Cat, Int, Module
from veriloggen.core.vtypes import get_width


@pytest.mark.parametrize("literal,width,emitted", [
    ("4'shF", 4, "4'shf"),
    ("9'sd257", 9, "9'sd257"),
    ("7'so177", 7, "7'so177"),
    ("3'sb111", 3, "3'sb111"),
    ("1_2'sh0_FF", 12, "12'shff"),
    ("8'shXZ", 8, "8'shXZ"),
    ("5'sb1x0z1", 5, "5'sb1x0z1"),
    ("7'sdz", 7, "7'sdz"),
])
def test_sized_signed_string_literal(literal, width, emitted):
    constant = Int(literal)
    assert constant.signed
    assert get_width(constant) == width
    assert str(constant) == emitted
    module = Module("signed_literal")
    module.Localparam("value", constant)
    module.Localparam("concat", Cat(constant, Int(1, width=1)))
    code = module.to_verilog()
    assert "localparam value = %s;" % emitted in code
    assert "localparam concat = { %s, 1'd1 };" % emitted in code


@pytest.mark.parametrize("literal,expected_width,expected_signed", [
    ("5'h1f", 5, False), ("7'd42", 7, False),
    ("'shF", 32, True), ("19", 32, False), ("'b1", 32, False),
])
def test_existing_literal_width_controls(literal, expected_width, expected_signed):
    constant = Int(literal)
    assert get_width(constant) == expected_width
    assert constant.signed == expected_signed


def test_explicit_width_override():
    constant = Int("4'shF", width=12)
    assert get_width(constant) == 12
    assert str(constant) == "12'shf"
