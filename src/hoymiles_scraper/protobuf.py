"""Lector mínimo del wire format de protobuf (sin .proto): lista de (campo, valor). Floats = fixed32."""
import struct


def _varint(b: bytes, i: int) -> tuple[int, int]:
    n = s = 0
    while True:
        c = b[i]
        i += 1
        n |= (c & 0x7F) << s
        s += 7
        if not c & 0x80:
            return n, i


def parse(b: bytes) -> list[tuple[int, object]]:
    i, out = 0, []
    while i < len(b):
        k, i = _varint(b, i)
        f, w = k >> 3, k & 7
        if w == 0:
            v, i = _varint(b, i)
        elif w == 1:
            v, i = struct.unpack("<d", b[i:i + 8])[0], i + 8
        elif w == 5:
            v, i = struct.unpack("<f", b[i:i + 4])[0], i + 4
        elif w == 2:
            n, i = _varint(b, i)
            v, i = b[i:i + n], i + n
        else:
            raise ValueError(f"wire type {w}")
        out.append((f, v))
    return out


def get(fields, num):
    return [v for f, v in fields if f == num]
