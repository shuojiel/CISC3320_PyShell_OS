import unittest
import tempfile
from pathlib import Path
from toyfs import ToyFS, FSError

class Tests(unittest.TestCase):
    def setUp(self):
        self.fs = ToyFS()
    def tearDown(self):
        self.assertTrue(self.fs.check_consistency())
    def fail_unchanged(self, message, fn, *args):
        before = bytes(self.fs.disk)
        with self.assertRaisesRegex(FSError, message):
            fn(*args)
        self.assertEqual(before, self.fs.disk)
        self.assertTrue(self.fs.check_consistency())
    def test_example(self):
        f = self.fs
        f.mkdir('/docs'); f.write('/docs/a.txt', b'hello'); f.write('/notes.txt', b'x'*600)
        self.assertEqual(f.stat('/notes.txt')['blocks'], [22,23,24])
        self.assertEqual(f.fsstat()['data_blocks_used'], 6)
        f.rm('/docs/a.txt'); f.write('/big.bin', b'x'*3000)
        self.assertEqual(f.stat('/big.bin')['inode'], 2)
        self.assertEqual(f.fsstat()['data_blocks_used'], 18)
    def test_boundaries(self):
        for size, blocks in [(0,0),(256,1),(257,2),(2560,10),(2561,12),(18944,75)]:
            data = b'x'*size
            self.fs.write('/x', data)
            self.assertEqual(self.fs.read('/x'), data)
            self.assertEqual(self.fs.stat('/x')['total_blocks'], blocks)
            self.assertTrue(self.fs.check_consistency())
        self.fail_unchanged('file too large', self.fs.write, '/x', b'x'*18945)
    def test_errors(self):
        f = self.fs
        f.mkdir('/d'); f.write('/d/x', b'x')
        self.fail_unchanged('exists', f.mkdir, '/d')
        self.fail_unchanged('not found', f.write, '/missing/x', b'x')
        self.fail_unchanged('not a directory', f.mkdir, '/d/x/y')
        self.fail_unchanged('directory not empty', f.rm, '/d')
    def test_disk_full(self):
        f = self.fs
        for i in range(3): f.write('/f'+str(i), b'x'*18944)
        self.fail_unchanged('disk full', f.write, '/extra', b'x'*18944)
        self.fail_unchanged('disk full', f.write, '/extra', b'x'*4000)
        f.rm('/f0'); f.write('/extra', b'y'*18944)
    def test_inode_full(self):
        for i in range(63): self.fs.write('/f'+str(i), b'')
        self.fail_unchanged('no free inodes', self.fs.write, '/extra', b'')
    def test_growth(self):
        for i in range(9): self.fs.write('/f'+str(i), b'x')
        self.assertEqual(self.fs.stat('/')['total_blocks'], 2)
        self.assertEqual(self.fs.fsstat()['data_blocks_used'], 11)
    def test_reuse(self):
        before = self.fs.fsstat()
        for i in range(20):
            self.fs.write('/x', b'x'*3000); self.fs.rm('/x')
            self.assertEqual(before, self.fs.fsstat())
            self.assertTrue(self.fs.check_consistency())
    def test_roundtrip(self):
        self.fs.mkdir('/d'); self.fs.write('/d/x', bytes(range(256))*12)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'disk.img'; self.fs.save(path); other = ToyFS(path)
            self.assertEqual(other.fsstat(), self.fs.fsstat())
            self.assertEqual(other.read('/d/x'), self.fs.read('/d/x'))
            self.assertEqual(other.disk, self.fs.disk)
            self.assertTrue(other.check_consistency())
            path.write_bytes(b'bad')
            self.fail_unchanged('invalid image size', self.fs.load, path)

if __name__ == '__main__': unittest.main()
