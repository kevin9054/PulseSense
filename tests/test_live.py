import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from pulsesense.core import Sample
from pulsesense.live import handshake, select_port, stream
from pulsesense.sources import Sensors, latest, parse_gpu, read_log

# Reduced LHM fixture. AMD graphics includes a decoy with the same label.
IDS = ',/amdcpu/0/temperature/0,/amdcpu/0/load/0,/amdcpu/0/power/0,/gpu-amd/0/temperature/0,' \
      '/gpu-nvidia/0/temperature/0,/gpu-nvidia/0/load/0,/gpu-nvidia/0/power/0,/gpu-nvidia/0/load/1'
NAMES = 'Time,Core (Tctl/Tdie),CPU Total,Package,GPU Core,GPU Core,GPU Core,GPU Package,GPU Memory'
ROW = '12:34:56,51.5,2.3,38.5,99,46,0,11.6,31.7'


class LogTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.log = self.folder/'LibreHardwareMonitorLog-a.csv'
        self.log.write_text('\n'.join([IDS, NAMES, ROW, 'partial,52']), encoding='utf-8-sig')

    def test_last_complete_row_and_zero(self):
        x, _ = read_log(self.log)
        self.assertEqual(x, (52, 2, 38, 46, 0, 12, -1, 32))

    def test_header_order_and_decimal_comma(self):
        text = '\n'.join([NAMES, IDS, ROW, '']).replace(',', ';').replace('51.5', '51,5')
        self.log.write_text(text, encoding='utf-8')
        self.assertEqual(read_log(self.log)[0].cpu_temp, 52)

    def test_stale_and_rotation(self):
        os.utime(self.log, (5, 5))
        with self.assertRaises(ValueError):
            latest([self.folder], 12)
        new = self.folder/'LibreHardwareMonitorLog-b.csv'
        new.write_bytes(self.log.read_bytes())
        os.utime(new, (11, 11))
        self.assertEqual(latest([self.folder], 12)[1][0], new)

    def test_no_complete_row(self):
        self.log.write_text(IDS + '\n' + NAMES + '\n' + ROW)
        with self.assertRaises(ValueError):
            read_log(self.log)

    def test_fallback_and_duplicate(self):
        fake = Mock()
        fake.cpu_percent.return_value = 5
        fake.virtual_memory.return_value.percent = 40
        with patch.dict('sys.modules', psutil=fake), patch('pulsesense.sources.nvidia', return_value=(43, 1, 9, 25)):
            sensors = Sensors(self.folder)
            self.assertEqual(sensors.sample()[1], 'csv')
            self.assertEqual(sensors.sample()[1], 'repeat')
            sensors.last_change -= 7
            x, status = sensors.sample()
            self.assertTrue(status.startswith('fallback'))
            self.assertEqual(x, (-1, 5, -1, 43, 1, 9, 40, 25))

    def test_nvidia_select_and_missing(self):
        self.assertEqual(parse_gpu('RTX 4090,56,40,51,2000,8000\nRTX 4070 SUPER,44,0,N/A,32,128'),
                         (44, 0, -1, 25))


class HostTests(TestCase):
    def test_packets(self):
        self.assertEqual(Sample(52, 2, 38, 46, 0, 12, 55, 32).packet(), b'M,52,2,38,46,0,12,55,32\n')
        with self.assertRaises(ValueError):
            Sample(cpu_load=101).packet()

    def test_never_guess_bluetooth(self):
        ports = [SimpleNamespace(device='COM5', description='Bluetooth')]
        self.assertIsNone(select_port(ports, None))
        ports.append(SimpleNamespace(device='COM6', description='USB CH343'))
        self.assertEqual(select_port(ports, None), 'COM6')
        ports.append(SimpleNamespace(device='COM9', description='USB CH343'))
        with self.assertRaises(SystemExit):
            select_port(ports, None)
        self.assertEqual(select_port(ports, 'COM9'), 'COM9')

    def test_handshake(self):
        device = Mock()
        device.readline.side_effect = [b'boot', b'PCMON1\r\n']
        self.assertTrue(handshake(device))
        device.readline.side_effect = None
        device.readline.return_value = b'not a monitor'
        self.assertFalse(handshake(device))
        device.write.assert_not_called()

    def test_stream_and_encoding(self):
        args = SimpleNamespace(log_dir=None, policy='adaptive', seconds=6)
        usb = Mock(in_waiting=0)
        usb.write.side_effect = len
        x = Sample(cpu_temp=40)
        with patch('pulsesense.live.Sensors') as source, patch('pulsesense.live.time') as clock, \
                patch('builtins.print'):
            source.return_value.sample.return_value = (x, 'csv')
            clock.process_time.return_value = 0.0
            clock.monotonic.side_effect = [0, 0, 0, .1, .1, 1, 1.1, 1.1, 3, 3.1]
            stream(args, usb, None)
            self.assertEqual(source.return_value.sample.call_count, 3)
            self.assertEqual([c.args[0] for c in usb.write.call_args_list], [x.packet()] * 3)
