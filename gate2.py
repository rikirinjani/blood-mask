#!/usr/bin/env python3
"""blood-mask round-2 gate (reviewer seq 708 / reviewer seq 709).

Synthetic data only. No MariaDB/MySQL is available on this machine,
so the parsed-value oracle is independent: expected value bytes are
written out by hand below from MySQL literal semantics and compared
against `./mask --values` hex output. That is weaker than reviewer's
load-into-MariaDB SELECT HEX() check and is reported as such.

Checks: value oracle, marker-per-column, qualified policy identity
(db_a/db_b, quoted dots), closed triggers/views/routines/session
SET, chunked-lexer split invariance (chunk 1/2/3/7 and every split
point), and masking one text column with the _ci join test.
"""
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent
FIX = ROOT / "fixtures2"
OUT = ROOT / "out2"
KEY = {"BLOOD_MASK_KEY": "synthetic-test-key-not-a-secret-0123456789"}

HEADER = """/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!50503 SET NAMES utf8mb4 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
"""
FOOTER = """/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;
/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
"""

failures = []
checks = 0


def check(name, ok, detail=""):
    global checks
    checks += 1
    print(f"{'PASS' if ok else 'FAIL'} {name}" + (f"  {detail}" if detail else ""))
    if not ok:
        failures.append(name)


def run(args, env_key=True):
    env = dict(os.environ)
    env.pop("BLOOD_MASK_KEY", None)
    if env_key:
        env.update(KEY)
    return subprocess.run([str(ROOT / "mask")] + args,
                          capture_output=True, env=env)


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


# ---------- 1. parsed-value oracle (independent expected bytes) ----------
ORACLE_SQL = (HEADER + """CREATE DATABASE /*!32312 IF NOT EXISTS*/ `synthetic` /*!40100 DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci */;
USE `synthetic`;
CREATE TABLE `contacts` (`id` int, `email` varchar(255) COLLATE utf8mb4_general_ci, `note` text, `data` blob, `empty` varchar(10), `flag` tinyint, `amount` decimal(10,2)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
INSERT INTO `contacts` (`email`,`id`,`note`,`data`,`empty`,`flag`,`amount`) VALUES
""" + "('Zed@Example.test',1,'it\\'s \\\\ \\n \\0 \\Z \\% \\_ ''q''',X'00FF10','',TRUE,-1.5e+10),\n" + """
""" + "(NULL,2,\"double \"\"quoted\"\"\",B'010101',NULL,FALSE,.5),\n" + """
(_utf8mb4'café',3,_binary'raw\\0bytes',0xDEADBEEF,'x',1,0);
INSERT INTO `synthetic`.`contacts` SET `id`=4,`email`='set@example.test',`note`='set form';
""" + FOOTER).encode()

# expected (db, table, column, row, kind, value bytes) written by hand
E = []
def exp(col, row, kind, val):
    E.append(("synthetic", "contacts", col, row, kind, val))
exp("email", 0, "string", b"Zed@Example.test")
exp("id", 0, "number", b"1")
exp("note", 0, "string", b"it's \\ \n \x00 \x1a \\% \\_ 'q'")
exp("data", 0, "string", b"\x00\xff\x10")
exp("empty", 0, "string", b"")
exp("flag", 0, "bool", b"1")
exp("amount", 0, "number", b"-1.5e+10")
exp("email", 1, "null", None)
exp("id", 1, "number", b"2")
exp("note", 1, "string", b'double "quoted"')
exp("data", 1, "string", b"\x15")
exp("empty", 1, "null", None)
exp("flag", 1, "bool", b"0")
exp("amount", 1, "number", b".5")
exp("email", 2, "string", "café".encode())
exp("id", 2, "number", b"3")
exp("note", 2, "string", b"raw\x00bytes")
exp("data", 2, "number", b"0xDEADBEEF")
exp("empty", 2, "string", b"x")
exp("flag", 2, "number", b"1")
exp("amount", 2, "number", b"0")
exp("id", 3, "number", b"4")
exp("email", 3, "string", b"set@example.test")
exp("note", 3, "string", b"set form")

# ---------- 2. join fixture ----------
JOIN_SQL = HEADER + """USE `synthetic`;
CREATE TABLE `a` (`id` int, `email` varchar(255) COLLATE utf8mb4_general_ci) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE `b` (`id` int, `email` varchar(255) COLLATE utf8mb4_general_ci) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `a` VALUES (1,'zed@example.test'),(2,'other@example.test'),(3,NULL),(4,'');
INSERT INTO `b` VALUES (1,'Zed@Example.test'),(2,'zed@example.test '),(3,'zed@example.test');
""" + FOOTER
JOIN_POL = policy([("synthetic", "a", "id", "keep"),
                   ("synthetic", "a", "email", "mask email"),
                   ("synthetic", "b", "id", "keep"),
                   ("synthetic", "b", "email", "mask email")])


def ci_join(rows):
    """Simulate a utf8mb4_general_ci join a.email = b.email."""
    def norm(v):
        return None if v is None else v.decode().lower().rstrip(" ")
    a = [norm(v) for _, t, c, _, _, v in rows if t == "a" and c == "email"]
    b = [norm(v) for _, t, c, _, _, v in rows if t == "b" and c == "email"]
    return sum(1 for x in a for y in b if x is not None and x == y)


def main():
    FIX.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    if not (ROOT / "mask").exists():
        print("error: ./mask not built", file=sys.stderr)
        return 2

    # oracle
    src = write("oracle.sql", ORACLE_SQL)
    r, rows = values(src)
    check("oracle: --values exits 0", r.returncode == 0,
          r.stderr.decode().strip().splitlines()[-1] if r.stderr else "")
    check("oracle: parsed values == hand-written expected hex",
          rows == E, f"{len(rows)} values")
    if rows != E:
        for got, want in zip(rows, E):
            if got != want:
                print(f"    got {got}\n    want {want}")
    check("oracle: NULL distinct from empty string",
          ("synthetic", "contacts", "empty", 0, "string", b"") in rows
          and ("synthetic", "contacts", "empty", 1, "null", None) in rows)

    # streaming split invariance on the oracle fixture
    base = run(["--values", str(src)]).stdout
    for chunk in (1, 2, 3, 7):
        rr = run(["--chunk", str(chunk), "--values", str(src)])
        check(f"streaming: --chunk {chunk} values identical",
              rr.returncode == 0 and rr.stdout == base)
    split_ok = 0
    for k in range(len(ORACLE_SQL) + 1):
        rr = run(["--split", str(k), "--values", str(src)])
        if rr.returncode == 0 and rr.stdout == base:
            split_ok += 1
        else:
            print(f"    split {k} differs rc={rr.returncode}")
            break
    check("streaming: every split point values identical",
          split_ok == len(ORACLE_SQL) + 1,
          f"{split_ok}/{len(ORACLE_SQL) + 1} splits")

    # marker per column
    marker_sql = """USE `synthetic`;
CREATE TABLE `m` (`a` varchar(50) COLLATE utf8mb4_general_ci, `b` varchar(50) COLLATE utf8mb4_general_ci, `c` int) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `m` (`b`,`a`,`c`) VALUES ('bee1','aye1',10),('bee2',NULL,20),('', 'aye3',NULL);
"""
    msrc = write("marker.sql", marker_sql)
    _, orig = values(msrc)
    for col in ("a", "b", "c"):
        entries = [("synthetic", "m", c,
                    "marker" if c == col else "keep") for c in "abc"]
        r, dst = mask("marker.sql", marker_sql, policy(entries),
                      f"marker-{col}.sql", env_key=False)
        _, got = values(dst) if r.returncode == 0 else (None, [])
        want = []
        for db, t, c, row, kind, v in orig:
            if c == col and kind != "null":
                want.append((db, t, c, row,
                             "number" if col == "c" else "string",
                             b"0" if col == "c" else b"MARKER"))
            else:
                want.append((db, t, c, row, kind, v))
        check(f"marker: only column {col} changed, every row",
              r.returncode == 0 and got == want,
              r.stderr.decode().strip().splitlines()[-1] if r.stderr else "")

    # mask one text column + _ci join
    jsrc = write("join.sql", JOIN_SQL)
    _, before = values(jsrc)
    r, dst = mask("join.sql", JOIN_SQL, JOIN_POL, "join-masked.sql")
    check("join: mask exits 0", r.returncode == 0,
          r.stderr.decode().replace("\n", " | ")[:300])
    _, after = values(dst) if r.returncode == 0 else (None, [])
    check("join: _ci join rows before == 3", ci_join(before) == 3,
          f"before={ci_join(before)}")
    check("join: _ci join rows after masking == 3", ci_join(after) == 3,
          f"after={ci_join(after)}")
    distinct_before = {v.decode().lower().rstrip(" ")
                       for _, _, c, _, k, v in before
                       if c == "email" and k == "string"}
    distinct_after = {v for _, _, c, _, k, v in after
                      if c == "email" and k == "string"}
    check("join: distinct email count preserved",
          len(distinct_before) == len(distinct_after) == 3,
          f"{len(distinct_before)} -> {len(distinct_after)}")
    check("join: NULL stayed NULL, empty was pseudonymised",
          ("synthetic", "a", "email", 2, "null", None) in after
          and all(v.startswith(b"m-") for _, _, c, _, k, v in after
                  if c == "email" and k == "string"))
    if dst.exists():
        out_bytes = dst.read_bytes()
        check("join: no original survives (case-insensitive)",
              b"zed@example.test" not in out_bytes.lower()
              and b"other@example.test" not in out_bytes.lower())
        scrubbed_out = re.sub(rb"'m-[0-9a-z]{29}'", b"'X'", out_bytes)
        scrubbed_in = re.sub(rb"'[^']*@example\.test ?'", b"'X'",
                             JOIN_SQL.encode(), flags=re.I)
        scrubbed_in = scrubbed_in.replace(b"''", b"'X'")
        check("join: only masked value spans changed",
              scrubbed_out == scrubbed_in)
        r3, dst3 = mask("join.sql", JOIN_SQL, JOIN_POL,
                        "join-masked-chunk3.sql", extra=("--chunk", "3"))
        check("streaming: --chunk 3 mask output identical",
              r3.returncode == 0 and dst3.read_bytes() == out_bytes)
    # deterministic with same key, different with another key
    r_again, dst_again = mask("join.sql", JOIN_SQL, JOIN_POL,
                              "join-masked-again.sql")
    check("mask: deterministic under same key",
          r_again.returncode == 0
          and dst_again.read_bytes() == dst.read_bytes())

    # qualified policy identity: db_a vs db_b, interleaved
    qual_sql = """USE `db_a`;
CREATE TABLE `contacts` (`id` int, `email` varchar(255) COLLATE utf8mb4_general_ci) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `contacts` VALUES (1,'a1@example.test');
USE `db_b`;
CREATE TABLE `contacts` (`id` int, `email` varchar(255) COLLATE utf8mb4_general_ci) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `contacts` VALUES (1,'b1@example.test');
INSERT INTO `db_a`.`contacts` VALUES (2,'a2@example.test');
USE `db_a`;
INSERT INTO `db_b`.`contacts` VALUES (2,'b2@example.test');
"""
    qual_pol = policy([("db_a", "contacts", "id", "keep"),
                       ("db_a", "contacts", "email", "mask email"),
                       ("db_b", "contacts", "id", "keep"),
                       ("db_b", "contacts", "email", "keep")])
    r, dst = mask("qual.sql", qual_sql, qual_pol, "qual-masked.sql")
    _, qrows = values(dst) if r.returncode == 0 else (None, [])
    emails = {(db, row): v for db, _, c, row, _, v in qrows if c == "email"}
    check("qualified: db_a masked, db_b kept, interleaved writes",
          r.returncode == 0
          and emails.get(("db_b", 0)) == b"b1@example.test"
          and emails.get(("db_b", 1)) == b"b2@example.test"
          and emails.get(("db_a", 0), b"").startswith(b"m-")
          and emails.get(("db_a", 1), b"").startswith(b"m-"),
          r.stderr.decode().strip().splitlines()[-1] if r.stderr else "")
    # omit db_b disposition -> refusal, no output (reviewer 709)
    partial = policy([("db_a", "contacts", "id", "keep"),
                      ("db_a", "contacts", "email", "mask email")])
    r, dst = mask("qual.sql", qual_sql, partial, "qual-partial.sql")
    check("qualified: omitted db_b policy refuses, no output",
          r.returncode != 0 and not dst.exists(),
          r.stderr.decode().strip())
    # quoted identifiers containing dots
    dot_sql = """USE `db.x`;
CREATE TABLE `con.tacts` (`id` int, `e.mail` varchar(255) COLLATE utf8mb4_general_ci) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `con.tacts` VALUES (1,'dot@example.test');
"""
    dot_pol = policy([("db.x", "con.tacts", "id", "keep"),
                      ("db.x", "con.tacts", "e.mail", "mask email")])
    r, dst = mask("dot.sql", dot_sql, dot_pol, "dot-masked.sql")
    check("qualified: quoted dots in db/table/column identity",
          r.returncode == 0 and b"dot@example.test" not in dst.read_bytes(),
          r.stderr.decode().strip().splitlines()[-1] if r.stderr else "")

    # closed-by-default negatives in mask mode
    base = """USE `synthetic`;
CREATE TABLE `t` (`id` int, `email` varchar(255) COLLATE utf8mb4_general_ci) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `t` VALUES (1,'zed@example.test');
"""
    base_pol = policy([("synthetic", "t", "id", "keep"),
                       ("synthetic", "t", "email", "mask email")])
    negs = {
        "trigger": base + "DELIMITER //\nCREATE TRIGGER `trg` BEFORE INSERT ON `t` FOR EACH ROW BEGIN SET NEW.email='x@example.test'; END//\nDELIMITER ;\n",
        "view-conditional": base + "/*!50001 CREATE VIEW `v` AS SELECT `id` FROM `t` WHERE `email`='zed@example.test' */;\n",
        "procedure": base + "DELIMITER $$\nCREATE PROCEDURE `p`() BEGIN SELECT 'zed@example.test'; END$$\nDELIMITER ;\n",
        "event": base + "DELIMITER ;;\nCREATE EVENT `e` ON SCHEDULE EVERY 1 DAY DO DELETE FROM `t`;;\nDELIMITER ;\n",
        "sql-mode-strict": "SET sql_mode='STRICT_TRANS_TABLES';\n" + base,
        "sql-mode-cond-ansi": "/*!40101 SET SQL_MODE='ANSI_QUOTES' */;\n" + base,
        "sql-mode-session": "SET SESSION sql_mode='NO_BACKSLASH_ESCAPES';\n" + base,
        "names-gbk-cond": "/*!50503 SET NAMES gbk */;\n" + base,
        "names-sjis": "SET NAMES sjis;\n" + base,
        "set-arbitrary": "SET @x='zed@example.test';\n" + base,
        "alter-add-column": base + "ALTER TABLE `t` ADD COLUMN `x` int;\n",
        "create-index": base + "CREATE INDEX `i` ON `t` (`email`);\n",
        "odku": base.replace("INSERT INTO `t` VALUES (1,'zed@example.test');",
                             "INSERT INTO `t` VALUES (1,'zed@example.test') ON DUPLICATE KEY UPDATE `email`='y@example.test';"),
        "comment-leak": "-- contact zed@example.test\n" + base,
        "keep-column-leak": base.replace(
            "CREATE TABLE `t` (`id` int, `email` varchar(255) COLLATE utf8mb4_general_ci)",
            "CREATE TABLE `t` (`id` int, `email` varchar(255) COLLATE utf8mb4_general_ci, `note` text)").replace(
            "VALUES (1,'zed@example.test')",
            "VALUES (1,'zed@example.test','zed@example.test')"),
        "unknown-insert-table": base + "INSERT INTO `nope` VALUES (1);\n",
        "unknown-insert-column": base + "INSERT INTO `t` (`id`,`nope`) VALUES (2,'x');\n",
        "redefined-table": base + "CREATE TABLE `t` (`id` int);\n",
        "create-like": "USE `synthetic`;\nCREATE TABLE `u` LIKE `t`;\n",
    }
    # keep-column-leak needs a note disposition
    neg_pols = {"keep-column-leak": base_pol + policy(
        [("synthetic", "t", "note", "keep")])}
    for name, sql in sorted(negs.items()):
        r, dst = mask(f"neg-{name}.sql", sql,
                      neg_pols.get(name, base_pol), f"neg-{name}.out.sql")
        check(f"closed: {name} refused, no output",
              r.returncode != 0 and not dst.exists(),
              r.stderr.decode().strip().splitlines()[-1] if r.stderr else "")
    # schema-shape negatives (custom CREATE, matching policy)
    shape_negs = {
        "generated-column": (
            "USE `synthetic`;\nCREATE TABLE `t` (`id` int, `email` varchar(255) COLLATE utf8mb4_general_ci, `upper_email` varchar(255) GENERATED ALWAYS AS (UPPER(`email`)) STORED) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\nINSERT INTO `t` (`id`,`email`) VALUES (1,'zed@example.test');\n",
            base_pol + policy([("synthetic", "t", "upper_email", "keep")])),
        "default-literal": (
            "USE `synthetic`;\nCREATE TABLE `t` (`id` int, `email` varchar(255) COLLATE utf8mb4_general_ci DEFAULT 'zed@example.test') ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\nINSERT INTO `t` VALUES (1,'a@example.test');\n",
            base_pol),
        "enum-literal": (
            "USE `synthetic`;\nCREATE TABLE `t` (`id` int, `email` enum('zed@example.test','other') COLLATE utf8mb4_general_ci) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\nINSERT INTO `t` VALUES (1,'zed@example.test');\n",
            base_pol),
        "varchar-too-short": (
            "USE `synthetic`;\nCREATE TABLE `t` (`id` int, `email` varchar(10) COLLATE utf8mb4_general_ci) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\nINSERT INTO `t` VALUES (1,'zed@example.test');\n",
            base_pol),
        "collation-unsupported": (
            "USE `synthetic`;\nCREATE TABLE `t` (`id` int, `email` varchar(255) COLLATE utf8mb4_turkish_ci) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\nINSERT INTO `t` VALUES (1,'zed@example.test');\n",
            base_pol),
        "non-ascii-ci": (
            "USE `synthetic`;\nCREATE TABLE `t` (`id` int, `email` varchar(255) COLLATE utf8mb4_general_ci) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\nINSERT INTO `t` VALUES (1,'café@example.test');\n",
            base_pol),
        "unknown-policy": (base, base_pol + policy(
            [("synthetic", "t", "nope", "keep")])),
        "missing-policy": (base, policy(
            [("synthetic", "t", "id", "keep")])),
    }
    for name, (sql, pol) in sorted(shape_negs.items()):
        r, dst = mask(f"neg-{name}.sql", sql, pol, f"neg-{name}.out.sql")
        check(f"closed: {name} refused, no output",
              r.returncode != 0 and not dst.exists(),
              r.stderr.decode().strip().splitlines()[-1] if r.stderr else "")
    # no key -> refuse; sentinel output untouched on refusal
    r, dst = mask("join.sql", JOIN_SQL, JOIN_POL, "join-nokey.sql",
                  env_key=False)
    check("closed: mask without BLOOD_MASK_KEY refused, no output",
          r.returncode != 0 and not dst.exists(),
          r.stderr.decode().strip())
    src = write("neg-trigger.sql", negs["trigger"])
    pol = write("neg-trigger.sql.policy", base_pol)
    dst = OUT / "sentinel.sql"
    dst.write_bytes(b"sentinel")
    r = run(["--mask", str(pol), str(src), str(dst)])
    check("closed: pre-existing output untouched on refusal",
          r.returncode != 0 and dst.read_bytes() == b"sentinel")
    # values mode is closed too (no trigger/view bodies)
    r, _ = values(src)
    check("closed: --values refuses trigger dump", r.returncode != 0,
          r.stderr.decode().strip())


    # _bin collation: raw bytes, case/trailing space stay distinct
    bin_sql = """USE `synthetic`;
CREATE TABLE `t` (`id` int, `email` varchar(255) COLLATE utf8mb4_bin) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `t` VALUES (1,'zed@example.test'),(2,'Zed@example.test'),(3,'zed@example.test ');
"""
    r, dst = mask("bin.sql", bin_sql, base_pol, "bin-masked.sql")
    _, brows = values(dst) if r.returncode == 0 else (None, [])
    bpseudos = [v for _, _, c, _, _, v in brows if c == "email"]
    check("bin: case/trailing-space variants stay distinct",
          r.returncode == 0 and len(set(bpseudos)) == 3,
          r.stderr.decode().strip().splitlines()[-1] if r.stderr else "")
    # --hex-blob equivalence: same blob bytes, same parsed value
    hex_sql = """USE `synthetic`;
CREATE TABLE `t` (`b` blob) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `t` VALUES (X'6162'),(_binary'ab'),('ab'),(0x6162);
"""
    hsrc = write("hexblob.sql", hex_sql)
    _, hrows = values(hsrc)
    check("oracle: X'..'/_binary/plain blob bytes equal",
          [v for *_, v in hrows[:3]] == [b"ab", b"ab", b"ab"]
          and hrows[3][4] == "number", f"{hrows}")

    print(f"\nround-2 gate: {checks - len(failures)}/{checks} checks passed")
    if failures:
        print("failed:", ", ".join(failures))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
