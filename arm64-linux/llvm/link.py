"""Final static PIE link. Keep the Rattle runtime, object addresses and
startup relocations; fill a separate RX load segment from LLVM ELF objects.
All application entries redirect to LLVM, never to the reference code."""

from pathlib import Path
from elftools.elf.elffile import ELFFile
import struct, io, json, subprocess as sp, sys
from llvm_ir import Module


def asm(m):
    parts = [Path(__file__).with_name("abi.S").read_text()]
    for i, f in m.fs.items():
        if f["params"] > 6:
            raise ValueError("stack parameters")
        # LLVM uses x6 for the result pointer, x7 for the TLS displacement.
        # Rattle reserves x26/x27/x28 and uses x8 for the result pointer.
        pages = (f["frame"] + 8191) // 4096
        parts.append(f"""
.global enter{i}, guard{i}
enter{i}:
    mov x6, x8
    mov x7, x26
guard{i}:
    sub x9, sp, #{pages}, lsl #12
    cmp x9, x28
    b.hs 1f
    b item6_3_0
1:  b fn{i}
""")
    for k in sorted(m.bridges):
        # Rattle's internal calling convention can clobber LLVM callee-saves.
        parts.append(f"""
.p2align 2
.global bridge{k}
bridge{k}:
    stp x29,x30,[sp,#-144]!
    stp x19,x20,[sp,#16]
    stp x21,x22,[sp,#32]
    stp x23,x24,[sp,#48]
    stp x25,x26,[sp,#64]
    stp d8,d9,[sp,#80]
    stp d10,d11,[sp,#96]
    stp d12,d13,[sp,#112]
    stp d14,d15,[sp,#128]
    mov x8,x6
    bl item{k}
    ldp d14,d15,[sp,#128]
    ldp d12,d13,[sp,#112]
    ldp d10,d11,[sp,#96]
    ldp d8,d9,[sp,#80]
    ldp x25,x26,[sp,#64]
    ldp x23,x24,[sp,#48]
    ldp x21,x22,[sp,#32]
    ldp x19,x20,[sp,#16]
    ldp x29,x30,[sp],#144
    ret
""")
    return "\n".join(parts)


def align(n, k=65536):
    return (n + k - 1) // k * k


def reloc(w, k, pc, to):
    if k in (282, 283):
        delta = to - pc
        if delta % 4 or abs(delta) >= 1 << 27:
            raise ValueError("branch out of range")
        return w & 0xFC000000 | (delta >> 2) & 0x3FFFFFF
    if k == 280:
        delta = to - pc
        if delta % 4 or abs(delta) >= 1 << 20:
            raise ValueError("conditional out of range")
        return w & ~(0x7FFFF << 5) | ((delta >> 2) & 0x7FFFF) << 5
    if k == 275:
        d = (to >> 12) - (pc >> 12)
        if abs(d) >= 1 << 20:
            raise ValueError("page out of range")
        return w & 0x9F00001F | (d & 3) << 29 | (d >> 2 & 0x7FFFF) << 5
    if k in (277, 278, 284, 285, 286, 299):
        scale = {277: 0, 278: 0, 284: 1, 285: 2, 286: 3, 299: 4}[k]
        if to % 2**scale:
            raise ValueError("unaligned data")
        return w & ~(4095 << 10) | ((to & 4095) >> scale) << 10
    raise ValueError(("not a supported position-independent relocation", k))


def link(p, m):
    raw = bytearray((p / "runtime").read_bytes())
    elf = ELFFile(io.BytesIO(raw))
    segs = list(elf.iter_segments())
    if (
        len(segs) != 4
        or segs[-1]["p_type"] != "PT_GNU_STACK"
        or elf["e_machine"] != "EM_AARCH64"
        or elf["e_type"] != "ET_DYN"
    ):
        raise ValueError("expected static Rattle PIE")
    base = align(max(s["p_vaddr"] + s["p_memsz"] for s in segs))
    off = align(len(raw))
    image = bytearray()
    objs = [ELFFile(io.BytesIO((p / f).read_bytes())) for f in ("code.o", "abi.o")]
    loc = {}
    symbols = {"item" + k: v for k, v in m.syms.items()}
    sizes = {}
    for j, o in enumerate(objs):
        for idx, s in enumerate(o.iter_sections()):
            if not s["sh_flags"] & 2 or not s["sh_size"]:
                continue
            if s["sh_flags"] & 1 or s["sh_type"] != "SHT_PROGBITS":
                raise ValueError(s.name)
            image.extend(bytes(-len(image) % s["sh_addralign"]))
            loc[j, idx] = base + len(image)
            image.extend(s.data())
        for sym in o.get_section_by_name(".symtab").iter_symbols():
            if (j, sym["st_shndx"]) in loc and sym["st_info"]["bind"] != "STB_LOCAL":
                symbols[sym.name] = loc[j, sym["st_shndx"]] + sym["st_value"]
                sizes[sym.name] = sym["st_size"]
    for j, o in enumerate(objs):
        for s in o.iter_sections():
            if s["sh_type"] != "SHT_RELA" or (j, s["sh_info"]) not in loc:
                continue
            table = o.get_section(s["sh_link"])
            for r in s.iter_relocations():
                sym = table.get_symbol(r["r_info_sym"])
                idx = sym["st_shndx"]
                target = (
                    symbols[sym.name]
                    if idx == "SHN_UNDEF"
                    else loc[j, idx] + sym["st_value"]
                )
                pc = loc[j, s["sh_info"]] + r["r_offset"]
                w = struct.unpack_from("<I", image, pc - base)[0]
                struct.pack_into(
                    "<I",
                    image,
                    pc - base,
                    reloc(w, r["r_info_type"], pc, target + r["r_addend"]),
                )
    manifest = []
    for i, f in m.fs.items():
        a = m.syms["1_" + i + "_0"]
        n = m.lens[i]
        entry = symbols["enter" + i]
        if not 65536 <= a < a + n <= segs[1]["p_vaddr"] + segs[1]["p_filesz"]:
            raise ValueError("application range")
        # Erase the reference body. Leave only the entry in the Rattle address
        # table so indirect references keep the same ABI.
        raw[a : a + n] = bytes(n)
        struct.pack_into("<I", raw, a, reloc(0x14000000, 282, a, entry))
        manifest.append(
            dict(
                name=f["name"],
                statements=len(f["body"]),
                loops=sum(t == "loop" for t, s in f["body"]),
                entry=a,
                llvm=symbols["fn" + i],
                bytes=sizes["fn" + i],
                reference_bytes=n,
            )
        )
    if any(raw[288:344]):
        raise ValueError("program header not free")
    struct.pack_into("<H", raw, 56, 5)
    struct.pack_into(
        "<IIQQQQQQ", raw, 288, 1, 5, off, base, base, len(image), len(image), 65536
    )
    raw.extend(bytes(off - len(raw)))
    raw.extend(image)
    out = p / "llvm"
    out.write_bytes(raw)
    out.chmod(0o755)
    (p / "coverage.json").write_text(
        json.dumps(
            dict(
                application=manifest,
                native_helpers={
                    k: m.names.get(k.split("_")[1], k) if k.startswith("1_") else k
                    for k in sorted(m.bridges)
                },
                llvm_segment=len(image),
            ),
            indent=2,
        )
    )


def build(rel, optimize_mir=True):
    p = Path("work") / rel
    m = Module(p, optimize_mir=optimize_mir)
    (p / "optimization.json").write_text(json.dumps(m.stats))
    (p / "code.ll").write_text(m.emit())
    (p / "abi.s").write_text(asm(m))
    for f in ["code.ll", "abi.s"]:
        sp.run([Path(__file__).with_name("cc"), "-c", p / f, "-o", p / (f.split(".")[0] + ".o")], check=True)
    link(p, m)
    print(rel, len(m.fs), flush=True)


if __name__ == "__main__":
    for rel in sys.argv[1:]:
        build(rel)
