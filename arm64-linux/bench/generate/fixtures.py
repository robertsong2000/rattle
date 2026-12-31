"""Deterministic data and independent CPU references (host only)."""

from pathlib import Path
import hashlib, json, sys, struct
import numpy as np


def digest(data):
    return hashlib.sha256(data).hexdigest()


def generate(folder):
    folder.mkdir(exist_ok=True)
    rng = np.random.default_rng(865012)

    def pixels(shape):
        return rng.integers(0, 256, shape, dtype=np.uint8)

    registry = {}

    def add(key, idx, label, detail, raw, expected, amount, unit):
        data = bytes([idx]) + raw
        (folder / key).write_bytes(data)
        # Keep the original input opcodes while numbering the displayed groups consecutively.
        registry[key] = dict(
            group=7 if idx == 13 else idx - 1,
            label=label,
            detail=detail,
            amount=amount,
            unit=unit,
            sha=digest(data),
            reference=digest(expected),
            size=len(expected),
        )
        if key == "fft":
            (folder / "fft.ref").write_bytes(expected)

    text = b"".join(
        (
            json.dumps(
                dict(
                    id=i * 23,
                    ok=i % 7 != 0,
                    name="job" + str(i % 31) + ('!"\\' if i % 5 == 0 else ""),
                ),
                separators=(",", ":"),
            )
            + "\n"
        ).encode()
        for i in range(40000)
    )
    records = [json.loads(line) for line in text.splitlines()]
    result = np.array(
        [[x["id"], x["ok"], sum(x["name"].encode())] for x in records], dtype="<i4"
    )
    add(
        "json",
        3,
        "JSON 解析",
        "4 万条固定结构 JSONL，含转义",
        text,
        result.tobytes(),
        len(text) / 2**20,
        "MiB/s",
    )
    n = 160
    for dtype in ("fp32", "int8"):
        f = dtype == "fp32"
        src = rng.integers(-128, 128, (2, n, n), dtype=np.int8)
        if f:
            src = src.astype("<f4") / np.float32(64)
        # Dyadic FP32 inputs give exact sums for these dimensions.
        ref = src.astype(np.float64 if f else np.int64)
        result = (ref[0] @ ref[1]).astype("<f4" if f else "<i4")
        add(
            dtype,
            4 if f else 5,
            dtype.upper() + " 矩阵乘法",
            "160 × 160 · " + ("FP32" if f else "INT32") + " 累加",
            src.tobytes(),
            result.tobytes(),
            2 * n**3 / 1e9,
            "GFLOP/s" if f else "GOP/s",
        )
    rgb = pixels((1080, 1920, 3))
    gray = ((rgb.astype(np.int32) @ np.array([77, 150, 29]) + 128) // 256).astype("u1")
    add(
        "gray",
        6,
        "RGB 转灰度",
        "1920 × 1080 · RGB888",
        rgb.tobytes(),
        gray.tobytes(),
        gray.size / 1e6,
        "MPix/s",
    )
    img = pixels((720, 1280))
    y, x = np.indices((450, 800))
    v, dy = divmod(y * 720 * 256 // 450, 256)
    u, dx = divmod(x * 1280 * 256 // 800, 256)
    interp = sum(
        img[v + j, u + i] * w * h
        for j, h in enumerate((256 - dy, dy))
        for i, w in enumerate((256 - dx, dx))
    )
    out = ((interp + 32768) // 65536).astype("u1")
    add(
        "resize",
        7,
        "双线性缩放",
        "灰度 1280 × 720 → 800 × 450 · Q8",
        img.tobytes(),
        out.tobytes(),
        out.size / 1e6,
        "MPix/s",
    )
    a = pixels(4 * 2**20)
    b = a.copy()
    b[17::1021] ^= 1
    add("copy", 8, "内存复制", "4 MiB · 整块复制", a.tobytes(), a.tobytes(), 4, "MiB/s")
    add(
        "compare",
        13,
        "内存比较",
        "4 MiB · 全量差异字节计数",
        a.tobytes() + b.tobytes(),
        struct.pack("<Q", np.count_nonzero(a != b)),
        4,
        "MiB/s",
    )
    a = rng.integers(-100000, 100001, 131072, dtype="<i4")
    add(
        "sort",
        9,
        "快速排序",
        "131072 个有符号整数，含重复值",
        a.tobytes(),
        np.sort(a).tobytes(),
        a.size / 1e6,
        "M 元素/s",
    )
    lines = [
        f"job-{i} result {'ERROR ERROR' if i % 23 == 0 else 'SUCCESS'} code {(i * 17) % 127}".encode()
        for i in range(100000)
    ]
    text = b"\n".join(lines)
    found = np.array([i + 1 for i, s in enumerate(lines) if b"ERROR" in s], dtype="<i4")
    add(
        "grep",
        10,
        "正文搜索",
        "10 万行 · 固定串 ERROR，输出行号",
        text,
        found.tobytes(),
        len(text) / 2**20,
        "MiB/s",
    )
    n = 65536
    src = (rng.random((n, 2)) * 2 - 1).astype("<f4").view("<c8").ravel()
    twiddle = np.exp(-2j * np.pi * np.arange(n // 2) / n).astype("<c8")
    ref = np.fft.fft(src.astype(np.complex128)).astype("<c8")
    add(
        "fft",
        11,
        "FFT",
        "65536 点 · 复数 FP32 正向变换",
        src.tobytes() + twiddle.tobytes(),
        ref.tobytes(),
        n / 1e6,
        "M 点/s",
    )
    a = pixels((480, 640))
    mask = np.array([[1, 2, 1], [2, -12, 2], [1, 2, 1]], dtype=np.int8)
    window = np.lib.stride_tricks.sliding_window_view(a, (3, 3))
    result = np.einsum("ijkl,kl->ij", window, mask, dtype="<i4")
    add(
        "conv",
        12,
        "二维卷积",
        "640 × 480 · 3 × 3 对称核，valid",
        a.tobytes() + mask.tobytes(),
        result.tobytes(),
        result.size / 1e6,
        "MPix/s",
    )
    (folder / "cases.json").write_text(
        json.dumps(registry, ensure_ascii=False, indent=2)
    )


if __name__ == "__main__":
    generate(Path(sys.argv[1]))
