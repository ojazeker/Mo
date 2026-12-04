import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from app.app import app
from app import netswitch
from app.routes import admin

spec = importlib.util.spec_from_file_location(
    'mo_wifi_setup', Path(__file__).resolve().parents[1] / 'scripts/deploy/mo-wifi-setup.py'
)
wifi_setup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wifi_setup)


class WifiProfileTests(unittest.TestCase):
    def test_saves_profile_without_putting_password_in_command(self):
        with tempfile.TemporaryDirectory() as directory:
            profile = Path(directory) / 'home.nmconnection'
            with mock.patch.object(wifi_setup, 'PROFILE', profile), \
                 mock.patch.object(wifi_setup.subprocess, 'run') as run:
                run.return_value.returncode = 0
                wifi_setup.save_profile({'ssid': 'My Wi-Fi', 'security': 'wpa-psk', 'password': 'test\\password'})
                self.assertIn('ssid=77;121;32;87;105;45;70;105;\n', profile.read_text())
                self.assertIn('psk=test\\\\password\n', profile.read_text())
                self.assertEqual(profile.stat().st_mode & 0o777, 0o600)
                self.assertNotIn('test\\password', str(run.call_args))

    def test_failed_load_restores_previous_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            profile = Path(directory) / 'home.nmconnection'
            profile.write_text('old profile')
            with mock.patch.object(wifi_setup, 'PROFILE', profile), \
                 mock.patch.object(wifi_setup.subprocess, 'run') as run:
                run.return_value.returncode = 1
                with self.assertRaises(RuntimeError):
                    wifi_setup.save_profile({'ssid': 'New', 'security': 'open', 'password': ''})
                self.assertEqual(profile.read_text(), 'old profile')

    def test_rejects_invalid_password_and_ssid(self):
        for data in (
            {'ssid': 'Net\n[connection]', 'security': 'open', 'password': ''},
            {'ssid': 'Net', 'security': 'wpa-psk', 'password': 'short'},
        ):
            with self.subTest(data=data), self.assertRaises(ValueError):
                wifi_setup.save_profile(data)


class WifiRouteTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_unauthenticated_requests_are_rejected(self):
        self.assertEqual(self.client.post('/api/admin/wifi/scan').status_code, 401)
        self.assertEqual(self.client.post('/api/admin/wifi', json={}).status_code, 401)

    def test_scan_unescapes_names_and_save_uses_stdin(self):
        with self.client.session_transaction() as session:
            session['admin'] = True
        with mock.patch.object(admin.subprocess, 'run') as run:
            run.return_value.returncode = 0
            run.return_value.stdout = 'Name\\:one:WPA2:99\nBack\\\\:--:70\n'
            response = self.client.post('/api/admin/wifi/scan')
            self.assertEqual([x['ssid'] for x in response.json['networks']], ['Name:one', 'Back\\'])
            response = self.client.post('/api/admin/wifi', json={
                'ssid': 'Name:one', 'security': 'wpa-psk', 'password': 'secret123',
            })
            self.assertEqual(response.status_code, 200)
            self.assertNotIn('secret123', str(run.call_args.args))
            self.assertEqual(json.loads(run.call_args.kwargs['input'])['password'], 'secret123')

    def test_new_profile_takes_precedence_over_old_home(self):
        with mock.patch.object(netswitch.subprocess, 'run') as run:
            run.return_value.stdout = 'old-home:wifi\nmomir-ap:wifi\nmo-admin-home:wifi\n'
            self.assertEqual(netswitch.find_home_conn(), 'mo-admin-home')

    def test_failed_home_connection_falls_back_to_hotspot(self):
        with mock.patch.object(netswitch, 'gpio_export'), \
             mock.patch.object(netswitch, 'gpio_unexport'), \
             mock.patch.object(netswitch, 'enable_pull_up'), \
             mock.patch.object(netswitch.time, 'sleep'), \
             mock.patch.object(netswitch, 'gpio_read', return_value=0), \
             mock.patch.object(netswitch, 'gpio_write') as led, \
             mock.patch.object(netswitch, 'find_home_conn', return_value='mo-admin-home'), \
             mock.patch.object(netswitch, 'nmcli_up', side_effect=[False, True]) as up:
            netswitch.main()
            self.assertEqual(up.call_args_list, [mock.call('mo-admin-home'), mock.call('momir-ap')])
            led.assert_called_with(netswitch.GPIO_LED, 0)
