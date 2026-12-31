from common import *
from collections import deque
import math, base64

rng = np.random.default_rng(17201)
rows = []


def add(
    k,
    label,
    detail,
    arr,
    ref,
    body,
    before="",
    ty="i32",
    ot="i32",
    count=None,
    cat="base",
    head=0,
    extra="",
):
    s = Suite(k)
    if isinstance(arr, np.ndarray):
        arr = arr.tobytes()
    if isinstance(ref, np.ndarray):
        ref = ref.tobytes()
    put(k, struct.pack("<II", 0, head) + arr)
    n = len(ref) // dict(i32=4, i64=8, f64=8, f32=4, u8=1)[ot]
    alloc = f"let mut out: {ot} = vec![{'0.0' if ot in ['f64', 'f32'] else '0'}; {count or n}];\n"
    if not count:
        alloc += f"let used: usize = {n};\n"
    s.add(k, ty, body, ot, before=alloc + before)
    s.write()
    rows.append(meta(k, k, label, detail, k, k, [], ref, cat))


if __name__ == "__main__":
    a = rng.choice(1 << 19, 32768, replace=False).astype("i4") + 1
    b = np.r_[a[::2], rng.integers(1, 1 << 19, 16384, dtype="i4")]
    rng.shuffle(b)
    add(
        "htable",
        "哈希表",
        "线性探测 · 32768 次插入及查询",
        np.r_[a, b],
        np.isin(b, a).astype("i4"),
        """for i in 0..32768usize {
    let mut p: usize = S(a[i])%65536;
    while table[p]!=0 { p=(p+1)%65536; }
    table[p]=a[i];
}
for i in 0..32768usize {
    let k: i32 = a[i+32768];
    let mut p: usize = S(k)%65536;
    while table[p]!=0 && table[p]!=k { p=(p+1)%65536; }
    if table[p]==k { out[i]=1; }
}""",
        "let mut table: i32 = vec![0; 65536];",
    )
    n = 131072
    order = rng.permutation(n).astype("i4")
    link = np.empty_like(order)
    link[order] = np.roll(order, -1)
    add(
        "linked",
        "链表遍历",
        "随机排列 · 131072 个索引节点",
        np.r_[np.int32(order[0]), link],
        order,
        """let mut j: usize = S(a[0]);
for i in 0..131072usize { out[i]=I(j); j=S(a[1+j]); }""",
    )
    n = 65535
    tree = np.zeros(n, "i4")
    for level in range(16):
        tree[(1 << level) - 1 : (2 << level) - 1] = np.arange(1, 2 << level, 2) * (
            1 << (15 - level)
        )
    q = rng.integers(0, 100000, 32768, dtype="i4")
    add(
        "bst",
        "二叉搜索树",
        "16 层平衡树 · 32768 次键查找",
        np.r_[tree, q],
        np.isin(q, tree).astype("i4"),
        """for i in 0..32768usize {
    let key: i32 = a[65535+i];
    let mut j: usize = 0;
    while j<65535 {
        if a[j]==key { out[i]=1; break; }
        if a[j]>key { j=j*2+1; } else { j=j*2+2; }
    }
}""",
    )
    a = rng.integers(-1000000, 1000000, 32768, dtype="i4")
    init = "for i in 0..len { out[i]=a[i]; }"
    add(
        "heaps",
        "堆排序",
        "32768 个有符号整数",
        a,
        np.sort(a),
        """let mut root: usize = len/2;
let mut end: usize = len;
while end>1 {
    if root>0 { root-=1; } else {
        end-=1; let t: i32 = out[0]; out[0]=out[end]; out[end]=t;
    }
    let mut p: usize = root;
    while p*2+1<end {
        let mut j: usize = p*2+1;
        if j+1<end && out[j+1]>out[j] { j+=1; }
        if out[p]>=out[j] { break; }
        let t: i32 = out[p]; out[p]=out[j]; out[j]=t; p=j;
    }
}""",
        init,
    )
    add(
        "merges",
        "归并排序",
        "自底向上 · 32768 个整数",
        a,
        np.sort(a),
        """let mut step: usize = 1;
while step<len {
    let mut p: usize = 0;
    while p<len {
        let mut i: usize = p; let mut j: usize = p+step;
        for k in p..p+2*step {
            if i<p+step && (j==p+2*step || out[i]<=out[j]) { tmp[k]=out[i]; i+=1; }
            else { tmp[k]=out[j]; j+=1; }
        }
        p+=step*2;
    }
    for k in 0..len { out[k]=tmp[k]; }
    step*=2;
}""",
        init + "\nlet mut tmp: i32 = vec![0; len];",
    )
    n = 32768
    g = rng.integers(0, n, (n, 6), dtype="i4")
    g[:, 0] = (np.arange(n) + 1) % n
    d = np.zeros(n, "i4")
    d[0] = 1
    q = deque([0])
    while q:
        u = q.popleft()
        for j in g[u]:
            if not d[j]:
                d[j] = d[u] + 1
                q.append(j)
    add(
        "bfs",
        "图广度优先遍历",
        "32768 个顶点 · 196608 条边",
        g,
        d,
        """let mut head: usize = 0; let mut tail: usize = 1;
out[0]=1;
while head<tail {
    let p: usize = S(queue[head]); head+=1;
    for j in 0..6usize {
        let next: usize = S(a[6*p+j]);
        if out[next]==0 { out[next]=out[p]+1; queue[tail]=I(next); tail+=1; }
    }
}""",
        "let mut queue: i32 = vec![0; 32768];",
    )
    n = 768
    g = rng.integers(1, 5000, (n, n), dtype="i4")
    d = np.full(n, 10000000, "i4")
    d[0] = 0
    seen = np.zeros(n, bool)
    for _ in range(n):
        u = np.argmin(np.where(seen, 10000001, d))
        seen[u] = True
        d = np.minimum(d, d[u] + g[u])
    add(
        "dijkstra",
        "Dijkstra 最短路径",
        "768 个顶点 · 稠密有向图",
        g,
        d,
        """for i in 1..768usize { out[i]=10000000; }
for i in 0..768usize {
    let mut p: usize = 0; let mut best: i32 = 10000001;
    for j in 0..768usize { if seen[j]==0 && out[j]<best { best=out[j]; p=j; } }
    seen[p]=1;
    for j in 0..768usize { let nd: i32 = best+a[p*768+j]; if nd<out[j] { out[j]=nd; } }
}""",
        "let mut seen: u8 = vec![0; 768];",
    )
    n = 524288
    a = np.array([4.0, 1.0 / n])
    v = 0.0
    for j in range(n):
        x = (j + 0.5) / n
        v += 4.0 / (1.0 + x * x)
    add(
        "integral",
        "数值积分",
        "FP64 中点法 · 524288 步",
        a,
        struct.pack("<d", v / n),
        """let mut acc: f64 = 0.0;
for i in 0..524288usize {
    let x: f64 = (D(i)+0.5)*a[1]; acc+=a[0]/(1.0+x*x);
}
out[0]=acc*a[1];""",
        ty="f64",
        ot="f64",
    )
    n = 128
    a = rng.random((n, n)) + np.eye(n) * 128
    put("lu64", struct.pack("<II", 0, 0) + a.tobytes())
    a = a.astype("f4")
    lu = a.copy()
    for k in range(n):
        lu[k + 1 :, k] /= lu[k, k]
        lu[k + 1 :, k + 1 :] -= lu[k + 1 :, k, None] * lu[None, k, k + 1 :]
    add(
        "lu",
        "LU 分解",
        "128 × 128 · 对角占优 FP32",
        a,
        lu,
        """for k in 0..128usize {
    for i in k+1..128usize {
        let scale: f32 = out[i*128+k]/out[k*128+k];
        out[i*128+k]=scale;
        for j in k+1..128usize { out[i*128+j]-=scale*out[k*128+j]; }
    }
}""",
        init,
        ty="f32",
        ot="f32",
    )
    a = rng.integers(-32000, 32000, 262144, dtype="i4")
    v = 0
    ans = []
    for x in a:
        v = (int(x) + 7 * v) >> 3
        ans.append(v)
    add(
        "iir",
        "IIR 低通滤波",
        "262144 个采样 · 一阶定点滤波",
        a,
        np.array(ans, "i4"),
        """let mut prev: i32 = 0;
for i in 0..len { prev=(a[i]+7*prev)>>3; out[i]=prev; }""",
    )
    a = rng.integers(0, 10000, (32768, 6), dtype="i4")
    raw = "".join(",".join(map(str, row)) + "\n" for row in a).encode()
    add(
        "csv",
        "CSV 解析",
        "32768 行 × 6 列 · 数字字段",
        raw,
        a.sum(axis=1, dtype="i4"),
        """let mut p: usize = 0; let mut v: i32 = 0;
for i in 0..len {
    if a[i]>=48 { v=10*v+I(a[i])-48; }
    else { out[p]+=v; v=0; if a[i]==10 { p+=1; } }
}""",
        ty="u8",
    )
    s = "".join(rng.choice(list("abcdxy 1234中英文Ωé🌍"), 240000))
    add(
        "utf",
        "UTF-8 解码",
        "24 万个有效码点 · 混合一至四字节",
        s.encode(),
        np.array(list(map(ord, s)), "i4"),
        """let mut pos: usize = 0; let mut i: usize = 0;
while i<len {
    let mut v: i32 = I(a[i]); i+=1;
    let mut left: usize = 0;
    if v>=240 { left=3; v=v&7; }
    else if v>=224 { left=2; v=v&15; }
    else if v>=192 { left=1; v=v&31; }
    while left>0 { v=v*64+(I(a[i])&63); i+=1; left-=1; }
    out[pos]=v; pos+=1;
}""",
        ty="u8",
    )
    raw = rng.bytes(3 * 131072)
    add(
        "b64",
        "Base64 编码",
        "384 KiB · 标准字母表",
        b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/" + raw,
        base64.b64encode(raw),
        """for j in 0..131072usize {
    let i: usize = 64+3*j;
    let v: usize = S(a[i])*65536+S(a[i+1])*256+S(a[i+2]);
    out[4*j]=a[v>>18]; out[4*j+1]=a[(v>>12)&63]; out[4*j+2]=a[(v>>6)&63]; out[4*j+3]=a[v&63];
}""",
        ty="u8",
        ot="u8",
    )
    a = rng.integers(32, 2048, 16384, dtype="i4")
    add(
        "allocs",
        "分配与释放",
        "16384 次分配、填充和反向读取",
        a,
        (a - 1).astype("i4"),
        """for i in 0..len {
    let n: usize = S(a[i]);
    let mut buf: u8 = vec![0; n];
    for j in 0..n { buf[j]=B(j&1); }
    let mut total: i32 = 0;
    for j in 1..n { total+=I(buf[n-j]^buf[n-j-1]); }
    out[i]=total;
}""",
    )
    c = src / "allocs/src/main.c"
    c.write_text(c.read_text().replace("out[i]=total;", "out[i]=total; free(buf);"))
    vals = rng.integers(0, 255, 65536, dtype="u1")
    lens = rng.integers(1, 48, len(vals))
    a = np.repeat(vals, lens)
    idx = np.r_[0, 1 + np.flatnonzero(a[:-1] != a[1:]), len(a)]
    assert np.diff(idx).max() < 256
    ref = np.array([np.diff(idx), a[idx[:-1]]], dtype="u1").T
    add(
        "rle",
        "RLE 压缩",
        "变长游程 · 计数与字节对",
        a,
        ref,
        """let mut i: usize = 0; let mut used: usize = 0;
while i<len {
    let v: u8 = a[i]; let startpos: usize = i; i+=1;
    while i<len && i-startpos<255 && a[i]==v { i+=1; }
    out[used]=B(i-startpos); out[used+1]=v; used+=2;
}""",
        ty="u8",
        ot="u8",
        count="len*2",
    )
    dump("extra", rows)
