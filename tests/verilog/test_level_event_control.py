"""A plain signal in Event() is sensitive to all value changes."""
import os
import subprocess
import tempfile
import unittest

import veriloggen
from veriloggen import Module, Delay, Event, Posedge, Negedge, Systask


def simulate(code):
    with tempfile.TemporaryDirectory() as directory:
        path = os.path.join(directory, 'test.v')
        binary = os.path.join(directory, 'sim')
        with open(path, 'w') as stream:
            stream.write(code)
        subprocess.run(['iverilog', '-g2012', '-s', 'test', '-o', binary, path],
                       check=True, capture_output=True)
        result = subprocess.run(['vvp', binary], check=True,
                                capture_output=True, text=True, timeout=10)
        return [line.strip() for line in result.stdout.splitlines()
                if line.startswith('event:')]


class LevelEventControlTest(unittest.TestCase):
    def test_plain_signals_and_explicit_edges(self):
        veriloggen.reset()
        module = Module('test')
        sig = module.Reg('sig', 4)
        module.Initial(sig(0), Delay(5), sig(1), Delay(5), sig(3),
                       Delay(5), sig(2), Delay(5), sig(7), Delay(5),
                       Systask('finish'))
        module.Initial(Delay(6), Event(sig), Systask('display', 'event: level %0d', sig))
        module.Initial(Delay(6), Event(Posedge(sig)),
                       Systask('display', 'event: posedge %0d', sig))
        module.Initial(Delay(6), Event(Negedge(sig)),
                       Systask('display', 'event: negedge %0d', sig))
        code = module.to_verilog()
        self.assertEqual(simulate(code), ['event: level 3',
                                          'event: negedge 2',
                                          'event: posedge 7'])

    def test_import_preserves_change_event(self):
        source = """
module test;
reg a;
initial begin
  a = 0; #5; a = 1; #5; a = 0; #5; a = 1; #5; $finish;
end
initial begin
  #6; @(a); $display("event: level %0d", a);
end
endmodule
"""
        veriloggen.reset()
        modules = veriloggen.from_verilog.read_verilog_module_str(source)
        self.assertEqual(simulate(source), ['event: level 0'])
        self.assertEqual(simulate(modules['test'].to_verilog()), ['event: level 0'])
