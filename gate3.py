#!/usr/bin/env python3
"""blood-mask v3 gate (reviewer seq 719 / reviewer seq 721).

Synthetic data only. Checks: reviewer's MariaDB 10.11 server oracle
(rows 1-7 exact HEX, NO_BACKSLASH_ESCAPES line refused), the
tested-collation rule with exact-bytes opt-in, whole-column JSON
masking with NULL/'NULL'/JSON-null/empty distinction, failure
atomicity (oversized token, EOF mid-INSERT, simulated disk-write
failure: destination untouched, no temp/spill left), and the
spilled leak search (Bloom/candidate path and short-needle AC
batches). Stress sizes/RSS live in stress.py.
"""
import json
import os
import pathlib
import resource
import signal
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent
FIX = ROOT / "fixtures3"
OUT = ROOT / "out3"
KEY = {"BLOOD_MASK_KEY": "synthetic-test-key-not-a-secret-0123456789"}

failures = []
checks = 0


def check(name, ok, detail=""):
    global checks
    checks += 1
    print(f"{'PASS' if ok else 'FAIL'} {name}" + (f"  {detail}" if detail else ""))
    if not ok:
        failures.append(name)


def run(args, env_key=True, **kw):
    env = dict(os.environ)
    env.pop("BLOOD_MASK_KEY", None)
    if env_key:
        env.update(KEY)
    return subprocess.run([str(ROOT / "mask")] + args,
                          capture_output=True, env=env, **kw)


def write(name, data):
    p = FIX / name
    p.write_bytes(data if isinstance(data, bytes) else data.encode())
    return p


def values(path, extra=()):
    r = run(list(extra) + ["--values", str(path)])
    rows = []
    if r.returncode == 0:
        for line in r.stdout.decode().splitlines():
            db, table, col, row, kind, vhex = line.split("\t")
            rows.append((bytes.fromhex(db).decode(),
                         bytes.fromhex(table).decode(),
                         bytes.fromhex(col).decode(),
                         int(row), kind,
                         None if vhex == "-" else bytes.fromhex(vhex)))
    return r, rows


def policy(entries):
    return "".join(f"`{db}`.`{t}`.`{c}` {action}\n"
                   for db, t, c, action in entries)


def mask(sql_name, sql, pol_text, out_name, env_key=True, extra=()):
    src = write(sql_name, sql)
    pol = write(sql_name + ".policy", pol_text)
    dst = OUT / out_name
    if dst.exists():
        dst.unlink()
    r = run(list(extra) + ["--mask", str(pol), str(src), str(dst)],
            env_key=env_key)
    return r, dst


def leftovers(directory):
    return sorted(p.name for p in directory.iterdir()
                  if ".blood-mask-" in p.name)


def main():
    FIX.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    if not (ROOT / "mask").exists():
        print("error: ./mask not built", file=sys.stderr)
        return 2

    # ---------- Reviewer seq 721 server oracle (MariaDB 10.11) ----------
    # Exact fixture from the review; row 1's b literal swallows
    # '),(9,' via the \' escape, which is the point.
    oracle_sql = (
        "CREATE TABLE `o` (`id` int, `a` varchar(40), `b` varbinary(40));\n"
        "INSERT INTO `o` VALUES (1,'it''s','x\\'),(9,\\'y'),"
        "(2,'a\\\\','b\\\\\\\\'),(3,'',NULL),"
        "(4,'NULL','\\0\\Z\\n\\t\\r\\\"\\b');\n"
        "INSERT INTO `o` (`b`,`id`,`a`) VALUES "
        "(_binary 'q;\\n-- z',5,'/* no */'),"
        "(0x00FF27,6,'\\%\\_\\q'),(X'4142',7,'é');\n"
    )
    # reviewer's measured HEX(a)/HEX(b) per id (empty text = b'', NULL=None)
    expected = {
        1: ("69742773", "7827292C28392C2779"),
        2: ("615C", "625C5C"),
        3: ("", None),
        4: ("4E554C4C", "001A0A090D2208"),
        5: ("2F2A206E6F202A2F", "713B0A2D2D207A"),
        6: ("5C255C5F71", "00FF27"),
        7: ("C3A9", "4142"),
    }
    src = write("server-oracle.sql", oracle_sql)
    # --values needs a current database; the fixture has none, so
    # prepend USE (does not change literal semantics)
    src_use = write("server-oracle-use.sql", "USE `synthetic`;\n" + oracle_sql)
    r, rows = values(src_use)
    by_id = {}
    cur = {}
    for db, t, c, row, kind, v in rows:
        cur.setdefault(row, {})[c] = (kind, v)
    for row, cols in cur.items():
        idv = int(cols["id"][1].decode())
        by_id[idv] = cols
    ok = r.returncode == 0 and len(by_id) == 7
    detail = ""
    if ok:
        for idv, (ha, hb) in expected.items():
            ka, va = by_id[idv]["a"]
            kb, vb = by_id[idv]["b"]
            def as_hex(kind, v):
                if v is None:
                    return None
                # 0x.. numeric literal is binary on the server:
                # HEX(b) is the decoded bytes, not the token text
                if kind == "number" and v[:2].lower() == b"0x":
                    return v[2:].decode().upper()
                return v.hex().upper()
            got_a = as_hex(ka, va) or ""
            got_b = as_hex(kb, vb)
            if got_a != ha or got_b != hb:
                ok = False
                detail = f"id {idv}: got a={got_a} b={got_b} want a={ha} b={hb}"
    check("server oracle: rows 1-7 HEX == MariaDB 10.11 measured", ok,
          detail or (r.stderr.decode().strip().splitlines() or [""])[-1])
    # NO_BACKSLASH_ESCAPES line: refusing the file is acceptable
    nbs_sql = oracle_sql + (
        "/*!40101 SET SQL_MODE='NO_BACKSLASH_ESCAPES' */;\n"
        "INSERT INTO `o` VALUES (8,'a\\','it''s\\');\n")
    src_nbs = write("server-oracle-nbs.sql", "USE `synthetic`;\n" + nbs_sql)
    r, _ = values(src_nbs)
    check("server oracle: NO_BACKSLASH_ESCAPES file refused",
          r.returncode != 0, r.stderr.decode().strip())
    dst = OUT / "server-nbs.out.sql"
    if dst.exists():
        dst.unlink()
    r = run([str(src_nbs), str(dst)])
    check("server oracle: NO_BACKSLASH_ESCAPES round-trip refused, no output",
          r.returncode != 0 and not dst.exists(),
          r.stderr.decode().strip())

    # ---------- collation rule (reviewer seq 721 section 2) ----------
    def coll_sql(coll, vals):
        rows = ",".join(f"({i},'{v}')" for i, v in enumerate(vals))
        return (f"USE `synthetic`;\nCREATE TABLE `t` (`id` int, "
                f"`code` varchar(50) COLLATE {coll}) ENGINE=InnoDB "
                f"DEFAULT CHARSET=utf8mb4;\n"
                f"INSERT INTO `t` VALUES {rows};\n")
    base_pol = policy([("synthetic", "t", "id", "keep"),
                       ("synthetic", "t", "code", "mask code")])
    exact_pol = policy([("synthetic", "t", "id", "keep"),
                        ("synthetic", "t", "code", "mask code exact")])

    def masked_codes(dst):
        _, rows = values(dst)
        return [v for _, _, c, _, k, v in rows if c == "code"]

    r, dst = mask("coll-ci.sql",
                  coll_sql("utf8mb4_general_ci", ["a", "A", "a "]),
                  base_pol, "coll-ci.out.sql")
    codes = masked_codes(dst) if r.returncode == 0 else []
    check("collation: general_ci 'a'/'A'/'a ' one pseudonym",
          r.returncode == 0 and len(set(codes)) == 1,
          r.stderr.decode().strip().splitlines()[-1] if r.stderr else "")
    r, dst = mask("coll-tab.sql",
                  coll_sql("utf8mb4_general_ci", ["a", "A", "a ", "a\\t"]),
                  base_pol, "coll-tab.out.sql")
    check("collation: general_ci 'a\\t' refused, column named, no output",
          r.returncode != 0 and not dst.exists()
          and "`synthetic`.`t`.`code`" in r.stderr.decode(),
          r.stderr.decode().strip())
    r, dst = mask("coll-tab-exact.sql",
                  coll_sql("utf8mb4_general_ci", ["a", "A", "a ", "a\\t"]),
                  exact_pol, "coll-tab-exact.out.sql")
    codes = masked_codes(dst) if r.returncode == 0 else []
    check("collation: exact-bytes opt-in masks tab value distinctly",
          r.returncode == 0 and len(set(codes)) == 4,
          r.stderr.decode().strip().splitlines()[-1] if r.stderr else "")
    for coll in ("utf8mb4_unicode_ci", "utf8mb4_unicode_520_ci",
                 "utf8mb4_uca1400_ai_ci"):
        r, dst = mask(f"coll-{coll}.sql", coll_sql(coll, ["a", "A", "a "]),
                      base_pol, f"coll-{coll}.out.sql")
        codes = masked_codes(dst) if r.returncode == 0 else []
        check(f"collation: {coll} pad-space fold",
              r.returncode == 0 and len(set(codes)) == 1)
    r, dst = mask("coll-nopad.sql",
                  coll_sql("utf8mb4_general_nopad_ci", ["a", "A", "a "]),
                  base_pol, "coll-nopad.out.sql")
    codes = masked_codes(dst) if r.returncode == 0 else []
    check("collation: general_nopad_ci lower only ('a ' distinct)",
          r.returncode == 0 and len(codes) == 3
          and codes[0] == codes[1] and codes[2] != codes[0],
          r.stderr.decode().strip().splitlines()[-1] if r.stderr else "")
    # v5 (reviewer seq 778, MySQL 8.0.46 measured): 0900_ai_ci is
    # lower-case only, trailing spaces kept
    r, dst = mask("coll-0900.sql",
                  coll_sql("utf8mb4_0900_ai_ci", ["a", "A", "a "]),
                  base_pol, "coll-0900.out.sql")
    codes = masked_codes(dst) if r.returncode == 0 else []
    check("collation: 0900_ai_ci lower only ('a ' distinct)",
          r.returncode == 0 and len(codes) == 3
          and codes[0] == codes[1] and codes[2] != codes[0],
          r.stderr.decode().strip())
    r, dst = mask("coll-0900-exact.sql",
                  coll_sql("utf8mb4_0900_ai_ci", ["a", "A"]),
                  exact_pol, "coll-0900-exact.out.sql")
    codes = masked_codes(dst) if r.returncode == 0 else []
    check("collation: 0900_ai_ci with exact opt-in masks distinctly",
          r.returncode == 0 and len(set(codes)) == 2)
    r, dst = mask("coll-nonascii-exact.sql",
                  coll_sql("utf8mb4_general_ci", ["café", "cafe"]),
                  exact_pol, "coll-nonascii-exact.out.sql")
    codes = masked_codes(dst) if r.returncode == 0 else []
    check("collation: exact opt-in never accent-folds (café != cafe)",
          r.returncode == 0 and len(set(codes)) == 2)
    # same domain, ci + exact mixing refuses
    mix_sql = ("USE `synthetic`;\n"
               "CREATE TABLE `a` (`code` varchar(50) COLLATE utf8mb4_general_ci) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\n"
               "CREATE TABLE `b` (`code` varchar(50) COLLATE utf8mb4_general_ci) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\n"
               "INSERT INTO `a` VALUES ('x');\nINSERT INTO `b` VALUES ('x');\n")
    mix_pol = policy([("synthetic", "a", "code", "mask code"),
                      ("synthetic", "b", "code", "mask code exact")])
    r, dst = mask("coll-mix.sql", mix_sql, mix_pol, "coll-mix.out.sql")
    check("collation: same domain ci+exact refused, no output",
          r.returncode != 0 and not dst.exists(),
          r.stderr.decode().strip().splitlines()[-1] if r.stderr else "")

    # ---------- JSON whole-column (reviewer 719 / reviewer 721 section 4) ----------
    json_sql = """USE `synthetic`;
CREATE TABLE `j` (`id` int, `doc` json, `note` varchar(50) COLLATE utf8mb4_general_ci) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `j` VALUES (1,'{"email":"zed@example.test","n":1}','NULL'),(2,'null',''),(3,NULL,'x'),(4,'""','y'),(5,'[1,"two",true]','z');
"""
    json_pol = policy([("synthetic", "j", "id", "keep"),
                       ("synthetic", "j", "doc", "mask doc"),
                       ("synthetic", "j", "note", "mask note")])
    r, dst = mask("json.sql", json_sql, json_pol, "json.out.sql")
    _, jrows = values(dst) if r.returncode == 0 else (None, [])
    docs = {row: (k, v) for _, _, c, row, k, v in jrows if c == "doc"}
    notes = {row: (k, v) for _, _, c, row, k, v in jrows if c == "note"}
    fake_ok = r.returncode == 0
    if fake_ok:
        for row in (0, 1, 3, 4):
            try:
                parsed = json.loads(docs[row][1].decode())
                if not (isinstance(parsed, str)
                        and parsed.startswith("m-")):
                    fake_ok = False
            except Exception:
                fake_ok = False
    check("json: masked fake is valid JSON string, original gone",
          fake_ok and b"zed@example.test" not in dst.read_bytes(),
          r.stderr.decode().strip().splitlines()[-1] if r.stderr else "")
    check("json: SQL NULL stays NULL, JSON null masked, ''/'NULL' masked",
          docs.get(2, (None,))[0] == "null"
          and docs.get(1, (b"", b""))[1].startswith(b'"m-')
          and notes.get(0, (b"", b""))[1].startswith(b"m-")
          and notes.get(1, (b"", b""))[1].startswith(b"m-")
          and notes[0][1] != notes[1][1])
    r, dst = mask("json-marker.sql", json_sql,
                  policy([("synthetic", "j", "id", "keep"),
                          ("synthetic", "j", "doc", "marker"),
                          ("synthetic", "j", "note", "keep")]),
                  "json-marker.out.sql", env_key=False)
    _, mrows = values(dst) if r.returncode == 0 else (None, [])
    mdocs = [v for _, _, c, _, k, v in mrows if c == "doc" and k == "string"]
    check("json: marker fake is valid JSON",
          r.returncode == 0 and mdocs
          and all(json.loads(v.decode()) == "MARKER" for v in mdocs))
    bad_json = json_sql.replace('\'{"email":"zed@example.test","n":1}\'',
                                 '\'{not json}\'')
    r, dst = mask("json-bad.sql", bad_json, json_pol, "json-bad.out.sql")
    check("json: invalid JSON original refused, no output",
          r.returncode != 0 and not dst.exists(),
          r.stderr.decode().strip().splitlines()[-1] if r.stderr else "")
    nested_pol = ("`synthetic`.`j`.`id` keep\n"
                  "`synthetic`.`j`.`doc` mask doc.email\n"
                  "`synthetic`.`j`.`note` keep\n")
    r, dst = mask("json-nested.sql", json_sql, nested_pol,
                  "json-nested.out.sql")
    check("json: nested/sub-path policy refused, no output",
          r.returncode != 0 and not dst.exists(),
          r.stderr.decode().strip())
    keep_json_pol = policy([("synthetic", "j", "id", "keep"),
                            ("synthetic", "j", "doc", "keep"),
                            ("synthetic", "j", "note", "keep")])
    r, dst = mask("json-keep.sql", json_sql, keep_json_pol,
                  "json-keep.out.sql", env_key=False)
    check("json: keep disposition passes JSON through verbatim",
          r.returncode == 0
          and b"zed@example.test" in dst.read_bytes())

    # ---------- failure atomicity ----------
    small_sql = """USE `synthetic`;
CREATE TABLE `t` (`id` int, `email` varchar(255) COLLATE utf8mb4_general_ci) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `t` VALUES (1,'zed@example.test'),(2,'other@example.test');
"""
    small_pol = policy([("synthetic", "t", "id", "keep"),
                        ("synthetic", "t", "email", "mask email")])
    sentinel = b"sentinel-do-not-touch"

    def atomic_case(name, sql, pol=small_pol, preexec=None):
        src = write(name + ".sql", sql)
        polp = write(name + ".sql.policy", pol)
        dst = OUT / (name + ".out.sql")
        dst.write_bytes(sentinel)
        before = leftovers(OUT)
        r = run(["--mask", str(polp), str(src), str(dst)],
                preexec_fn=preexec)
        after = leftovers(OUT)
        check(f"atomicity: {name} destination untouched, temp removed",
              r.returncode != 0 and dst.read_bytes() == sentinel
              and after == before,
              f"rc={r.returncode} leftovers={after} "
              + r.stderr.decode().strip().splitlines()[-1]
              if r.stderr else f"rc={r.returncode}")

    atomic_case("eof-mid-insert",
                small_sql.replace(";\n", ",(3,'cut@example.test')"))
    atomic_case("malformed-mid-insert",
                small_sql.replace("(2,'other@example.test')",
                                  "(2,NOW())"))
    big_literal = "a" * (18 * 1024 * 1024)
    atomic_case("oversized-token",
                "USE `synthetic`;\nCREATE TABLE `t` (`id` int, "
                "`email` longtext COLLATE utf8mb4_general_ci) "
                "ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\n"
                f"INSERT INTO `t` VALUES (1,'{big_literal}');\n")

    def limit_fsize():
        signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
        resource.setrlimit(resource.RLIMIT_FSIZE, (4096, 4096))

    many_rows = ",".join(f"({i},'user{i}@example.test')"
                         for i in range(5000))
    atomic_case("disk-write-failure",
                "USE `synthetic`;\nCREATE TABLE `t` (`id` int, "
                "`email` varchar(255) COLLATE utf8mb4_general_ci) "
                "ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\n"
                f"INSERT INTO `t` VALUES {many_rows};\n",
                preexec=limit_fsize)

    # ---------- spilled leak search ----------
    n = 80000
    rows = ",".join(f"({i},'user{i}@example.test')" for i in range(n))
    spill_sql = ("USE `synthetic`;\nCREATE TABLE `t` (`id` int, "
                 "`email` varchar(255) COLLATE utf8mb4_general_ci) "
                 "ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\n"
                 f"INSERT INTO `t` VALUES {rows};\n")
    r, dst = mask("spill-clean.sql", spill_sql, small_pol,
                  "spill-clean.out.sql")
    check("spill: 80k distinct masked, distinct count exact, no leftovers",
          r.returncode == 0
          and f"distinct domain=email values={n}" in r.stderr.decode()
          and not leftovers(OUT),
          r.stderr.decode().strip().splitlines()[-1] if r.stderr else "")
    leak_sql = spill_sql + "-- contact user4242@example.test\n"
    r, dst = mask("spill-leak.sql", leak_sql, small_pol,
                  "spill-leak.out.sql")
    check("spill: Bloom-path leak in trailing comment refused, no output",
          r.returncode != 0 and not dst.exists()
          and not leftovers(OUT),
          r.stderr.decode().strip().splitlines()[-1] if r.stderr else "")
    # short needles (<8 bytes) beyond the in-memory cap: AC batches
    n2 = 200000
    rows2 = ",".join(f"({i},'a{i:05d}')" for i in range(n2))
    short_sql = ("USE `synthetic`;\nCREATE TABLE `t` (`id` int, "
                 "`email` varchar(50) COLLATE utf8mb4_general_ci) "
                 "ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\n"
                 f"INSERT INTO `t` VALUES {rows2};\n")
    r, dst = mask("short-clean.sql", short_sql, small_pol,
                  "short-clean.out.sql")
    check("spill: 200k short distinct masked, no leftovers",
          r.returncode == 0 and not leftovers(OUT),
          r.stderr.decode().strip().splitlines()[-1] if r.stderr else "")
    r, dst = mask("short-leak.sql",
                  short_sql + "-- code a42424 here\n", small_pol,
                  "short-leak.out.sql")
    check("spill: short-needle AC-batch leak refused, no output",
          r.returncode != 0 and not dst.exists()
          and not leftovers(OUT),
          r.stderr.decode().strip().splitlines()[-1] if r.stderr else "")

    # streaming vs in-memory diagnostic equivalence on a fixture
    src = FIX / "spill-clean.sql"
    r1 = run(["--values", str(src)])
    r2 = run(["--chunk", "7", "--values", str(src)])
    check("streaming: values identical to --chunk 7 diagnostic",
          r1.returncode == 0 and r1.stdout == r2.stdout)
    r = run(["--lex-only", str(src)])
    check("streaming: --lex-only counts tokens",
          r.returncode == 0 and b"tokens=" in r.stderr,
          r.stderr.decode().strip())

    print(f"\nround-3 gate: {checks - len(failures)}/{checks} checks passed")
    if failures:
        print("failed:", ", ".join(failures))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
