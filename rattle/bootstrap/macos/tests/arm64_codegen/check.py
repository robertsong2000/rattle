# SPDX-License-Identifier: Apache-2.0
"""Compare an ARM64 probe against independent little-endian reference values."""

import random
import struct
import subprocess
import sys


def reference(data):
    expected = bytearray()
    for i in range(len(data) - 7):
        x, y = struct.unpack_from("<II", data, i)
        k = x if x < 2**31 else 0
        mixed = (((max(x, y) + k) << 3) ^ (x >> 11) ^ (y & 65535)) & 0xffffffff
        expected.extend(data[i:i + 8])
        expected.extend(struct.pack("<IBBBB", mixed, data[i], data[i + 1] ^ 85,
                                    data[i], data[i + 3]))
    for i in range(len(data) - 63):
        mask = sum((data[i + k] == data[i + k + 32]) << k for k in range(32))
        expected.extend(struct.pack("<II", mask, mask ^ 0xffffffff))
    return expected


def check(command):
    rng = random.Random(1977)
    windows = masks = 0
    for n in (0, 1, 7, 8, 9, 15, 16, 17, 31, 32, 33, 4095, 4096, 4097, 65543):
        data = rng.randbytes(n)
        if n == 4096:
            data = bytes(rng.randrange(2) for _ in range(n))
        elif n == 4095:
            data = bytes(n)
        expected = reference(data)
        actual = subprocess.run(command, input=data, stdout=subprocess.PIPE,
                                timeout=30, check=True).stdout
        if actual != expected:
            offset = next((j for j, (x, y) in enumerate(zip(actual, expected)) if x != y),
                          min(len(actual), len(expected)))
            raise SystemExit(f"Input length {n}, first mismatch at output byte {offset}")
        windows += max(n - 7, 0)
        masks += max(n - 63, 0)
    print(f"PASS {windows} byte windows and {masks} SIMD mask pairs")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("Usage: python3 check.py [emulator] /path/to/probe")
    check(sys.argv[1:])
