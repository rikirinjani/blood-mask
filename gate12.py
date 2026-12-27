#!/usr/bin/env python3
"""blood-mask v12 gate.

Synthetic only. Scoped leak-ok suffix bypass: a shorter
original from another source that is a suffix of a longer
scoped-allowed original ending at the same byte refuses in
the raw, decoded, --chunk and spill searches, while allowing
both sources passes. Disk budget estimate counts decoded
kept values, the second raw-originals set and 24-byte span
records, plus per-source needle duplication only when a
scoped leak-ok= is present, so a clean large-ish synthetic
dump passes the default budget; the long-needle Bloom join's
second length+hash filter keeps prefix-hit candidate records
from spilling quadratically. MariaDB 11.8 NOTE_VERBOSITY
header line allowed exact, closing restore line guessed
symmetric and untested against a real 11.8 dump here. Leak
copies: binary null from 0x needles the decoded bytes, a
short original after a JSON \\n/\\t escape is at a boundary,
the JSON \\/ form is always staged, and a nulled
trailing-space value is searched trimmed. README carries a
production warning at the top and no round history or
reviewer names.
"""
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent
FIX = ROOT / "fixtures12"
OUT = ROOT / "out12"
KEY = "synthetic-test-key-not-a-secret-0123456789"
NS = ("--namespace", "gate12")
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


def hexlit(text):
    return "X'" + text.encode().hex() + "'"


SUFFIX_BASE = (
    "USE `synthetic`;\n"
    "CREATE TABLE `t` (`name` varchar(50) COLLATE "
    "utf8mb4_general_ci, `code` varchar(50) COLLATE "
    "utf8mb4_general_ci, `note` varchar(200)) "
    "ENGINE=InnoDB;\n")
SUFFIX_SQL = (SUFFIX_BASE + "INSERT INTO `t` VALUES "
              "('Alice Exampleton','Exampleton',"
              "'call Alice Exampleton please');\n")


def suffix_pol(note_action):
    return pol([("t", "name", "mask link=name"),
                ("t", "code", "mask link=code"),
                ("t", "note", note_action)])


SCOPED_NAME = "keep leak-ok=`synthetic`.`t`.`name`"
SCOPED_BOTH = (SCOPED_NAME +
               " leak-ok=`synthetic`.`t`.`code`")


def main():
    if not (ROOT / "mask").exists():
        print("error: ./mask not built", file=sys.stderr)
        return 2
    FIX.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)

    # --- 1: scoped suffix bypass, raw/decoded/chunk ---
    r, dst = mask("suffix-raw", SUFFIX_SQL,
                  suffix_pol(SCOPED_NAME), sentinel=True)
    check("suffix: scoped name does not hide code suffix "
          "(raw, attributed to code, sentinel)",
          r.returncode == 2
          and b"`synthetic`.`t`.`code`" in r.stderr
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace"))
    r, dst = mask("suffix-both", SUFFIX_SQL,
                  suffix_pol(SCOPED_BOTH))
    check("suffix: both sources allowed passes (raw)",
          r.returncode == 0
          and b"Alice Exampleton" in dst.read_bytes(),
          r.stderr.decode(errors="replace"))
    r, dst = mask("suffix-chunk", SUFFIX_SQL,
                  suffix_pol(SCOPED_NAME),
                  extra=("--chunk", "7"), sentinel=True)
    check("suffix: scoped name does not hide code suffix "
          "(--chunk, sentinel)",
          r.returncode == 2
          and b"`synthetic`.`t`.`code`" in r.stderr
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace"))
    r, dst = mask("suffix-both-chunk", SUFFIX_SQL,
                  suffix_pol(SCOPED_BOTH),
                  extra=("--chunk", "7"))
    check("suffix: both sources allowed passes (--chunk)",
          r.returncode == 0,
          r.stderr.decode(errors="replace"))
    dec_sql = (SUFFIX_BASE + "INSERT INTO `t` VALUES "
               "('Alice Exampleton','Exampleton'," +
               hexlit("call Alice Exampleton please") +
               ");\n")
    r, dst = mask("suffix-decoded", dec_sql,
                  suffix_pol(SCOPED_NAME), sentinel=True)
    check("suffix: scoped name does not hide code suffix "
          "(decoded hex note, sentinel)",
          r.returncode == 2
          and b"decoded kept value" in r.stderr
          and b"`synthetic`.`t`.`code`" in r.stderr
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace"))
    r, dst = mask("suffix-both-decoded", dec_sql,
                  suffix_pol(SCOPED_BOTH))
    check("suffix: both sources allowed passes (decoded)",
          r.returncode == 0,
          r.stderr.decode(errors="replace"))
    # three-level chain: name+code allowed, tag suffix not
    chain_sql = (
        "USE `synthetic`;\nCREATE TABLE `t` "
        "(`name` varchar(50) COLLATE utf8mb4_general_ci, "
        "`code` varchar(50) COLLATE utf8mb4_general_ci, "
        "`tag` varchar(50), `note` varchar(200)) "
        "ENGINE=InnoDB;\nINSERT INTO `t` VALUES "
        "('Alice Exampleton','Exampleton','ampleton',"
        "'call Alice Exampleton please');\n")
    chain_pol = pol([("t", "name", "mask link=name"),
                     ("t", "code", "mask link=code"),
                     ("t", "tag", "marker"),
                     ("t", "note", SCOPED_BOTH)])
    r, dst = mask("suffix-chain", chain_sql, chain_pol,
                  sentinel=True)
    check("suffix chain: name+code allowed, tag suffix "
          "still refuses",
          r.returncode == 2
          and b"`synthetic`.`t`.`tag`" in r.stderr
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace"))

    # --- 2: suffix at spill scale (raw + decoded) ---
    n = 30000
    rows = ",".join(
        f"('user{i}@example.test','code{i}longvalue','hello')"
        for i in range(n))
    rows += (",('Alice Exampleton','Exampleton',"
             "'call Alice Exampleton please')")
    r, dst = mask("suffix-spill",
                  SUFFIX_BASE +
                  f"INSERT INTO `t` VALUES {rows};\n",
                  suffix_pol(SCOPED_NAME), sentinel=True)
    (FIX / "suffix-spill.sql").unlink()
    check("suffix spill 30k: scoped name does not hide "
          "code suffix",
          r.returncode == 2
          and b"`synthetic`.`t`.`code`" in r.stderr
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace")[-400:])
    r, dst = mask("suffix-spill-both",
                  SUFFIX_BASE +
                  f"INSERT INTO `t` VALUES {rows};\n",
                  suffix_pol(SCOPED_BOTH))
    check("suffix spill 30k: both sources allowed passes",
          r.returncode == 0,
          r.stderr.decode(errors="replace")[-400:])
    if dst.exists():
        dst.unlink()
    (FIX / "suffix-spill-both.sql").unlink()
    rows = ",".join(
        f"('user{i}@example.test','code{i}longvalue',"
        f"{hexlit('hello')})" for i in range(n))
    rows += (",('Alice Exampleton','Exampleton'," +
             hexlit("call Alice Exampleton please") + ")")
    r, dst = mask("suffix-spill-decoded",
                  SUFFIX_BASE +
                  f"INSERT INTO `t` VALUES {rows};\n",
                  suffix_pol(SCOPED_NAME), sentinel=True)
    (FIX / "suffix-spill-decoded.sql").unlink()
    check("suffix spill decoded 30k: scoped name does not "
          "hide code suffix",
          r.returncode == 2
          and b"decoded kept value" in r.stderr
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace")[-400:])

    # --- 3: disk estimate + clean large-ish passes default ---
    # estimate terms: keep+nonkeep allowance, scoped-only
    # per-source allowance, neither when no keep column
    small = (SUFFIX_BASE + "INSERT INTO `t` VALUES "
             "('Alice Exampleton','Exampleton','hello');\n")

    def estimate_of(name, sql, pol_text):
        r, _dst = mask(name, sql, pol_text)
        m = re.search(rb"disk budget=(\d+) estimate=(\d+) "
                      rb"peak_observed=(\d+)", r.stderr)
        return r, (int(m.group(2)) if m else -1)

    r, est_plain = estimate_of("est-plain", small,
                               suffix_pol("keep"))
    r2, est_scoped = estimate_of("est-scoped", small,
                                 suffix_pol(SCOPED_NAME))
    in_len = len(small.encode())
    base_est = (6 * in_len + 8388608
                + min(6 * in_len, 201326592))
    check("disk estimate counts decoded/second/spans "
          "(keep+nonkeep) and per-source only when scoped",
          r.returncode == 0 and r2.returncode == 0
          and est_plain == base_est + min(3 * in_len,
                                          201326592)
          and est_scoped == est_plain + min(2 * in_len,
                                            134217728),
          f"plain={est_plain} scoped={est_scoped} "
          f"base={base_est} in={in_len}")
    # clean large-ish: 8 masked columns sharing values, a
    # nulled date, hex kept notes scoped to the date -- the
    # shape whose live spill passed the old estimate
    n = 60000
    cols = ", ".join(
        f"`c{j}` varchar(50) COLLATE utf8mb4_general_ci"
        for j in range(8))
    big_base = (f"USE `synthetic`;\nCREATE TABLE `t` "
                f"({cols}, `born` date, `note` varchar(200)) "
                f"ENGINE=InnoDB;\n")
    note_hex = hexlit("born 1990-05-17")
    rows = ",".join(
        "(" + ",".join([f"'val{i:06d}x'"] * 8) +
        f",'1990-05-17',{note_hex})" for i in range(n))
    big_sql = big_base + f"INSERT INTO `t` VALUES {rows};\n"
    big_pol = "".join(
        f"`synthetic`.`t`.`c{j}` mask link=c{j}\n"
        for j in range(8))
    big_pol += ("`synthetic`.`t`.`born` null\n"
                "`synthetic`.`t`.`note` keep "
                "leak-ok=`synthetic`.`t`.`born`\n")
    r, dst = mask("disk-large-clean", big_sql, big_pol)
    m = re.search(rb"disk budget=(\d+) estimate=(\d+) "
                  rb"peak_observed=(\d+)", r.stderr)
    check("clean large-ish synthetic (60k x 8 masked + "
          "scoped hex notes) passes default disk budget",
          r.returncode == 0 and m
          and int(m.group(3)) <= int(m.group(1))
          and b"decoded_kept_values=60000" in r.stderr,
          r.stderr.decode(errors="replace")[-400:])
    if dst.exists():
        dst.unlink()
    (FIX / "disk-large-clean.sql").unlink()

    # --- 4: Bloom second filter (prefix hits x lengths) ---
    n = 60000
    rows = []
    for i in range(n):
        email = f"sharedprefix{'a' * (i % 30)}{i}@example.test"
        rows.append(
            f"({i},'{email}','sharedprefix"
            "ZZZZZZZZZZZZZZZZZZZZZZZZZZZZZZZZZZZZZZZZZZZZ')")
    bloom_base = (
        "USE `synthetic`;\nCREATE TABLE `t` (`id` int, "
        "`email` varchar(100) COLLATE utf8mb4_general_ci, "
        "`note` varchar(200)) ENGINE=InnoDB;\n")
    bloom_pol = pol([("t", "id", "keep"),
                     ("t", "email", "mask link=email"),
                     ("t", "note", "keep")])
    bloom_sql = (bloom_base + "INSERT INTO `t` VALUES " +
                 ",".join(rows) + ";\n")
    r, dst = mask("bloom-prefix-hits", bloom_sql, bloom_pol)
    m = re.search(rb"peak_observed=(\d+)", r.stderr)
    peak = int(m.group(1)) if m else -1
    check("bloom: 60k prefix-hit notes x 30 needle lengths "
          "clean, peak < 6x input (second filter)",
          r.returncode == 0 and 0 < peak < 6 * len(bloom_sql),
          f"peak={peak} in={len(bloom_sql)} " +
          r.stderr.decode(errors="replace")[-300:])
    if dst.exists():
        dst.unlink()
    (FIX / "bloom-prefix-hits.sql").unlink()
    # last note carries row 0's whole email original
    rows[-1] = ("(59999,'sharedprefix" + "a" * 29 +
                "59999@example.test',"
                "'sharedprefix0@example.test')")
    r, dst = mask("bloom-prefix-leak",
                  bloom_base + "INSERT INTO `t` VALUES " +
                  ",".join(rows) + ";\n",
                  bloom_pol, sentinel=True)
    (FIX / "bloom-prefix-leak.sql").unlink()
    check("bloom: whole original in prefix-hit note still "
          "refuses (no false negative)",
          r.returncode == 2
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace")[-300:])

    # --- 5: MariaDB 11.8 NOTE_VERBOSITY exact allow ---
    nv_head = ("/*M!100616 SET @OLD_NOTE_VERBOSITY="
               "@@NOTE_VERBOSITY, NOTE_VERBOSITY=0 */;\n")
    nv_tail = ("/*M!100616 SET NOTE_VERBOSITY="
               "@OLD_NOTE_VERBOSITY */;\n")
    nv_sql = ("/*M!999999\\- enable the sandbox mode */ \n"
              + nv_head + SUFFIX_BASE +
              "INSERT INTO `t` VALUES "
              "('Alice Exampleton','Exampleton','hello');\n"
              + nv_tail)
    r, dst = mask("note-verbosity", nv_sql,
                  suffix_pol("keep"))
    check("NOTE_VERBOSITY header+closing exact pass, "
          "lines preserved",
          r.returncode == 0
          and b"@OLD_NOTE_VERBOSITY=@@NOTE_VERBOSITY"
          in dst.read_bytes()
          and b"NOTE_VERBOSITY=@OLD_NOTE_VERBOSITY"
          in dst.read_bytes(),
          r.stderr.decode(errors="replace"))
    r, dst = mask("note-verbosity-chunk", nv_sql,
                  suffix_pol("keep"), extra=("--chunk", "7"))
    check("NOTE_VERBOSITY passes in --chunk pipeline",
          r.returncode == 0,
          r.stderr.decode(errors="replace"))
    src, _pf = write("note-verbosity-copy", nv_sql, "")
    dst = OUT / "note-verbosity-copy.out.sql"
    r = run(["--copy", str(src), str(dst)])
    check("NOTE_VERBOSITY passes --copy identical",
          r.returncode == 0
          and dst.read_bytes() == src.read_bytes(),
          r.stderr.decode(errors="replace"))
    for name, bad in [
            ("note-verbosity-value",
             nv_sql.replace("NOTE_VERBOSITY=0",
                            "NOTE_VERBOSITY=2")),
            ("note-verbosity-version",
             nv_sql.replace("/*M!100616", "/*M!100617")),
            ("note-verbosity-payload",
             nv_sql.replace("NOTE_VERBOSITY=0 */",
                            "NOTE_VERBOSITY=0, "
                            "SQL_MODE='' */")),
            ("note-verbosity-plain-cond",
             nv_sql.replace("/*M!100616", "/*!100616"))]:
        r, dst = mask(name, bad, suffix_pol("keep"),
                      sentinel=True)
        check(f"{name} refuses + sentinel",
              r.returncode == 2
              and dst.read_bytes() == b"SENTINEL",
              r.stderr.decode(errors="replace"))

    # --- 6: leak copies ---
    # binary null from 0x: decoded bytes and hex text refuse
    bin_base = ("USE `synthetic`;\nCREATE TABLE `t` "
                "(`blob` varbinary(50), `note` varchar(200)) "
                "ENGINE=InnoDB;\n")
    bin_pol = pol([("t", "blob", "null"),
                   ("t", "note", "keep")])
    r, dst = mask(
        "binary-null-decoded",
        bin_base + "INSERT INTO `t` VALUES "
        "(0x416c6963654578616d706c65,"
        "'call AliceExample please');\n",
        bin_pol, sentinel=True)
    check("binary null 0x: decoded original in note "
          "refuses source_action=null",
          r.returncode == 2
          and b"source_action=null" in r.stderr
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace"))
    r, dst = mask(
        "binary-null-hextext",
        bin_base + "INSERT INTO `t` VALUES "
        "(0x416c6963654578616d706c65,"
        "'see 0x416c6963654578616d706c65 ok');\n",
        bin_pol, sentinel=True)
    check("binary null 0x: hex text copy still refuses",
          r.returncode == 2
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace"))
    r, dst = mask(
        "binary-null-chunk",
        bin_base + "INSERT INTO `t` VALUES "
        "(0x416c6963654578616d706c65,"
        "'call AliceExample please');\n",
        bin_pol, extra=("--chunk", "7"), sentinel=True)
    check("binary null 0x decoded refuses in --chunk",
          r.returncode == 2
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace"))
    r, dst = mask(
        "binary-null-clean",
        bin_base + "INSERT INTO `t` VALUES "
        "(0x416c6963654578616d706c65,'hello');\n",
        bin_pol)
    check("binary null clean passes, NULL written",
          r.returncode == 0 and b"(NULL,'hello')" in
          dst.read_bytes(),
          r.stderr.decode(errors="replace"))

    # short name after JSON \n / \t escape
    json_base = ("USE `synthetic`;\nCREATE TABLE `t` "
                 "(`name` varchar(50) COLLATE "
                 "utf8mb4_general_ci, `doc` json, "
                 "`note` varchar(200)) ENGINE=InnoDB;\n")
    json_pol = pol([("t", "name", "mask link=name"),
                    ("t", "doc", "keep"),
                    ("t", "note", "keep")])
    for name, esc in [("short-json-n", "n"),
                      ("short-json-t", "t")]:
        sql = (json_base + "INSERT INTO `t` VALUES "
               "('Rose','{\\\"x\\\":\\\"a\\\\" + esc +
               "Rose\\\"}','hi');\n")
        r, dst = mask(name, sql, json_pol, sentinel=True)
        check(f"short name after JSON \\{esc} in kept JSON "
              "refuses",
              r.returncode == 2
              and dst.read_bytes() == b"SENTINEL",
              r.stderr.decode(errors="replace"))
    sql = (json_base + "INSERT INTO `t` VALUES "
           "('Rose','{\\\"x\\\":\\\"a\\\\nRosemont\\\"}',"
           "'hi');\n")
    r, dst = mask("short-json-longer-word", sql, json_pol)
    check("short name inside longer word after JSON \\n "
          "still passes (boundary rule kept)",
          r.returncode == 0,
          r.stderr.decode(errors="replace"))

    # JSON \/ always staged when the original has a slash
    sql = (json_base + "INSERT INTO `t` VALUES "
           "('path/to/secret',"
           "'{\\\"u\\\":\\\"path\\\\/to\\\\/secret\\\"}',"
           "'hi');\n")
    r, dst = mask("json-slash-doc", sql, json_pol,
                  sentinel=True)
    check("JSON \\/ copy in kept JSON refuses",
          r.returncode == 2
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace"))
    sql = ("USE `synthetic`;\n"
           "-- {\"u\":\"path\\/to\\/secret\"}\n"
           "CREATE TABLE `t` (`name` varchar(50) COLLATE "
           "utf8mb4_general_ci, `note` varchar(200)) "
           "ENGINE=InnoDB;\n"
           "INSERT INTO `t` VALUES ('path/to/secret','hi');\n")
    r, dst = mask("json-slash-comment", sql,
                  pol([("t", "name", "mask link=name"),
                       ("t", "note", "keep")]),
                  sentinel=True)
    check("JSON \\/ copy in comment refuses",
          r.returncode == 2
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace"))

    # null trailing spaces: trimmed variant searched
    trail_base = ("USE `synthetic`;\nCREATE TABLE `t` "
                  "(`name` varchar(50) COLLATE "
                  "utf8mb4_general_ci, `note` varchar(200)) "
                  "ENGINE=InnoDB;\n")
    trail_sql = (trail_base + "INSERT INTO `t` VALUES "
                 "('Alice Example  ',"
                 "'call Alice Example please');\n")
    trail_pol = pol([("t", "name", "null"),
                     ("t", "note", "keep")])
    r, dst = mask("null-trailing-trim", trail_sql, trail_pol,
                  sentinel=True)
    check("null trailing spaces: trimmed copy refuses "
          "source_action=null",
          r.returncode == 2
          and b"source_action=null" in r.stderr
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace"))
    r, dst = mask("null-trailing-chunk", trail_sql, trail_pol,
                  extra=("--chunk", "7"), sentinel=True)
    check("null trailing spaces trimmed refuses in --chunk",
          r.returncode == 2
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace"))
    r, dst = mask(
        "null-trailing-scoped", trail_sql,
        pol([("t", "name", "null"),
             ("t", "note",
              "keep leak-ok=`synthetic`.`t`.`name`")]))
    check("null trailing spaces: scoped leak-ok=name "
          "allows trimmed copy",
          r.returncode == 0,
          r.stderr.decode(errors="replace"))

    # --- 7: README ---
    readme = (ROOT / "README.md").read_text()
    check("README production warning at top",
          "NOT PRODUCTION-SAFE" in readme[:600]
          and "synthetic dumps" in readme[:600])
    check("README no round history / reviewer names",
          not re.search(r"\b(Dots|Duet)\b", readme)
          and not re.search(r"\b[Rr]ound \d", readme)
          and not re.search(r"\bseq \d", readme))
    check("README NOTE_VERBOSITY closing untested stated",
          "NOTE_VERBOSITY" in readme
          and "guessed symmetric" in readme
          and "untested against a real 11.8" in readme)
    check("README gate12 listed",
          "python3 gate12.py" in readme)

    check("no work-dir leftovers",
          not list(OUT.glob("*.work"))
          and not list(FIX.glob("*.work")))

    passed = sum(1 for _, ok in results if ok)
    print(f"\ngate12: {passed}/{len(results)} checks passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
