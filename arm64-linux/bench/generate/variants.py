from common import *

rng = np.random.default_rng(17021)
legacy = json.loads((src / "legacy.json").read_text())
tasks = []


def register(k, label, ty, out, n, h, body, raw=None, result=None):
    if raw is None:
        raw = (dst / k).read_bytes()[1:]
    else:
        raw = raw.tobytes()
    tasks.append((k, label, ty, out, n, h, body, raw, result))


for k, ty, ot in [("fp32", "f32", "f32"), ("int8", "u8", "i32")]:
    formula = (
        "a[y*n+k]*a[n*n+k*n+x]" if k == "fp32" else "I(Q(a[y*n+k]))*I(Q(a[n*n+k*n+x]))"
    )
    register(
        k,
        legacy[k]["label"],
        ty,
        ot,
        160,
        160,
        f"""let mut acc: {ot} = {"0.0" if ot == "f32" else "0"};
for k in 0..n {{ acc += {formula}; }}
out[y*n+x]=acc;""",
    )
register(
    "gray",
    "RGB 转灰度",
    "u8",
    "u8",
    1920 * 1080,
    1,
    """let p: usize = x*3;
out[x]=B((77*U(a[p])+150*U(a[p+1])+29*U(a[p+2])+128)>>8);""",
)
register(
    "resize",
    "双线性缩放",
    "u8",
    "u8",
    800,
    450,
    """let v: usize = y*720*256/450;
let u: usize = x*1280*256/n;
let dy: u32 = U(v&255); let dx: u32 = U(u&255);
let p: usize = (v>>8)*1280+(u>>8);
let top: u32 = (256-dx)*U(a[p])+dx*U(a[p+1]);
let bot: u32 = (256-dx)*U(a[p+1280])+dx*U(a[p+1281]);
out[y*n+x]=B(((256-dy)*top+dy*bot+32768)>>16);""",
)
register(
    "conv",
    "二维卷积",
    "u8",
    "i32",
    638,
    478,
    """let mut acc: i32 = 0;
for dy in 0..3usize {
    for dx in 0..3usize { acc+=I(a[(y+dy)*(n+2)+x+dx])*I(Q(a[640*480+dy*3+dx])); }
}
out[y*n+x]=acc;""",
)
N = 131072
a = rng.integers(-512, 512, N + 15, dtype=np.int32)
w = rng.integers(-32, 32, 16, dtype=np.int32)
register(
    "fir",
    "FIR 滤波",
    "i32",
    "i32",
    N,
    1,
    """let mut acc: i32 = 0;
for k in 0..16usize { acc+=a[x+k]*a[n+15+k]; }
out[x]=acc;""",
    np.r_[a, w],
    np.correlate(a, w, "valid").tobytes(),
)
a = rng.integers(0, 256, (480, 640), dtype=np.uint8)
t = a.astype("i4")
t = t[:-2] + 2 * t[1:-1] + t[2:]
ref = ((t[:, :-2] + 2 * t[:, 1:-1] + t[:, 2:] + 8) >> 4).astype("u1")
register(
    "gauss",
    "高斯模糊",
    "u8",
    "u8",
    638,
    478,
    """let p: usize = y*(n+2)+x;
let v: u32 = U(a[p])+2*U(a[p+1])+U(a[p+2]);
let b: usize = p+n+2;
let w: u32 = U(a[b])+2*U(a[b+1])+U(a[b+2]);
let c: usize = b+n+2;
let z: u32 = U(a[c])+2*U(a[c+1])+U(a[c+2]);
out[y*n+x]=B((v+2*w+z+8)>>4);""",
    a,
    ref.tobytes(),
)
a = rng.integers(0, 256, (3, 640 * 480), dtype=np.uint8)
Y, U, V = a.astype("i4") - np.array([[16], [128], [128]], dtype="i4")
ref = (
    np.clip(
        (
            (
                np.array(
                    [298 * Y + 409 * V, 298 * Y - 100 * U - 208 * V, 298 * Y + 516 * U]
                )
                + 128
            )
            >> 8
        ),
        0,
        255,
    )
    .astype("i4")
    .T
)
register(
    "yuv",
    "YUV444 转 RGB",
    "u8",
    "i32",
    640 * 480,
    1,
    """let l: i32 = 298*(I(a[x])-16);
let u: i32 = I(a[n+x])-128;
let v: i32 = I(a[2*n+x])-128;
"""
    + "".join(
        f"""let mut c{k}: i32 = ({e}+128)>>8;
if c{k}<0 {{ c{k}=0; }}
if c{k}>255 {{ c{k}=255; }}
out[x*3+{k}]=c{k};
"""
        for k, e in enumerate(["l+409*v", "l-100*u-208*v", "l+516*u"])
    ),
    a,
    ref.tobytes(),
)
a = rng.integers(0, 2**27, 65536, dtype="i4")
a.sort()
q = rng.integers(0, 2**27, 16384, dtype="i4")
register(
    "binary",
    "二分查找",
    "i32",
    "i32",
    len(q),
    1,
    """let mut lo: usize = 0;
let mut hi: usize = 65536;
let target: i32 = a[65536+x];
while lo<hi { let mid: usize = (lo+hi)/2; if a[mid]<target { lo=mid+1; } else { hi=mid; } }
out[x]=I(lo);""",
    np.r_[a, q],
    np.searchsorted(a, q).astype("i4").tobytes(),
)
n = 32768
p = np.r_[0, rng.integers(2, 18, n).cumsum()].astype("i4")
nn = p[-1]
col = rng.integers(0, n, nn, dtype="i4")
val = rng.integers(-64, 63, nn, dtype="i4")
vec = rng.integers(-64, 63, n, dtype="i4")
register(
    "spmv",
    "稀疏矩阵乘向量",
    "i32",
    "i32",
    n,
    1,
    """let nn: usize = S(a[n]);
let mut acc: i32 = 0;
for k in S(a[x])..S(a[x+1]) { let j: usize = S(a[n+1+k]); acc+=a[n+1+nn+k]*a[n+1+2*nn+j]; }
out[x]=acc;""",
    np.r_[p, col, val, vec],
    np.add.reduceat(val * vec[col], p[:-1]).astype("i4").tobytes(),
)
labels = [
    "常规",
    "运行时宽度",
    "while 递增",
    "逆序遍历",
    "二路展开",
    "四路展开",
    "分块 31",
    "奇偶分离",
    "跨步八列",
    "提取辅助函数",
    "双端交替",
]
rows = []
for variant in range(11):
    name = f"form{variant}"

    for id, (key, label, ty, out, n, h, body, raw, result) in enumerate(tasks):
        ix = 0
        suite = Suite(name + key)
        file = ("alt" if variant else "reg") + key
        if variant < 2:
            put(file, struct.pack("<II", ix, n) + raw)
        total = n * h * (3 if key == "yuv" else 1)
        before = f"""let n: usize = {"width" if variant == 1 else n};
let used: usize = {total};
let mut out: {out} = vec![{"0.0" if out == "f32" else "0"}; used];"""
        help = ""
        if variant == 9:
            help = (
                f"fn calc_{key}(a: &[{ty}],out: &mut [{out}],n: usize,y: usize,x: usize) {{\n"
                + convert(body, False)
                + "\n}\n",
                f"static void calc_{key}(const {ct[ty]} *a,{ct[out]} *out,size_t n,size_t y,size_t x){{\n"
                + convert(body, True)
                + "\n}\n",
            )
            body = f"calc_{key}(a,&mut out,n,y,x);"

        def block(index):
            return (
                "{ let x: usize = "
                + index
                + ";\n"
                + textwrap.indent(body, "    ")
                + "\n}"
            )

        if variant in [0, 1, 9]:
            code = "for x in 0..n {\n" + body + "\n}"
        if variant == 2:
            code = "let mut x: usize = 0;\nwhile x<n {\n" + body + "\nx+=1; }"
        if variant == 3:
            code = "let mut x: usize = n;\nwhile x>0 { x-=1;\n" + body + "\n}"
        if variant in [4, 5]:
            step = 2 if variant == 4 else 4
            code = (
                f"let mut b0: usize = 0;\nwhile b0+{step}<=n {{\n"
                + "\n".join(block(f"b0+{j}") for j in range(step))
                + f"\nb0+={step}; }}\nfor x in b0..n {{\n"
                + body
                + "\n}"
            )
        if variant == 6:
            code = (
                "let mut base: usize = 0;\nwhile base<n { let mut end: usize = base+31; if end>n { end=n; }\nfor x in base..end {\n"
                + body
                + "\n} base=end; }"
            )
        if variant in [7, 8]:
            step = 2 if variant == 7 else 8
            code = (
                f"for lane in 0..{step}usize {{ let mut x: usize = lane; while x<n {{\n"
                + body
                + f"\nx+={step}; }} }}"
            )
        if variant == 10:
            code = (
                "for p0 in 0..n/2 {\n"
                + block("p0")
                + "\n"
                + block("n-1-p0")
                + "\n}\nif n%2==1 { "
                + block("n/2")
                + " }"
            )
        code = (
            "for y in 0.."
            + str(h)
            + "usize {\n"
            + textwrap.indent(code, "    ")
            + "\n}"
            if h > 1
            else "let y: usize = 0;\n" + code
        )
        suite.add(key, ty, code, out, help, before)
        m = meta(
            f"{key}-{variant}" if variant else key,
            key,
            label,
            f"{n} × {h} · {labels[variant]}",
            suite.name,
            file,
            [],
            result or b"",
            "variant" if variant else "base",
            variant=variant,
            form=labels[variant],
        )
        if result is None:
            m.update(size=legacy[key]["size"], reference=legacy[key]["reference"])
        if not variant and id < 5:
            m.update(cat="controls", key="ctrl-" + key)
        rows.append(m)
        suite.write()
        if variant == 9:
            path = src / suite.name / "src/main.c"
            path.write_text(path.read_text().replace("&mut out", "out"))
dump("matrix", [r for r in rows if r["cat"] != "controls"])
dump("controls", [r for r in rows if r["cat"] == "controls"])
