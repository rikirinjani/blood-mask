#!/usr/bin/env python3
"""blood-mask v14 gate.

Synthetic only. JSON object member names are searched decoded
as well as string values (kept {"\\u0041nna":1} refuses a
masked Anna), including duplicate member names, nested
numeric/string arrays and valid escape pairs; each decoded
string is searched separately so a match cannot cross a JSON
value boundary, and scoped leak-ok allowances judge a decoded
member name and a value from another source independently.
Malformed JSON keeps the raw/canonical search (a raw copy
refuses) and, since v16, is also whole-text JSON-unescaped
and searched, as are a JSON scalar / bare escapes in text. A kept TEXT value that is a whole
valid JSON object/array gets the same decoded search as a
known JSON column: MariaDB longtext + CHECK json_valid is
the main server form, a MySQL JSON column's \\u form is
hand-made files only (server-decoded on dump). Invalid JSON
text keeps the raw result. Bloom filters are capped at
16 MiB per filter; 4M/8M distinct-phone stress numbers are
in README/REPORT (stress7.py phones 4 8), not rerun here.
"""
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent
FIX = ROOT / "fixtures14"
OUT = ROOT / "out14"
KEY = "synthetic-test-key-not-a-secret-0123456789"
NS = ("--namespace", "gate14")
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
    """JSON/text value -> SQL literal as a dump writes it."""
    return "'" + s.replace("\\", "\\\\").replace(
        "'", "\\'") + "'"


NAME = "`name` varchar(50) COLLATE utf8mb4_general_ci"
NAME_POL = [("t", "name", "mask link=name")]


def doc_sql(docdef, doc_text, name_val="Anna"):
    return ("USE `synthetic`;\n"
            f"CREATE TABLE `t` ({NAME}, `doc` {docdef}) "
            "ENGINE=InnoDB;\n"
            f"INSERT INTO `t` VALUES ({sqlstr(name_val)},"
            f"{sqlstr(doc_text)});\n")


def expect(name, sql, pol_text, refuse, extra=()):
    r, dst = mask(name, sql, pol_text, extra=extra,
                  sentinel=refuse)
    if refuse:
        ok = (r.returncode == 2
              and dst.read_bytes() == b"SENTINEL")
    else:
        ok = r.returncode == 0 and dst.exists()
    check(f"{name} {'refuses' if refuse else 'passes'}", ok,
          r.stderr.decode(errors="replace")[-400:])
    return r, dst


def main():
    if not (ROOT / "mask").exists():
        print("error: ./mask not built", file=sys.stderr)
        return 2
    FIX.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)

    doc_pol = pol(NAME_POL + [("t", "doc", "keep")])
    maria = "longtext CHECK (json_valid(`doc`))"

    # --- 1: member names, every kept-JSON form ---
    member = '{"\\u0041nna":1}'
    for label, docdef in [("json", "json"), ("maria", maria),
                          ("text", "text"),
                          ("varchar", "varchar(200)")]:
        expect(f"member-name-{label}",
               doc_sql(docdef, member), doc_pol, True)
        expect(f"member-name-{label}-chunk",
               doc_sql(docdef, member), doc_pol, True,
               extra=("--chunk", "7"))
    # duplicate member names, nested arrays, escape pairs
    expect("member-duplicate",
           doc_sql(maria, '{"\\u0041nna":1,"\\u0041nna":2}'),
           doc_pol, True)
    expect("nested-string-array",
           doc_sql("text", '{"a":[123,["\\u0041nna"]]}'),
           doc_pol, True)
    expect("nested-array-value",
           doc_sql(maria, '{"a":[[1,2],["x","\\u0041nna"]]}'),
           doc_pol, True)
    for label, doc in [
            ("escape-surrogate-pair",
             '{"t":"\\ud83d\\ude00Anna"}'),
            ("escape-quote", '{"t":"\\"Anna\\""}'),
            ("escape-backslash", '{"t":"\\\\Anna"}'),
            ("escape-slash", '{"t":"Anna\\/x"}'),
            ("escape-controls", '{"t":"\\b\\f\\tAnna"}'),
            ("escape-member-curly",
             '{"\\u201cAnna\\u201d":1}')]:
        expect(label, doc_sql("text", doc), doc_pol, True)
    # numeric originals in nested arrays (raw search)
    code_sql = ("USE `synthetic`;\nCREATE TABLE `t` "
                f"({NAME}, `code` varchar(50) COLLATE "
                "utf8mb4_general_ci, `doc` json) "
                "ENGINE=InnoDB;\nINSERT INTO `t` VALUES "
                "('Anna','{code}',{doc});\n")
    code_pol = pol(NAME_POL + [("t", "code", "mask link=code"),
                               ("t", "doc", "keep")])
    expect("nested-numeric-long",
           code_sql.format(code="12345678",
                           doc=sqlstr('{"a":[[123,12345678]]}')),
           code_pol, True)
    expect("nested-numeric-short",
           code_sql.format(code="1234",
                           doc=sqlstr('{"a":[1234]}')),
           code_pol, True)
    expect("nested-numeric-longer-word",
           code_sql.format(code="1234",
                           doc=sqlstr('{"a":[12345]}')),
           code_pol, False)

    # --- 2: no match across JSON value boundaries ---
    for label, doc in [
            ("cross-array", '["\\u0041nn","\\u0061"]'),
            ("cross-member-value", '{"\\u0041nn":"a"}'),
            ("cross-two-values",
             '{"a":"\\u0041nn","b":"a"}')]:
        expect(label, doc_sql("text", doc), doc_pol, False)
        expect(label + "-chunk", doc_sql("text", doc),
               doc_pol, False, extra=("--chunk", "7"))

    # --- 3: malformed JSON: raw search not suppressed ---
    expect("malformed-raw-refuses",
           doc_sql("text", '{"t":"Anna",}'), doc_pol, True)
    expect("malformed-maria-raw-refuses",
           doc_sql(maria, '{"t":"Anna",}'), doc_pol, True)
    # v16: malformed escaped member now refuses via the
    # whole-text unescape pass (was raw-only pass in v14)
    expect("malformed-escaped-raw-only",
           doc_sql("text", '{"\\u0041nna":1,}'), doc_pol,
           True)
    r_invalid, _d = expect(
        "invalid-text-not-json-pass",
        doc_sql("text", "{not json \\u0042Anna"), doc_pol,
        False)
    expect("invalid-text-not-json-pass-chunk",
           doc_sql("text", "{not json \\u0042Anna"), doc_pol,
           False, extra=("--chunk", "7"))

    # --- 4: kept TEXT JSON (main) vs MariaDB vs MySQL json ---
    jose_name = "José Example"
    jose_doc = '{"t":"Jos\\u00e9 Example"}'
    curly_doc = '{"t":"\\u201cAnna\\u201d"}'
    jose_sql = lambda docdef: (  # noqa: E731
        "USE `synthetic`;\nCREATE TABLE `t` "
        "(`name` varchar(50) COLLATE utf8mb4_bin, "
        f"`doc` {docdef}) ENGINE=InnoDB;\n"
        f"INSERT INTO `t` VALUES ({sqlstr(jose_name)},"
        f"{sqlstr(jose_doc)});\n")
    for label, docdef in [("text", "text"), ("maria", maria),
                          ("json", "json")]:
        expect(f"jose-{label}", jose_sql(docdef), doc_pol,
               True)
        expect(f"curly-{label}", doc_sql(docdef, curly_doc),
               doc_pol, True)
    expect("curly-text-chunk", doc_sql("text", curly_doc),
           doc_pol, True, extra=("--chunk", "7"))
    expect("jose-text-chunk", jose_sql("text"), doc_pol, True,
           extra=("--chunk", "7"))
    # leading whitespace, top-level array, INSERT SET, hex
    expect("text-leading-ws",
           doc_sql("text", "  " + curly_doc), doc_pol, True)
    expect("text-top-array",
           doc_sql("text", '["\\u201cAnna\\u201d"]'),
           doc_pol, True)
    set_sql = ("USE `synthetic`;\nCREATE TABLE `t` "
               f"({NAME}, `doc` text) ENGINE=InnoDB;\n"
               "INSERT INTO `t` SET `name`='Anna', "
               f"`doc`={sqlstr(curly_doc)};\n")
    expect("text-insert-set", set_sql, doc_pol, True)
    hex_doc = "X'" + curly_doc.encode().hex() + "'"
    hex_sql = ("USE `synthetic`;\nCREATE TABLE `t` "
               f"({NAME}, `doc` text) ENGINE=InnoDB;\n"
               f"INSERT INTO `t` VALUES ('Anna',{hex_doc});\n")
    expect("text-hex-json", hex_sql, doc_pol, True)
    # v16: scalar / bare escapes in text are whole-text
    # JSON-unescaped and searched (were raw-only passes in
    # v14); the kept_text receipt warning states the bound
    expect("text-scalar-bound",
           doc_sql("text", '"\\u201cAnna\\u201d"'),
           doc_pol, True)
    check("kept_text warning states JSON bound",
          b"warning kept_text=`synthetic`.`t`.`doc`"
          in r_invalid.stderr
          and b"valid JSON" in r_invalid.stderr
          and b"whole-text JSON-unescaped" in r_invalid.stderr
          and b"percent/HTML" in r_invalid.stderr,
          r_invalid.stderr.decode(errors="replace"))
    expect("text-bare-escape-bound",
           doc_sql("text", "\\u201cAnna\\u201d"), doc_pol,
           True)

    # --- 5: scoped leak-ok independence, member vs value ---
    scoped_sql = ("USE `synthetic`;\nCREATE TABLE `t` "
                  f"({NAME}, `code` varchar(50) COLLATE "
                  "utf8mb4_general_ci, `doc` {docdef}) "
                  "ENGINE=InnoDB;\nINSERT INTO `t` VALUES "
                  "('Anna','Exampleton',{doc});\n")

    def scoped(docdef, doc, allow):
        entries = NAME_POL + [("t", "code", "mask link=code"),
                              ("t", "doc", "keep " + allow)]
        return (scoped_sql.format(docdef=docdef,
                                  doc=sqlstr(doc)),
                pol(entries))

    allow_name = "leak-ok=`synthetic`.`t`.`name`"
    sql, p = scoped("text",
                    '{"\\u0041nna":"\\u0045xampleton"}',
                    allow_name)
    expect("scoped-member-ok-value-other", sql, p, True)
    sql, p = scoped("text",
                    '{"\\u0045xampleton":"\\u201cAnna\\u201d"}',
                    allow_name)
    expect("scoped-value-ok-member-other", sql, p, True)
    sql, p = scoped(maria,
                    '{"\\u0041nna":"\\u0045xampleton"}',
                    allow_name)
    expect("scoped-maria-member-ok-value-other", sql, p, True)
    sql, p = scoped("text", '{"\\u0041nna":1}', allow_name)
    expect("scoped-member-allowed", sql, p, False)
    sql, p = scoped("text", curly_doc, allow_name)
    expect("scoped-value-allowed", sql, p, False)
    sql, p = scoped("text",
                    '{"\\u0041nna":"\\u0045xampleton"}',
                    allow_name
                    + " leak-ok=`synthetic`.`t`.`code`")
    expect("scoped-both-allowed", sql, p, False)
    sql, p = scoped("text",
                    '{"\\u0041nna":"\\u0045xampleton"}',
                    allow_name)
    expect("scoped-member-ok-value-other-chunk", sql, p, True,
           extra=("--chunk", "7"))

    # --- 6: spill scale (30k distinct long originals) ---
    n = 30000
    spill_base = ("USE `synthetic`;\nCREATE TABLE `t` "
                  "(`email` varchar(100) COLLATE "
                  f"utf8mb4_general_ci, {NAME}, "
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
    sql = (spill_base + f"INSERT INTO `t` VALUES {rows},"
           "('last@example.test','Anna','Exampleton',"
           f"{sqlstr(member)});\n")
    r, dst = mask("spill-member-name", sql, spill_pol,
                  sentinel=True)
    (FIX / "spill-member-name.sql").unlink()
    check("spill member name refuses (30k)",
          r.returncode == 2
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace")[-400:])
    spill_scoped_pol = pol(
        [("t", "email", "mask link=email"),
         ("t", "name", "mask link=name"),
         ("t", "code", "mask link=code"),
         ("t", "doc", "keep " + allow_name)])
    sql = (spill_base + f"INSERT INTO `t` VALUES {rows},"
           "('last@example.test','Anna','Exampleton',"
           + sqlstr('{"\\u0041nna":"\\u0045xampleton"}')
           + ");\n")
    r, dst = mask("spill-scoped-other", sql,
                  spill_scoped_pol, sentinel=True)
    (FIX / "spill-scoped-other.sql").unlink()
    check("spill scoped member-ok value-other refuses (30k)",
          r.returncode == 2
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace")[-400:])

    # --- 7: Bloom cap + README ---
    r = run(["--help"])
    check("help states Bloom cap + JSON bound",
          b"Bloom adaptive capped at 16MiB per filter"
          in r.stderr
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
    check("README member names + cross-boundary + scoped",
          "member name" in readme
          and "cross" in readme
          and "independently" in readme)
    check("README MariaDB main, MySQL json hand-made only",
          "MariaDB" in readme and "hand-made" in readme)
    check("README malformed JSON raw bound",
          "malformed" in readme.lower())
    check("README Bloom cap + 4M/8M stress stated",
          "16 MiB" in readme and "4M" in readme
          and "8M" in readme and "untested" in readme)
    check("README gate14 listed",
          "python3 gate14.py" in readme)

    check("no work-dir leftovers",
          not list(OUT.glob("*.work"))
          and not list(FIX.glob("*.work")))

    passed = sum(1 for _, ok in results if ok)
    print(f"\ngate14: {passed}/{len(results)} checks passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
