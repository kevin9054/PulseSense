import shutil
import subprocess
import sys
import zipfile
from tempfile import TemporaryDirectory
from pathlib import Path
import unittest

from pulsesense.core import Sample
from research.traces import synthetic


class OfflineExporter(unittest.TestCase):
    def test_embedded_sources(self):
        script = Path(__file__).resolve().parents[1]/'tools'/'sync_wait_usb.py'
        subprocess.run([sys.executable, str(script), '--check'], check=True)


@unittest.skipUnless(shutil.which('g++'), 'Native sketch harness needs g++')
class Protocol(unittest.TestCase):
    def test_original_sketch(self):
        self.run_sketch('firmware.cpp')

    def test_touch_sketch(self):
        self.run_sketch('touch.cpp')

    @unittest.skipUnless(shutil.which('node'), 'Offline GIF exporter needs Node.js 18+ for tests')
    def test_gif_exports(self):
        with TemporaryDirectory() as output:
            script = Path(__file__).with_name('wait_usb.js')
            subprocess.run(['node', str(script), output], timeout=15, check=True)
            for mode, name, source in [('fixed', 'PCMonitorGIF', 'firmware.cpp'),
                                       ('touch', 'PulseSenseTouchGIF', 'touch.cpp')]:
                with self.subTest(mode=mode):
                    self.run_sketch(source, Path(output)/(mode+'.zip'), name)

    def run_sketch(self, filename, archive=None, name=None):
        with TemporaryDirectory() as tmp:
            flags = []
            if archive:
                with zipfile.ZipFile(archive) as z:
                    self.assertCountEqual(z.namelist(), [f'{name}/{name}.ino',
                                          f'{name}/src/WaitPlayer.h', f'{name}/src/WaitFrames.h'])
                    self.assertIsNone(z.testzip())
                    z.extractall(tmp)
                flags.append('-DTEST_WAIT_GIF')
            for header in ('SPI.h', 'Adafruit_ILI9341.h', 'Adafruit_GFX.h',
                           'Preferences.h', 'XPT2046_Touchscreen.h'):
                (Path(tmp)/header).touch()
            exe = Path(tmp)/'probe.exe'
            source = Path(__file__).with_name(filename)
            subprocess.run(['g++', '-std=c++17', *flags, '-I', tmp, str(source), '-o', str(exe)], check=True)
            frames = [Sample(), *synthetic('mixed', 123)]
            data = ''.join(x.packet().decode() for x in frames)
            process = subprocess.run([str(exe)], input=data, stdout=subprocess.PIPE,
                                     text=True, check=True, timeout=15)
            self.assertEqual(data, process.stdout)
