"""Shared generator for trusted binary fixtures."""

from pathlib import Path
import numpy as np, re, hashlib, json, textwrap, struct

src = Path("src")
dst = Path("stage/data")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def put(name, raw):
    (dst / name).write_bytes(raw)


def meta(key, group, label, detail, program, file, cmd, out, cat="base", **extra):
    return dict(
        key=key,
        group=group,
        label=label,
        detail=detail,
        program=program,
        file=file,
        cmd=cmd,
        sha=sha((dst / file).read_bytes()),
        reference=sha(out),
        size=len(out),
        cat=cat,
        **extra,
    )


def dump(k, rows):
    (src / (k + ".json")).write_text(json.dumps(rows, ensure_ascii=False, indent=2))


def series(name, s):
    path = src / name / "src"
    path.mkdir(exist_ok=True, parents=True)
    for lang, txt in s.items():
        (path / ("main." + lang)).write_text(txt)


ct = {
    "usize": "size_t",
    "u8": "uint8_t",
    "i8": "int8_t",
    "i32": "int32_t",
    "u32": "uint32_t",
    "i64": "int64_t",
    "f32": "float",
    "f64": "double",
}
casts = {
    "I": "i32",
    "U": "u32",
    "B": "u8",
    "S": "usize",
    "Q": "i8",
    "D": "f64",
    "F": "f32",
    "L": "i64",
}
rt_start = (src / "main.rt").read_text().split("fn floats")[0]
c_start = (src / "main.c").read_text().split("static void fp32")[0]


def convert(s, c):
    if c:
        s = re.sub(
            r"let (?:mut )?(\w+): (\w+) = vec!\[[^;]*; (.*?)\];",
            lambda m: f"{ct[m[2]]} *{m[1]}=zeros(({m[3]})*sizeof({ct[m[2]]}));",
            s,
        )
        s = re.sub(r"let (?:mut )?(\w+): (\w+)", lambda m: f"{ct[m[2]]} {m[1]}", s)
        s = re.sub(
            r"for (\w+) in ([^{}\n]*?)\.\.([^{}\n]*?) \{",
            lambda m: f"for(size_t {m[1]}={m[2]}; {m[1]}<({m[3]}); {m[1]}++){{",
            s,
        )
        s = re.sub(r"\b(if|while) ([^{}\n]*?) \{", r"\1 (\2) {", s)
        s = re.sub(r"([0-9])(usize|i32|u32|i64|f64|f32|u8)\b", r"\1", s)
    else:
        s = re.sub(r"(let mut \w+: )(\w+)( = vec!)", r"\1Vec<\2>\3", s)
        while True:
            hits = list(re.finditer(r"\b([UIBSQDFL])\(", s))
            if not hits:
                break
            m = hits[-1]
            depth = 1
            j = m.end()
            while depth:
                depth += (s[j] == "(") - (s[j] == ")")
                j += 1
            s = (
                s[: m.start()]
                + "(("
                + s[m.end() : j - 1]
                + ") as "
                + casts[m[1]]
                + ")"
                + s[j:]
            )
    return s


class Suite:
    def __init__(self, name):
        self.name = name
        self.items = []

    def add(self, key, ty, body, out="i32", helper="", before="", after=""):
        self.items.append((key, ty, body, out, helper, before, after))

    def write(self):
        texts = {}
        for c in (False, True):
            code = (
                c_start
                + "".join(f"#define {k}(x) (({ct[v]})(x))\n" for k, v in casts.items())
                if c
                else rt_start
            )
            dispatch = []
            for num, (key, ty, body, out, helper, before, after) in enumerate(
                self.items
            ):
                if helper:
                    code += helper[int(c)]
                if c:
                    code += f"static void run_{key}(const {ct[ty]} *a,size_t len,size_t width){{\n"
                    dispatch.append(
                        f"case {num}:run_{key}((const {ct[ty]}*)a,n/sizeof({ct[ty]}),width);break;"
                    )
                    timer = "uint64_t start=now();"
                    stop = "report(start);"
                    emit = f"emit(out,used*sizeof({ct[out]}));"
                else:
                    code += f"fn run_{key}(a: &[{ty}],len: usize,width: usize) {{\n"
                    sz = {"i32": 4, "u8": 1, "f32": 4, "f64": 8}[ty]
                    load = (
                        "let a = data;"
                        if sz == 1
                        else f"""let mut a = Vec::new();
            let mut i=0usize;
            while i<data.len() {{
                a.push({ty}::from_le_bytes([{",".join(f"data[i+{j}]" for j in range(sz))}]));
                i+={sz};
            }}"""
                    )
                    dispatch.append(
                        f"{num} => {{ {load} run_{key}(&a,a.len(),width); }}"
                    )
                    timer = "let start=Instant::now();"
                    stop = 'eprintln!("{}",start.elapsed().as_nanos());'
                    emit = (
                        "io::stdout().write_all(&out[..used]).unwrap();"
                        if out == "u8"
                        else """let mut bytes=Vec::new();
    for q in 0..used { bytes.extend_from_slice(&out[q].to_le_bytes()); }
    io::stdout().write_all(&bytes).unwrap();"""
                    )
                code += (
                    textwrap.indent(
                        convert(before, c)
                        + "\n"
                        + timer
                        + "\n"
                        + convert(body, c)
                        + "\n"
                        + stop
                        + "\n"
                        + convert(after, c)
                        + "\n"
                        + emit,
                        "    ",
                    )
                    + "\n}\n"
                )
            if c:
                code += (
                    """int main(void){
    uint32_t hd[2]; check(fread(hd,4,2,stdin)==2);
    size_t n=0,width=hd[1],cap=32*1024*1024; uint8_t *a=alloc_bytes(cap);
    n=fread(a,1,cap,stdin);check(n<cap);
    switch(hd[0]){
    """
                    + "\n    ".join(dispatch)
                    + "\n    default: return 1;}\n}\n"
                )
            else:
                code += (
                    """fn main(){
    let mut buf=Vec::new();
    io::stdin().read_to_end(&mut buf).unwrap();
    let width=u32::from_le_bytes([buf[4],buf[5],buf[6],buf[7]]) as usize;
    let data=&buf[8..];
    match buf[0] {
        """
                    + "\n        ".join(dispatch)
                    + '\n        _ => panic!("bad selector"),\n    }\n}\n'
                )
            if not c and ty == "f64":
                code = re.sub("let width=.*?;", "let width=0usize;", code)
            if not c and ty == "f64":
                length = (dst / key).stat().st_size
                code = code.replace(
                    "let mut buf=Vec::new();", f"let mut buf=vec![0u8; {length}];"
                ).replace("read_to_end", "read_exact")
                code = code.replace(
                    "let mut bytes=Vec::new();", "let mut bytes=vec![0u8; used*8];"
                ).replace(
                    "bytes.extend_from_slice(&out[q].to_le_bytes());",
                    "let word=out[q].to_bits(); for j in 0..8usize { bytes[q*8+j]=(word>>(8*j)) as u8; }",
                )
                code = (
                    code.replace(
                        "let mut a = Vec::new();",
                        "let mut a = vec![0.0f64; data.len()/8];",
                    )
                    .replace(
                        "a.push(f64::from_le_bytes([", "a[i/8]=f64::from_le_bytes(["
                    )
                    .replace("data[i+7]]));", "data[i+7]]);")
                )
            texts["c" if c else "rt"] = code
        series(self.name, texts)
