#!/usr/bin/env python3
"""blood-mask v10 gate (reviewer seq 849).

Synthetic only. Decoded kept-value leak search: transformed
kept INSERT literals (mixed SQL escaping, X'..'/B'..',
unsigned 0x../0b..) are decoded with the --values decoder and
searched against the raw masked originals, so a mixed-escape
or hex kept note spelling a masked original refuses with the
sentinel output untouched, in streaming and --chunk modes.
Clean controls pass (innocuous hex/mixed, Rosemont boundary,
leak-ok, a needle
spanning two kept values), odd-length X'..' kept refuses
undecodable, receipt counts decoded kept values, and scale
cases (120k distinct long + hex notes, 60k distinct short
codes + hex notes, leak at 30k) stay under the 50 MiB RSS
gate with no work-dir leftovers.
"""
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent
FIX = ROOT / "fixtures10"
OUT = ROOT / "out10"
KEY = "synthetic-test-key-not-a-secret-0123456789"
results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name +
          (("  " + detail) if detail and not cond else ""))


def run(args, extra_env=None):
    env = dict(os.environ)
    env["BLOOD_MASK_KEY"] = KEY
    if extra_env:
        env.update(extra_env)
    return subprocess.run([str(ROOT / "mask")] + args,
                          capture_output=True, env=env)


def mask(name, sql, pol, extra=(), sentinel=False):
    src = FIX / (name + ".sql")
    src.write_text(sql)
    pf = FIX / (name + ".sql.policy")
    pf.write_text(pol)
    dst = OUT / (name + ".out.sql")
    if sentinel:
        dst.write_bytes(b"SENTINEL")
    elif dst.exists():
        dst.unlink()
    r = run(list(extra) + ["--mask", str(pf), str(src), str(dst)])
    return r, dst


def pol(entries):
    return "".join(f"`synthetic`.`{t}`.`{c}` {a}\n"
                   for t, c, a in entries)


HELPER = (
    "import resource,subprocess,sys,time,os;"
    "t0=time.time();"
    "r=subprocess.run(sys.argv[1:],capture_output=True,"
    "env={**os.environ,'BLOOD_MASK_KEY':"
    "'synthetic-test-key-not-a-secret-0123456789',"
    "'BLOOD_MASK_DEBUG_RSS':'1'});"
    "print(f'rc={r.returncode} wall={time.time()-t0:.2f} "
    "rss_mib={resource.getrusage(resource.RUSAGE_CHILDREN)"
    ".ru_maxrss/1024:.1f}');"
    "sys.stdout.write(r.stderr.decode())")


def measure(args):
    hr = subprocess.run([sys.executable, "-c", HELPER,
                         str(ROOT / "mask")] + args,
                        capture_output=True, text=True)
    m = re.search(r"rc=(\d+) wall=([0-9.]+) rss_mib=([0-9.]+)",
                  hr.stdout)
    if not m:
        return 2, 0.0, -1.0, hr.stdout + hr.stderr
    return int(m.group(1)), float(m.group(2)), float(m.group(3)), \
        hr.stdout


BASE = ("USE `synthetic`;\n"
        "CREATE TABLE `t` (`id` int, "
        "`name` varchar(100) COLLATE utf8mb4_general_ci, "
        "`note` text COLLATE utf8mb4_general_ci) "
        "ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\n")
BASE_BIN = BASE.replace("`name` varchar(100) COLLATE "
                        "utf8mb4_general_ci",
                        "`name` varchar(100) COLLATE "
                        "utf8mb4_bin")
POL = pol([("t", "id", "keep"), ("t", "name", "mask link=name"),
           ("t", "note", "keep")])
NS = ("--namespace", "synthetic")


def hexlit(text):
    return "X'" + text.encode().hex() + "'"


def main():
    FIX.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    if not (ROOT / "mask").exists():
        print("error: ./mask not built", file=sys.stderr)
        return 1

    # --- mixed-escape / hex kept notes refuse, sentinel kept ---
    cases = [
        ("mixed-escape",
         "INSERT INTO `t` VALUES (1,'O\\'Brien O\\'Neil Example',"
         "'call O\\'Brien O''Neil Example ok');\n"),
        ("hex-note",
         "INSERT INTO `t` VALUES (1,'Alice Example',"
         + hexlit("call Alice Example ok") + ");\n"),
        ("hex0x-note",
         "INSERT INTO `t` VALUES (1,'Alice Example',0x"
         + b"call Alice Example ok".hex() + ");\n"),
        ("binary-note",
         "INSERT INTO `t` VALUES (1,'Alice Example',B'"
         + "".join(f"{b:08b}" for b in b"call Alice Example")
         + "');\n"),
        ("binary-prefix-mixed",
         "INSERT INTO `t` VALUES (1,'O\\'Brien O\\'Neil Example',"
         "_binary'call O\\'Brien O''Neil Example ok');\n"),
        ("dquote-mixed",
         'INSERT INTO `t` VALUES (1,\'Bob "Q" "R" Example\','
         '"call Bob \\"Q\\" ""R"" Example ok");\n'),
        ("hex-before-masked-row",
         "INSERT INTO `t` VALUES (1,'Someone Else',"
         + hexlit("call Alice Example ok")
         + "),(2,'Alice Example','ok');\n"),
        ("hex-insert-set",
         "INSERT INTO `t` SET `id`=1,`name`='Alice Example',"
         "`note`=" + hexlit("call Alice Example ok") + ";\n"),
        ("hex-short-boundary",
         "INSERT INTO `t` VALUES (1,'Rose',"
         + hexlit("call Rose") + ");\n"),
    ]
    for name, ins in cases:
        r, dst = mask(name, BASE + ins, POL, NS, sentinel=True)
        check(f"decoded leak refuses + sentinel: {name}",
              r.returncode == 2
              and b"masked original still present in decoded "
                  b"kept value" in r.stderr
              and dst.read_bytes() == b"SENTINEL",
              r.stderr.decode(errors="replace"))
    # chunk pipeline agrees on the two headline shapes
    for name, ins in cases[:2]:
        r, dst = mask(name, BASE + ins, POL,
                      ("--chunk", "7") + NS, sentinel=True)
        check(f"decoded leak refuses in --chunk: {name}",
              r.returncode == 2
              and b"decoded kept value" in r.stderr
              and dst.read_bytes() == b"SENTINEL",
              r.stderr.decode(errors="replace"))

    # --- clean controls pass ---
    r, dst = mask("hex-clean",
                  BASE + "INSERT INTO `t` VALUES "
                  "(1,'Alice Example',"
                  + hexlit("nothing here") + ");\n", POL, NS)
    check("clean hex kept note passes, receipt counts it",
          r.returncode == 0 and b"m-" in dst.read_bytes()
          and b"decoded_kept_values=1" in r.stderr
          and b"decoded_kept_bytes=12" in r.stderr,
          r.stderr.decode(errors="replace"))
    r, dst = mask("mixed-clean",
                  BASE + "INSERT INTO `t` VALUES "
                  "(1,'Alice Example','it\\'s fine ''ok''');\n",
                  POL, NS)
    check("clean mixed-escape kept note passes",
          r.returncode == 0 and b"decoded_kept_values=1"
          in r.stderr, r.stderr.decode(errors="replace"))
    r, dst = mask("plain-clean",
                  BASE + "INSERT INTO `t` VALUES "
                  "(1,'Alice Example','nothing here');\n",
                  POL, NS)
    check("plain kept note: no decoded spill needed",
          r.returncode == 0 and b"decoded_kept_values=0"
          in r.stderr, r.stderr.decode(errors="replace"))
    r, dst = mask("hex-rosemont",
                  BASE + "INSERT INTO `t` VALUES (1,'Rose',"
                  + hexlit("Rosemont") + ");\n", POL, NS)
    check("hex Rosemont passes (short-needle boundary)",
          r.returncode == 0, r.stderr.decode(errors="replace"))
    r, dst = mask("hex-leak-ok",
                  BASE + "INSERT INTO `t` VALUES "
                  "(1,'Alice Example',"
                  + hexlit("call Alice Example ok") + ");\n",
                  pol([("t", "id", "keep"),
                       ("t", "name", "mask link=name"),
                       ("t", "note", "keep leak-ok")]), NS)
    check("keep leak-ok suppresses decoded search by name",
          r.returncode == 0 and b"leak_ok=1" in r.stderr
          and b"decoded_kept_values=0" in r.stderr,
          r.stderr.decode(errors="replace"))
    # v16: literal backslash-n in non-document kept text is
    # whole-text JSON-unescaped and searched, so it now
    # false-refuses a newline original (safe side, was a
    # pass in v10; a literal escaped backslash-n inside a
    # valid JSON document still passes, gate16)
    r, dst = mask("hex-literal-backslash-n",
                  BASE_BIN + "INSERT INTO `t` VALUES "
                  "(1,'line one\\nline two',"
                  + hexlit("line one\\nline two") + ");\n",
                  POL, NS, sentinel=True)
    check("decoded literal backslash-n false-refuses vs "
          "newline original (v16 whole-text unescape)",
          r.returncode == 2
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace"))
    # a needle spanning the separator between two kept values
    # is inside neither: pass; inside one value: refuse
    r, dst = mask("hex-cross-value",
                  BASE_BIN + "INSERT INTO `t` VALUES "
                  "(1,'abc\\0defgh'," + hexlit("xxabc")
                  + "),(2,'Someone Else',"
                  + hexlit("defghyy") + ");\n", POL, NS)
    check("needle spanning two kept values passes",
          r.returncode == 0, r.stderr.decode(errors="replace"))
    nul_note = "X'" + b"xxabc\x00defghyy".hex() + "'"
    r, dst = mask("hex-nul-inside",
                  BASE_BIN + "INSERT INTO `t` VALUES "
                  "(1,'abc\\0defgh'," + nul_note + ");\n",
                  POL, NS, sentinel=True)
    check("NUL original inside one hex kept value refuses",
          r.returncode == 2
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace"))
    # odd-length X'..' kept: --values decoder refuses, so do we
    r, dst = mask("hex-odd-kept",
                  BASE + "INSERT INTO `t` VALUES "
                  "(1,'Alice Example',X'abc');\n",
                  POL, NS, sentinel=True)
    check("odd-length X'' kept refuses undecodable + sentinel",
          r.returncode == 2
          and b"undecodable kept value" in r.stderr
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace"))

    # --- scale: long needles + hex notes, memory tracked ---
    n = 120000
    rows = ",".join(
        f"({i},'user{i}@example.test',"
        f"{hexlit('ref' + str(i))})" for i in range(n))
    sql = (BASE + f"INSERT INTO `t` VALUES {rows};\n")
    src = FIX / "scale-long.sql"
    src.write_text(sql)
    pf = FIX / "scale-long.sql.policy"
    pf.write_text(POL)
    dst = OUT / "scale-long.out.sql"
    if dst.exists():
        dst.unlink()
    rc, wall, rss, err = measure(
        list(NS) + ["--mask", str(pf), str(src), str(dst)])
    check("scale: 120k distinct masked + hex kept notes, "
          "RSS<50MiB, decoded phase tracked",
          rc == 0 and rss < 50
          and f"decoded_kept_values={n}" in err
          and "values=120000" in err
          and "phase=decoded_leak_done" in err,
          f"rc={rc} wall={wall} rss={rss} {err[-300:]}")
    print(f"scale-long wall={wall:.1f}s isolated_rss={rss:.1f}MiB")
    src.unlink()
    if dst.exists():
        dst.unlink()

    # leak at scale refuses, sentinel intact
    n = 30000
    parts = []
    for i in range(n):
        note = hexlit("call user7@example.test ok") \
            if i == n - 1 else hexlit("ref" + str(i))
        parts.append(f"({i},'user{i}@example.test',{note})")
    sql = BASE + "INSERT INTO `t` VALUES " + ",".join(parts) + ";\n"
    r, dst = mask("scale-leak", sql, POL, NS, sentinel=True)
    check("scale: one hex leak among 30k refuses + sentinel",
          r.returncode == 2
          and b"decoded kept value" in r.stderr
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace")[-300:])

    # --- scale: short needles + hex notes (Bloom decoded) ---
    n = 60000
    rows = ",".join(
        f"('{i:05d}',{hexlit('ref' + str(i))})"
        for i in range(n))
    sql = ("USE `synthetic`;\nCREATE TABLE `t` (`code` "
           "varchar(50) COLLATE utf8mb4_general_ci, `note` "
           "text) ENGINE=InnoDB;\n"
           f"INSERT INTO `t` VALUES {rows};\n")
    src = FIX / "scale-short.sql"
    src.write_text(sql)
    pf = FIX / "scale-short.sql.policy"
    pf.write_text(pol([("t", "code", "mask link=code"),
                       ("t", "note", "keep")]))
    dst = OUT / "scale-short.out.sql"
    if dst.exists():
        dst.unlink()
    rc, wall, rss, err = measure(
        list(NS) + ["--mask", str(pf), str(src), str(dst)])
    check("scale: 60k distinct short codes + hex kept notes, "
          "RSS<50MiB",
          rc == 0 and rss < 50
          and f"decoded_kept_values={n}" in err,
          f"rc={rc} wall={wall} rss={rss} {err[-300:]}")
    print(f"scale-short wall={wall:.1f}s "
          f"isolated_rss={rss:.1f}MiB")
    src.unlink()
    if dst.exists():
        dst.unlink()

    check("no work-dir leftovers",
          not list(OUT.glob("*.work"))
          and not list(FIX.glob("*.work")))

    readme = (ROOT / "README.md").read_text()
    check("README states decoded kept search + bounds",
          "decoded kept" in readme
          and "mixed" in readme
          and "X'..'" in readme
          and "hex/binary literals in kept columns are not "
              "decoded" not in readme)

    passed = sum(1 for _, ok in results if ok)
    print(f"\ngate10: {passed}/{len(results)} checks passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
