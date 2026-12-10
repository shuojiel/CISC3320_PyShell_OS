import struct
import threading
from pathlib import Path
from functools import wraps

BLOCK_SIZE = 256
NUM_BLOCKS = 256
NUM_INODES = 64
DATA_START = 19
MAX_SIZE = 18944
FMT = "<BI10II"
SUPER = struct.pack("<8I", 256, 256, 64, 1, 2, 3, 19, 64)

class FSError(Exception):
    pass

def locked(fn):
    @wraps(fn)
    def wrapper(self, *args, **kwargs):
        with self.lock:
            return fn(self, *args, **kwargs)
    return wrapper

def atomic(fn):
    @wraps(fn)
    def wrapper(self, *args, **kwargs):
        with self.lock:
            before = self.disk[:]
            try:
                return fn(self, *args, **kwargs)
            except Exception:
                self.disk[:] = before
                raise
    return wrapper

class ToyFS:
    def __init__(self, image_path=None):
        self.lock = threading.RLock()
        self.disk = bytearray(BLOCK_SIZE * NUM_BLOCKS)
        self.mkfs()
        if image_path is not None and Path(image_path).exists():
            self.load(image_path)

    def _bit(self, region, n):
        return bool(self.disk[region * 256 + n // 8] & (1 << (n % 8)))

    def _set(self, region, n, used):
        pos = region * 256 + n // 8
        mask = 1 << (n % 8)
        if used:
            self.disk[pos] |= mask
        else:
            self.disk[pos] &= 255 ^ mask

    def _alloc(self, region, start, end, error):
        for n in range(start, end):
            if not self._bit(region, n):
                self._set(region, n, True)
                if region == 2:
                    self.disk[n*256:(n+1)*256] = bytes(256)
                return n
        raise FSError(error)

    def _inode(self, n):
        return struct.unpack_from(FMT, self.disk, 3*256+n*64)

    def _put(self, n, kind, size, blocks, indirect=0):
        pos = 3*256+n*64
        direct = list(blocks[:10])
        self.disk[pos:pos+64] = bytes(64)
        struct.pack_into(FMT, self.disk, pos, kind, size,
                         *(direct + [0]*(10-len(direct))), indirect)

    def _blocks(self, n):
        record = self._inode(n)
        blocks = [b for b in record[2:12] if b]
        if record[12]:
            blocks += [b for b in struct.unpack_from("<64I", self.disk, record[12]*256) if b]
        return blocks

    def _owned(self, n):
        return self._blocks(n) + ([self._inode(n)[12]] if self._inode(n)[12] else [])

    def _new_block(self):
        return self._alloc(2, 19, 256, "disk full")

    @locked
    def mkfs(self):
        self.disk[:] = bytes(65536)
        self.disk[:len(SUPER)] = SUPER
        for b in range(19):
            self._set(2, b, True)
        self._set(1, 0, True)
        self._put(0, 2, 0, [self._new_block()])

    def _parts(self, path):
        if not isinstance(path, str) or not path.startswith("/"):
            raise FSError("absolute path required")
        parts = [s for s in path.split("/") if s]
        for s in parts:
            if s in (".", "..") or "\x00" in s or len(s.encode()) > 28:
                raise FSError("invalid name")
        return parts

    def _entries(self, n):
        if self._inode(n)[0] != 2:
            raise FSError("not a directory")
        for b in self._blocks(n):
            for pos in range(b*256, (b+1)*256, 32):
                name, child = struct.unpack_from("<28sI", self.disk, pos)
                yield name.rstrip(b"\x00").decode(), child, pos

    def _lookup(self, n, name):
        for entry, child, _ in self._entries(n):
            if entry == name:
                return child
        return None

    def _resolve(self, parts):
        n = 0
        for name in parts:
            n = self._lookup(n, name)
            if n is None:
                raise FSError("not found")
        return n

    def _parent(self, path):
        parts = self._parts(path)
        if not parts:
            raise FSError("cannot modify root")
        parent = self._resolve(parts[:-1])
        if self._inode(parent)[0] != 2:
            raise FSError("not a directory")
        return parent, parts[-1]

    def _add(self, parent, name, child):
        for entry, _, pos in self._entries(parent):
            if not entry:
                break
        else:
            blocks = self._blocks(parent)
            if len(blocks) >= 10:
                raise FSError("directory full")
            b = self._new_block()
            blocks.append(b)
            self._put(parent, 2, 0, blocks)
            pos = b*256
        struct.pack_into("<28sI", self.disk, pos, name.encode(), child)

    @atomic
    def mkdir(self, path):
        parent, name = self._parent(path)
        if self._lookup(parent, name) is not None:
            raise FSError("exists")
        n = self._alloc(1, 0, 64, "no free inodes")
        self._put(n, 2, 0, [self._new_block()])
        self._add(parent, name, n)

    @atomic
    def write(self, path, data):
        if not isinstance(data, (bytes, bytearray)):
            raise FSError("bytes required")
        if len(data) > MAX_SIZE:
            raise FSError("file too large")
        parent, name = self._parent(path)
        n = self._lookup(parent, name)
        new = n is None
        if new:
            n = self._alloc(1, 0, 64, "no free inodes")
        else:
            if self._inode(n)[0] != 1:
                raise FSError("is a directory")
            for b in self._owned(n):
                self._set(2, b, False)
        blocks = []
        for offset in range(0, len(data), 256):
            b = self._new_block()
            chunk = data[offset:offset+256]
            self.disk[b*256:b*256+len(chunk)] = chunk
            blocks.append(b)
        indirect = 0
        if len(blocks) > 10:
            indirect = self._new_block()
            struct.pack_into("<64I", self.disk, indirect*256,
                             *(blocks[10:] + [0]*(74-len(blocks))))
        self._put(n, 1, len(data), blocks, indirect)
        if new:
            self._add(parent, name, n)

    @locked
    def read(self, path):
        n = self._resolve(self._parts(path))
        kind, size = self._inode(n)[:2]
        if kind != 1:
            raise FSError("is a directory")
        return b"".join(self.disk[b*256:(b+1)*256] for b in self._blocks(n))[:size]

    @atomic
    def rm(self, path):
        parent, name = self._parent(path)
        n = self._lookup(parent, name)
        if n is None:
            raise FSError("not found")
        if self._inode(n)[0] == 2 and any(e for e, _, _ in self._entries(n)):
            raise FSError("directory not empty")
        for b in self._owned(n):
            self._set(2, b, False)
        self._set(1, n, False)
        self._put(n, 0, 0, [])
        for entry, _, pos in self._entries(parent):
            if entry == name:
                self.disk[pos:pos+32] = bytes(32)
                break

    @locked
    def ls(self, path):
        n = self._resolve(self._parts(path))
        return [(name + ("/" if self._inode(child)[0] == 2 else ""),
                 self._inode(child)[1]) for name, child, _ in self._entries(n) if name]

    @locked
    def stat(self, path):
        n = self._resolve(self._parts(path))
        kind, size = self._inode(n)[:2]
        return {"inode": n, "type": "file" if kind == 1 else "directory",
                "size": size, "blocks": self._blocks(n),
                "indirect": self._inode(n)[12], "total_blocks": len(self._owned(n))}

    @locked
    def fsstat(self):
        used = [n for n in range(64) if self._bit(1, n)]
        blocks = sum(self._bit(2, b) for b in range(19, 256))
        return {"inodes_used": len(used), "inodes_free": 64-len(used),
                "data_blocks_used": blocks, "data_blocks_free": 237-blocks,
                "files": sum(self._inode(n)[0] == 1 for n in used),
                "dirs": sum(self._inode(n)[0] == 2 for n in used)}

    @locked
    def check_consistency(self):
        if self.disk[:len(SUPER)] != SUPER:
            raise FSError("invalid superblock")
        owned = set(range(19))
        used = {n for n in range(64) if self._bit(1, n)}
        if 0 not in used or self._inode(0)[0] != 2:
            raise FSError("invalid root")
        for n in used:
            kind, size = self._inode(n)[:2]
            blocks = self._blocks(n)
            if kind not in (1, 2) or (kind == 1 and len(blocks) != (size+255)//256):
                raise FSError("invalid inode")
            for b in self._owned(n):
                if b in owned or not 19 <= b < 256:
                    raise FSError("invalid or duplicate block")
                owned.add(b)
        if owned != {b for b in range(256) if self._bit(2, b)}:
            raise FSError("bitmap mismatch")
        seen = set()
        def walk(n):
            if n in seen or n not in used:
                raise FSError("invalid directory reference")
            seen.add(n)
            if self._inode(n)[0] == 2:
                names = set()
                for name, child, _ in self._entries(n):
                    if name:
                        if name in names:
                            raise FSError("duplicate name")
                        names.add(name)
                        walk(child)
        walk(0)
        if seen != used:
            raise FSError("unreachable inode")
        return True

    @locked
    def save(self, image_path="disk.img"):
        Path(image_path).write_bytes(self.disk)

    @atomic
    def load(self, image_path="disk.img"):
        data = Path(image_path).read_bytes()
        if len(data) != 65536:
            raise FSError("invalid image size; reformat required")
        self.disk[:] = data
        try:
            self.check_consistency()
        except (ValueError, struct.error, RecursionError) as exc:
            raise FSError("corrupt image") from exc
