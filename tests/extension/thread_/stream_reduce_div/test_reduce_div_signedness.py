import subprocess

import pytest
import veriloggen
from veriloggen import Module, Delay, Systask, simulation
import veriloggen.thread as vthread
from veriloggen.stream import div


def build_reduce_div(rhs_signed, signed, initval):
    veriloggen.reset()
    m = Module('test')
    clk = m.Reg('CLK', initval=0)
    rst = m.Reg('RST', initval=0)
    ram_a = vthread.RAM(m, 'ram_a', clk, rst, 8, 4)
    ram_b = vthread.RAM(m, 'ram_b', clk, rst, 8, 4)
    strm = vthread.Stream(m, 'mystream', clk, rst, datawidth=8)
    a = strm.source('a', datawidth=8, signed=rhs_signed)
    z, valid = strm.ReduceDivValid(a, 1, initval=initval, width=8, signed=signed)
    strm.sink(z, 'z', when=valid, when_name='z_valid')

    def comp():
        ram_a.write(0, 128)
        ram_a.write(1, 16)
        ram_a.write(2, 254)
        for i in range(3):
            strm.set_source('a', ram_a, i, 1)
            strm.set_sink('z', ram_b, i, 1)
            strm.run()
            strm.join()
        for i in range(3):
            result = ram_b.read(i)
            print('RESULT %d %d' % (i, result))
        vthread.finish()

    th = vthread.Thread(m, 'th', clk, rst, comp)
    th.start()
    simulation.setup_clock(m, clk, hperiod=5)
    init = simulation.setup_reset(m, rst, m.make_reset(), period=100)
    init.add(Delay(100000), Systask('finish'))
    return m


def run_iverilog(tmp_path, *sources):
    compiled = tmp_path / 'test.vvp'
    subprocess.check_call(['iverilog', '-g2005', '-s', 'test', '-o', str(compiled)]
                          + [str(s) for s in sources])
    return subprocess.check_output(['vvp', str(compiled)], universal_newlines=True)


@pytest.mark.parametrize('rhs_signed,signed,initval,expected', [
    (False, True, -128, [-1, -8, 0]),
    (True, True, -128, [1, -8, 64]),
    (False, False, 128, [1, 8, 0]),
])
def test_reduce_div_signedness(tmp_path, rhs_signed, signed, initval, expected):
    source = tmp_path / 'reduce.v'
    build_reduce_div(rhs_signed, signed, initval).to_verilog(str(source))
    lines = run_iverilog(tmp_path, source).splitlines()
    observed = [tuple(map(int, line.split()[1:]))
                for line in lines if line.startswith('RESULT')]
    assert observed == list(enumerate(expected))


@pytest.mark.parametrize('a_signed,b_signed', [(False, True), (True, False),
                                               (True, True), (False, False)])
def test_divider_operand_signs(tmp_path, a_signed, b_signed):
    # Exhaustive 4-bit combinations with nonzero divisor and representable
    # quotient; check raw remainder bits too. No overflow/zero-divisor claims.
    o_signed = a_signed or b_signed
    lower, upper = (-8, 7) if o_signed else (0, 15)
    def decode(bits, signed):
        return bits - 16 if signed and bits & 8 else bits

    cases = []
    for a_bits in range(16):
        for b_bits in range(1, 16):
            a, b = decode(a_bits, a_signed), decode(b_bits, b_signed)
            q = abs(a) // abs(b) * (-1 if (a < 0) != (b < 0) else 1)
            if lower <= q <= upper:
                r = a - q * b
                cases.append((a_bits, b_bits, q & 15, r & 15))

    statements = []
    for a_bits, b_bits, q_bits, r_bits in cases:
        statements.append(
            "a = 4'd%d; b = 4'd%d; repeat(10) @(negedge clk); "
            "if (!valid || quotient !== 4'd%d || remainder !== 4'd%d) begin "
            "$display(\"MISMATCH a=%%d b=%%d q=%%d r=%%d\",a,b,quotient,remainder); "
            "failures = failures + 1; end" %
            (a_bits, b_bits, q_bits, r_bits))
    tb = tmp_path / 'tb.v'
    tb.write_text("""
module test;
reg clk=0; always #5 clk=~clk;
reg rst=1;
reg [3:0] a=0,b=1;
wire [3:0] quotient,remainder;
wire valid;
integer failures=0;
Divider #(.W_D(4), .A_SIGNED(%d), .B_SIGNED(%d), .O_SIGNED(%d))
  dut(.CLK(clk), .RST(rst), .in_a(a), .in_b(b), .update(1'b1),
      .enable(1'b1), .rslt(quotient), .mod(remainder), .valid(valid));
initial begin
  repeat(3) @(negedge clk); rst=0;
  %s
  $display("FAILURES %%d", failures);
  $finish;
end
endmodule
""" % (a_signed, b_signed, o_signed, '\n'.join(statements)))
    veriloggen.reset()
    divider = tmp_path / 'divider.v'
    div.get_div().to_verilog(str(divider))
    output = run_iverilog(tmp_path, divider, tb)
    assert 'FAILURES           0' in output, output
