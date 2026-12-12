from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
CONVERTER = ROOT / "tools" / "ppm2raster.py"


class RasterConversionTests(unittest.TestCase):
    def test_line_endings_preserve_first_pixel(self):
        pixels = bytes((10, 13, 255))
        headers = (b"P6\n1 1\n255\n", b"P6\r\n1 1\r\n255\r\n", b"P6\r1 1\r255\r")
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source.ppm"
            raster = Path(directory) / "card.ras"
            for header in headers:
                with self.subTest(header=header):
                    source.write_bytes(header + pixels)
                    subprocess.run([sys.executable, str(CONVERTER), str(raster), str(source)], check=True)
                    self.assertEqual(raster.read_bytes()[4 + 1796:], pixels)

    def test_mixed_duplex_matches_saved_raster(self):
        fixtures = ROOT / "testdata"
        with tempfile.TemporaryDirectory() as directory:
            raster = Path(directory) / "duplex.ras"
            subprocess.run(
                [sys.executable, str(CONVERTER), str(raster), str(fixtures / "photo_text.ppm"), str(fixtures / "bars.ppm")],
                check=True,
            )
            self.assertEqual(raster.read_bytes(), (fixtures / "duplex_mixed.ras").read_bytes())

    def test_truncated_ppm_fails_promptly(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source.ppm"
            source.write_bytes(b"P6\n# unfinished comment")
            raster = Path(directory) / "card.ras"
            result = subprocess.run(
                [sys.executable, str(CONVERTER), str(raster), str(source)],
                capture_output=True,
                timeout=5,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b"incomplete PPM comment", result.stderr)
