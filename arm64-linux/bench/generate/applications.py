"""Public deterministic workload substitutes. No photos, checkpoints or speech files."""

import io, struct, json, sqlite3, wave, zlib
from PIL import Image
import numpy as np


def photo(num, w, h):
    y, x = np.mgrid[:h, :w]
    return Image.fromarray(
        np.stack([x + 3 * y + num, x ^ y, (x // 8 + y // 8) * 50], axis=2).astype("u1")
    )


def generate():
    rng = np.random.default_rng(314159)

    def floats(n):
        return rng.normal(0, 0.06, n).astype("<f")

    for num, n in enumerate([48, 128]):
        yield (
            "lm" + str(num),
            struct.pack("<f", n)
            + floats(106496).tobytes()
            + rng.integers(0, 256, n).astype("<f").tobytes(),
        )
    model = []
    ci = 1
    for j, co in enumerate(
        [
            8,
            8,
            12,
            12,
            16,
            16,
            16,
            16,
            24,
            24,
            24,
            24,
            32,
            32,
            32,
            32,
            32,
            32,
            32,
            32,
            32,
            32,
            32,
            32,
            64,
            64,
            64,
        ]
    ):
        k = 3 if not j or j % 2 else 1
        st = 2 if j in (3, 7, 11, 23) else 1
        model.extend(
            [
                np.array([co, k, st], dtype="<f"),
                floats(co),
                floats(co * (9 if k == 3 else ci)),
            ]
        )
        ci = co
    model.extend([floats(10), floats(640)])
    for num, n in enumerate([2, 12]):
        yield (
            "mobile" + str(num),
            struct.pack("<f", n) + np.concatenate(model + [floats(n * 1024)]).tobytes(),
        )
    wave_data = floats(160000)
    win = np.hamming(400).astype("f")
    w = np.exp(-2j * np.pi * np.arange(256) / 512)
    bins = np.floor(
        513 * 700 * (10 ** (np.linspace(0, np.log10(1 + 8000 / 700), 28)) - 1) / 16000
    ).astype(int)
    bank = np.zeros((26, 257), "f")
    for i, (l, c, r) in enumerate(zip(bins, bins[1:], bins[2:])):
        bank[i, l:c] = np.arange(c - l) / (c - l)
        bank[i, c:r] = np.arange(r - c, 0, -1) / (r - c)
    dct = (
        np.cos(np.pi / 26 * np.outer(np.arange(13), np.arange(26) + 0.5))
        * np.sqrt(2 / 26)
    ).astype("f")
    dct[0] /= np.sqrt(2)
    rev = np.array([int(f"{i:09b}"[::-1], 2) for i in range(512)], "f")
    head = np.concatenate([win, w.real, w.imag, rev, bank.ravel(), dct.ravel()]).astype(
        "<f"
    )
    for num, d in enumerate([2, 10]):
        yield "mfcc" + str(num), head.tobytes() + wave_data[: 16000 * d].tobytes()
    w = floats((1536, 2048))
    x = floats((2, 2048))
    x = x / np.sqrt((x * x).mean(1, keepdims=True))
    for kind, bits in enumerate([4, 8, 16]):
        for v, n in enumerate([512, 1536]):
            wt = w[:n].reshape(n, 32, 64)
            if bits < 16:
                amp = 2 ** (bits - 1) - 1
                scale = np.maximum(np.abs(wt).max(2), 1e-8) / amp
                q = np.rint(wt / scale[:, :, None]).astype("i1")
                packed = (
                    q.tobytes()
                    if bits == 8
                    else ((q[:, :, ::2] & 15) | ((q[:, :, 1::2] & 15) << 4)).tobytes()
                )
                data = scale.tobytes() + packed
            else:
                data = wt.astype("<f2").tobytes()
            yield (
                "quant" + str(kind * 2 + v),
                struct.pack("<II", bits, n) + x[v].tobytes() + data,
            )
    for num, n in enumerate([65536, 262144]):
        rng = np.random.default_rng(340 + num)
        # Simulated ground and vertical returns with range noise, millimetres.
        theta = rng.uniform(-np.pi, np.pi, n)
        r = rng.uniform(2000, 46000, n)
        wall = np.minimum(
            26000 / (abs(np.cos(theta)) + 1e-6), 18000 / (abs(np.sin(theta)) + 1e-6)
        )
        z = np.where(r > wall, rng.uniform(-1450, 6300, n), rng.normal(-1400, 45, n))
        r = np.minimum(r, wall) + rng.normal(0, 38, n)
        pts = np.stack((r * np.cos(theta), r * np.sin(theta), z), 1).astype("<i4")
        yield "cloud" + str(num), pts.tobytes()
    for num, n in enumerate([26000, 180000]):
        rng = np.random.default_rng(330 + num)
        db = sqlite3.connect(":memory:")
        db.execute("PRAGMA page_size=4096")
        db.execute("CREATE TABLE events(service INTEGER, ms INTEGER, status INTEGER)")
        db.executemany(
            "INSERT INTO events VALUES (?,?,?)",
            np.column_stack(
                [
                    rng.integers(0, 128, n),
                    rng.integers(0, 60001, n),
                    rng.choice([200, 301, 404, 500], n),
                ]
            ).tolist(),
        )
        db.commit()
        yield "db" + str(num), db.serialize()
        db.close()
    for num, n in enumerate([1500, 13500]):
        doc = [
            {
                "id": i,
                "name": "北区/Device " + str(i % 93) + " 🧭",
                "flags": [True, False, None, [], {}],
                "value": [-i, i * 1.0234e-8, 2.5e31],
                "message": 'a\tb\n"quoted"\\',
                "properties": {"zones": [{"offset": i % 23}], "mode": "cpu"},
            }
            for i in range(n)
        ]
        raw = json.dumps(doc, ensure_ascii=bool(num), separators=(",", ":")).encode()
        yield "jsonx" + str(num), raw
    for num, (w, h) in enumerate([(320, 192), (768, 448)]):
        b = io.BytesIO()
        photo(num, w, h).convert("L").save(b, format="JPEG", quality=82, optimize=True)
        yield "jpeg" + str(num), b.getvalue()

    def be(n):
        return struct.pack(">I", n)

    def chunk(k, b):
        return be(len(b)) + k + b + be(zlib.crc32(k + b))

    for num, (w, h) in enumerate([(384, 224), (768, 480)]):
        im = photo(num, w, h).convert("L")
        pix = np.array(im, dtype=int)
        l = np.pad(pix[:, :-1], ((0, 0), (1, 0)))
        u = np.pad(pix[:-1], ((1, 0), (0, 0)))
        d = np.pad(l[:-1], ((1, 0), (0, 0)))
        da = abs(u - d)
        db = abs(l - d)
        dc = abs(u + l - d * 2)
        paeth = np.where((da <= db) & (da <= dc), l, np.where(db <= dc, u, d))
        filters = [pix, pix - l, pix - u, pix - (l + u) // 2, pix - paeth]

        def scan(m):
            return b"".join(
                bytes([f]) + filters[f][i].astype("u1").tobytes()
                for i, f in enumerate(m)
            )

        def wrap(z):
            return (
                b"\x89PNG\r\n\x1a\n"
                + chunk(b"IHDR", be(w) + be(h) + bytes([8, 0, 0, 0, 0]))
                + chunk(b"IDAT", z)
                + chunk(b"IEND", b"")
            )

        c = zlib.compressobj(6, zlib.DEFLATED, 15, 8, zlib.Z_FIXED)
        raw = wrap(c.compress(scan([i % 5 for i in range(h)])) + c.flush())
        yield "png" + str(num), raw
    for num, (w, h) in enumerate([(960, 540), (480, 640)]):
        im = np.array(photo(num, w, h), dtype="i4")
        size = 640
        fw = 640 * w // max(w, h)
        fh = 640 * h // max(w, h)
        ox = (size - fw) // 2
        oy = (size - fh) // 2
        rng = np.random.default_rng(869 + num)
        head = rng.uniform(0, 0.2, (84, 8400)).astype("f")
        head[:4] = rng.integers(32, 160, (4, 8400)) * 2
        for j in range(240 if not num else 680):
            idx = (j * 29) % 8400
            if j % 4 == 0:
                group = int(rng.integers(0, 80))
                box = rng.integers(60, 560, 2)
                wh = rng.integers(18, 75, 2) * 2
            head[:2, idx] = box + rng.integers(-14, 14, 2)
            head[2:4, idx] = wh
            head[group + 4, idx] = np.float32(0.98 - j * 0.0008)
        raw = (
            struct.pack("<4I", w, h, fw, fh)
            + im.astype("u1").tobytes()
            + head.tobytes()
        )
        yield "yolo" + str(num), raw
    rng = np.random.default_rng(2381)
    pcm = rng.integers(-22000, 22000, (480000, 2), dtype="i4")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as f:
        f.setnchannels(2)
        f.setsampwidth(2)
        f.setframerate(48000)
        f.writeframes(pcm.astype("<i2").tobytes())
    yield "resample", buf.getvalue()
    yield "thumb", b"P6\n1920 1080\n255\n" + photo(0, 1920, 1080).tobytes()
    yield "digits", rng.integers(0, 17, 34880, dtype="u1").tobytes()
    lines = [
        b'{"service":"app-%02d","status":%d,"elapsed_us":%d,"bytes":%d}\n'
        % (i % 64, 500 if i % 7 == 0 else 200, i % 500, i % 4000)
        for i in range(42227)
    ]
    raw = b"".join(lines)
    yield "worker", raw[:-1] + b" " * (4194218 - len(raw)) + b"\n"
