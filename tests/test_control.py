import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from gateway import control
from gateway.runtime import Manager,resolve,Fault


class Settings(unittest.TestCase):
    def test_config(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(control,'KEYS',Path(tmp)/'key'), patch.object(control,'CONFIG',Path(tmp)/'conf'):
            manager=Manager()
            control.init()
            first=control.read(control.KEYS)
            control.init()
            self.assertEqual(control.read(control.KEYS),first)
            self.assertEqual(len(set(first.values())),3)
            row=dict(alias='A',uid='1234:ABCD:XYZ',serial='SL0123456789',mode='read',enabled=False,baud=115200)
            req=dict(command='save',revision=0,rows=[row])
            self.assertFalse(control.execute(manager,req)['status'][0]['connected'])
            with self.assertRaises(Fault): control.execute(manager,req)
            with self.assertRaises(Fault): control.execute(manager,dict(req,revision=1,rows=[row,row]))
            self.assertEqual(control.read(control.CONFIG)['rows'],[row])
            self.assertEqual(control.execute(manager,dict(req,revision=1,rows=[]))['status'],[])

    def test_identity(self):
        with patch('gateway.runtime.devices') as devices:
            devices.return_value=[]
            with self.assertRaisesRegex(Fault,'NOT_FOUND'):resolve('a')
            devices.return_value=[dict(device='COM2',uid='a')]
            self.assertEqual(resolve('a'),'COM2')
            devices.return_value.append(dict(device='COM3',uid='a'))
            with self.assertRaisesRegex(Fault,'AMBIGUOUS'):resolve('a')
