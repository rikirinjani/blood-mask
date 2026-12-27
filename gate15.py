#!/usr/bin/env python3
"""blood-mask v15 gate.

Synthetic only. A non-ASCII original stages its ASCII-only
JSON form (ensure-ascii \\uXXXX, surrogate pairs, \\/ variant)
in the decoded kept-value needle set, searched in the
SQL-decoded kept value and in every JSON-decoded string:
JSON-escaped copies inside nested JSON, JSON-lines,
truncated JSON and a log prefix refuse (output untouched),
plain, --chunk and at spill scale, while the same shapes
with a different name pass. Leak refusals say
hit=member_name for a decoded JSON member name
({"price":10} against a masked Price) and hit=value
otherwise ({"buyer":"Price"}), never the text itself.
Snapshot mode skips the real mysqldump/mariadb-dump
view/trigger surrounding lines (conditional DROP VIEW,
multi-line stand-in CREATE VIEW, saved/restore SET lines,
sql_mode, split CREATE/DEFINER/TRIGGER fragments), naming
each skipped object once with no body text in the stream;
unknown conditional fragments still refuse, and
mask/values modes still refuse the same dump.
"""
import json
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent
FIX = ROOT / "fixtures15"
OUT = ROOT / "out15"
KEY = "synthetic-test-key-not-a-secret-0123456789"
NS = ("--namespace", "gate15")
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


def sqlstr(s):
    return "'" + s.replace("\\", "\\\\").replace(
        "'", "\\'") + "'"


NAME_POL = [("t", "name", "mask link=name")]
DOC_POL = pol(NAME_POL + [("t", "doc", "keep")])


def doc_sql(doc_text, name_val="José Example",
            docdef="text", hex_doc=False):
    doc_lit = ("X'" + doc_text.encode().hex() + "'"
               if hex_doc else sqlstr(doc_text))
    return ("USE `synthetic`;\n"
            "CREATE TABLE `t` (`name` varchar(50) COLLATE "
            f"utf8mb4_bin, `doc` {docdef}) ENGINE=InnoDB;\n"
            f"INSERT INTO `t` VALUES ({sqlstr(name_val)},"
            f"{doc_lit});\n")


def expect(name, sql, pol_text, refuse, extra=(), hit=None,
           absent=()):
    r, dst = mask(name, sql, pol_text, extra=extra,
                  sentinel=refuse)
    if refuse:
        ok = (r.returncode == 2
              and dst.read_bytes() == b"SENTINEL")
    else:
        ok = r.returncode == 0 and dst.exists()
    if hit is not None:
        ok = ok and f"hit={hit}".encode() in r.stderr
    for a in absent:
        ok = ok and a.encode() not in r.stderr
    check(f"{name} {'refuses' if refuse else 'passes'}", ok,
          r.stderr.decode(errors="replace")[-400:])
    return r, dst


JOSE = "José Example"
INNER = '{"t":"Jos\\u00e9 Example"}'
SHAPES = [
    ("nested", json.dumps({"payload": INNER},
                          ensure_ascii=False,
                          separators=(",", ":"))),
    ("jsonl", '{"t":"x"}\n{"t":"Jos\\u00e9 Example"}'),
    ("truncated", '{"t":"Jos\\u00e9 Example","more":"abcdefg'),
    ("log-prefix", 'ERROR {"t":"Jos\\u00e9 Example"}'),
]


def main():
    if not (ROOT / "mask").exists():
        print("error: ./mask not built", file=sys.stderr)
        return 2
    FIX.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)

    # --- 1: four shapes, plain + --chunk, other passes ---
    for label, doc in SHAPES:
        for suffix, extra in [("", ()), ("-chunk",
                                         ("--chunk", "7"))]:
            expect(f"{label}{suffix}", doc_sql(doc), DOC_POL,
                   True, extra=extra, hit="value",
                   absent=(JOSE, "Jos\\u00e9"))
            expect(f"{label}-other{suffix}",
                   doc_sql(doc.replace("Example", "Other")),
                   DOC_POL, False, extra=extra)
        # hex-spelled kept value: raw output is hex, the
        # SQL-decoded whole value carries the escape
        expect(f"{label}-hex", doc_sql(doc, hex_doc=True),
               DOC_POL, True, hit="value", absent=(JOSE,))
    expect("nested-other-hex",
           doc_sql(SHAPES[0][1].replace("Example", "Other"),
                   hex_doc=True),
           DOC_POL, False)
    # MariaDB longtext + CHECK json_valid form (nested is a
    # valid outer document; the prefix shape is not)
    maria = "longtext CHECK (json_valid(`doc`))"
    expect("nested-maria", doc_sql(SHAPES[0][1], docdef=maria),
           DOC_POL, True, hit="value")
    expect("log-prefix-maria",
           doc_sql(SHAPES[3][1], docdef=maria), DOC_POL, True,
           hit="value")
    expect("nested-json-col",
           doc_sql(SHAPES[0][1], docdef="json"), DOC_POL, True,
           hit="value")

    # --- 2: hex case, surrogate pair, slash forms, trim ---
    expect("nested-uppercase-hex",
           doc_sql(SHAPES[0][1].replace("\\u00e9", "\\u00E9")),
           DOC_POL, True, hit="value")
    expect("jsonl-uppercase-hex",
           doc_sql(SHAPES[1][1].replace("\\u00e9", "\\u00E9")),
           DOC_POL, True, hit="value")
    emoji_inner = '{"t":"\\ud83d\\ude00 Example"}'
    emoji_doc = json.dumps({"payload": emoji_inner},
                           separators=(",", ":"))
    expect("nested-surrogate-pair",
           doc_sql(emoji_doc, name_val="😀 Example"),
           DOC_POL, True, hit="value", absent=("😀 Example",))
    expect("nested-surrogate-other",
           doc_sql(emoji_doc.replace("Example", "Other"),
                   name_val="😀 Example"),
           DOC_POL, False)
    slash_inner = '{"t":"Jos\\u00e9\\/Example"}'
    slash_doc = json.dumps({"payload": slash_inner},
                           separators=(",", ":"))
    expect("nested-slash-escaped",
           doc_sql(slash_doc, name_val="José/Example"),
           DOC_POL, True, hit="value")
    expect("nested-slash-plain",
           doc_sql(slash_doc.replace("\\/", "/"),
                   name_val="José/Example"),
           DOC_POL, True, hit="value")
    expect("nested-slash-other",
           doc_sql(slash_doc.replace("Example", "Other"),
                   name_val="José/Example"),
           DOC_POL, False)
    # trailing-space original: trimmed ASCII form refuses
    expect("nested-trimmed",
           doc_sql(SHAPES[0][1], name_val="José Example "),
           DOC_POL, True, hit="value")
    # scoped allowance: allowing the name source passes the
    # nested shape, allowing another source still refuses
    scoped_sql = (
        "USE `synthetic`;\nCREATE TABLE `t` "
        "(`name` varchar(50) COLLATE utf8mb4_bin, "
        "`code` varchar(50) COLLATE utf8mb4_general_ci, "
        "`doc` text) ENGINE=InnoDB;\n"
        f"INSERT INTO `t` VALUES ({sqlstr(JOSE)},"
        f"'Exampleton',{sqlstr(SHAPES[0][1])});\n")

    def scoped_pol(allow):
        return pol(NAME_POL + [("t", "code", "mask link=code"),
                               ("t", "doc", "keep " + allow)])

    expect("nested-scoped-name-ok", scoped_sql,
           scoped_pol("leak-ok=`synthetic`.`t`.`name`"), False)
    expect("nested-scoped-code-ok", scoped_sql,
           scoped_pol("leak-ok=`synthetic`.`t`.`code`"), True,
           hit="value")

    # --- 3: hit=member_name vs hit=value (Price) ---
    for label, doc, hit in [
            ("member", '{"price":10}', "member_name"),
            ("value", '{"buyer":"Price"}', "value"),
            ("member-escaped", '{"\\u0050rice":10}',
             "member_name"),
            ("value-escaped", '{"buyer":"\\u0050rice"}',
             "value"),
            ("member-nested-obj", '{"a":{"price":10}}',
             "member_name"),
            ("value-array", '["Price"]', "value")]:
        for suffix, extra in [("", ()), ("-chunk",
                                         ("--chunk", "7"))]:
            expect(f"price-{label}{suffix}",
                   doc_sql(doc, name_val="Price"), DOC_POL,
                   True, extra=extra, hit=hit,
                   absent=("Price", "price"))
        expect(f"price-{label}-hex",
               doc_sql(doc, name_val="Price", hex_doc=True),
               DOC_POL, True, hit=hit, absent=("Price",))
    for label, docdef in [("maria", maria), ("json", "json"),
                          ("varchar", "varchar(200)")]:
        expect(f"price-member-{label}",
               doc_sql('{"price":10}', name_val="Price",
                       docdef=docdef),
               DOC_POL, True, hit="member_name",
               absent=("Price", "price"))
    expect("price-member-other-name",
           doc_sql('{"price":10}', name_val="Othername"),
           DOC_POL, False)
    expect("price-value-other-name",
           doc_sql('{"buyer":"Price"}', name_val="Othername"),
           DOC_POL, False)
    expect("price-member-scoped-ok",
           doc_sql('{"price":10}', name_val="Price"),
           pol(NAME_POL + [("t", "doc",
                            "keep leak-ok="
                            "`synthetic`.`t`.`name`")]),
           False)
    # plain kept text hit is a value hit, never the text
    expect("rose-note-hit-value",
           doc_sql("call Rose", name_val="Rose"), DOC_POL,
           True, hit="value", absent=("Rose",))

    # --- 4: spill scale, long needles (30k distinct) ---
    n = 30000
    spill_base = ("USE `synthetic`;\nCREATE TABLE `t` "
                  "(`email` varchar(100) COLLATE "
                  "utf8mb4_general_ci, "
                  "`name` varchar(50) COLLATE utf8mb4_bin, "
                  "`code` varchar(50) COLLATE "
                  "utf8mb4_general_ci, `doc` text) "
                  "ENGINE=InnoDB;\n")
    rows = ",".join(
        f"('user{i}@example.test','Name {i} Example',"
        f"'Code{i}Example','{{}}')" for i in range(n))
    spill_pol = pol([("t", "email", "mask link=email"),
                     ("t", "name", "mask link=name"),
                     ("t", "code", "mask link=code"),
                     ("t", "doc", "keep")])

    def spill(name, last_name, doc, refuse, hit=None):
        sql = (spill_base + f"INSERT INTO `t` VALUES {rows},"
               f"('last@example.test',{sqlstr(last_name)},"
               f"'Exampleton',{sqlstr(doc)});\n")
        r, dst = mask(name, sql, spill_pol, sentinel=refuse)
        (FIX / (name + ".sql")).unlink()
        if refuse:
            ok = (r.returncode == 2
                  and dst.read_bytes() == b"SENTINEL")
        else:
            ok = r.returncode == 0 and dst.exists()
            if dst.exists():
                dst.unlink()
        if hit is not None:
            ok = ok and f"hit={hit}".encode() in r.stderr
        check(f"{name} {'refuses' if refuse else 'passes'} "
              f"(spill 30k)", ok,
              r.stderr.decode(errors="replace")[-400:])

    for label, doc in SHAPES:
        spill(f"spill-{label}", JOSE, doc, True, hit="value")
    spill("spill-nested-other", JOSE,
          SHAPES[0][1].replace("Example", "Other"), False)
    spill("spill-price-member", "Price", '{"price":10}',
          True, hit="member_name")
    spill("spill-price-value", "Price", '{"buyer":"Price"}',
          True, hit="value")

    # --- 5: spill scale, short needles past the Bloom
    # threshold (120k distinct 5-char codes + Price key) ---
    n2 = 120000
    rows2 = ",".join(
        f"('{i:05d}','Price','{{}}')" for i in range(n2))
    bloom_base = ("USE `synthetic`;\nCREATE TABLE `t` "
                  "(`code` varchar(50) COLLATE "
                  "utf8mb4_general_ci, "
                  "`name` varchar(50) COLLATE "
                  "utf8mb4_general_ci, `doc` text) "
                  "ENGINE=InnoDB;\n")
    bloom_pol = pol([("t", "code", "mask link=code"),
                     ("t", "name", "mask link=name"),
                     ("t", "doc", "keep")])
    sql = (bloom_base + f"INSERT INTO `t` VALUES {rows2},"
           "('99999','Price','{\"price\":10}');\n")
    r, dst = mask("spill-bloom-price-member", sql, bloom_pol,
                  sentinel=True)
    (FIX / "spill-bloom-price-member.sql").unlink()
    check("spill bloom short Price member refuses (120k)",
          r.returncode == 2
          and dst.read_bytes() == b"SENTINEL"
          and b"hit=member_name" in r.stderr
          and b"Price" not in r.stderr
          and b"price" not in r.stderr,
          r.stderr.decode(errors="replace")[-400:])

    # --- 6: snapshot real view/trigger surroundings ---
    def snap(name, sql, extra=()):
        src = FIX / (name + ".sql")
        src.write_text(sql)
        return run(["--snapshot"] + list(extra) + [str(src)])

    def skip_lines(out):
        return [l for l in out.decode().splitlines()
                if l.startswith("!skip\t")]

    def hx(s):
        return s.encode().hex()

    real_dump = r"""USE `shop`;
CREATE TABLE `g` (`id` int PRIMARY KEY, `v` varchar(20));
INSERT INTO `g` VALUES (1,'one');
/*!50001 DROP VIEW IF EXISTS `v`*/;
/*!50001 CREATE VIEW `v` AS SELECT
 1 AS `id`*/;
DELIMITER ;;
/*!50003 SET @saved_cs_client = @@character_set_client */ ;;
/*!50003 SET character_set_client = utf8mb4 */ ;;
/*!50003 SET @saved_cs_results = @@character_set_results */ ;;
/*!50003 SET character_set_results = utf8mb4 */ ;;
/*!50003 SET @saved_col_connection = @@collation_connection */ ;;
/*!50003 SET collation_connection = utf8mb4_general_ci */ ;;
/*!50003 SET @saved_sql_mode = @@sql_mode */ ;;
/*!50003 SET sql_mode = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION' */ ;;
/*!50003 CREATE*/ /*!50017 DEFINER=`root`@`localhost`*/ /*!50003 TRIGGER `trg` BEFORE INSERT ON `g` FOR EACH ROW BEGIN SET @x = NEW.id; END */;;
/*!50003 SET sql_mode = @saved_sql_mode */ ;;
/*!50003 SET character_set_client = @saved_cs_client */ ;;
/*!50003 SET character_set_results = @saved_cs_results */ ;;
/*!50003 SET collation_connection = @saved_col_connection */ ;;
DELIMITER ;
CREATE TABLE `h` (`id` int PRIMARY KEY, `v` varchar(20));
INSERT INTO `h` VALUES (2,'a\\b');
/*!50001 DROP VIEW IF EXISTS `v`*/;
/*!50001 SET @saved_cs_results = @@character_set_results */;
/*!50001 SET @saved_col_connection = @@collation_connection */;
/*!50001 SET character_set_results = utf8mb4 */;
/*!50001 SET collation_connection = utf8mb4_0900_ai_ci */;
/*!50001 CREATE ALGORITHM=UNDEFINED */
/*!50013 DEFINER=`root`@`localhost` SQL SECURITY DEFINER */
/*!50001 VIEW `v` AS select `g`.`id` AS `id`,`g`.`v` AS `v` from `g` */;
/*!50001 SET character_set_results = @saved_cs_results */;
/*!50001 SET collation_connection = @saved_col_connection */;
"""
    r = snap("snap-real", real_dump)
    skips = skip_lines(r.stdout)
    check("snapshot real view+trigger surroundings pass",
          r.returncode == 0,
          r.stderr.decode(errors="replace")[-400:])
    check("snapshot view+trigger named once each",
          skips == [f"!skip\t{hx('shop')}\t{hx('v')}\tview",
                    f"!skip\t{hx('shop')}\t{hx('trg')}"
                    "\ttrigger"],
          repr(skips))
    check("snapshot no view/trigger body text",
          b"NEW.id" not in r.stdout
          and b"root" not in r.stdout
          and b"ONLY_FULL_GROUP_BY" not in r.stdout
          and hx("select").encode() not in r.stdout)
    check("snapshot following a\\b value read right",
          f"{hx('shop')}\t{hx('h')}\t{hx('v')}\t0\tstring\t"
          f"{hx(chr(97) + chr(92) + 'b')}".encode()
          in r.stdout)
    check("snapshot tables g+h counted",
          f"rows={hx('shop')}.{hx('g')}:1,"
          f"{hx('shop')}.{hx('h')}:1".encode() in r.stdout)
    # mask/values still refuse the same dump
    src = FIX / "snap-real.sql"
    r = run(["--values", str(src)])
    check("values still refuses real view/trigger dump",
          r.returncode == 2 and r.stdout == b"")
    pf = FIX / "snap-real.policy"
    pf.write_text("`shop`.`g`.`id` keep\n`shop`.`g`.`v` keep\n"
                  "`shop`.`h`.`id` keep\n`shop`.`h`.`v` keep\n")
    dst = OUT / "snap-real.out.sql"
    dst.write_bytes(b"SENTINEL")
    r = run(list(NS) + ["--mask", str(pf), str(src), str(dst)])
    check("mask still refuses real view/trigger dump",
          r.returncode == 2
          and dst.read_bytes() == b"SENTINEL")
    # plain SET spellings of the surrounding lines too
    plain_set = ("USE `shop`;\n"
                 "CREATE TABLE `g` (`id` int);\n"
                 "SET @saved_cs_results = "
                 "@@character_set_results;\n"
                 "SET character_set_results = utf8mb4;\n"
                 "SET @saved_sql_mode = @@sql_mode;\n"
                 "SET sql_mode = 'STRICT_TRANS_TABLES';\n"
                 "/*!50003 CREATE*/ /*!50017 "
                 "DEFINER=`root`@`localhost`*/ /*!50003 "
                 "TRIGGER `trg` BEFORE INSERT ON `g` "
                 "FOR EACH ROW SET @x = NEW.id */;\n"
                 "SET sql_mode = @saved_sql_mode;\n"
                 "SET character_set_results = "
                 "@saved_cs_results;\n"
                 "INSERT INTO `g` VALUES (1);\n")
    r = snap("snap-plain-set", plain_set)
    check("snapshot plain SET sql_mode surroundings pass",
          r.returncode == 0
          and len(skip_lines(r.stdout)) == 1,
          r.stderr.decode(errors="replace")[-400:])
    # split trigger without DELIMITER, single semicolon
    nod = ("USE `shop`;\nCREATE TABLE `g` (`id` int);\n"
           "/*!50003 CREATE*/ /*!50017 "
           "DEFINER=`root`@`localhost`*/ /*!50003 TRIGGER "
           "`trg` AFTER UPDATE ON `g` FOR EACH ROW "
           "SET @x = NEW.id */;\n"
           "INSERT INTO `g` VALUES (1);\n")
    r = snap("snap-trigger-nodelim", nod)
    check("snapshot split trigger no DELIMITER passes",
          r.returncode == 0
          and skip_lines(r.stdout) ==
          [f"!skip\t{hx('shop')}\t{hx('trg')}\ttrigger"],
          r.stderr.decode(errors="replace")[-400:])
    # single-fragment final view + plain view duplicate dedup,
    # view/trigger same name both emit, qualified view db
    dup = ("USE `shop`;\nCREATE TABLE `g` (`id` int);\n"
           "CREATE VIEW `v` AS SELECT `id` FROM `g`;\n"
           "/*!50001 CREATE ALGORITHM=UNDEFINED "
           "DEFINER=`root`@`localhost` SQL SECURITY DEFINER "
           "VIEW `v` AS select `g`.`id` AS `id` from `g` */;\n"
           "CREATE TRIGGER `v` BEFORE DELETE ON `g` "
           "FOR EACH ROW SET @x = OLD.id;\n"
           "/*!50001 CREATE OR REPLACE VIEW `other`.`w` AS "
           "SELECT 1 AS `id` */;\n")
    r = snap("snap-dedup", dup)
    check("snapshot skip dedup + same-name view/trigger",
          r.returncode == 0
          and skip_lines(r.stdout) ==
          [f"!skip\t{hx('shop')}\t{hx('v')}\tview",
           f"!skip\t{hx('shop')}\t{hx('v')}\ttrigger",
           f"!skip\t{hx('other')}\t{hx('w')}\tview"],
          repr(skip_lines(r.stdout)) + " " +
          r.stderr.decode(errors="replace")[-300:])
    # unknown / malformed conditional fragments refuse,
    # stdout empty
    base = ("USE `shop`;\nCREATE TABLE `g` (`id` int);\n"
            "INSERT INTO `g` VALUES (1);\n")
    unknowns = {
        "grant": "/*!50001 GRANT SELECT ON `g` TO `u` */;\n",
        "procedure": "/*!50003 CREATE PROCEDURE `p`() "
                     "SELECT 1 */;\n",
        "saved-evil": "/*!50001 SET @saved_evil = "
                      "@@character_set_results */;\n",
        "charset-gbk": "/*!50001 SET character_set_results "
                       "= gbk */;\n",
        "sql-mode-nbe": "/*!50003 SET sql_mode = "
                        "'NO_BACKSLASH_ESCAPES' */;\n",
        "sql-mode-ansi": "SET sql_mode = 'ANSI_QUOTES';\n",
        "lone-create": "/*!50003 CREATE*/;\n",
        "lone-definer": "/*!50017 DEFINER=`root`@"
                        "`localhost`*/;\n",
        "trigger-garbage": "/*!50003 TRIGGER `trg` "
                           "WHENEVER */;\n",
        "drop-view-extra": "/*!50001 DROP VIEW IF EXISTS "
                           "`v`, `w` */;\n",
        "view-no-as": "/*!50001 VIEW `v` `g` */;\n",
        "set-arbitrary": "/*!40101 SET @x = 1 */;\n",
    }
    for label, frag in unknowns.items():
        r = snap(f"snap-unknown-{label}", base + frag)
        check(f"snapshot unknown {label} refuses",
              r.returncode == 2 and r.stdout == b"",
              r.stderr.decode(errors="replace")[-300:])

    # --- 7: help + README ---

    r = run(["--help"])
    check("help states ASCII JSON needle + hit kind",
          b"ASCII-only JSON-escaped" in r.stderr
          and b"hit=member_name" in r.stderr
          and b"valid JSON object/array" in r.stderr,
          r.stderr.decode(errors="replace")[-400:])
    readme = (ROOT / "README.md").read_text()
    check("README production warning at top",
          "NOT PRODUCTION-SAFE" in readme[:600]
          and "synthetic dumps" in readme[:600])
    check("README no round history / reviewer names",
          not re.search(r"\b(D\157ts|D\165et)\b", readme)
          and not re.search(r"\b[Rr]ound \d", readme)
          and not re.search(r"\bseq \d", readme))
    check("README ASCII needle four shapes + other passes",
          "ASCII-only" in readme and "nested" in readme
          and "JSON document per line" in readme
          and "truncated" in readme
          and "log prefix" in readme
          and "José Other" in readme)
    check("README hit member_name vs value, never text",
          "hit=member_name" in readme
          and "hit=value" in readme
          and "never the value itself" in readme)
    check("README snapshot surrounding lines + dedup",
          "stand-in" in readme
          and "@saved_sql_mode" in readme
          and "named once" in readme
          and "NO_BACKSLASH_ESCAPES" in readme)
    check("README 8M four-column measurement distinct",
          "756,690,159" in readme
          and "6,941,896,043" in readme
          and "7,019,926,631" in readme
          and "57.4 MiB" in readme
          and "distinct-phone" in readme
          and "1.4M rows" in readme)
    check("README gate15 listed",
          "python3 gate15.py" in readme)

    check("no work-dir leftovers",
          not list(OUT.glob("*.work"))
          and not list(FIX.glob("*.work")))

    passed = sum(1 for _, ok in results if ok)
    print(f"\ngate15: {passed}/{len(results)} checks passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
