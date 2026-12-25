"""Packed part-selects of indexed unpacked array elements (#47)."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import veriloggen as vg
from veriloggen.core import vtypes


class ArrayWordSliceTest(unittest.TestCase):
    def setUp(self):
        vg.reset()

    def test_reported_array_word_slice(self):
        m = vg.Module('test')
        words = m.Wire('words', 8, 2)
        result = m.Output('result', 2)
        result.assign(words[0][0:2])
        self.assertIn('assign result = words[0][1:0];', m.to_verilog())

    def test_incomplete_dimension_and_bit_select_rejected(self):
        m = vg.Module('test_invalid')
        matrix = m.Wire('matrix', 8, (2, 2))
        vector = m.Wire('vector', 8)
        with self.assertRaises(TypeError):
            vtypes.Slice(matrix[0], 1, 0)
        with self.assertRaises(TypeError):
            vtypes.Slice(vector[0], 0, 0)
        with self.assertRaises(TypeError):
            vtypes.Slice(matrix[0][0][0], 0, 0)

    def test_native_dynamic_nested_and_lhs_slices(self):
        if not shutil.which('iverilog') or not shutil.which('vvp'):
            self.skipTest('Icarus Verilog is unavailable')
        m = vg.Module('dut')
        idx = m.Input('idx')
        payload = m.Input('payload', 3)
        low = m.Output('low', 2)
        nested = m.Output('nested', 3)
        full = m.Output('full', 8)
        words = m.Wire('words', 8, 2)
        matrix = m.Wire('matrix', 8, (2, 2))
        writes = m.Wire('writes', 8, 2)
        words[0].assign(vg.Int(0xA6, 8))
        words[1].assign(vg.Int(0x35, 8))
        matrix[0][0].assign(vg.Int(0x3C, 8))
        matrix[1][0].assign(vg.Int(0x08, 8))
        low.assign(words[idx][0:2])
        nested.assign(matrix[idx][0][2:5])
        writes[0][0:2].assign(vg.Int(1, 2))
        writes[0][2:5].assign(payload)
        writes[0][5:8].assign(vg.Int(5, 3))
        full.assign(writes[0])

        code = m.to_verilog()
        self.assertIn('words[idx][1:0]', code)
        self.assertIn('matrix[idx][0][4:2]', code)
        self.assertIn('assign writes[0][4:2] = payload;', code)
        tb = """
module tb;
reg idx;
reg [2:0] payload;
wire [1:0] low;
wire [2:0] nested;
wire [7:0] full;
integer i,j;
dut inst(.idx(idx),.payload(payload),.low(low),.nested(nested),.full(full));
initial begin
  for (i=0;i<2;i=i+1) begin
    for (j=0;j<8;j=j+1) begin
      idx=i; payload=j; #1;
      if (low !== (i ? 2'd1 : 2'd2)) $fatal(1,"dynamic slice");
      if (nested !== (i ? 3'd2 : 3'd7)) $fatal(1,"nested slice");
      if (full !== {3'd5,payload,2'd1}) $fatal(1,"lhs slice");
    end
  end
  $display("PASS 16 array-word slice vectors");
  $finish;
end
endmodule
"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            (path / 'dut.v').write_text(code)
            (path / 'tb.v').write_text(tb)
            subprocess.run(['iverilog', '-g2012', '-s', 'tb', '-o', 'run',
                            'dut.v', 'tb.v'], cwd=directory, check=True)
            result = subprocess.run(['vvp', 'run'], cwd=directory, check=True,
                                    stdout=subprocess.PIPE, text=True)
            self.assertIn('PASS 16 array-word slice vectors', result.stdout)


if __name__ == '__main__':
    unittest.main()
