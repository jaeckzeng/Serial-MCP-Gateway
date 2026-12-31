import unittest
from gateway.core import History, Link, Fault
from gateway.runtime import validate

class Core(unittest.TestCase):
    def test_wrap(self):
        h=History(7)
        data=b''
        for size in range(1,64):
            part=bytes(range(size))
            h.append(part)
            data+=part
            for start in range(max(0,len(data)-10),len(data)+1):
                r=h.read(start,encoding='hex')
                self.assertEqual(bytes.fromhex(r['data']),data[max(len(data)-7,start):])
                self.assertEqual(r['lost_bytes'],max(0,len(data)-7-start))
        with self.assertRaises(Fault): h.read(0,'old')

    def test_fragment(self):
        h=History(10)
        h.append(b'xy\xe4')
        self.assertEqual(h.read(encoding='utf-8')['next_seq'],2)
        h.append(b'\xb8\xad')
        self.assertEqual(h.read(2,encoding='utf-8')['data'],'中')

    def test_lease(self):
        import io
        l=Link({},64)
        p=io.BytesIO()
        l.attach(p,{})
        with self.assertRaises(Fault): l.send(b'a','ai')
        l.cfg['mode']='shared'
        key=l.reserve(2)['lease_id']
        with self.assertRaises(Fault): l.send(b'x','human')
        l.send(b'y','ai',key)
        l.until=0
        with self.assertRaises(Fault): l.send(b'z','ai',key)
        l.send(b'v','human')
        self.assertEqual(p.getvalue(),b'yv')
        l.detach()
        with self.assertRaises(Fault): l.send(b'x','ai')

    def test_unique(self):
        row=dict(alias='board',uid='U',serial='S',mode='read',baud=115200)
        with self.assertRaises(Fault): validate([row,row])
