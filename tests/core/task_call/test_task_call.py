"""Regression for #60: task calls emitted as Verilog statements."""
import re
import shutil
import subprocess

import pytest

import veriloggen as vg


def make_task_module():
    module = vg.Module("task_module")
    clk = module.Input("CLK")
    reset = module.Input("reset")
    a = module.Input("a", 8)
    b = module.Input("b", 8)
    result = module.OutputReg("result", 8)

    update = vg.Task("update_result")
    lhs = update.Input("lhs", 8)
    rhs = update.Input("rhs", 8)
    update.Body(result(lhs + rhs, blk=True))
    module.add_task(update)

    clear = vg.Task("clear_result")
    clear.Body(result(0, blk=True))
    module.add_task(clear)

    module.Always(vg.Posedge(clk))(
        vg.If(reset)(clear.call()).Else(update.call(a, b + 1))
    )
    return module


def test_reported_single_argument_task():
    module = vg.Module("single_task")
    clk = module.Input("CLK")
    a = module.Input("a")
    init_task = vg.Task("init")
    init_task.Input("a")
    init_task.Body()
    module.add_task(init_task)
    module.Always(vg.Posedge(clk))(init_task.call(a))
    assert "init(a);" in module.to_verilog()


def test_task_call_syntax():
    generated = make_task_module().to_verilog()
    assert re.search(r"update_result\(a,\s*\(?b\s*\+\s*1\)?\);", generated)
    assert "clear_result;" in generated


def test_task_call_iverilog(tmp_path):
    if not shutil.which("iverilog") or not shutil.which("vvp"):
        pytest.skip("Icarus Verilog required for emitted RTL semantics")
    rtl = tmp_path / "task_module.v"
    rtl.write_text(make_task_module().to_verilog())
    bench = tmp_path / "bench.v"
    bench.write_text("""
module tb;
  reg CLK=0, reset=1;
  reg [7:0] a=0, b=0;
  wire [7:0] result;
  task_module dut(CLK, reset, a, b, result);
  task check;
    input [7:0] wanted;
    begin
      #5; CLK=1; #1;
      if (result !== wanted) $fatal(1, "wrong task result %d expected %d", result, wanted);
      #4; CLK=0;
    end
  endtask
  initial begin
    check(0);
    reset=0; a=4; b=5; check(10);
    a=250; b=10; check(5);
    reset=1; check(0);
    $display("PASS: zero-arg task, two-arg task, expression argument and wraparound");
    $finish;
  end
endmodule
""")
    executable = tmp_path / "task.vvp"
    subprocess.run(["iverilog", "-g2005", "-s", "task_module", "-o", str(tmp_path / "dut.vvp"), str(rtl)],
                   check=True, capture_output=True, text=True)
    subprocess.run(["iverilog", "-g2012", "-s", "tb", "-o", str(executable), str(rtl), str(bench)],
                   check=True, capture_output=True, text=True)
    result = subprocess.run(["vvp", str(executable)], check=True, capture_output=True, text=True)
    assert "PASS: zero-arg task, two-arg task, expression argument and wraparound" in result.stdout
