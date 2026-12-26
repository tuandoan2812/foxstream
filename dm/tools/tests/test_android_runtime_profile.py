"""Persisted launcher profiles, with native validation handled by t_android_runtime_profile.c."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
JAVA = ROOT / 'android/app/src/main/java/dev/nxnative/android'
TEST = ROOT / 'android/app/src/jvmtest/java/dev/nxnative/android/RuntimeProfileJvmTest.java'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class RuntimeProfileJvm(unittest.TestCase):
    def test_registry(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            stub = root / 'BuildConfig.java'
            stub.write_text('package dev.nxnative.android; final class BuildConfig { static final String NX_PROFILES = "01006BB00C6F0000\\tZelda\\t0\\t\\t0 main=' + 'b' * 32 + '"; }')
            subprocess.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', d, str(JAVA / 'Words.java'), str(JAVA / 'Profile.java'), str(TEST), str(stub)], check=True, capture_output=True)
            result = subprocess.run(['java', '-cp', d, 'dev.nxnative.android.RuntimeProfileJvmTest', d], check=True, capture_output=True, text=True)
            self.assertIn('catalog priority retained', result.stdout)


if __name__ == '__main__': unittest.main()
