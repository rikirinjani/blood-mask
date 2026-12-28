#!/usr/bin/env python3
"""blood-mask v20/v20.1/v20.2/v20.3 gate.

Synthetic only. Two changes:

1. latin1 accepted only with latin1_swedish_ci
   (explicit, or implicit as the latin1 default
   collation), normalised in class 1 (PAD SPACE _ci:
   printable-ASCII lower-case + strip trailing
   spaces). The dump FILE must be UTF-8: SET NAMES
   latin1 [COLLATE ...] and CHARACTER_SET_CLIENT=
   latin1 refuse (v20.1, dump again with
   --default-character-set=utf8mb4), and a non-binary
   value that is not valid UTF-8 refuses (exact and
   kept included; binary columns exempt). Every
   other latin1 collation refuses in
   mask/values modes and is unsupported_charset in
   snapshot mode. Non-ASCII values under the _ci
   class refuse unless the policy says exact: swedish
   folds y=ü, ä=æ, d=ð on the server, which class 1
   never models (fixtures carry those characters as
   UTF-8 bytes, plus one raw latin1 byte, consistent
   with existing accented fixtures; either encoding
   is non-ASCII to the class-1 rule).

2. DEFAULT cause fix: on a non-keep column
   (mask/marker/null/fixed) only DEFAULT NULL and
   DEFAULT '' (plain empty string) pass. Everything
   else refuses naming the column with the way out:
   unquoted/negative/decimal numbers, 0x, b'', x'',
   TRUE/FALSE, CURRENT_TIMESTAMP, expressions,
   non-empty strings, and the _latin1''/N''/('')/""
   spellings (deliberately refused: one canonical
   empty form). Keep columns are unaffected,
   keep-meta covers enum/set members and COMMENT
   only (never a DEFAULT), and DEFAULT CHARSET table
   options, a column named `default`, a COMMENT
   string mentioning DEFAULT, and ON DELETE/UPDATE
   SET DEFAULT do not trigger the rule. Refusals
   leave a sentinel output byte-identical.

3. v20.3: snapshot CREATE TRIGGER/VIEW definition
   bodies may carry raw latin1 bytes (0xE9) only
   while character_set_client is latin1; no SET,
   results-only, CREATE TABLE and other fragments
   still refuse.
"""
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent
FIX = ROOT / "fixtures20"
OUT = ROOT / "out20"
KEY = "synthetic-test-key-not-a-secret-0123456789"
NS = ("--namespace", "gate20")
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


def write(name, sql, pol_text=None):
    src = FIX / (name + ".sql")
    if isinstance(sql, bytes):
        src.write_bytes(sql)
    else:
        src.write_text(sql)
    pf = None
    if pol_text is not None:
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


def leftovers():
    return sorted(p.name for p in OUT.iterdir()
                  if ".blood-mask-" in p.name)


def one_col(decl, value, table_opts="DEFAULT CHARSET=utf8mb4 "
            "COLLATE=utf8mb4_general_ci", head="USE `synthetic`;\n"):
    return (head
            + f"CREATE TABLE `t` (`c` {decl}) ENGINE=InnoDB "
            + table_opts + ";\n"
            + f"INSERT INTO `t` VALUES ({value});\n")


MASK_C = pol([("t", "c", "mask link=c")])
VARCHAR = "varchar(50) COLLATE utf8mb4_general_ci"


def expect_pass(name, sql, pol_text, extra=()):
    r, dst = mask(name, sql, pol_text, extra=extra)
    check(f"{name} passes",
          r.returncode == 0 and dst.exists()
          and not leftovers(),
          r.stderr.decode(errors="replace")[-300:])
    return r, dst


def expect_refuse(name, sql, pol_text, needle=b"",
                  extra=()):
    r, dst = mask(name, sql, pol_text, extra=extra,
                  sentinel=True)
    check(f"{name} refuses, sentinel untouched",
          r.returncode == 2
          and dst.read_bytes() == b"SENTINEL"
          and needle in r.stderr
          and not leftovers(),
          r.stderr.decode(errors="replace")[-300:])
    return r, dst


def main():
    FIX.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)

    # --- DEFAULT: the two allowed spellings, per action ---
    expect_pass("default-mask-empty",
                one_col(VARCHAR + " NOT NULL DEFAULT ''",
                        "'Anna Example'"), MASK_C)
    expect_pass("default-mask-null",
                one_col(VARCHAR + " DEFAULT NULL",
                        "'Anna Example'"), MASK_C)
    expect_pass("default-marker-empty",
                one_col(VARCHAR + " DEFAULT ''",
                        "'note-one'"),
                pol([("t", "c", "marker")]))
    expect_pass("default-null-null",
                one_col("date DEFAULT NULL", "'1980-01-02'"),
                pol([("t", "c", "null")]))
    expect_pass("default-fixed-null",
                one_col("int DEFAULT NULL", "123456"),
                pol([("t", "c", "fixed:0")]))
    # keep columns unaffected by any DEFAULT
    expect_pass("default-keep-any",
                "USE `synthetic`;\n"
                "CREATE TABLE `t` (`a` int DEFAULT 0, "
                "`b` varchar(20) DEFAULT 'pending', "
                "`d` timestamp DEFAULT CURRENT_TIMESTAMP, "
                "`e` varchar(20) DEFAULT (uuid())) "
                "ENGINE=InnoDB;\n"
                "INSERT INTO `t` VALUES (1,'x',"
                "'2020-01-01 00:00:00','y');\n",
                pol([("t", "a", "keep"), ("t", "b", "keep"),
                     ("t", "d", "keep"), ("t", "e", "keep")]))
    # enum/set keep-meta preserved; DEFAULT NULL passes
    expect_pass("default-enum-keep-meta-null",
                one_col("enum('new','old') DEFAULT NULL",
                        "'new'"),
                pol([("t", "c", "null keep-meta")]))
    # column named `default`, DEFAULT '' on it
    expect_pass("default-column-named-default",
                "USE `synthetic`;\n"
                "CREATE TABLE `t` (`default` varchar(50) "
                "COLLATE utf8mb4_general_ci DEFAULT '') "
                "ENGINE=InnoDB;\n"
                "INSERT INTO `t` VALUES ('Anna Example');\n",
                pol([("t", "default", "mask link=c")]))
    # COMMENT string mentioning DEFAULT, keep-meta
    expect_pass("default-comment-mention-keep-meta",
                one_col(VARCHAR + " DEFAULT '' COMMENT "
                        "'DEFAULT is not a value here'",
                        "'Anna Example'"),
                pol([("t", "c", "mask link=c keep-meta")]))
    expect_refuse("default-comment-no-keep-meta",
                  one_col(VARCHAR + " DEFAULT '' COMMENT "
                          "'DEFAULT is not a value here'",
                          "'Anna Example'"), MASK_C,
                  needle=b"COMMENT on masked column")
    # ON DELETE SET DEFAULT: constraint and inline forms
    fk_sql = (
        "USE `synthetic`;\n"
        "CREATE TABLE `p` (`code` varchar(50) COLLATE "
        "utf8mb4_general_ci, PRIMARY KEY (`code`)) "
        "ENGINE=InnoDB;\n"
        "CREATE TABLE `c` (`code` varchar(50) COLLATE "
        "utf8mb4_general_ci DEFAULT '', FOREIGN KEY "
        "(`code`) REFERENCES `p` (`code`) "
        "ON DELETE SET DEFAULT ON UPDATE SET DEFAULT) "
        "ENGINE=InnoDB;\n"
        "CREATE TABLE `d` (`code` varchar(50) COLLATE "
        "utf8mb4_general_ci DEFAULT '' REFERENCES "
        "`p` (`code`) ON DELETE SET DEFAULT) "
        "ENGINE=InnoDB;\n"
        "INSERT INTO `p` VALUES ('Anna Example');\n"
        "INSERT INTO `c` VALUES ('Anna Example');\n"
        "INSERT INTO `d` VALUES ('Anna Example');\n")
    expect_pass("default-set-default-ref-action", fk_sql,
                pol([("p", "code", "mask link=code"),
                     ("c", "code", "mask link=code"),
                     ("d", "code", "mask link=code")]))
    # --chunk agrees on pass and refuse
    expect_pass("default-mask-empty-chunk",
                one_col(VARCHAR + " DEFAULT ''",
                        "'Anna Example'"), MASK_C,
                extra=("--chunk", "7"))

    # --- DEFAULT: everything else refuses by column name ---
    refuse_cases = [
        ("default-mask-nonempty", VARCHAR + " DEFAULT 'x'",
         "'Anna Example'", MASK_C),
        ("default-mask-secret-not-echoed",
         VARCHAR + " DEFAULT 'secret-default-value'",
         "'Anna Example'", MASK_C),
        ("default-mask-number", VARCHAR + " DEFAULT 0",
         "'Anna Example'", MASK_C),
        ("default-fixed-zero", "int DEFAULT 0", "123456",
         pol([("t", "c", "fixed:0")])),
        ("default-fixed-negative", "int DEFAULT -1",
         "123456", pol([("t", "c", "fixed:0")])),
        ("default-fixed-decimal", "decimal(10,2) "
         "DEFAULT 1.50", "123456.25",
         pol([("t", "c", "fixed:0")])),
        ("default-fixed-hex", "int DEFAULT 0x10", "123456",
         pol([("t", "c", "fixed:0")])),
        ("default-fixed-bit", "int DEFAULT b'101'",
         "123456", pol([("t", "c", "fixed:0")])),
        ("default-mask-xempty", VARCHAR + " DEFAULT x''",
         "'Anna Example'", MASK_C),
        ("default-fixed-true", "tinyint DEFAULT TRUE", "7",
         pol([("t", "c", "fixed:0")])),
        ("default-fixed-false", "tinyint DEFAULT FALSE",
         "7", pol([("t", "c", "fixed:0")])),
        ("default-null-current-ts",
         "timestamp DEFAULT CURRENT_TIMESTAMP",
         "'2020-01-01 00:00:00'",
         pol([("t", "c", "null")])),
        ("default-null-current-ts-parens",
         "timestamp DEFAULT CURRENT_TIMESTAMP()",
         "'2020-01-01 00:00:00'",
         pol([("t", "c", "null")])),
        ("default-marker-expr-number",
         VARCHAR + " DEFAULT (5551234)", "'note-one'",
         pol([("t", "c", "marker")])),
        ("default-mask-expr-uuid",
         VARCHAR + " DEFAULT (uuid())",
         "'Anna Example'", MASK_C),
        ("default-mask-uuid-bare",
         VARCHAR + " DEFAULT uuid()", "'Anna Example'",
         MASK_C),
        ("default-null-zero-date",
         "date DEFAULT '0000-00-00'", "'1980-01-02'",
         pol([("t", "c", "null")])),
        ("default-mask-two-quotes",
         VARCHAR + " DEFAULT ''''''", "'Anna Example'",
         MASK_C),
        # deliberately refused empty spellings
        ("default-mask-paren-empty",
         VARCHAR + " DEFAULT ('')", "'Anna Example'",
         MASK_C),
        ("default-mask-latin1-introducer",
         VARCHAR + " DEFAULT _latin1''",
         "'Anna Example'", MASK_C),
        ("default-mask-n-empty",
         VARCHAR + " DEFAULT N''", "'Anna Example'",
         MASK_C),
        ("default-mask-dquote-empty",
         VARCHAR + ' DEFAULT ""', "'Anna Example'",
         MASK_C),
        # keep-meta never exempts a DEFAULT
        ("default-mask-keep-meta-nonempty",
         VARCHAR + " DEFAULT 'x'", "'Anna Example'",
         pol([("t", "c", "mask link=c keep-meta")])),
        ("default-enum-keep-meta-member",
         "enum('new','old') DEFAULT 'new'", "'new'",
         pol([("t", "c", "null keep-meta")])),
    ]
    for name, decl, value, p in refuse_cases:
        r, _dst = expect_refuse(
            name, one_col(decl, value), p,
            needle=b"DEFAULT on non-keep column "
                   b"`synthetic`.`t`.`c`")
        check(f"{name} way out named",
              b"only DEFAULT NULL and DEFAULT '' pass"
              in r.stderr)
    r, _dst = expect_refuse(
        "default-secret-value-absent",
        one_col(VARCHAR + " DEFAULT 'secret-default-value'",
                "'Anna Example'"), MASK_C,
        needle=b"DEFAULT on non-keep column")
    check("default refusal does not echo the value",
          b"secret-default-value" not in r.stderr)
    expect_refuse("default-fixed-zero-chunk",
                  one_col("int DEFAULT 0", "123456"),
                  pol([("t", "c", "fixed:0")]),
                  needle=b"DEFAULT on non-keep column",
                  extra=("--chunk", "7"))

    # --- latin1_swedish_ci: class 1 ---
    latin1_opts = ("DEFAULT CHARSET=latin1 "
                   "COLLATE=latin1_swedish_ci")
    r, dst = expect_pass(
        "latin1-swedish-mask-merge",
        "SET NAMES utf8mb4;\nUSE `synthetic`;\n"
        "CREATE TABLE `t` (`name` varchar(50) NOT NULL "
        "DEFAULT '', `id` int DEFAULT 0) ENGINE=InnoDB "
        + latin1_opts + ";\n"
        "INSERT INTO `t` VALUES ('Anna Example',1),"
        "('ANNA EXAMPLE ',2);\n",
        pol([("t", "name", "mask link=name"),
             ("t", "id", "keep")]))
    fakes = re.findall(rb"m-[0-9a-z]+", dst.read_bytes())
    check("latin1 swedish case/trailing-space merge "
          "(one fake, values=1)",
          len(fakes) == 2 and fakes[0] == fakes[1]
          and b"values=1" in r.stderr
          and b"class1(ci)" in r.stderr,
          r.stderr.decode(errors="replace")[-300:])
    # implicit collation: CHARSET=latin1 alone
    expect_pass("latin1-implicit-swedish",
                one_col("varchar(50) DEFAULT ''",
                        "'Anna Example'",
                        table_opts="DEFAULT CHARSET=latin1"),
                MASK_C)
    # column-level latin1 in a utf8mb4 table
    expect_pass("latin1-column-level",
                one_col("varchar(50) CHARACTER SET latin1 "
                        "COLLATE latin1_swedish_ci "
                        "DEFAULT ''", "'Anna Example'"),
                MASK_C)
    expect_pass("latin1-column-charset-only",
                one_col("varchar(50) CHARACTER SET latin1 "
                        "DEFAULT ''", "'Anna Example'"),
                MASK_C)
    # database inheritance, plain and conditional forms
    expect_pass("latin1-database-inherit",
                "CREATE DATABASE IF NOT EXISTS `synthetic` "
                "DEFAULT CHARACTER SET latin1 COLLATE "
                "latin1_swedish_ci;\nUSE `synthetic`;\n"
                "CREATE TABLE `t` (`c` varchar(50) "
                "DEFAULT '') ENGINE=InnoDB;\n"
                "INSERT INTO `t` VALUES ('Anna Example');\n",
                MASK_C)
    expect_pass("latin1-database-cond-inherit",
                "CREATE DATABASE /*!32312 IF NOT EXISTS*/ "
                "`synthetic` /*!40100 DEFAULT CHARACTER "
                "SET latin1 COLLATE latin1_swedish_ci */;\n"
                "USE `synthetic`;\n"
                "CREATE TABLE `t` (`c` varchar(50) "
                "DEFAULT '') ENGINE=InnoDB;\n"
                "INSERT INTO `t` VALUES ('Anna Example');\n",
                MASK_C)
    # COLLATE latin1_swedish_ci alone implies latin1
    expect_pass("latin1-column-collate-only",
                one_col("varchar(50) COLLATE "
                        "latin1_swedish_ci DEFAULT ''",
                        "'Anna Example'"), MASK_C)
    expect_pass("latin1-table-collate-only",
                one_col("varchar(50) DEFAULT ''",
                        "'Anna Example'",
                        table_opts="COLLATE=latin1_swedish_ci"),
                MASK_C)
    expect_pass("latin1-table-utf8mb4-file",
                one_col("varchar(50) DEFAULT ''",
                        "'Anna Example'",
                        table_opts=latin1_opts,
                        head="SET NAMES utf8mb4;\n"
                             "USE `synthetic`;\n"),
                MASK_C)
    # values mode passes swedish
    src, _pf = write("latin1-values",
                     one_col("varchar(50) DEFAULT ''",
                             "'Anna Example'",
                             table_opts=latin1_opts))
    r = run(["--values", str(src)])
    check("latin1 swedish --values passes",
          r.returncode == 0 and b"416e6e61" in r.stdout,
          r.stderr.decode(errors="replace")[-200:])
    # snapshot: swedish modelled, no unsupported token
    r = run(["--snapshot", str(src)])
    schema = [ln for ln in r.stdout.decode(
        errors="replace").splitlines()
        if ln.startswith("!schema\t")]
    cols = ""
    if schema:
        cols = bytes.fromhex(
            schema[0].split("\t")[3].split(":")[1]
        ).decode(errors="replace")
    check("latin1 swedish snapshot modelled "
          "(collate carried, no unsupported_charset)",
          r.returncode == 0 and schema
          and "collate=latin1_swedish_ci" in cols
          and b"unsupported_charset" not in r.stdout,
          cols + r.stderr.decode(errors="replace")[-200:])

    # --- other latin1 collations refuse ---
    for coll in ("latin1_general_ci", "latin1_bin",
                 "latin1_danish_ci", "latin1_general_cs"):
        expect_refuse(
            f"latin1-{coll}-table",
            one_col("varchar(50) DEFAULT ''",
                    "'Anna Example'",
                    table_opts="DEFAULT CHARSET=latin1 "
                               f"COLLATE={coll}"),
            MASK_C, needle=b"only latin1_swedish_ci")
    expect_refuse("latin1-bin-column",
                  one_col("varchar(50) CHARACTER SET latin1 "
                          "COLLATE latin1_bin DEFAULT ''",
                          "'Anna Example'"), MASK_C,
                  needle=b"only latin1_swedish_ci")
    expect_refuse("latin1-general-database",
                  "CREATE DATABASE IF NOT EXISTS "
                  "`synthetic` DEFAULT CHARACTER SET "
                  "latin1 COLLATE latin1_general_ci;\n"
                  "USE `synthetic`;\n"
                  "CREATE TABLE `t` (`c` varchar(50)) "
                  "ENGINE=InnoDB;\n"
                  "INSERT INTO `t` VALUES ('x');\n",
                  MASK_C, needle=b"only latin1_swedish_ci")
    expect_refuse("latin1-general-database-cond",
                  "CREATE DATABASE /*!32312 IF NOT EXISTS*/ "
                  "`synthetic` /*!40100 DEFAULT CHARACTER "
                  "SET latin1 COLLATE latin1_general_ci */;\n"
                  "USE `synthetic`;\n"
                  "CREATE TABLE `t` (`c` varchar(50)) "
                  "ENGINE=InnoDB;\n"
                  "INSERT INTO `t` VALUES ('x');\n",
                  MASK_C, needle=b"only latin1_swedish_ci")
    expect_refuse("latin1-set-names-general",
                  one_col("varchar(50) DEFAULT ''",
                          "'Anna Example'",
                          table_opts=latin1_opts,
                          head="SET NAMES latin1 COLLATE "
                               "latin1_general_ci;\n"
                               "USE `synthetic`;\n"),
                  MASK_C,
                  needle=b"--default-character-set=utf8mb4")
    expect_refuse("latin1-charset-utf8-collate-mismatch",
                  one_col("varchar(50) DEFAULT ''",
                          "'Anna Example'",
                          table_opts="DEFAULT CHARSET=latin1 "
                          "COLLATE=utf8mb4_general_ci"),
                  MASK_C, needle=b"only latin1_swedish_ci")
    # snapshot: other latin1 named/skipped, not refused
    src, _pf = write(
        "latin1-general-snapshot",
        one_col("varchar(50) DEFAULT ''", "'Anna Example'",
                table_opts="DEFAULT CHARSET=latin1 "
                           "COLLATE=latin1_general_ci"))
    r = run(["--snapshot", str(src)])
    check("latin1 general_ci snapshot unsupported_charset",
          r.returncode == 0
          and b"unsupported_charset" in r.stdout,
          r.stderr.decode(errors="replace")[-200:])
    r = run(["--values", str(src)])
    check("latin1 general_ci --values refuses",
          r.returncode == 2,
          r.stderr.decode(errors="replace")[-200:])

    # --- non-ASCII under swedish _ci: refuse / exact ---
    def linked_sql(a_val, b_val):
        return ("USE `synthetic`;\n"
                "CREATE TABLE `a` (`code` varchar(50) "
                "DEFAULT '', PRIMARY KEY (`code`)) "
                "ENGINE=InnoDB " + latin1_opts + ";\n"
                "CREATE TABLE `b` (`code` varchar(50) "
                "DEFAULT '') ENGINE=InnoDB "
                + latin1_opts + ";\n"
                f"INSERT INTO `a` VALUES ('{a_val}');\n"
                f"INSERT INTO `b` VALUES ('{b_val}');\n")

    linked = pol([("a", "code", "mask link=code"),
                  ("b", "code", "mask link=code")])
    linked_exact = pol(
        [("a", "code", "mask link=code exact"),
         ("b", "code", "mask link=code exact")])
    for name, a_val, b_val in (
            ("latin1-fold-y-u", "y", "ü"),
            ("latin1-fold-ae", "ä", "æ"),
            ("latin1-fold-d-eth", "d", "ð")):
        expect_refuse(name + "-linked-refuses",
                      linked_sql(a_val, b_val), linked,
                      needle=b"non-printable/non-ASCII")
    r, dst = expect_pass("latin1-fold-y-u-exact-passes",
                         linked_sql("y", "ü"), linked_exact)
    fakes = re.findall(rb"m-[0-9a-z]+", dst.read_bytes())
    check("latin1 exact keeps y and ü distinct",
          len(fakes) == 2 and fakes[0] != fakes[1])
    # raw latin1 byte (0xfc = ü in latin1): invalid UTF-8,
    # refuses under _ci and exact alike (v20.1)
    raw = (b"USE `synthetic`;\n"
           b"CREATE TABLE `t` (`c` varchar(50) DEFAULT '') "
           b"ENGINE=InnoDB DEFAULT CHARSET=latin1 "
           b"COLLATE=latin1_swedish_ci;\n"
           b"INSERT INTO `t` VALUES ('caf\xfc');\n")
    expect_refuse("latin1-raw-byte-refuses", raw, MASK_C,
                  needle=b"not valid UTF-8")
    expect_refuse("latin1-raw-byte-exact-refuses-utf8",
                  raw,
                  pol([("t", "c", "mask link=c exact")]),
                  needle=b"not valid UTF-8")

    # --- v20.1: latin1-encoded dump file refuses ---
    vnote = pol([("t", "v", "mask exact"),
                 ("t", "note", "keep")])
    latin1_head = (b"USE `synthetic`;\n"
                   b"CREATE TABLE `t` (`v` varchar(50) "
                   b"DEFAULT '', `note` text) ENGINE=InnoDB "
                   b"DEFAULT CHARSET=latin1 "
                   b"COLLATE=latin1_swedish_ci;\n")
    for nm, rawb, esc in (
            ("curly", b"D\x92Angelo Ruiz",
             b"D\\u2019Angelo Ruiz"),
            ("euro", b"\x80uro Example",
             b"\\u20acuro Example"),
            ("scaron", b"\x9aime Example",
             b"\\u0161ime Example")):
        expect_refuse(
            f"latin1-file-{nm}-set-names",
            b"SET NAMES latin1;\n" + latin1_head
            + b"INSERT INTO `t` VALUES ('" + rawb
            + b"','{\"n\":\"" + esc + b"\"}');\n",
            vnote,
            needle=b"--default-character-set=utf8mb4")
        expect_refuse(
            f"latin1-file-{nm}-no-set-names",
            b"SET NAMES utf8mb4;\n" + latin1_head
            + b"INSERT INTO `t` VALUES ('" + rawb
            + b"','{\"n\":\"" + esc + b"\"}');\n",
            vnote, needle=b"not valid UTF-8")
    expect_refuse(
        "latin1-file-set-names-collate-swedish",
        b"SET NAMES latin1 COLLATE latin1_swedish_ci;\n"
        + latin1_head
        + b"INSERT INTO `t` VALUES ('Anna Example','x');\n",
        vnote, needle=b"--default-character-set=utf8mb4")
    expect_refuse(
        "latin1-file-character-set-client",
        b"SET CHARACTER_SET_CLIENT=latin1;\n"
        + latin1_head
        + b"INSERT INTO `t` VALUES ('Anna Example','x');\n",
        vnote, needle=b"--default-character-set=utf8mb4")
    expect_refuse(
        "latin1-file-conditional-set-names",
        b"/*!40101 SET NAMES latin1 */;\n"
        + latin1_head
        + b"INSERT INTO `t` VALUES ('Anna Example','x');\n",
        vnote, needle=b"--default-character-set=utf8mb4")
    # mixed encodings, both directions
    expect_refuse(
        "mixed-utf8-then-latin1",
        "SET NAMES utf8mb4;\n".encode() + latin1_head
        + "INSERT INTO `t` VALUES "
          "('Renée Dupont','x');\n".encode()
        + b"SET NAMES latin1;\n"
        + b"INSERT INTO `t` VALUES ('other',"
          b"'saw Ren\xe9e Dupont');\n",
        vnote, needle=b"--default-character-set=utf8mb4")
    expect_refuse(
        "mixed-latin1-then-utf8",
        b"SET NAMES latin1;\n" + latin1_head
        + b"INSERT INTO `t` VALUES "
          b"('Ren\xe9e Dupont','x');\n"
        + b"SET NAMES utf8mb4;\n"
        + "INSERT INTO `t` VALUES ('other',"
          "'saw Renée Dupont');\n".encode(),
        vnote, needle=b"--default-character-set=utf8mb4")
    # mixed with no SET NAMES at all: kept latin1 copy
    expect_refuse(
        "mixed-kept-latin1-copy-no-set",
        "SET NAMES utf8mb4;\n".encode() + latin1_head
        + "INSERT INTO `t` VALUES "
          "('Renée Dupont','saw Ren".encode()
        + b"\xe9e Dupont');\n",
        vnote, needle=b"not valid UTF-8")
    # invalid UTF-8 per protected action + chunk path
    bad = (b"USE `synthetic`;\nCREATE TABLE `t` "
           b"(`c` varchar(50) DEFAULT '') ENGINE=InnoDB "
           b"DEFAULT CHARSET=utf8mb4 "
           b"COLLATE=utf8mb4_general_ci;\n"
           b"INSERT INTO `t` VALUES ('D\x92Angelo');\n")
    for act in ("mask exact", "marker", "null"):
        expect_refuse(
            "invalid-utf8-" + act.replace(" ", "-"),
            bad, pol([("t", "c", act)]),
            needle=b"not valid UTF-8")
    expect_refuse("invalid-utf8-mask-chunk", bad,
                  pol([("t", "c", "mask exact")]),
                  needle=b"not valid UTF-8",
                  extra=("--chunk", "7"))
    # binary columns keep their own byte rule
    expect_pass(
        "binary-charset-mask-invalid-utf8-passes",
        b"USE `synthetic`;\nCREATE TABLE `t` "
        b"(`v` varchar(50) CHARACTER SET binary "
        b"DEFAULT '', `note` text) ENGINE=InnoDB;\n"
        b"INSERT INTO `t` VALUES "
        b"('D\x92Angelo Ruiz','x');\n",
        vnote)
    expect_pass(
        "binary-blob-keep-invalid-utf8-passes",
        b"USE `synthetic`;\nCREATE TABLE `t` "
        b"(`v` varchar(50) DEFAULT '', `note` blob) "
        b"ENGINE=InnoDB DEFAULT CHARSET=latin1 "
        b"COLLATE=latin1_swedish_ci;\n"
        b"INSERT INTO `t` VALUES ('Anna Example',"
        b"_binary 'D\x92Angelo');\n",
        vnote)
    expect_pass(
        "binary-blob-null-invalid-utf8-passes",
        b"USE `synthetic`;\nCREATE TABLE `t` "
        b"(`c` blob) ENGINE=InnoDB;\n"
        b"INSERT INTO `t` VALUES "
        b"(_binary 'D\x92Angelo');\n",
        pol([("t", "c", "null")]))
    # small: utf8mb4 column, no COLLATE, latin1 table
    expect_refuse(
        "utf8mb4-column-no-collate-latin1-table",
        b"USE `synthetic`;\nCREATE TABLE `t` "
        b"(`v` varchar(50) CHARACTER SET utf8mb4 "
        b"DEFAULT '', `note` text) ENGINE=InnoDB "
        b"DEFAULT CHARSET=latin1 "
        b"COLLATE=latin1_swedish_ci;\n"
        b"INSERT INTO `t` VALUES ('Anna Example','x');\n",
        vnote, needle=b"collation not stated")
    expect_pass(
        "utf8mb4-column-collate-only-latin1-table",
        b"USE `synthetic`;\nCREATE TABLE `t` "
        b"(`v` varchar(50) COLLATE utf8mb4_bin "
        b"DEFAULT '', `note` text) ENGINE=InnoDB "
        b"DEFAULT CHARSET=latin1 "
        b"COLLATE=latin1_swedish_ci;\n"
        b"INSERT INTO `t` VALUES ('Anna Example','x');\n",
        vnote)


    # --- v20.2: snapshot trigger/view latin1 SET ---
    snap_base = ("USE `synthetic`;\n"
                 "CREATE TABLE `t` (`c` varchar(50) "
                 "COLLATE utf8mb4_general_ci DEFAULT '') "
                 "ENGINE=InnoDB;\n"
                 "INSERT INTO `t` VALUES "
                 "('Anna Example');\n")
    trig_sql = (snap_base
        + "/*!50003 SET @SAVED_CS_CLIENT="
          "@@CHARACTER_SET_CLIENT */;\n"
        + "/*!50003 SET @SAVED_CS_RESULTS="
          "@@CHARACTER_SET_RESULTS */;\n"
        + "/*!50003 SET @SAVED_COL_CONNECTION="
          "@@COLLATION_CONNECTION */;\n"
        + "/*!50003 SET character_set_client  = latin1 */;\n"
        + "/*!50003 SET character_set_results = latin1 */;\n"
        + "/*!50003 SET collation_connection  = "
          "latin1_swedish_ci */;\n"
        + "DELIMITER ;;\n"
        + "/*!50003 CREATE*/ /*!50017 DEFINER=`root`@"
          "`localhost`*/ /*!50003 TRIGGER `trg` BEFORE "
          "INSERT ON `t` FOR EACH ROW SET @x=1 */;;\n"
        + "DELIMITER ;\n"
        + "/*!50003 SET character_set_client  = "
          "@SAVED_CS_CLIENT */;\n"
        + "/*!50003 SET character_set_results = "
          "@SAVED_CS_RESULTS */;\n"
        + "/*!50003 SET collation_connection  = "
          "@SAVED_COL_CONNECTION */;\n"
        + "INSERT INTO `t` VALUES ('Beth Example');\n")
    src, _pf = write("snapshot-trigger-latin1-set", trig_sql)
    r = run(["--snapshot", str(src)])
    check("snapshot trigger latin1 surrounding SET passes",
          r.returncode == 0 and b"trigger" in r.stdout,
          r.stderr.decode(errors="replace")[-300:])
    src, _pf = write(
        "snapshot-trigger-insert-before-restore",
        trig_sql.replace(
            "DELIMITER ;;",
            "INSERT INTO `t` VALUES ('Cara Example');\n"
            "DELIMITER ;;"))
    r = run(["--snapshot", str(src)])
    check("snapshot INSERT before latin1 restore refuses",
          r.returncode == 2
          and b"character_set_client/results is latin1"
          in r.stderr,
          r.stderr.decode(errors="replace")[-300:])
    view_sql = (snap_base
        + "/*!50001 SET @SAVED_CS_CLIENT="
          "@@CHARACTER_SET_CLIENT */;\n"
        + "/*!50001 SET @SAVED_CS_RESULTS="
          "@@CHARACTER_SET_RESULTS */;\n"
        + "/*!50001 SET @SAVED_COL_CONNECTION="
          "@@COLLATION_CONNECTION */;\n"
        + "/*!50001 SET character_set_client  = latin1 */;\n"
        + "/*!50001 SET character_set_results = latin1 */;\n"
        + "/*!50001 SET collation_connection  = "
          "latin1_swedish_ci */;\n"
        + "/*!50001 CREATE ALGORITHM=UNDEFINED */\n"
        + "/*!50013 DEFINER=`root`@`localhost` "
          "SQL SECURITY DEFINER */\n"
        + "/*!50001 VIEW `v` AS SELECT `c` AS `c` "
          "FROM `t` */;\n"
        + "/*!50001 SET character_set_client  = "
          "@SAVED_CS_CLIENT */;\n"
        + "/*!50001 SET character_set_results = "
          "@SAVED_CS_RESULTS */;\n"
        + "/*!50001 SET collation_connection  = "
          "@SAVED_COL_CONNECTION */;\n")
    src, _pf = write("snapshot-view-latin1-set", view_sql)
    r = run(["--snapshot", str(src)])
    check("snapshot view latin1 surrounding SET passes",
          r.returncode == 0 and b"view" in r.stdout,
          r.stderr.decode(errors="replace")[-300:])
    src, _pf = write("snapshot-set-names-latin1",
                     "SET NAMES latin1;\n" + snap_base)
    r = run(["--snapshot", str(src)])
    check("snapshot SET NAMES latin1 still refuses",
          r.returncode == 2
          and b"--default-character-set=utf8mb4" in r.stderr,
          r.stderr.decode(errors="replace")[-300:])

    # --- v20.3: latin1 trigger/view accented body ---
    # 0xE9 = latin1 e-acute in the definition body,
    # under the surrounding client=latin1 SET: passes
    # (named/skipped, body never emitted).
    trig_e9 = trig_sql.replace("SET @x=1",
                               "SET @x='caf\xe9'")
    src, _pf = write("snapshot-trigger-latin1-body-e9",
                     trig_e9.encode("latin1"))
    r = run(["--snapshot", str(src)])
    check("snapshot trigger latin1 body 0xE9 passes",
          r.returncode == 0 and b"trigger" in r.stdout
          and b"caf" not in r.stdout,
          r.stderr.decode(errors="replace")[-300:])
    view_e9 = view_sql.replace("SELECT `c` AS `c`",
                               "SELECT 'caf\xe9' AS `c`")
    src, _pf = write("snapshot-view-latin1-body-e9",
                     view_e9.encode("latin1"))
    r = run(["--snapshot", str(src)])
    check("snapshot view latin1 body 0xE9 passes",
          r.returncode == 0 and b"view" in r.stdout
          and b"caf" not in r.stdout,
          r.stderr.decode(errors="replace")[-300:])
    # plain (non-conditional) CREATE TRIGGER/VIEW
    plain_trig = (snap_base
        + "SET character_set_client = latin1;\n"
        + "DELIMITER ;;\n"
        + "CREATE TRIGGER `trg` BEFORE INSERT ON `t` "
          "FOR EACH ROW SET @x='caf\xe9';;\n"
        + "DELIMITER ;\n"
        + "SET character_set_client = utf8mb4;\n")
    src, _pf = write("snapshot-plain-trigger-latin1-e9",
                     plain_trig.encode("latin1"))
    r = run(["--snapshot", str(src)])
    check("snapshot plain CREATE TRIGGER latin1 "
          "body 0xE9 passes",
          r.returncode == 0 and b"trigger" in r.stdout,
          r.stderr.decode(errors="replace")[-300:])
    plain_view = (snap_base
        + "SET character_set_client = latin1;\n"
        + "CREATE VIEW `v` AS SELECT 'caf\xe9' "
          "AS `c` FROM `t`;\n"
        + "SET character_set_client = utf8mb4;\n")
    src, _pf = write("snapshot-plain-view-latin1-e9",
                     plain_view.encode("latin1"))
    r = run(["--snapshot", str(src)])
    check("snapshot plain CREATE VIEW latin1 "
          "body 0xE9 passes",
          r.returncode == 0 and b"view" in r.stdout,
          r.stderr.decode(errors="replace")[-300:])
    # tight: same bodies without client=latin1 refuse
    for nm, sql in (
            ("snapshot-trigger-e9-no-set",
             trig_e9.replace(
                 "SET character_set_client  = latin1",
                 "SET character_set_client  = utf8mb4")),
            ("snapshot-view-e9-no-set",
             view_e9.replace(
                 "SET character_set_client  = latin1",
                 "SET character_set_client  = utf8mb4")),
            ("snapshot-trigger-e9-results-only",
             trig_e9.replace(
                 "SET character_set_client  = latin1",
                 "SET character_set_client  = utf8mb4")),
            ("snapshot-plain-trigger-e9-no-set",
             plain_trig.replace(
                 "character_set_client = latin1",
                 "character_set_client = utf8mb4"))):
        src, _pf = write(nm, sql.encode("latin1"))
        r = run(["--snapshot", str(src)])
        check(nm + " refuses",
              r.returncode == 2
              and b"outside INSERT values" in r.stderr,
              r.stderr.decode(errors="replace")[-300:])
    # tight: CREATE TABLE raw latin1 while client
    # is latin1 still refuses (not a trigger/view)
    src, _pf = write(
        "snapshot-table-e9-client-latin1",
        (snap_base
         + "SET character_set_client = latin1;\n"
         + "CREATE TABLE `u` (`c` varchar(50) "
           "DEFAULT 'caf\xe9') ENGINE=InnoDB;\n"
         ).encode("latin1"))
    r = run(["--snapshot", str(src)])
    check("snapshot CREATE TABLE 0xE9 while client "
          "latin1 refuses",
          r.returncode == 2
          and b"outside INSERT values" in r.stderr,
          r.stderr.decode(errors="replace")[-300:])
    # tight: accented pending DEFINER fragment (not
    # the definition) still refuses
    src, _pf = write(
        "snapshot-definer-e9-client-latin1",
        trig_sql.replace("DEFINER=`root`@`localhost`",
                         "DEFINER=`ro\xe9t`@`localhost`")
        .encode("latin1"))
    r = run(["--snapshot", str(src)])
    check("snapshot DEFINER fragment 0xE9 refuses",
          r.returncode == 2
          and b"outside INSERT values" in r.stderr,
          r.stderr.decode(errors="replace")[-300:])
    # mask mode: trigger body still closed outright
    expect_refuse(
        "mask-trigger-latin1-body-e9",
        trig_e9.encode("latin1"),
        pol([("t", "c", "mask link=c")]))

    # --- v20.2: decoded hex search, text types ---
    vk_pol = pol([("t", "v", "mask exact"),
                  ("t", "k", "keep")])
    hex_head = ("USE `synthetic`;\n"
                "CREATE TABLE `t` (`v` varchar(50) "
                "COLLATE utf8mb4_general_ci DEFAULT '', "
                "`k` text) ENGINE=InnoDB;\n")
    expect_refuse(
        "kept-hex-latin1-text",
        hex_head + "INSERT INTO `t` VALUES "
        "('Renée Dupont', "
        "0x52656EE965204475706F6E74);\n", vk_pol,
        needle=b"leak")
    expect_refuse(
        "kept-hex-latin1-text-chunk",
        hex_head + "INSERT INTO `t` VALUES "
        "('Renée Dupont', "
        "0x52656EE965204475706F6E74);\n", vk_pol,
        needle=b"leak", extra=("--chunk", "7"))
    expect_refuse(
        "kept-hex-binary-charset-text",
        "USE `synthetic`;\nCREATE TABLE `t` "
        "(`v` varchar(50) COLLATE utf8mb4_general_ci "
        "DEFAULT '', `k` varchar(50) "
        "CHARACTER SET binary) ENGINE=InnoDB;\n"
        "INSERT INTO `t` VALUES ('Renée Dupont', "
        "0x52656EE965204475706F6E74);\n", vk_pol,
        needle=b"leak")
    null_pol = pol([("t", "v", "null"), ("t", "k", "keep")])
    expect_refuse(
        "null-varchar-hex-utf8",
        hex_head + "INSERT INTO `t` VALUES "
        "(0x52656EC3A965204475706F6E74, "
        "'Renée Dupont');\n", null_pol, needle=b"leak")
    expect_refuse(
        "null-varchar-hex-latin1",
        hex_head + "INSERT INTO `t` VALUES "
        "(0x52656EE965204475706F6E74, "
        "'Renée Dupont');\n", null_pol, needle=b"leak")
    expect_refuse(
        "null-binary-charset-varchar-hex",
        "USE `synthetic`;\nCREATE TABLE `t` "
        "(`v` varchar(50) CHARACTER SET binary "
        "DEFAULT '', `k` text) ENGINE=InnoDB;\n"
        "INSERT INTO `t` VALUES "
        "(0x52656EE965204475706F6E74, "
        "'Renée Dupont');\n", null_pol, needle=b"leak")

    # --- v20.2: raw latin1 outside INSERT values ---
    for nm, raw_sql in (
            ("raw-latin1-default",
             b"USE `synthetic`;\nCREATE TABLE `t` "
             b"(`c` varchar(50) COLLATE "
             b"utf8mb4_general_ci DEFAULT 'Ren\xe9e') "
             b"ENGINE=InnoDB;\n"
             b"INSERT INTO `t` VALUES ('x');\n"),
            ("raw-latin1-column-comment",
             b"USE `synthetic`;\nCREATE TABLE `t` "
             b"(`c` varchar(50) COLLATE "
             b"utf8mb4_general_ci DEFAULT '' "
             b"COMMENT 'Ren\xe9e') ENGINE=InnoDB;\n"
             b"INSERT INTO `t` VALUES ('Anna Example');\n"),
            ("raw-latin1-enum",
             b"USE `synthetic`;\nCREATE TABLE `t` "
             b"(`c` enum('Ren\xe9e','old') DEFAULT NULL) "
             b"ENGINE=InnoDB;\n"
             b"INSERT INTO `t` VALUES ('old');\n"),
            ("raw-latin1-table-comment",
             b"USE `synthetic`;\nCREATE TABLE `t` "
             b"(`c` varchar(50) COLLATE "
             b"utf8mb4_general_ci DEFAULT '') "
             b"ENGINE=InnoDB COMMENT='Ren\xe9e';\n"
             b"INSERT INTO `t` VALUES ('Anna Example');\n"),
            ("raw-latin1-sql-comment",
             b"-- Ren\xe9e\nUSE `synthetic`;\n"
             b"CREATE TABLE `t` (`c` varchar(50) COLLATE "
             b"utf8mb4_general_ci DEFAULT '') "
             b"ENGINE=InnoDB;\n"
             b"INSERT INTO `t` VALUES ('Anna Example');\n"),
            ("raw-latin1-sql-comment-insert",
             b"USE `synthetic`;\nCREATE TABLE `t` "
             b"(`c` varchar(50) COLLATE "
             b"utf8mb4_general_ci DEFAULT '') "
             b"ENGINE=InnoDB;\nINSERT INTO `t` VALUES "
             b"('Anna Example') /* Ren\xe9e */;\n")):
        expect_refuse(
            nm, raw_sql,
            pol([("t", "c", "mask link=c keep-meta")]),
            needle=b"outside INSERT values")
    expect_refuse(
        "raw-latin1-sql-comment-chunk",
        b"-- Ren\xe9e\nUSE `synthetic`;\n"
        b"CREATE TABLE `t` (`c` varchar(50) COLLATE "
        b"utf8mb4_general_ci DEFAULT '') ENGINE=InnoDB;\n"
        b"INSERT INTO `t` VALUES ('Anna Example');\n",
        pol([("t", "c", "mask link=c")]),
        needle=b"outside INSERT values",
        extra=("--chunk", "7"))

    # copy mode: round-trip only, charset not judged
    src, _pf = write("latin1-copy-swedish",
                     one_col("varchar(50) DEFAULT ''",
                             "'Anna Example'",
                             table_opts=latin1_opts))
    dst = OUT / "latin1-copy-swedish.out.sql"
    if dst.exists():
        dst.unlink()
    r = run(["--copy", str(src), str(dst)])
    check("latin1 swedish --copy passes identical",
          r.returncode == 0
          and dst.read_bytes() == src.read_bytes(),
          r.stderr.decode(errors="replace")[-200:])
    src, _pf = write("latin1-copy-general",
                     one_col("varchar(50) DEFAULT ''",
                             "'Anna Example'",
                             table_opts="DEFAULT CHARSET=latin1 "
                             "COLLATE=latin1_general_ci"))
    dst = OUT / "latin1-copy-general.out.sql"
    if dst.exists():
        dst.unlink()
    r = run(["--copy", str(src), str(dst)])
    # --copy/--check are lex/validate round-trip only and
    # never judge charset/collation (gbk copies too, as
    # before v20); the latin1 refusal is mask/values.
    check("latin1 general_ci --copy round-trips "
          "(charset not judged in copy mode)",
          r.returncode == 0
          and dst.read_bytes() == src.read_bytes()
          and b"UNMASKED" in r.stderr,
          r.stderr.decode(errors="replace")[-200:])

    # --- docs / version pins ---
    readme = (ROOT / "README.md").read_text()
    check("README lists gate20, DEFAULT rule, latin1, "
          "v20.3",
          "gate20.py" in readme
          and "only DEFAULT NULL and DEFAULT ''" in readme
          and "latin1_swedish_ci" in readme
          and "v20.3" in readme
          and "SET NAMES latin1" in readme
          and "--default-character-set=utf8mb4" in readme
          and "character_set_client" in readme)
    check("package.blood is 0.20.3",
          'version: "0.20.3"' in
          (ROOT / "package.blood").read_text())
    r = run(["--help"])
    check("help states DEFAULT + latin1 rules",
          b"only DEFAULT NULL and DEFAULT '' pass"
          in r.stderr
          and b"latin1_swedish_ci" in r.stderr
          and b"SET NAMES latin1" in r.stderr)

    passed = sum(1 for _, ok in results if ok)
    print(f"\ngate20: {passed}/{len(results)} checks passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
