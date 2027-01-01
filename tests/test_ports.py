from types import SimpleNamespace
from unittest import TestCase
from gateway.core import Fault
from gateway.binding import inventory, normalize, check_changes
from gateway.renumber import plan
from gateway.demo import Demo

class Ports(TestCase):
    def test_identity(self):
        p=SimpleNamespace(vid=0x1a86,pid=0x7523,description='CH340',serial_number=None,location=None,device='COM7')
        def uid(path):
            return inventory([p],{p.device:[('USB/VID_1A86&PID_7523/X',path)]})[0]['uid']
        first=uid('loc1')
        p.device='COM27'
        self.assertEqual(first,uid('loc1'))
        self.assertNotEqual(first,uid('loc2'))
        self.assertEqual(inventory([p],{}),[])
        p.serial_number='UNIQUE'
        self.assertEqual(uid('loc2'),'1A86:7523:UNIQUE')

    def test_target(self):
        for invalid in ('COM257','COM0','COM01','com-1','x'):
            with self.assertRaises(Fault):normalize(invalid)
        self.assertEqual(normalize(' com256 '),'COM256')
        with self.assertRaisesRegex(Fault,'COM_BUSY'):
            check_changes([dict(serial='a',target='COM3')],[],{}, {'COM3'})

    def test_conflicts_and_simulated_rename(self):
        demo=Demo()
        p=demo.ports[1]
        data=dict(uid=p['uid'],old=p['device'],target='COM25')
        for n,why in [('COM11','COM_BUSY'),('COM22','COM_DUPLICATE')]:
            with self.assertRaisesRegex(Fault,why): demo('renumber',**dict(data,target=n))
        with self.assertRaisesRegex(Fault,'STOP_MAPPING'):
            demo('renumber',uid=demo.ports[0]['uid'],old='COM11',target='COM33')
        self.assertEqual(demo('renumber',**data)['device'],'COM25')
        with self.assertRaisesRegex(Fault,'DEVICE_CHANGED'):demo('renumber',**data)
