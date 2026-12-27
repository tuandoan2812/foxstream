"""Decision, rollback, identity and rule validation on the JVM; no game files needed."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
APP = ROOT / 'android/app/src'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class CompatibilityTrials(unittest.TestCase):
    def test_decisions(self):
        with tempfile.TemporaryDirectory() as folder:
            sources = [APP / 'main/java/dev/nxnative/android/CompatEngine.java',
                       APP / 'jvmtest/java/dev/nxnative/android/CompatEngineJvmTest.java']
            compiled = subprocess.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', folder,
                                       *map(str, sources)], capture_output=True, text=True)
            self.assertEqual(compiled.returncode, 0, compiled.stderr)
            result = subprocess.run(['java', '-cp', folder, 'dev.nxnative.android.CompatEngineJvmTest',
                                     str(APP / 'main/res/raw/compat_rules.tsv')],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('compatibility checks passed', result.stdout)
            print(result.stdout.strip())


if __name__ == '__main__':
    unittest.main()
