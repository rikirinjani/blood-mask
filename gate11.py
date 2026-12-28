#!/usr/bin/env python3
"""blood-mask v11 gate (external review).

Synthetic only. Plain IN OUT refuses naming --copy/--mask
(an identical unmasked copy needs explicit --copy and warns);
the receipt lists every kept text column with a
whole-value-only warning (Alice from Alice Example passes,
receipted; the whole value refuses); null/fixed/marker
originals stay leak-searched with source_action= in the
refusal; keep leak-ok=`db`.`t`.`c` scopes the allowance to
one source column (other sources still refuse, in streaming,
--chunk, INSERT SET, decoded hex kept values, and at spill /
Bloom scale; a multi-source original is never scoped-
suppressed); README top what/how/can't and Delta v4 snapshot
descriptors match the binary.
"""
import os
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent
FIX = ROOT / "fixtures11"
OUT = ROOT / "out11"
KEY = "synthetic-test-key-not-a-secret-0123456789"
NS = ("--namespace", "gate11")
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


BASE = ("USE `synthetic`;\n"
        "CREATE TABLE `t` (`id` int, `name` varchar(50) "
        "COLLATE utf8mb4_general_ci, `born` date, "
        "`phone` bigint, `note` varchar(200), "
        "`city` varchar(50)) ENGINE=InnoDB;\n")


def row(note, name="Alice Example", born="1990-05-17",
        phone=81234567890):
    return (BASE + f"INSERT INTO `t` VALUES (1,'{name}',"
            f"'{born}',{phone},'{note}','Rosemont');\n")


def policy(note_action="keep"):
    return pol([("t", "id", "keep"),
                ("t", "name", "mask link=name"),
                ("t", "born", "null"),
                ("t", "phone", "fixed:800000000000"),
                ("t", "note", note_action),
                ("t", "city", "keep")])


SCOPED_BORN = "keep leak-ok=`synthetic`.`t`.`born`"


def hexlit(text):
    return "X'" + text.encode().hex() + "'"


def main():
    if not (ROOT / "mask").exists():
        print("error: ./mask not built", file=sys.stderr)
        return 2
    FIX.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)

    # --- 1: plain IN OUT refuses; --copy explicit + warns ---
    src, _pf = write("plain", row("hello"), policy())
    dst = OUT / "plain.out.sql"
    dst.write_bytes(b"SENTINEL")
    r = run([str(src), str(dst)])
    check("plain IN OUT refuses rc2 naming --copy/--mask, "
          "sentinel untouched",
          r.returncode == 2 and b"--copy" in r.stderr
          and b"--mask" in r.stderr
          and b"UNMASKED" in r.stderr
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace"))
    r = run(["--chunk", "7", str(src), str(dst)])
    check("plain --chunk IN OUT refuses too, sentinel intact",
          r.returncode == 2 and b"--copy" in r.stderr
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace"))
    r = run(["--copy", str(src), str(dst)])
    check("--copy identical + unmasked warning",
          r.returncode == 0
          and dst.read_bytes() == src.read_bytes()
          and b"UNMASKED copy" in r.stderr
          and b"no masking" in r.stderr,
          r.stderr.decode(errors="replace"))
    r = run(["--chunk", "7", "--copy", str(src), str(dst)])
    check("--chunk --copy identical + warning",
          r.returncode == 0
          and dst.read_bytes() == src.read_bytes()
          and b"UNMASKED copy" in r.stderr,
          r.stderr.decode(errors="replace"))
    r = run(["--help"])
    check("help: --copy, plain refusal, scoped leak-ok",
          b"--copy IN.sql OUT.sql" in r.stderr
          and b"plain IN.sql OUT.sql refuses" in r.stderr
          and b"leak-ok=`db`.`table`.`column`" in r.stderr,
          r.stderr.decode(errors="replace"))

    # --- 2: part-value passes, receipt warns per kept text ---
    r, dst = mask("alice-part", row("call Alice please"),
                  policy())
    err = r.stderr.decode(errors="replace")
    check("part of masked value (Alice) passes",
          r.returncode == 0 and b"Alice" in dst.read_bytes(),
          err)
    check("receipt lists every kept text column, whole-value "
          "warning (note+city, not id)",
          "warning kept_text=`synthetic`.`t`.`note` "
          "whole_value_leak_search_only" in err
          and "warning kept_text=`synthetic`.`t`.`city` "
          "whole_value_leak_search_only" in err
          and "kept_text=`synthetic`.`t`.`id`" not in err
          and "sources=mask+marker+null+fixed" in err, err)
    r, dst = mask("alice-whole",
                  row("call Alice Example please"), policy(),
                  sentinel=True)
    check("whole masked value in note refuses "
          "source_action=mask + sentinel",
          r.returncode == 2 and b"source_action=mask" in r.stderr
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace"))

    # --- 3: null/fixed originals searched, distinct error ---
    r, dst = mask("born-note", row("born 1990-05-17 ok"),
                  policy(), sentinel=True)
    check("nulled born in note refuses source_action=null, "
          "scoped suggestion",
          r.returncode == 2 and b"source_action=null" in r.stderr
          and b"leak-ok=`synthetic`.`t`.`born`" in r.stderr
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace"))
    r, dst = mask("phone-note", row("call 81234567890 ok"),
                  policy(), sentinel=True)
    check("fixed phone in note refuses source_action=fixed",
          r.returncode == 2
          and b"source_action=fixed" in r.stderr
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace"))

    # --- 4: scoped leak-ok ---
    r, dst = mask("scoped-born", row("born 1990-05-17 ok"),
                  policy(SCOPED_BORN))
    err = r.stderr.decode(errors="replace")
    check("scoped leak-ok=born allows born in note, receipted",
          r.returncode == 0
          and "leak_ok_scoped=`synthetic`.`t`.`born`" in err
          and b"1990-05-17" in dst.read_bytes()
          and b"NULL" in dst.read_bytes(), err)
    r, dst = mask("scoped-born-phone",
                  row("born 1990-05-17 call 81234567890"),
                  policy(SCOPED_BORN), sentinel=True)
    check("scoped born does not allow fixed phone",
          r.returncode == 2
          and b"`synthetic`.`t`.`phone`" in r.stderr
          and b"source_action=fixed" in r.stderr
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace"))
    r, dst = mask("scoped-unquoted", row("born 1990-05-17 ok"),
                  policy("keep leak-ok=synthetic.t.born"))
    check("scoped unquoted db.table.column spelling passes",
          r.returncode == 0,
          r.stderr.decode(errors="replace"))
    r, dst = mask("scoped-two",
                  row("born 1990-05-17 call 81234567890"),
                  policy(SCOPED_BORN +
                         " leak-ok=`synthetic`.`t`.`phone`"))
    check("two scoped sources allow both",
          r.returncode == 0,
          r.stderr.decode(errors="replace"))
    r, dst = mask("scoped-wrong", row("born 1990-05-17 ok"),
                  policy("keep leak-ok=`synthetic`.`t`.`name`"),
                  sentinel=True)
    check("scoped to name does not allow born",
          r.returncode == 2 and b"source_action=null" in r.stderr
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace"))
    r, dst = mask("bare-leakok",
                  row("born 1990-05-17 call 81234567890"),
                  policy("keep leak-ok"))
    err = r.stderr.decode(errors="replace")
    check("bare leak-ok still allows every source, receipted",
          r.returncode == 0 and "leak_ok=1" in err
          and "bare: every source" in err, err)
    for name, note_action, frag in [
            ("scoped-mixed", "keep leak-ok " +
             "leak-ok=`synthetic`.`t`.`born`", b"trailing"),
            ("scoped-dup", SCOPED_BORN +
             " leak-ok=`synthetic`.`t`.`born`", b"duplicate"),
            ("scoped-keep-src",
             "keep leak-ok=`synthetic`.`t`.`city`",
             b"not a mask/marker/null/fixed"),
            ("scoped-unknown",
             "keep leak-ok=`synthetic`.`t`.`nope`",
             b"not a mask/marker/null/fixed"),
            ("scoped-bad", "keep leak-ok=born",
             b"bad leak-ok=")]:
        r, dst = mask(name, row("hello"), policy(note_action),
                      sentinel=True)
        check(f"{name} refuses at policy parse + sentinel",
              r.returncode == 2 and frag in r.stderr
              and dst.read_bytes() == b"SENTINEL",
              r.stderr.decode(errors="replace"))
    bad = policy().replace("mask link=name",
                           "mask link=name "
                           "leak-ok=`synthetic`.`t`.`born`")
    r, dst = mask("scoped-on-mask", row("hello"), bad,
                  sentinel=True)
    check("scoped leak-ok on mask policy refuses",
          r.returncode == 2
          and b"only allowed with keep" in r.stderr
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace"))

    # chunk pipeline scoped both ways
    r, dst = mask("scoped-chunk", row("born 1990-05-17 ok"),
                  policy(SCOPED_BORN), extra=("--chunk", "7"))
    check("--chunk scoped born passes + kept_text warning",
          r.returncode == 0
          and b"warning kept_text=" in r.stderr,
          r.stderr.decode(errors="replace"))
    r, dst = mask("scoped-chunk-phone",
                  row("born 1990-05-17 call 81234567890"),
                  policy(SCOPED_BORN), extra=("--chunk", "7"),
                  sentinel=True)
    check("--chunk scoped born + phone refuses",
          r.returncode == 2
          and b"source_action=fixed" in r.stderr
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace"))

    # INSERT SET scoped
    set_sql = (BASE + "INSERT INTO `t` SET `id`=1,"
               "`name`='Alice Example',`born`='1990-05-17',"
               "`phone`=81234567890,"
               "`note`='born 1990-05-17 ok',"
               "`city`='Rosemont';\n")
    r, dst = mask("scoped-set", set_sql, policy(SCOPED_BORN))
    check("INSERT SET scoped born passes",
          r.returncode == 0,
          r.stderr.decode(errors="replace"))
    r, dst = mask("scoped-set-phone",
                  set_sql.replace("born 1990-05-17 ok",
                                  "call 81234567890"),
                  policy(SCOPED_BORN), sentinel=True)
    check("INSERT SET scoped born + phone refuses",
          r.returncode == 2
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace"))

    # decoded hex kept note scoped both ways
    hex_base = BASE + "INSERT INTO `t` VALUES (1," \
        "'Alice Example','1990-05-17',81234567890,"
    r, dst = mask("scoped-hex-born",
                  hex_base + hexlit("born 1990-05-17 ok") +
                  ",'Rosemont');\n", policy(SCOPED_BORN))
    check("decoded hex note scoped born passes",
          r.returncode == 0
          and b"decoded_kept_values=1" in r.stderr,
          r.stderr.decode(errors="replace"))
    r, dst = mask("scoped-hex-phone",
                  hex_base + hexlit("call 81234567890") +
                  ",'Rosemont');\n", policy(SCOPED_BORN),
                  sentinel=True)
    check("decoded hex note scoped born + phone refuses",
          r.returncode == 2
          and b"decoded kept value" in r.stderr
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace"))

    # multi-source original never scoped-suppressed:
    # name masked value == born date bytes
    r, dst = mask("scoped-multi",
                  row("born 1990-05-17 ok", name="1990-05-17"),
                  policy(SCOPED_BORN), sentinel=True)
    check("multi-source value (mask+null) not scoped-"
          "suppressed",
          r.returncode == 2
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace"))
    r, dst = mask("scoped-multi-chunk",
                  row("born 1990-05-17 ok", name="1990-05-17"),
                  policy(SCOPED_BORN), extra=("--chunk", "7"),
                  sentinel=True)
    check("--chunk multi-source not scoped-suppressed",
          r.returncode == 2
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace"))
    # short multi-source: Rose masked + Rose marker
    short_sql = ("USE `synthetic`;\nCREATE TABLE `t` "
                 "(`first_name` varchar(50) COLLATE "
                 "utf8mb4_general_ci, `tag` varchar(50), "
                 "`note` varchar(100)) ENGINE=InnoDB;\n"
                 "INSERT INTO `t` VALUES "
                 "('Rose','Rose','call Rose');\n")
    short_pol = pol([("t", "first_name", "mask link=first"),
                     ("t", "tag", "marker"),
                     ("t", "note",
                      "keep leak-ok="
                      "`synthetic`.`t`.`first_name`")])
    r, dst = mask("scoped-short-multi", short_sql, short_pol,
                  sentinel=True)
    check("short multi-source (mask+marker) not scoped-"
          "suppressed",
          r.returncode == 2
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace"))

    # --- scale: spilled long needles + scoped raw span ---
    n = 30000
    rows = ",".join(
        f"({i},'user{i}@example.test','1990-05-17',"
        f"81234567890,'born 1990-05-17 ref{i}','Rosemont')"
        for i in range(n))
    r, dst = mask("scoped-scale-long",
                  BASE + f"INSERT INTO `t` VALUES {rows};\n",
                  policy(SCOPED_BORN))
    check("scale 30k spilled long needles, scoped born passes",
          r.returncode == 0
          and b"leak_span_skips=" in r.stderr,
          r.stderr.decode(errors="replace")[-400:])
    rows = ",".join(
        f"({i},'user{i}@example.test','1990-05-17',"
        f"81234567890,'"
        + ("call 81234567890" if i == n - 1
           else f"born 1990-05-17 ref{i}")
        + "','Rosemont')" for i in range(n))
    r, dst = mask("scoped-scale-long-leak",
                  BASE + f"INSERT INTO `t` VALUES {rows};\n",
                  policy(SCOPED_BORN), sentinel=True)
    check("scale scoped born + one phone leak refuses",
          r.returncode == 2
          and b"source_action=fixed" in r.stderr
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace")[-400:])

    # scale: short-needle Bloom path + scoped
    n = 60000
    rows = ",".join(
        f"('{i:05d}','1990-05-17','born 1990-05-17')"
        for i in range(n))
    short_base = ("USE `synthetic`;\nCREATE TABLE `t` "
                  "(`code` varchar(50) COLLATE "
                  "utf8mb4_general_ci, `born` date, "
                  "`note` varchar(100)) ENGINE=InnoDB;\n")
    short_pol2 = pol([("t", "code", "mask link=code"),
                      ("t", "born", "null"),
                      ("t", "note", SCOPED_BORN)])
    r, dst = mask("scoped-scale-short",
                  short_base +
                  f"INSERT INTO `t` VALUES {rows};\n",
                  short_pol2)
    check("scale 60k short codes (Bloom), scoped born passes",
          r.returncode == 0,
          r.stderr.decode(errors="replace")[-400:])
    rows = ",".join(
        f"('{i:05d}','1990-05-17','"
        + ("call 00007 ok" if i == n - 1
           else "born 1990-05-17") + "')"
        for i in range(n))
    r, dst = mask("scoped-scale-short-leak",
                  short_base +
                  f"INSERT INTO `t` VALUES {rows};\n",
                  short_pol2, sentinel=True)
    check("scale scoped born + one short code leak refuses",
          r.returncode == 2
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace")[-400:])

    # --- snapshot v4 descriptors match README claims ---
    snap_sql = ("USE `synthetic`;\nCREATE TABLE `t` "
                "(`id` bigint NOT NULL AUTO_INCREMENT, "
                "`state` enum('a','b') DEFAULT 'a', "
                "`email` varchar(50) COLLATE "
                "utf8mb4_general_ci, PRIMARY KEY (`id`), "
                "UNIQUE KEY `uq_email` (`email`)) "
                "ENGINE=InnoDB;\n"
                "INSERT INTO `t` VALUES (1,'a','x@y.test');\n")
    src, _pf = write("snapshot-v4", snap_sql, "")
    r = run(["--snapshot", str(src)])
    out = r.stdout.decode(errors="replace")
    schema = [ln for ln in out.splitlines()
              if ln.startswith("!schema\t")]
    desc = ""
    if schema:
        cols = schema[0].split("\t")[3]
        desc = " ".join(
            bytes.fromhex(part.split(":", 1)[1]).decode()
            for part in cols.split(","))
        indexes = schema[0].split("\t")[6]
        idx = ";".join(bytes.fromhex(x).decode()
                       for x in indexes.split(";"))
    else:
        idx = ""
    extras = schema[0].split("\t")[7] if schema else ""
    check("snapshot Delta v4 stream + receipt + descriptors "
          "(members/default/auto_increment/indexes/extras)",
          r.returncode == 0
          and out.startswith("!blood-delta-stream\t4\t")
          and "\n!receipt\t4\tparser=blood-mask/9\t" in out
          and extras == "engine=innodb"
          and "members=2:sha256:" in desc
          and "default=string:sha256:" in desc
          and "auto_increment" in desc
          and idx.startswith("unique:")
          and "uq_email".encode().hex() in idx,
          out[:500] + " desc=" + desc + " idx=" + idx)

    check("no work-dir leftovers",
          not list(OUT.glob("*.work"))
          and not list(FIX.glob("*.work")))

    readme = (ROOT / "README.md").read_text()
    top = readme[:3000]
    check("README top what/how/can't + --copy + scoped",
          "## What" in top and "## How" in top
          and "## Can't" in top and "--copy" in top
          and "leak-ok=" in readme
          and "whole_value_leak_search_only" in readme)
    # v4 extras: CHECK presence token; --db-map renames
    chk_sql = ("USE `old`;\nCREATE TABLE `t` "
               "(`id` int PRIMARY KEY, `v` int, "
               "CHECK (`v` > 0));\n"
               "INSERT INTO `t` VALUES (1,7);\n")
    src, _pf = write("snapshot-v4-check", chk_sql, "")
    r = run(["--db-map", "old=new", "--snapshot", str(src)])
    out = r.stdout.decode(errors="replace")
    schema = [ln for ln in out.splitlines()
              if ln.startswith("!schema\t")]
    check("snapshot v4 CHECK extras + --db-map rename",
          r.returncode == 0 and schema
          and schema[0].split("\t")[1] == b"new".hex()
          and "check_constraints"
              in schema[0].split("\t")[7]
          and "budget=0" in r.stderr.decode(
              errors="replace"),
          out[:400] + r.stderr.decode(errors="replace")[-200:])
    check("README snapshot is Delta v4, no v2 stream claim",
          "Delta v4" in readme
          and "!blood-delta-stream<TAB>4" in readme
          and "!receipt<TAB>4" in readme
          and "Delta v2" not in readme
          and "blood-delta-stream<TAB>2" not in readme)

    # Delta v5 snapshot skips: view/trigger named via !skip,
    # utf8mb3 tables carry unsupported_charset, and a
    # mysqldump conditional PARTITION fragment is presence.
    # v20: the CHARSET=latin1 table below (implicit
    # latin1_swedish_ci) is modelled and no longer carries
    # unsupported_charset, so the count is 1, not 2.
    skip_sql = ("USE `shop`;\n"
                "CREATE TABLE `g` (`id` int PRIMARY KEY);\n"
                "INSERT INTO `g` VALUES (1);\n"
                "CREATE VIEW `v` AS SELECT `id` FROM `g`;\n"
                "DELIMITER ;;\n"
                "CREATE TRIGGER `trg` AFTER INSERT ON `g` "
                "FOR EACH ROW BEGIN SET @x = NEW.id; END ;;\n"
                "DELIMITER ;\n"
                "CREATE TABLE `tl` (`id` int PRIMARY KEY, "
                "`m` varchar(20)) DEFAULT CHARSET=latin1;\n"
                "INSERT INTO `tl` VALUES (1,'x');\n"
                "CREATE TABLE `t3` (`id` int PRIMARY KEY) "
                "DEFAULT CHARSET=utf8mb3;\n"
                "CREATE TABLE `tp` (`id` int PRIMARY KEY, "
                "`d` date) ENGINE=InnoDB "
                "DEFAULT CHARSET=utf8mb4\n"
                "/*!50100 PARTITION BY RANGE (YEAR(`d`)) "
                "(PARTITION p0 VALUES LESS THAN (2020)) */;\n")
    src, _pf = write("snapshot-v5-skip", skip_sql, "")
    r = run(["--snapshot", str(src)])
    out = r.stdout.decode(errors="replace")
    check("snapshot v5 view/trigger !skip + charset/"
          "partition presence",
          r.returncode == 0
          and "!skip\t73686f70\t76\tview\n" in out
          and "!skip\t73686f70\t747267\ttrigger\n" in out
          and out.count("unsupported_charset") == 1
          and ",partitioning" in out,
          out[:800] + r.stderr.decode(errors="replace")[-200:])
    src, _pf = write("values-v5-refuse", skip_sql, "")
    r = run(["--values", str(src)])
    check("values mode still refuses view/trigger (latin1_swedish modelled since v20)",
          r.returncode == 2 and r.stdout == b"",
          r.stderr.decode(errors="replace")[-200:])
    check("README snapshot-only skip wording",
          "!skip" in readme and "unsupported_charset" in readme
          and "snapshot-only" in readme)

    passed = sum(1 for _, ok in results if ok)
    print(f"\ngate11: {passed}/{len(results)} checks passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
