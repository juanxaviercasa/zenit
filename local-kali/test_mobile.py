import unittest
from unittest.mock import patch
import mobile_diagnostics as mobile
class MobileTests(unittest.TestCase):
    def test_scan_separates_authorization_and_hides_serial(self):
        devices=mobile.parse_devices('List of devices attached\nSECRET123 device product:x model:Test_Phone\nSECOND unauthorized\n')
        self.assertEqual(devices[0]['model'],'Test Phone');self.assertEqual(devices[1]['state'],'unauthorized');self.assertNotIn('SECRET123',devices[0]['ref'])
    def test_diagnostic_uses_only_fixed_read_commands(self):
        commands=[]
        def read(adb,args):
            commands.append(args)
            if args[-3:]==['df','-k','/data']:return 'Filesystem 1K-blocks Used Available Use% Mounted\n/dev/block 1000 250 750 25% /data'
            if args[-2:]==['dumpsys','battery']:return 'level: 80\nscale: 100\nprivate: secret'
            return 'Test'
        with patch.object(mobile,'call',side_effect=read):result=mobile.diagnose('adb',{'serial':'SERIAL','ref':'a'*12,'state':'device'})
        self.assertEqual(len(commands),10);self.assertEqual(result['storage']['freeKiB'],750);self.assertEqual(result['battery'],{'level':80,'scale':100});self.assertNotIn('SERIAL',str(result));self.assertTrue(all(c[:3]==['-s','SERIAL','shell'] for c in commands));self.assertTrue(all(c[3] in ['getprop','df','dumpsys'] for c in commands))
    def test_no_diagnostic_without_phone_authorization(self):
        with patch.object(mobile,'call') as read:
            with self.assertRaises(ValueError):mobile.diagnose('adb',{'state':'unauthorized'})
            read.assert_not_called()
