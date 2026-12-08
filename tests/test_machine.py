"""Tipo de máquina que o Vigil mostra (server/machine.py): a deteção é uma função pura, testada com o que cada sistema expõe."""
import unittest

try:
    from test_panel import shared_session  # noqa: F401  (prepara a pasta de dados temporária)
except ImportError:
    from tests.test_panel import shared_session  # noqa: F401
from server import machine, store

classify = machine.classify


class ClassifyTests(unittest.TestCase):
    def test_macs_running_linux(self):
        self.assertEqual(classify('Apple Inc.', 'Macmini8,1', 35)['kind'], 'mac-mini')                    # Mac mini T2
        self.assertEqual(classify('Apple Inc.', 'iMac19,1', 13)['kind'], 'imac')
        self.assertEqual(classify('Apple Inc.', 'MacBookPro15,2', 10)['kind'], 'macbook')
        self.assertEqual(classify('Apple Inc.', 'MacPro7,1', 7)['kind'], 'mac-pro')
        self.assertEqual(classify(None, None, devtree='Apple Mac mini (M1, 2020)')['kind'], 'mac-mini')   # Asahi Linux
        self.assertEqual(classify(None, None, devtree='Apple Mac Studio (M1 Max, 2022)')['kind'], 'mac-studio')
        self.assertEqual(classify('Apple', 'Mac13,1', system_name='Darwin')['kind'], 'mac-studio')
        self.assertEqual(classify('Apple Inc.', 'Macmini8,1')['vendor'], 'Apple')

    def test_virtual_machines_are_vps_or_cloud(self):
        self.assertEqual(classify('Hetzner', 'vServer', 1, 'vm', 'kvm'), {'kind': 'vps', 'vendor': 'Hetzner', 'model': 'vServer', 'provider': 'hetzner'})
        self.assertEqual(classify('DigitalOcean', 'Droplet', 1, None, 'kvm')['provider'], 'digitalocean')
        aws = classify('Amazon EC2', 't3.small', 1, 'vm', 'amazon')
        self.assertEqual((aws['kind'], aws['provider']), ('cloud', 'aws'))
        self.assertEqual(classify('Google', 'Google Compute Engine', virt='kvm')['kind'], 'cloud')
        self.assertEqual(classify('QEMU', 'Standard PC (Q35 + ICH9, 2009)', 1, 'vm', 'kvm'), {'kind': 'vps', 'vendor': 'QEMU', 'model': 'Standard PC (Q35 + ICH9, 2009)', 'provider': None})

    def test_containers_phones_and_boards(self):
        self.assertEqual(classify('Hetzner', 'vServer', virt='lxc')['kind'], 'container')
        self.assertEqual(classify(None, None, virt='docker')['kind'], 'container')
        self.assertEqual(classify(None, None, chassis_label='handset')['kind'], 'phone')
        pi = classify(None, None, devtree='Raspberry Pi 5 Model B Rev 1.0')
        self.assertEqual((pi['kind'], pi['vendor'], pi['model']), ('raspberry-pi', 'Raspberry Pi', 'Raspberry Pi 5 Model B Rev 1.0'))

    def test_physical_pcs(self):
        self.assertEqual(classify('LENOVO', '20XW', 10, None, 'none')['kind'], 'laptop')
        self.assertEqual(classify('Dell Inc.', 'OptiPlex 7090', 3, None, 'none')['kind'], 'desktop')
        self.assertEqual(classify('Intel(R) Client Systems', 'NUC11PAHi5', 3)['kind'], 'mini-pc')
        self.assertEqual(classify('Beelink', 'SER5', 3)['kind'], 'mini-pc')
        self.assertEqual(classify('Synology', 'DS920+')['kind'], 'nas')
        self.assertEqual(classify('Supermicro', 'SYS-5019C', 23, None, 'none')['kind'], 'unknown')       # servidor de bastidor: fotografia neutra
        self.assertEqual(classify(None, None)['kind'], 'unknown')

    def test_every_kind_has_a_label(self):
        self.assertEqual(set(machine.LABELS), set(machine.KINDS))


class ChoiceTests(unittest.TestCase):
    def setUp(self):
        store.init()

    def tearDown(self):
        store.execute("DELETE FROM settings WHERE key='vigil:hardware'")

    def test_the_administrator_choice_wins(self):
        machine._cache.update(at=10 ** 12, value={'kind': 'vps', 'vendor': 'QEMU', 'model': None, 'provider': None})
        try:
            self.assertEqual(machine.hardware()['kind'], 'vps')
            store.set_setting('vigil:hardware', {'kind': 'mac-mini'})
            self.assertEqual(machine.hardware()['kind'], 'mac-mini')
            store.set_setting('vigil:hardware', {'kind': 'not-a-kind'})
            self.assertEqual(machine.hardware()['kind'], 'vps')
        finally:
            machine._cache.update(at=0.0, value=None)


if __name__ == '__main__':
    unittest.main()
