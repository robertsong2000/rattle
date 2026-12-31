"""Independently check all linked function entries and non-relocated instructions."""

import io, json, struct, hashlib
from pathlib import Path
from elftools.elf.elffile import ELFFile
from mir import read
from llvm_ir import Module


def audit():
    table = json.load(open("results/coverage.json"))
    count = 0
    for key, entry in table.items():
        p = Path("work") / key
        raw = (p / "llvm").read_bytes()
        assert hashlib.sha256(raw).hexdigest() == entry["sha256"]
        assert (p / "code.ll").read_text() == Module(
            p,
            optimize_mir=(p / "optimization.json").exists()
            and bool(json.loads((p / "optimization.json").read_text())),
        ).emit()
        fs, names, syms, lens = read(p)
        assert {i for i, s in names.items() if s.startswith(p.name + "::")} == set(fs)
        e = ELFFile(io.BytesIO(raw))
        rx = e.get_segment(4)
        assert rx["p_type"] == "PT_LOAD" and rx["p_flags"] == 5

        def offset(a):
            return a - rx["p_vaddr"] + rx["p_offset"]

        o = ELFFile(io.BytesIO((p / "code.o").read_bytes()))
        section = o.get_section_by_name(".text")
        code = section.data()
        relocs = {
            r["r_offset"]
            for s in o.iter_sections()
            if s["sh_type"] == "SHT_RELA"
            and o.get_section(s["sh_info"]).name == ".text"
            for r in s.iter_relocations()
        }
        assert len(fs) == len(entry["application"])
        for f in entry["application"]:
            a = f["entry"]
            n = f["reference_bytes"]
            i = next(i for i in fs if syms["1_" + i + "_0"] == a)
            assert f["name"] == names[i] and raw[a + 4 : a + n] == bytes(n - 4)
            ins = struct.unpack_from("<I", raw, a)[0]
            assert ins >> 26 == 5
            off = offset(a + 4 * (ins & 0x3FFFFFF))
            assert rx["p_offset"] <= off < len(raw)
            branch = struct.unpack_from("<I", raw, off + 24)[0]
            assert branch >> 26 == 5
            delta = ((branch & 0x3FFFFFF) ^ 0x2000000) - 0x2000000
            assert off + 24 + delta * 4 == offset(f["llvm"])
            sym = o.get_section_by_name(".symtab").get_symbol_by_name("fn" + i)[0]
            x = sym["st_value"]
            y = offset(f["llvm"])
            assert f["bytes"] == sym["st_size"] > 0
            for j in range(0, f["bytes"], 4):
                if x + j not in relocs:
                    assert code[x + j : x + j + 4] == raw[y + j : y + j + 4]
            count += 1
    print(len(table), "programs,", count, "functions verified")


if __name__ == "__main__":
    audit()
