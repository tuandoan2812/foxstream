"""Execute the actual ZCull sizing function on synthetic texture descriptors, without a GPU."""
import ctypes
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
CC = shutil.which('clang') or (shutil.which('cc') if os.name != 'nt' else None)


@unittest.skipUnless(CC, 'no native C compiler')
class ZCullSize(unittest.TestCase):
    def test_hardware_sizes(self):
        text = (ROOT / 'dm/gfx/nvn/hle_nvn.c').read_text(encoding='utf-8')
        body = re.search(r'static size_t zcull_size\(const nvn_texdesc \*d\) \{.*?^\}', text, re.S | re.M)
        self.assertIsNotNone(body)
        header = (ROOT / 'dm/gfx/nvn/include/nvn.h').read_text(encoding='utf-8')
        names = ['NVN_FORMAT_DEPTH16', 'NVN_FORMAT_DEPTH32F_STENCIL8', 'NVN_FORMAT_STENCIL8',
                 'NVN_TEXTURE_FLAGS_ZCULL_SUPPORT_STENCIL']
        constants = {name: int(re.search(r'\b' + name + r'\s*=\s*(0x[0-9a-fA-F]+|[0-9]+)', header)[1], 0) for name in names}
        code = 'typedef unsigned long long uint64_t; typedef __SIZE_TYPE__ size_t;\n'
        code += ''.join(f'#define {name} {value}\n' for name, value in constants.items())
        code += 'typedef struct { int width, height, depth, format, flags; } nvn_texdesc;\n'
        code += body[0] + '\n'
        code += '__attribute__((visibility("default"))) uint64_t probe(int w,int h,int l,int f,int flags) { nvn_texdesc d={w,h,l,f,flags}; return zcull_size(&d); }\n'
        if os.name == 'nt':
            code += 'int entry(void *module, unsigned long reason, void *reserved) { return 1; }\n'
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            src = tmp / 'zcull.c'
            src.write_text(code, encoding='utf-8')
            lib = tmp / ('zcull.dll' if os.name == 'nt' else 'zcull.so')
            args = [CC, '-O2', '-ffreestanding', '-shared', '-nostdlib']
            args += ['--target=x86_64-w64-windows-gnu', '-fuse-ld=lld', '-Wl,--entry,entry', '-Wl,--export-all-symbols'] if os.name == 'nt' else ['-fPIC']
            built = subprocess.run([*args, str(src), '-o', str(lib)], capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stderr)
            dll = ctypes.CDLL(str(lib))
            fn = dll.probe
            fn.argtypes = [ctypes.c_int] * 5
            fn.restype = ctypes.c_uint64
            depth, stencil, flag = (constants[name] for name in (names[0], names[2], names[3]))
            for w, h, layers, expected in [(1920, 1080, 1, 0xffe0), (1, 1, 1, 256), (32, 32, 1, 256),
                                            (33, 1, 1, 288), (64, 64, 6, 992), (64, 64, 0, 352)]:
                self.assertEqual(fn(w, h, layers, depth, 0), expected)
            self.assertEqual(fn(1920, 1080, 1, 0, 0), 0)
            self.assertEqual(fn(1920, 1080, 1, stencil, 0), 0)
            self.assertEqual(fn(1920, 1080, 1, stencil, flag), 0xffe0)
            if os.name == 'nt':
                # Windows keeps a loaded DLL locked, even after all calls returned.
                ctypes.windll.kernel32.FreeLibrary.argtypes = [ctypes.c_void_p]
                ctypes.windll.kernel32.FreeLibrary(dll._handle)


if __name__ == '__main__':
    unittest.main()
