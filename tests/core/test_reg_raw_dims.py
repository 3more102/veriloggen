import re
import shutil
import subprocess

import veriloggen


def test_reg_preserves_explicit_unpacked_bounds(tmp_path):
    module = veriloggen.Module('top')
    high = module.Parameter('HIGH', 7)
    low = module.Parameter('LOW', 3)
    module.Reg('mem', width=8, raw_dims=((high, low), (4, 1)))
    module.Reg('legacy', width=8, dims=(5,))
    source = module.to_verilog()
    assert re.search(r'\bmem\s*\[HIGH:LOW\]\s*\[4:1\]', source)
    assert re.search(r'\blegacy\s*\[0:5-1\]', source)
    if shutil.which('iverilog'):
        path = tmp_path / 'top.v'
        path.write_text(source)
        subprocess.run(['iverilog', '-g2012', '-tnull', str(path)], check=True)
