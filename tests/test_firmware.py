import shutil
import subprocess
from tempfile import TemporaryDirectory
from pathlib import Path
import unittest

from pulsesense.core import Sample
from research.traces import synthetic


@unittest.skipUnless(shutil.which('g++'), 'Native sketch harness needs g++')
class Protocol(unittest.TestCase):
    def test_original_sketch(self):
        self.run_sketch('firmware.cpp')

    def test_touch_sketch(self):
        self.run_sketch('touch.cpp')

    def run_sketch(self, filename):
        with TemporaryDirectory() as tmp:
            for header in ('SPI.h', 'Adafruit_ILI9341.h', 'Adafruit_GFX.h',
                           'Preferences.h', 'XPT2046_Touchscreen.h'):
                (Path(tmp)/header).touch()
            exe = Path(tmp)/'probe.exe'
            source = Path(__file__).with_name(filename)
            subprocess.run(['g++', '-std=c++17', '-I', tmp, str(source), '-o', str(exe)], check=True)
            frames = [Sample(), *synthetic('mixed', 123)]
            data = ''.join(x.packet().decode() for x in frames)
            process = subprocess.run([str(exe)], input=data, stdout=subprocess.PIPE,
                                     text=True, check=True, timeout=15)
            self.assertEqual(data, process.stdout)
