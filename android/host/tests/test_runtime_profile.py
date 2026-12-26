"""Runtime profiles use the surveyed game's ABI, not another game's presets."""
import importlib.util
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'dm/games'))
import game
import runtime_profile as rp


class RuntimeProfile(unittest.TestCase):
    def make(self, sw2=False):
        g = rp.generic(game, ROOT, sw2)
        g.id = ('04' if sw2 else '01') + '00000000AA0000'
        g.rows = [(k, [g.id] if k in ('title_id', 'program_id') else v) for k, v in g.rows]
        return g

    def test_both_platforms_export_without_catalog_entry(self):
        for sw2 in (False, True):
            with self.subTest(sw2=sw2), tempfile.TemporaryDirectory() as d:
                g = self.make(sw2)
                rp.export(g, Path(d))
                data = dict(l.split('\t', 1) for l in (Path(d) / 'native.tsv').read_text().splitlines())
                self.assertEqual(data['ID'], g.id)
                self.assertEqual(int(data['PROGRAM_ID']), int(g.id, 16))
                self.assertEqual(data['MODULES'], 'main sdk')
                self.assertEqual(int(data['APP_POOL']), 0x240000000 if sw2 else 0xCD500000)
                self.assertEqual(data['schema'], rp.SCHEMA)
                self.assertEqual(set(data), rp.FIELDS | {'schema'})
                self.assertTrue((Path(d) / 'launcher.tsv').read_text().startswith(g.id + '\t'))

    def test_invalid_guesses_are_not_published(self):
        for key, value in [('name', 'bad\tname'), ('modules', 'main ../../sdk'), ('mem_reserve', '0x10000000000'),
                           ('mem_alias', '0x140000000'), ('core_mask', '0'), ('modules', 'sdk')]:
            with self.subTest(key=key, value=value), tempfile.TemporaryDirectory() as d:
                g = self.make()
                g.rows = [(k, v) for k, v in g.rows if k != key] + [(key, [value])]
                with self.assertRaises(ValueError): rp.export(g, Path(d))
                self.assertFalse((Path(d) / 'launcher.tsv').exists())

    def test_catalog_preserves_known_rows_and_has_empty_generic_recipes(self):
        spec = importlib.util.spec_from_file_location('android_catalog', ROOT / 'android/host/catalog.py')
        catalog = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(catalog)
        with tempfile.TemporaryDirectory() as d:
            catalog.generate(['01006BB00C6F0000', '04000470212CE000'], Path(d))
            text = (Path(d) / 'catalog.inc').read_text()
            self.assertIn('"01006BB00C6F0000"', text)
            self.assertIn('"04000470212CE000"', text)
            self.assertIn('#define DM_RUNTIME_SW1 2', text)
            self.assertIn('#define DM_RUNTIME_SW2 3', text)
            header = (Path(d) / 'game_profile.h').read_text()
            for key in rp.NUMBERS:
                self.assertIn(f'#define DM_GAME_{key} (dm_selected->p_{key.lower()})', header)


if __name__ == '__main__': unittest.main()
