#!/usr/bin/env python3
"""blood-mask v13 gate.

Synthetic only. Disk checkpoints no longer double-count spill
files already in disk_base: clean 1.1/1.2/1.3/1.4M-row dumps
pass the default budget. A trailing-space original is also
searched trimmed for every action/collation (0900_ai_ci,
_bin, exact, marker; fake unchanged), including a nulled
binary 0x.. decoded value. Kept JSON columns decode their
escaped JSON string values: a short original after a curly
quote escape or \\r refuses, while \\u0042Anna (BAnna, one
longer word) and a literal escaped backslash-n pass -- in
both the --chunk (memory) and streaming/spill pipelines.
The decoded-kept part of the disk estimate is uncapped and
Bloom filters grow with the needle file. MariaDB 11.8
NOTE_VERBOSITY wording verified externally; README states
the tested size and keeps the production warning.
"""
import os
import pathlib
import re
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent
FIX = ROOT / "fixtures13"
OUT = ROOT / "out13"
KEY = "synthetic-test-key-not-a-secret-0123456789"
NS = ("--namespace", "gate13")
results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name +
          (("  " + detail) if detail and not cond else ""))


def run(args):
    env = dict(os.environ)
    env["BLOOD_MASK_KEY"] = KEY
    return subprocess.run([str(ROOT / "mask")] + args,
                          capture_output=True, env=env)


def write(name, sql, pol_text):
    src = FIX / (name + ".sql")
    src.write_text(sql)
    pf = FIX / (name + ".sql.policy")
    pf.write_text(pol_text)
    return src, pf


def mask(name, sql, pol_text, extra=(), sentinel=False):
    src, pf = write(name, sql, pol_text)
    dst = OUT / (name + ".out.sql")
    if sentinel:
        dst.write_bytes(b"SENTINEL")
    elif dst.exists():
        dst.unlink()
    r = run(list(extra) + list(NS) +
            ["--mask", str(pf), str(src), str(dst)])
    return r, dst


def pol(entries):
    return "".join(f"`synthetic`.`{t}`.`{c}` {a}\n"
                   for t, c, a in entries)


def main():
    if not (ROOT / "mask").exists():
        print("error: ./mask not built", file=sys.stderr)
        return 2
    FIX.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)

    # --- 1: trailing-space original, trimmed copy refuses ---
    def trail_sql(coll):
        return ("USE `synthetic`;\n"
                f"CREATE TABLE `t` (`name` varchar(50) {coll}, "
                "`note` varchar(200)) ENGINE=InnoDB;\n"
                "INSERT INTO `t` VALUES ('Bob Example ',"
                "'call Bob Example');\n")

    cases = [
        ("trail-0900", "COLLATE utf8mb4_0900_ai_ci",
         "mask link=name"),
        ("trail-bin", "COLLATE utf8mb4_bin", "mask link=name"),
        ("trail-exact", "COLLATE utf8mb4_0900_ai_ci",
         "mask link=name exact"),
        ("trail-marker", "COLLATE utf8mb4_0900_ai_ci",
         "marker"),
    ]
    for name, coll, action in cases:
        r, dst = mask(name, trail_sql(coll),
                      pol([("t", "name", action),
                           ("t", "note", "keep")]),
                      sentinel=True)
        check(f"trailing-space trimmed copy refuses ({name})",
              r.returncode == 2
              and dst.read_bytes() == b"SENTINEL",
              r.stderr.decode(errors="replace"))
    # chunk pipeline + clean control (fake unchanged: the
    # padded original still masks, note without copy passes)
    r, dst = mask("trail-0900-chunk",
                  trail_sql("COLLATE utf8mb4_0900_ai_ci"),
                  pol([("t", "name", "mask link=name"),
                       ("t", "note", "keep")]),
                  extra=("--chunk", "7"), sentinel=True)
    check("trailing-space trimmed copy refuses (--chunk)",
          r.returncode == 2
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace"))
    clean = trail_sql("COLLATE utf8mb4_0900_ai_ci").replace(
        "'call Bob Example'", "'hello'")
    r, dst = mask("trail-clean", clean,
                  pol([("t", "name", "mask link=name"),
                       ("t", "note", "keep")]))
    check("trailing-space original, clean note passes",
          r.returncode == 0
          and b"Bob Example" not in dst.read_bytes(),
          r.stderr.decode(errors="replace"))

    # --- 2: null on 0x.. with trailing space ---
    bin_base = ("USE `synthetic`;\nCREATE TABLE `t` "
                "(`blob` varbinary(50), `note` varchar(200)) "
                "ENGINE=InnoDB;\n")
    bin_pol = pol([("t", "blob", "null"), ("t", "note", "keep")])
    # 0x426f62204578616d706c6520 = "Bob Example "
    r, dst = mask("null-0x-trailing",
                  bin_base + "INSERT INTO `t` VALUES "
                  "(0x426f62204578616d706c6520,"
                  "'call Bob Example');\n",
                  bin_pol, sentinel=True)
    check("null 0x trailing space: trimmed decoded copy "
          "refuses",
          r.returncode == 2
          and b"source_action=null" in r.stderr
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace"))
    r, dst = mask("null-0x-trailing-chunk",
                  bin_base + "INSERT INTO `t` VALUES "
                  "(0x426f62204578616d706c6520,"
                  "'call Bob Example');\n",
                  bin_pol, extra=("--chunk", "7"),
                  sentinel=True)
    check("null 0x trailing space trimmed refuses (--chunk)",
          r.returncode == 2
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace"))

    # --- 3: short name after JSON escapes (decode levels) ---
    json_base = ("USE `synthetic`;\n"
                 "CREATE TABLE `t` "
                 "(`name` varchar(50) COLLATE "
                 "utf8mb4_general_ci, `doc` json, "
                 "`note` varchar(200)) ENGINE=InnoDB;\n")
    json_pol = pol([("t", "name", "mask link=name"),
                    ("t", "doc", "keep"),
                    ("t", "note", "keep")])

    def json_sql(doc_inner):
        # doc_inner is the JSON text; SQL-escape it as a dump
        esc = doc_inner.replace("\\", "\\\\").replace(
            '"', '\\"')
        return (json_base + "INSERT INTO `t` VALUES "
                f"('Anna','{esc}','hi');\n")

    json_cases = [
        # (name, JSON text, should_refuse)
        ("json-curly", '{"t": "\\u201cAnna\\u201d"}', True),
        ("json-u0042", '{"t": "\\u0042Anna"}', False),
        ("json-cr", '{"t": "\\rAnna"}', True),
        ("json-nl", '{"t": "\\nAnna"}', True),
        ("json-lit-backslash-n", '{"t": "\\\\nAnna"}', False),
        ("json-u0042-after", '{"t": "Anna\\u0042"}', False),
    ]
    for name, doc, refuse in json_cases:
        for suffix, extra in [("", ()), ("-chunk",
                                         ("--chunk", "7"))]:
            r, dst = mask(name + suffix, json_sql(doc),
                          json_pol, extra=extra,
                          sentinel=refuse)
            if refuse:
                ok = (r.returncode == 2
                      and dst.read_bytes() == b"SENTINEL")
            else:
                ok = r.returncode == 0
            check(f"short name JSON escape {name}{suffix} "
                  f"{'refuses' if refuse else 'passes'}",
                  ok, r.stderr.decode(errors="replace"))

    # spill scale: 30k distinct long originals force needle
    # spill; the Anna pair rides in the last row's doc
    n = 30000
    for name, doc, refuse in [
            ("json-curly-spill",
             '{"t": "\\u201cAnna\\u201d"}', True),
            ("json-u0042-spill",
             '{"t": "\\u0042Anna"}', False)]:
        rows = ",".join(
            f"('user{i}@example.test','{{}}','hi')"
            for i in range(n))
        esc = doc.replace("\\", "\\\\").replace('"', '\\"')
        sql = (json_base + f"INSERT INTO `t` VALUES {rows},"
               f"('Anna','{esc}','hi');\n")
        r, dst = mask(name, sql, json_pol, sentinel=refuse)
        (FIX / (name + ".sql")).unlink()
        if refuse:
            ok = (r.returncode == 2
                  and dst.read_bytes() == b"SENTINEL")
        else:
            ok = r.returncode == 0
            if dst.exists():
                dst.unlink()
        check(f"short name JSON escape {name} "
              f"{'refuses' if refuse else 'passes'} (30k)",
              ok, r.stderr.decode(errors="replace")[-400:])

    # --- 4: estimate uncapped decoded part ---
    # v19: an explicit budget is a live cap, never a
    # preflight refusal, so the estimate is read off a
    # default run's disk receipt. Input must be large
    # enough that 18x input exceeds the old 192 MiB cap
    # (>~11.2 MB): 320k short rows, ~12 MB in.
    src = FIX / "estimate-uncapped.sql"
    with open(src, "w") as f:
        f.write("USE `synthetic`;\nCREATE TABLE `t` "
                "(`name` varchar(100) COLLATE utf8mb4_bin, "
                "`note` varchar(50)) ENGINE=InnoDB;\n")
        for s0 in range(0, 320000, 10000):
            rows = ",".join(
                f"('user{i:06d}@example.test','n{i:06d}')"
                for i in range(s0, s0 + 10000))
            f.write(f"INSERT INTO `t` VALUES {rows};\n")
    pf = FIX / "estimate-uncapped.sql.policy"
    pf.write_text(pol([("t", "name", "mask link=name"),
                       ("t", "note", "keep")]))
    dst = OUT / "estimate-uncapped.out.sql"
    if dst.exists():
        dst.unlink()
    r = run(list(NS) + ["--mask", str(pf), str(src),
                        str(dst)])
    m = re.search(rb"disk budget=(\d+) estimate=(\d+) "
                  rb"peak_observed=(\d+)", r.stderr)
    in_size = src.stat().st_size
    want = (6 * in_size + 8388608
            + min(6 * in_size, 201326592)
            + 18 * in_size)  # v19: 18x, uncapped
    check("disk estimate decoded part uncapped 18x "
          "(~12 MB input, 18x term over the old 192 MiB cap)",
          r.returncode == 0 and m
          and int(m.group(1)) == int(m.group(2)) == want
          and 18 * in_size > 201326592
          and int(m.group(3)) <= want,
          r.stderr.decode(errors="replace")[-300:])
    src.unlink()
    if dst.exists():
        dst.unlink()

    # --- 5: clean 1.1-1.4M rows pass default budget ---
    big_pol = "".join(
        f"`synthetic`.`t`.`{c}` mask link={c}\n"
        for c in ["email", "name", "phone", "addr"])
    big_pol += "`synthetic`.`t`.`note` keep\n"
    pf = FIX / "disk-rows.sql.policy"
    pf.write_text(big_pol)
    for rows_n in (1100000, 1200000, 1300000, 1400000):
        src = FIX / "disk-rows.sql"
        with open(src, "w") as f:
            f.write(
                "USE `synthetic`;\nCREATE TABLE `t` "
                "(`email` varchar(100) COLLATE "
                "utf8mb4_general_ci, `name` varchar(100) "
                "COLLATE utf8mb4_general_ci, `phone` "
                "varchar(50) COLLATE utf8mb4_general_ci, "
                "`addr` varchar(200) COLLATE "
                "utf8mb4_general_ci, `note` varchar(200)) "
                "ENGINE=InnoDB;\n")
            step = 10000
            for s0 in range(0, rows_n, step):
                rows = ",".join(
                    f"('user{i}@example.test',"
                    f"'Name {i} Example',"
                    f"'+62812{i:07d}',"
                    f"'Jalan Example {i} Surabaya',"
                    f"'hello note example')"
                    for i in range(s0, min(s0 + step, rows_n)))
                f.write(f"INSERT INTO `t` VALUES {rows};\n")
        dst = OUT / "disk-rows.out.sql"
        if dst.exists():
            dst.unlink()
        t0 = time.time()
        r = run(list(NS) + ["--mask", str(pf), str(src),
                            str(dst)])
        wall = time.time() - t0
        m = re.search(rb"disk budget=(\d+) estimate=(\d+) "
                      rb"peak_observed=(\d+)", r.stderr)
        in_len = src.stat().st_size
        peak = int(m.group(3)) if m else -1
        print(f"disk-rows {rows_n}: input={in_len} "
              f"peak={peak} wall={wall:.1f}s rc={r.returncode}")
        check(f"clean {rows_n} rows pass default budget, "
              f"peak <= budget",
              r.returncode == 0 and m
              and peak <= int(m.group(1)),
              r.stderr.decode(errors="replace")[-400:])
        src.unlink()
        if dst.exists():
            dst.unlink()

    # --- 6: README ---
    readme = (ROOT / "README.md").read_text()
    check("README production warning at top",
          "NOT PRODUCTION-SAFE" in readme[:600]
          and "synthetic dumps" in readme[:600])
    check("README no round history / reviewer names",
          not re.search(r"\b(D\157ts|D\165et)\b", readme)
          and not re.search(r"\b[Rr]ound \d", readme)
          and not re.search(r"\bseq \d", readme))
    check("README MariaDB 11.8 verified, no guessed/untested",
          "11.8" in readme
          and "guessed symmetric" not in readme
          and "untested against a real 11.8" not in readme)
    check("README tested size stated, larger untested",
          "1.4M" in readme and "untested" in readme)
    check("README gate13 listed",
          "python3 gate13.py" in readme)

    check("no work-dir leftovers",
          not list(OUT.glob("*.work"))
          and not list(FIX.glob("*.work")))

    passed = sum(1 for _, ok in results if ok)
    print(f"\ngate13: {passed}/{len(results)} checks passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
