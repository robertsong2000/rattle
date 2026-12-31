"""Supplementary boundary, failure and data distribution checks."""

import random, struct, io
from PIL import Image


def stress(root):
    rng = random.Random(934351)
    data = lambda name: (root / "data" / name).read_bytes()
    pack = lambda f: struct.pack("<f", f)
    b = data("lm0")
    for n in [1, 3, 7, 8, 9, 17, 47, 63, 64]:
        yield (
            "lm",
            str(n),
            pack(n)
            + b[4 : -48 * 4]
            + b"".join(pack(rng.randrange(256)) for _ in range(n)),
        )
    b = data("mobile0")
    for n in [1, 3, 4]:
        yield (
            "mobile",
            str(n),
            pack(n)
            + b[4:-8192]
            + (b[-4096:] + b[-8192:-4096]) * (n // 2)
            + b[-4096:] * (n % 2),
        )
    b = data("mfcc0")
    for n in [1, 2, 9, 37, 51]:
        yield "mfcc", str(n), b[: (8444 + 400 + 160 * (n - 1)) * 4]
    b = data("cloud0")
    for n in [1, 4, 7, 8, 9, 15, 16, 17, 31, 32, 33, 85, 341, 342, 1025, 8191]:
        yield "cloud", str(n), b[-12 * n :]
    for i in [0, 2, 4]:
        b = data("quant" + str(i))
        mode, N = struct.unpack("<II", b[:8])
        for n in [1, 3, 7, 16, 33]:
            mid = b[8:8200]
            if mode == 16:
                mid += b[8200 : 8200 + 4096 * n]
            else:
                mid += b[8200 : 8200 + 128 * n]
                count = n * 256 * mode
                mid += (
                    rng.randbytes(count)
                    if n != 3
                    else bytes([128, 127, 0, 255]) * (count // 4)
                )
            yield "quant", f"{mode}-{n}", struct.pack("<II", mode, n) + mid
    # Exercise all bit patterns of the software decoder, including exponent
    # 31 and signed zero. Only the application semantics apply to this table.
    b = data("quant4")
    for j in range(3):
        values = list(range(65536))
        if j == 1:
            rng.shuffle(values)
        if j == 2:
            values = [0, 0x8000, 1, 0x8001, 0x7C00, 0xFC00, 0x7FFF, 0xFFFF] * 8192
        yield (
            "quant",
            "software16-" + str(j),
            struct.pack("<II", 16, 32) + b[8:8200] + struct.pack("<65536H", *values),
        )
    for w, h in [(8, 8), (16, 40), (120, 88), (136, 112)]:
        for q in [30, 88]:
            a = Image.frombytes("L", (w, h), rng.randbytes(w * h))
            b = io.BytesIO()
            a.save(b, "JPEG", optimize=True, quality=q)
            yield "jpeg", f"{w}-{q}", b.getvalue()


def edges(root):
    rng = random.Random(63949)
    for i, (pt, err) in enumerate(
        [
            ((2147483647, 0, 0), "multiply"),
            ((-2147483648, 0, 0), "multiply"),
            ((2600000, -1000000, 0), "subtract"),
            ((-2600000, 1000000, 0), "subtract"),
            ((2000000, 1800000, 0), "add"),
            ((-2000000, -1800000, 0), "add"),
            ((0, 0, 2147483647), "add"),
        ]
    ):
        yield "cloud", f"failure-{i}", struct.pack("<iii", *pt), err
    pts = [
        (i, j, k)
        for i in range(-2500, 2501, 5)
        for j in (-1000, -1, 0, 1, 1000)
        for k in [-1800, -1301, -1300, -1, 0, 6199, 6200]
    ]
    yield "cloud", "division", b"".join(struct.pack("<iii", *p) for p in pts), ""
    blob = (root / "data/yolo0").read_bytes()
    for w, h, fw, fh in [
        (1, 1, 1, 1),
        (1, 7, 97, 640),
        (17, 19, 601, 640),
        (53, 13, 640, 157),
        (640, 640, 640, 640),
    ]:
        b = (
            struct.pack("<4I", w, h, fw, fh)
            + rng.randbytes(w * h * 3)
            + blob[16 + 960 * 540 * 3 :]
        )
        yield "yolo", f"{w}x{h}", b, ""
    prefix = (root / "data/mfcc0").read_bytes()[: 8444 * 4]
    for i in range(4):
        vals = [rng.uniform(-1.0, 1.0) if i else 0 for _ in range(400 + 160 * 7 * i)]
        yield "mfcc", str(i), prefix + struct.pack("<%df" % len(vals), *vals), ""


def payload(stage, job):
    i, n = job
    m = 4 << i
    a = (stage / "data" / ("quant" + str(2 * i))).read_bytes()
    start = 8200 if i == 2 else 8328
    b = struct.pack("<II", m, 1) + a[8:start] + bytes([0x92]) * n
    return b


rng = random.Random(5878)
U = 2**32 - 1


def case(x, y, z, r=0, g=0, b=0):
    return struct.pack("<IIIBBBx", x, y, z, r, g, b)


valid = [(U - 128, 1, 0, 0, 0, 0), (0, U, U - 128, 0, 0, 0), (1, 0, 0, 255, 255, 255)]
valid += [
    (
        rng.randrange(32000),
        rng.randrange(32000),
        rng.randrange(1 << 30),
        *rng.randbytes(3),
    )
    for _ in range(1000)
]
ref = b"".join(
    struct.pack("<I", x * y + z + 128 + r * 13 + g * 257 + b * 65537)
    for x, y, z, r, g, b in valid
)
invalid = [
    ((1 << 16, 1 << 16, 0), "multiply"),
    ((U, 2, 0), "multiply"),
    ((U, 1, 1), "add"),
    ((U - 127, 1, 0), "add"),
    ((U - 128, 1, 0, 1), "add"),
    ((0, 0, U - 129, 0, 0, 255), "add"),
]


def generate(root):
    for app, _, b in stress(root):
        yield app, b, None
    for app, _, b, err in edges(root):
        yield app, b, (err + " with overflow" if err else None)
    for i in range(3):
        for n in [0, 1, 27, 63, 255, (1024 << i) - 1]:
            yield "quant", payload(root, (i, n)), "index out of bounds"
    yield "uintcheck", b"".join(case(*x) for x in valid), None
    for vals, err in invalid:
        yield "uintcheck", case(*vals), err + " with overflow"
