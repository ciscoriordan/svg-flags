"""Regression checks for standalone assets (run with unittest discover)."""
from pathlib import Path
import json
import math
import re
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
VARIANTS = ('circle', 'square', 'full-size', 'full-size-simplified')


class SVGAssetsTests(unittest.TestCase):
    def test_references_resolve_uniquely(self):
        for variant in VARIANTS:
            for path in (ROOT / variant).rglob('*.svg'):
                with self.subTest(path=path.relative_to(ROOT)):
                    root = ET.parse(path).getroot()
                    ids = [e.attrib['id'] for e in root.iter() if 'id' in e.attrib]
                    self.assertEqual(len(ids), len(set(ids)))
                    for element in root.iter():
                        for value in element.attrib.values():
                            for ref in re.findall(r'url\(#([^)]*)\)', value):
                                self.assertIn(ref, ids)

    def test_unsupported_svg_elements_are_absent(self):
        forbidden = {'mask', 'use', 'text', 'filter', 'marker', 'image', 'style'}
        for variant in VARIANTS:
            for path in (ROOT / variant).rglob('*.svg'):
                with self.subTest(path=path.relative_to(ROOT)):
                    tags = {e.tag.rsplit('}', 1)[-1] for e in ET.parse(path).iter()}
                    self.assertFalse(tags & forbidden, tags & forbidden)

    def test_australian_star_positions(self):
        # Flags Act 1953, Schedule 1, Tables A and B. The hoist is 5040 units.
        # Map each centre to (point count, outer radius), independent of draw order.
        expected = {
            (2520, 3780): (7, 756),  # Commonwealth
            (7560, 4200): (7, 360),  # Alpha
            (6300, 2205): (7, 360),  # Beta
            (7560, 840): (7, 360),   # Gamma
            (8680, 1869): (7, 360),  # Delta
            (8064, 2730): (5, 210),  # Epsilon
        }
        for variant in VARIANTS[2:]:
            with self.subTest(variant=variant):
                root = ET.parse(ROOT / variant / 'countries/au.svg').getroot()
                self.assertEqual(root.get('viewBox'), '0 0 10080 5040')
                stars = root.find("./{*}g[@fill='#fff']")
                self.assertIsNotNone(stars)
                self.assertIsNone(stars.get('transform'))
                self.assertEqual(len(stars), len(expected))
                remaining = expected.copy()
                for star in stars:
                    transform = star.get('transform')
                    self.assertIsNotNone(transform, 'Missing star placement after expanding <use>')
                    match = re.fullmatch(r'translate\((\d+)[, ]+(\d+)\)(?: scale\(([\d.]+)\))?', transform)
                    self.assertIsNotNone(match, transform)
                    x, y, scale = match.groups()
                    scale = float(scale or 1)
                    centre = (int(x), int(y))
                    self.assertIn(centre, remaining)
                    points, radius = remaining.pop(centre)
                    self.assertEqual(len(star), 1)
                    path = star.find('{*}path')
                    self.assertIsNotNone(path)
                    self.assertIsNone(path.get('transform'))
                    # Each path starts at its top tip and alternates outer and inner vertices.
                    vertices = path.get('d').removeprefix('M').removesuffix('z').split()
                    self.assertEqual(len(vertices), 2 * points)
                    for i, vertex in enumerate(vertices):
                        dx, dy = map(float, vertex.split(','))
                        angle = i * math.pi / points
                        r = radius if i % 2 == 0 else radius * 4 / 9
                        self.assertAlmostEqual(dx * scale, r * math.sin(angle), delta=1e-5, msg=centre)
                        self.assertAlmostEqual(dy * scale, -r * math.cos(angle), delta=1e-5, msg=centre)

    def test_israel_has_scalable_viewbox(self):
        for variant in VARIANTS[2:]:
            country = ROOT / variant / 'countries/il.svg'
            self.assertEqual(ET.parse(country).getroot().get('viewBox'), '0 0 1100 800')
            self.assertEqual(country.read_bytes(), (ROOT / variant / 'languages/he.svg').read_bytes())

    def test_israel_triangles_point_in_opposite_directions(self):
        # Both triangles formerly pointed upward. The lower triangle must have
        # a broad top edge and its apex below the flag's vertical midpoint.
        for variant in VARIANTS[2:]:
            for name in ('countries/il', 'languages/he'):
                root = ET.parse(ROOT / variant / (name + '.svg')).getroot()
                triangles = [e for e in root if e.get('stroke') == '#0038B8']
                self.assertEqual(len(triangles), 2)
                self.assertIn('L550.00001 254.29492', triangles[0].get('d'))
                self.assertIn('L550 545.70508', triangles[1].get('d'))

    def test_regional_languages_have_every_variant(self):
        for code in ('en-ca', 'en-us', 'es-mx', 'es-us', 'fr-ca', 'fr-ca-qc', 'pt-br'):
            for variant in VARIANTS:
                path = ROOT / variant / 'languages' / f'{code}.svg'
                self.assertTrue(path.exists(), path)
                if variant.startswith('full-size'):
                    self.assertEqual(ET.parse(path).getroot().get('viewBox'), '0 0 900 600')

    def test_restored_subdivisions_keep_source_proportions(self):
        recipes = json.loads((ROOT / 'scripts/subdivisions/flags.json').read_text())['flags']
        sources = json.loads((ROOT / 'scripts/subdivisions/sources.json').read_text())
        for code, recipe in recipes.items():
            if not recipe.get('full_size_only'):
                continue
            with self.subTest(code=code):
                full = ROOT / 'full-size/states' / (code + '.svg')
                root = ET.parse(full).getroot()
                viewbox = [float(x) for x in root.get('viewBox').split()]
                source = sources[code]['revision']
                self.assertAlmostEqual(viewbox[2] / viewbox[3], source['width'] / source['height'], delta=0.005)
                self.assertNotEqual(full.read_bytes(), (ROOT / 'square/states' / (code + '.svg')).read_bytes())
                self.assertEqual(full.read_bytes(), (ROOT / 'full-size-simplified/states' / (code + '.svg')).read_bytes())

    def test_mexico_has_standard_border(self):
        self.assertIn('<!-- border --><circle cx="256" cy="256" r="256" fill="none" stroke="#cdcfd3" stroke-width="16"/>',
                      (ROOT / 'circle/countries/mx.svg').read_text())


if __name__ == '__main__':
    unittest.main()
