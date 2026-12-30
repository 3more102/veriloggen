from pathlib import Path
import subprocess
import tempfile

import veriloggen


def make_delayed_module(ldelay, rdelay, blocking):
    m = veriloggen.Module("dut")
    clk = m.Input("clk")
    d = m.Input("d", 8)
    q = m.OutputReg("q", 8)
    m.Always(veriloggen.Posedge(clk))(
        q(d, blk=blocking, ldelay=ldelay, rdelay=rdelay)
    )
    return m


def test_generated_always_delay_controls():
    for blocking in (False, True):
        for ldelay, rdelay in ((3, None), (None, 4), (0, None), (None, 0)):
            code = make_delayed_module(ldelay, rdelay, blocking).to_verilog()
            if ldelay is not None:
                assert "#%d q" % ldelay in code
            if rdelay is not None:
                op = "=" if blocking else "<="
                assert "q %s #%d d" % (op, rdelay) in code


def test_generated_always_delays_with_icarus():
    for blocking in (False, True):
        for ldelay, rdelay in ((3, None), (None, 3)):
            code = make_delayed_module(ldelay, rdelay, blocking).to_verilog()
            # Input changes before the assignment's scheduled time. A leading
            # delay samples the later input; intra-assignment delay captures it
            # at the triggering edge.
            expected = 23 if ldelay is not None else 11
            bench = """
module tb;
  reg clk=0;
  reg [7:0] d=11;
  wire [7:0] q;
  dut u(clk,d,q);
  initial begin
    #1 clk=1;
    #1 d=23;
    #1;
    if(q !== 8'hxx) $fatal(1,"updated before delay");
    #2;
    if(q !== 8'dEXPECTED) $fatal(1,"wrong delayed sample");
    $finish;
  end
endmodule
""".replace("EXPECTED", str(expected))
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder)
                src = path / "dut.v"
                exe = path / "sim"
                src.write_text(code + bench)
                subprocess.run(["iverilog", "-g2012", "-s", "tb", "-o", str(exe), str(src)], check=True)
                subprocess.run(["vvp", str(exe)], check=True)
