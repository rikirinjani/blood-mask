#!/usr/bin/env python3
"""blood-mask v9 gate (reviewer seq 830 / reviewer seq 832).

Synthetic only. Escaped-form leak search (SQL backslash,
doubled quotes, backslash, newline, JSON quotes, comment),
trailing-space trimmed needle in both row orders, MariaDB
/*M! executable comment whitelist (sandbox passes, payload
refuses in mask/chunk/round-trip), short spill names under a
long output name, shared-prefix length+hash join at scale
(time + isolated RSS), prefix-length UNIQUE mask refusal,
--chunk output 0600, README leak limits stated.
"""
import os
import pathlib
import re
import stat
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent
FIX = ROOT / "fixtures9"
OUT = ROOT / "out9"
KEY = "synthetic-test-key-not-a-secret-0123456789"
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


def mask(name, sql, pol, extra=(), sentinel=False, out_name=None):
    src = FIX / (name + ".sql")
    if isinstance(sql, bytes):
        src.write_bytes(sql)
    else:
        src.write_text(sql)
    pf = FIX / (name + ".sql.policy"); pf.write_text(pol)
    dst = OUT / (out_name or (name + ".out.sql"))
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
    "'synthetic-test-key-not-a-secret-0123456789'});"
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
POL = pol([("t", "id", "keep"), ("t", "name", "mask link=name"),
           ("t", "note", "keep")])


def main():
    FIX.mkdir(exist_ok=True); OUT.mkdir(exist_ok=True)
    if not (ROOT / "mask").exists():
        print("error: ./mask not built", file=sys.stderr); return 1
    NS = ("--namespace", "synthetic")

    # --- escaped-form leaks refuse (reviewer 830.1) ---
    cases = [
        ("esc-apostrophe",
         r"INSERT INTO `t` VALUES (1,'Bob O\'Example',"
         r"'call Bob O\'Example');" + "\n"),
        ("esc-doubled",
         "INSERT INTO `t` VALUES (1,'Bob O''Example',"
         "'call Bob O''Example');\n"),
        ("esc-backslash",
         r"INSERT INTO `t` VALUES (1,'DOMAIN\\alice',"
         r"'login DOMAIN\\alice ok');" + "\n"),
        ("esc-newline",
         r"INSERT INTO `t` VALUES (1,'line one\nline two',"
         r"'addr line one\nline two end');" + "\n"),
        ("esc-dquote",
         r"""INSERT INTO `t` VALUES (1,'Bob "Q" Example',"""
         r"""'say \"Bob \"Q\" Example\"');""" + "\n"),
        ("esc-comment",
         r"-- call Bob O\'Example" + "\n"
         r"INSERT INTO `t` VALUES (1,'Bob O\'Example','x');"
         + "\n"),
        ("esc-mixed-quote-newline",
         "INSERT INTO `t` VALUES (1,'Bob O\\'Example\\nRoad',"
         "'call Bob O\\'Example\nRoad end');\n"),
        ("esc-doubled-newline-esc",
         r"INSERT INTO `t` VALUES (1,'Bob O''Example\nRoad',"
         r"'call Bob O''Example\nRoad end');" + "\n"),
    ]
    base_bin = BASE.replace(
        "`name` varchar(100) COLLATE utf8mb4_general_ci",
        "`name` varchar(100) COLLATE utf8mb4_bin")
    for name, ins in cases:
        base = base_bin if "newline" in name else BASE
        r, dst = mask(name, base + ins, POL, NS, sentinel=True)
        check(f"leak escaped form refuses: {name}",
              r.returncode == 2
              and b"masked original still present" in r.stderr
              and dst.read_bytes() == b"SENTINEL",
              r.stderr.decode(errors="replace"))
    # chunk pipeline agrees on the headline case
    r, _ = mask("esc-apostrophe", BASE + cases[0][1], POL,
                ("--chunk", "7") + NS)
    check("leak escaped apostrophe refuses in --chunk too",
          r.returncode == 2
          and b"masked original still present" in r.stderr)
    # clean escaped value passes, fake in, original out
    r, dst = mask("esc-clean",
                  BASE + r"INSERT INTO `t` VALUES "
                  r"(1,'Bob O\'Example','nothing here');" + "\n",
                  POL, NS)
    check("escaped original masked clean passes",
          r.returncode == 0 and b"m-" in dst.read_bytes()
          and b"Example" not in dst.read_bytes(),
          r.stderr.decode(errors="replace"))

    # JSON holding quotes: kept JSON column, SQL-escaped JSON
    sql = ("USE `synthetic`;\n"
           "CREATE TABLE `t` (`id` int, "
           "`name` varchar(100) COLLATE utf8mb4_general_ci, "
           "`doc` json) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\n"
           r"""INSERT INTO `t` VALUES (1,'Bob "Q" Example',"""
           r"""'{"n":"Bob \"Q\" Example"}');""" + "\n")
    r, dst = mask("esc-json", sql,
                  pol([("t", "id", "keep"),
                       ("t", "name", "mask link=name"),
                       ("t", "doc", "keep")]), NS, sentinel=True)
    check("leak JSON-escaped quotes in kept JSON refuses",
          r.returncode == 2
          and b"masked original still present" in r.stderr
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace"))

    # --- trailing-space trimmed needle (reviewer 830.2) ---
    for name, rows in [
        ("trail-padded-first",
         "(1,'x@example.test  ','ok'),"
         "(2,'x@example.test','mail x@example.test')"),
        ("trail-trimmed-first",
         "(1,'x@example.test','ok'),"
         "(2,'x@example.test  ','mail x@example.test')"),
        ("trail-only-padded",
         "(1,'x@example.test  ','mail x@example.test')"),
    ]:
        sql = BASE.replace("`name`", "`name`") + \
            f"INSERT INTO `t` VALUES {rows};\n"
        r, dst = mask(name, sql, POL, NS, sentinel=True)
        check(f"leak trailing-space trimmed needle: {name}",
              r.returncode == 2
              and b"masked original still present" in r.stderr
              and dst.read_bytes() == b"SENTINEL",
              r.stderr.decode(errors="replace"))

    # --- /*M! executable whitelist (reviewer 830.3) ---
    payload = (BASE + "INSERT INTO `t` VALUES "
               "(1,'Bob Example','x') "
               "/*M! ,(2,'Carl Hidden','y') */;\n")
    r, dst = mask("maria-payload", payload, POL, NS, sentinel=True)
    check("/*M! payload row refuses in mask mode",
          r.returncode == 2 and b"/*M!" in r.stderr
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace"))
    r, _ = mask("maria-payload", payload, POL,
                ("--chunk", "7") + NS)
    check("/*M! payload refuses in --chunk too",
          r.returncode == 2)
    src = FIX / "maria-payload.sql"
    dst2 = OUT / "maria-payload.rt.sql"
    if dst2.exists():
        dst2.unlink()
    r = run([str(src), str(dst2)])
    check("/*M! payload refuses in round-trip too",
          r.returncode == 2 and not dst2.exists(),
          r.stderr.decode(errors="replace"))
    sandbox = ("/*M!999999\\- enable the sandbox mode */ \n"
               + BASE
               + "INSERT INTO `t` VALUES (1,'Bob Example','x');\n")
    r, dst = mask("maria-sandbox", sandbox, POL, NS)
    check("/*M! sandbox line passes and is copied",
          r.returncode == 0
          and b"enable the sandbox mode" in dst.read_bytes()
          and b"Bob Example" not in dst.read_bytes(),
          r.stderr.decode(errors="replace"))
    hint = BASE + "INSERT INTO `t` VALUES (1,'Bob Example','x') /*+ hint */;\n"
    r, _ = mask("hint", hint, POL, NS)
    check("/*+ hint comment refuses", r.returncode == 2)

    # --- prefix-length UNIQUE (reviewer 832) ---
    def uq_sql(keydef):
        return ("USE `synthetic`;\nCREATE TABLE `t` (`id` int, "
                "`name` varchar(100) COLLATE utf8mb4_general_ci, "
                f"{keydef}) ENGINE=InnoDB "
                "DEFAULT CHARSET=utf8mb4;\n"
                "INSERT INTO `t` VALUES (1,'alice example'),"
                "(2,'bob example');\n")
    pol2 = pol([("t", "id", "keep"),
                ("t", "name", "mask link=name")])
    r, dst = mask("uq-prefix3", uq_sql("UNIQUE KEY `uq_n` (`name`(3))"),
                  pol2, NS, sentinel=True)
    check("mask on UNIQUE KEY(name(3)) refuses naming key",
          r.returncode == 2 and b"uq_n" in r.stderr
          and b"prefix-length" in r.stderr
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace"))
    r, _ = mask("uq-prefix-comp",
                uq_sql("UNIQUE KEY `uq_c` (`id`,`name`(10))"),
                pol2, NS)
    check("mask in composite prefix UNIQUE refuses",
          r.returncode == 2 and b"uq_c" in r.stderr)
    r, _ = mask("uq-prefix-full",
                uq_sql("UNIQUE KEY `uq_f` (`name`(31))"), pol2, NS)
    check("mask with prefix covering whole fake passes",
          r.returncode == 0, r.stderr.decode(errors="replace"))
    r, _ = mask("uq-prefix-keep",
                uq_sql("UNIQUE KEY `uq_k` (`name`(3))"),
                pol([("t", "id", "keep"), ("t", "name", "keep")]),
                NS)
    check("keep on prefix UNIQUE passes", r.returncode == 0)
    r, _ = mask("uq-func",
                uq_sql("UNIQUE KEY `uq_fn` ((left(`name`,3)))"),
                pol2, NS)
    check("mask in functional UNIQUE refuses",
          r.returncode == 2 and b"uq_fn" in r.stderr,
          r.stderr.decode(errors="replace"))
    r, _ = mask("key-prefix-mask",
                uq_sql("KEY `k_n` (`name`(3))"), pol2, NS)
    check("mask on plain prefix KEY passes", r.returncode == 0)

    # --- --chunk output 0600 (reviewer 832) ---
    r, dst = mask("chunk-mode", BASE +
                  "INSERT INTO `t` VALUES (1,'Bob Example','x');\n",
                  POL, ("--chunk", "7") + NS)
    mode = stat.S_IMODE(dst.stat().st_mode) if dst.exists() else 0
    check("--chunk mask output is 0600",
          r.returncode == 0 and mode == 0o600, oct(mode))
    r, dst = mask("normal-mode", BASE +
                  "INSERT INTO `t` VALUES (1,'Bob Example','x');\n",
                  POL, NS)
    mode = stat.S_IMODE(dst.stat().st_mode) if dst.exists() else 0
    check("normal mask output is 0600",
          r.returncode == 0 and mode == 0o600, oct(mode))

    # --- shared prefix + spill names at scale (830.4/5) ---
    # 120k distinct URLs sharing https://example.test/ masked,
    # kept ref column with the same prefix and distinct ids:
    # v8 was quadratic here (16k rows 78s) and spill partition
    # names grew past 255 bytes at depth ~6. Long output name
    # exercises the short counter names too.
    n = 120000
    rows = []
    for i in range(n):
        rows.append(
            f"({i},'https://example.test/u{i}',"
            f"'https://example.test/r{i}')")
    sql = ("USE `synthetic`;\nCREATE TABLE `t` (`id` int, "
           "`link` varchar(100) COLLATE utf8mb4_general_ci, "
           "`ref` varchar(100) COLLATE utf8mb4_general_ci) "
           "ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\n"
           "INSERT INTO `t` VALUES " + ",".join(rows) + ";\n")
    long_out = "shared-prefix-" + "x" * 160 + ".out.sql"
    src = FIX / "shared-prefix.sql"; src.write_text(sql)
    pf = FIX / "shared-prefix.sql.policy"
    pf.write_text(pol([("t", "id", "keep"),
                       ("t", "link", "mask link=url"),
                       ("t", "ref", "keep")]))
    dst = OUT / long_out
    if dst.exists():
        dst.unlink()
    t0 = time.time()
    rc, wall, rss, out = measure(
        ["--namespace", "synthetic", "--mask", str(pf),
         str(src), str(dst)])
    leftovers = [p.name for p in OUT.iterdir()
                 if ".blood-mask-" in p.name]
    print(f"shared-prefix n={n} wall={wall:.1f}s "
          f"isolated_rss={rss:.1f}MiB")
    check("shared-prefix 120k masked+kept refs finish, RSS<50MiB",
          rc == 0 and wall < 30 and 0 < rss < 50
          and not leftovers and dst.exists(),
          f"rc={rc} wall={wall} rss={rss} leftovers={leftovers} "
          + out[-300:])
    if dst.exists():
        data = dst.read_bytes()
        check("shared-prefix output: fakes in, masked URLs out",
              b"https://example.test/u" not in data
              and b"https://example.test/r0" in data
              and data.count(b"m-") >= n)
    # one kept ref equal to a masked link must refuse at scale
    rows2 = rows[:20000] + [
        "(999999,'https://example.test/zzz',"
        "'see https://example.test/u12345 end')"]
    sql2 = sql.split("INSERT INTO")[0] + \
        "INSERT INTO `t` VALUES " + ",".join(rows2) + ";\n"
    r, dst = mask("shared-prefix-leak", sql2,
                  pol([("t", "id", "keep"),
                       ("t", "link", "mask link=url"),
                       ("t", "ref", "keep")]), NS, sentinel=True)
    check("shared-prefix leak at scale refuses",
          r.returncode == 2
          and b"masked original still present" in r.stderr
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace")[-300:])

    # --- README limits stated (830.6) ---
    readme = (ROOT / "README.md").read_text()
    for phrase in ["only whole values are searched",
                   "hex",
                   "non-ASCII case is not folded",
                   "Host:",
                   "canonical escaped forms"]:
        check(f"README states limit: {phrase}",
              phrase in readme)

    failed = [name for name, ok in results if not ok]
    print(f"gate9: {len(results) - len(failed)}/{len(results)} "
          "checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
