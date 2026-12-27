#!/usr/bin/env python3
"""blood-mask v16 gate.

Synthetic only. A short original (Anna, and accented Jose)
after a JSON \\n/\\r/\\t escape in kept text that is not a
whole valid JSON document -- log prefix, JSON-lines,
truncated JSON, JSON-in-JSON, form data, payload={...},
BOM prefix -- refuses (output untouched), plain and
--chunk, while the same shapes with a different name pass:
the SQL-decoded kept value is whole-text JSON-unescaped
(up to 3 passes) and searched when it was not decoded as
a valid JSON document, and a decoded JSON string carrying
JSON text gets the same passes. A valid JSON document
keeps level-aware decoding (a literal escaped backslash-n
inside it passes); C:\\nanna as plain kept text
false-refuses (safe side); percent encodings stay
undecoded. Scoped leak-ok independence and
hit=member_name|value reporting are intact. JSON validity
is iterative: valid nesting at depth 99/100/101/500 is
decoded and searched the same way, depth over 100 is
receipted json_depth_over_limit (never counted for
malformed JSON, which still refuses via the whole-text
passes), and a masked JSON column accepts a valid
depth-500 document while malformed JSON refuses.
"""
import json
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent
FIX = ROOT / "fixtures16"
OUT = ROOT / "out16"
KEY = "synthetic-test-key-not-a-secret-0123456789"
NS = ("--namespace", "gate16")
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


def doc_sql(doc_text, name_val="Anna", docdef="text",
            hex_doc=False):
    doc_lit = ("X'" + doc_text.encode().hex() + "'"
               if hex_doc else sqlstr(doc_text))
    return ("USE `synthetic`;\n"
            "CREATE TABLE `t` (`name` varchar(50) COLLATE "
            f"utf8mb4_bin, `doc` {docdef}) ENGINE=InnoDB;\n"
            f"INSERT INTO `t` VALUES ({sqlstr(name_val)},"
            f"{doc_lit});\n")


def expect(name, sql, pol_text, refuse, extra=(), hit=None,
           absent=(), depth_warn=None):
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
    if depth_warn is not None:
        ok = ok and ((b"json_depth_over_limit=" in r.stderr)
                     == depth_warn)
    check(f"{name} {'refuses' if refuse else 'passes'}", ok,
          r.stderr.decode(errors="replace")[-400:])
    return r, dst


def shape(label, esc, name):
    inner = '{"body":"Hello,' + esc + name + '"}'
    if label == "log":
        return "app.ERROR: mail failed " + inner
    if label == "jsonl":
        return '{"t":"x"}\n' + inner
    if label == "truncated":
        return ('{"body":"Hello,' + esc + name +
                '","more":"abcdefg')
    if label == "nested":
        return json.dumps({"payload": inner},
                          ensure_ascii=False,
                          separators=(",", ":"))
    if label == "form":
        return "body=Hello," + esc + name + "&x=1"
    raise AssertionError(label)


SHAPES = ["log", "jsonl", "truncated", "nested", "form"]
MODES = [("", ()), ("-chunk", ("--chunk", "7"))]


def main():
    if not (ROOT / "mask").exists():
        print("error: ./mask not built", file=sys.stderr)
        return 2
    FIX.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)

    # --- 1: Anna after \n/\r/\t in every non-document
    # shape, plain + --chunk; other name passes ---
    for esc_label, esc in [("n", "\\n"), ("r", "\\r"),
                           ("t", "\\t")]:
        for label in SHAPES:
            for suffix, extra in MODES:
                expect(f"anna-{esc_label}-{label}{suffix}",
                       doc_sql(shape(label, esc, "Anna")),
                       DOC_POL, True, extra=extra,
                       hit="value", absent=("Anna",))
                expect(f"anna-{esc_label}-{label}-other"
                       f"{suffix}",
                       doc_sql(shape(label, esc, "Beth")),
                       DOC_POL, False, extra=extra)

    # --- 2: accented short name, same shapes ---
    for label in SHAPES:
        for suffix, extra in MODES:
            expect(f"jose-{label}{suffix}",
                   doc_sql(shape(label, "\\n", "José"),
                           name_val="José"),
                   DOC_POL, True, extra=extra, hit="value",
                   absent=("José",))
            expect(f"jose-{label}-other{suffix}",
                   doc_sql(shape(label, "\\n", "María"),
                           name_val="José"),
                   DOC_POL, False, extra=extra)

    # --- 3: payload=, BOM, hex-spelled, server JSON forms,
    # INSERT SET ---
    for label, doc in [
            ("payload", 'payload={"body":"Hello,\\nAnna"}'),
            ("bom", '\ufeff{"body":"Hello,\\nAnna"}')]:
        for suffix, extra in MODES:
            expect(f"{label}{suffix}", doc_sql(doc), DOC_POL,
                   True, extra=extra, hit="value",
                   absent=("Anna",))
            expect(f"{label}-other{suffix}",
                   doc_sql(doc.replace("Anna", "Beth")),
                   DOC_POL, False, extra=extra)
    expect("log-hex",
           doc_sql(shape("log", "\\n", "Anna"), hex_doc=True),
           DOC_POL, True, hit="value", absent=("Anna",))
    expect("nested-hex",
           doc_sql(shape("nested", "\\n", "Anna"),
                   hex_doc=True),
           DOC_POL, True, hit="value", absent=("Anna",))
    triple = json.dumps(
        {"a": json.dumps(
            {"payload": '{"body":"Hello,\\nAnna"}'})},
        separators=(",", ":"))
    expect("triple-nested", doc_sql(triple), DOC_POL, True,
           hit="value", absent=("Anna",))
    expect("triple-nested-chunk", doc_sql(triple), DOC_POL,
           True, extra=("--chunk", "7"), hit="value")
    expect("triple-nested-other",
           doc_sql(triple.replace("Anna", "Beth")), DOC_POL,
           False)
    maria = "longtext CHECK (json_valid(`doc`))"
    expect("log-maria",
           doc_sql(shape("log", "\\n", "Anna"), docdef=maria),
           DOC_POL, True, hit="value")
    expect("nested-json-col",
           doc_sql(shape("nested", "\\n", "Anna"),
                   docdef="json"),
           DOC_POL, True, hit="value")
    set_sql = ("USE `synthetic`;\nCREATE TABLE `t` "
               "(`name` varchar(50) COLLATE utf8mb4_bin, "
               "`doc` text) ENGINE=InnoDB;\n"
               "INSERT INTO `t` SET `name`='Anna', `doc`="
               + sqlstr(shape("log", "\\n", "Anna")) + ";\n")
    expect("log-insert-set", set_sql, DOC_POL, True,
           hit="value")
    expect("log-insert-set-chunk", set_sql, DOC_POL, True,
           extra=("--chunk", "7"), hit="value")

    # --- 4: level-aware must-passes + stated bounds ---
    # literal escaped backslash-n inside valid JSON passes
    for suffix, extra in MODES:
        expect(f"valid-lit-backslash-n{suffix}",
               doc_sql('{"t":"\\\\nAnna"}'), DOC_POL, False,
               extra=extra)
        expect(f"valid-escaped-n{suffix}",
               doc_sql('{"t":"\\nAnna"}'), DOC_POL, True,
               extra=extra, hit="value")
    # plain-text C:\nanna false-refuses (safe side, README)
    expect("plain-path-false-refuse",
           doc_sql("C:\\nanna"), DOC_POL, True, hit="value")
    expect("plain-path-other",
           doc_sql("C:\\nbeth"), DOC_POL, False)
    # percent encoding is still not decoded (stated bound)
    expect("percent-bound",
           doc_sql("body=Hello%2C%0AAnna&x=1"), DOC_POL,
           False)
    # no match across JSON value boundaries; \u0042Anna is
    # the longer word BAnna; Annabelle is a longer word
    expect("cross-boundary",
           doc_sql('["\\u0041nn","\\u0061"]'), DOC_POL, False)
    expect("cross-boundary-chunk",
           doc_sql('["\\u0041nn","\\u0061"]'), DOC_POL, False,
           extra=("--chunk", "7"))
    expect("invalid-u0042-longer-word",
           doc_sql("{not json \\u0042Anna"), DOC_POL, False)
    expect("log-longer-word",
           doc_sql(shape("log", "\\n", "Annabelle")),
           DOC_POL, False)
    # malformed / scalar / bare escapes now refuse
    expect("malformed-escaped-member",
           doc_sql('{"\\u0041nna":1,}'), DOC_POL, True,
           hit="value")
    expect("scalar-escaped",
           doc_sql('"\\u201cAnna\\u201d"'), DOC_POL, True,
           hit="value")
    expect("bare-escaped",
           doc_sql("\\u201cAnna\\u201d"), DOC_POL, True,
           hit="value")

    # --- 5: scoped leak-ok independence (whole-text entry
    # judges each source; allowing one never allows other)
    scoped_sql = (
        "USE `synthetic`;\nCREATE TABLE `t` "
        "(`name` varchar(50) COLLATE utf8mb4_bin, "
        "`code` varchar(50) COLLATE utf8mb4_bin, "
        "`doc` text) ENGINE=InnoDB;\n"
        "INSERT INTO `t` VALUES ('Anna','Exampleton',"
        + sqlstr('ERROR {"body":"Hello,\\nAnna '
                 '\\nExampleton"}') + ");\n")

    def scoped_pol(allow):
        return pol(NAME_POL +
                   [("t", "code", "mask link=code"),
                    ("t", "doc", "keep " + allow)])

    allow_name = "leak-ok=`synthetic`.`t`.`name`"
    allow_code = "leak-ok=`synthetic`.`t`.`code`"
    for suffix, extra in MODES:
        expect(f"scoped-allow-name{suffix}", scoped_sql,
               scoped_pol(allow_name), True, extra=extra,
               hit="value")
        expect(f"scoped-allow-code{suffix}", scoped_sql,
               scoped_pol(allow_code), True, extra=extra,
               hit="value")
        expect(f"scoped-allow-both{suffix}", scoped_sql,
               scoped_pol(allow_name + " " + allow_code),
               False, extra=extra)
    # member name vs value from another source, scoped
    member_sql = (
        "USE `synthetic`;\nCREATE TABLE `t` "
        "(`name` varchar(50) COLLATE utf8mb4_bin, "
        "`code` varchar(50) COLLATE utf8mb4_bin, "
        "`doc` text) ENGINE=InnoDB;\n"
        "INSERT INTO `t` VALUES ('Price','Exampleton',"
        + sqlstr('{"price":"Exampleton"}') + ");\n")
    expect("scoped-member-allow-name", member_sql,
           scoped_pol(allow_name), True, hit="value")
    expect("scoped-member-allow-code", member_sql,
           scoped_pol(allow_code), True, hit="member_name")
    expect("scoped-member-allow-both", member_sql,
           scoped_pol(allow_name + " " + allow_code), False)

    # --- 6: hit=member_name vs hit=value intact ---
    for label, doc, hit in [
            ("member", '{"price":10}', "member_name"),
            ("value", '{"buyer":"Price"}', "value")]:
        for suffix, extra in MODES:
            expect(f"price-{label}{suffix}",
                   doc_sql(doc, name_val="Price"), DOC_POL,
                   True, extra=extra, hit=hit,
                   absent=("Price", "price"))

    # --- 7: depth boundary, array value ---
    for depth in (99, 100, 101, 500):
        doc = ("[" * depth + '"Hello,\\nAnna"' +
               "]" * depth)
        other = doc.replace("Anna", "Beth")
        expect(f"depth{depth}", doc_sql(doc), DOC_POL,
               True, hit="value", absent=("Anna",))
        expect(f"depth{depth}-other", doc_sql(other),
               DOC_POL, False, depth_warn=depth > 100)
    for depth in (101, 500):
        doc = ("[" * depth + '"Hello,\\nAnna"' +
               "]" * depth)
        expect(f"depth{depth}-chunk", doc_sql(doc), DOC_POL,
               True, extra=("--chunk", "7"), hit="value")
        expect(f"depth{depth}-other-chunk",
               doc_sql(doc.replace("Anna", "Beth")), DOC_POL,
               False, extra=("--chunk", "7"),
               depth_warn=True)
    # depth warning counts kept over-limit values only
    r, _dst = expect(
        "depth500-count",
        doc_sql("[" * 500 + '"Beth"' + "]" * 500),
        DOC_POL, False, depth_warn=True)
    check("depth warning count is 1",
          b"json_depth_over_limit=1" in r.stderr,
          r.stderr.decode(errors="replace")[-400:])

    # --- 8: depth boundary, object member name ---
    # wrap wrappers + inner object: member value depth is
    # wrap+1, so wrap=99 is the old limit, 100/499 over it
    for wrap in (98, 99, 100, 499):
        doc = ('{"a":' * wrap + '{"\\u0050rice":10}' +
               "}" * wrap)
        expect(f"deep-member{wrap + 1}",
               doc_sql(doc, name_val="Price"), DOC_POL,
               True, hit="member_name",
               absent=("Price", "price"))
        other = doc.replace("rice", "ricex")
        expect(f"deep-member{wrap + 1}-other",
               doc_sql(other, name_val="Price"), DOC_POL,
               False, depth_warn=wrap > 99)
    for wrap in (100, 499):
        doc = ('{"a":' * wrap + '{"\\u0050rice":10}' +
               "}" * wrap)
        expect(f"deep-member{wrap + 1}-chunk",
               doc_sql(doc, name_val="Price"), DOC_POL,
               True, extra=("--chunk", "7"),
               hit="member_name")

    # --- 9: deep in server JSON forms; malformed deep ---
    deep101 = "[" * 101 + '"Hello,\\nAnna"' + "]" * 101
    expect("depth101-json-col",
           doc_sql(deep101, docdef="json"), DOC_POL, True,
           hit="value")
    expect("depth101-json-col-other",
           doc_sql(deep101.replace("Anna", "Beth"),
                   docdef="json"),
           DOC_POL, False, depth_warn=True)
    deep500 = "[" * 500 + '"Beth"' + "]" * 500
    expect("depth500-maria-other",
           doc_sql(deep500, docdef=maria), DOC_POL, False,
           depth_warn=True)
    # malformed at depth: refuses via whole-text passes,
    # and a clean malformed value is NOT counted as
    # json_depth_over_limit
    bad = "[" * 101 + '"Hello,\\nAnna"' + "]" * 100
    expect("malformed-deep101", doc_sql(bad), DOC_POL,
           True, hit="value")
    expect("malformed-deep101-chunk", doc_sql(bad), DOC_POL,
           True, extra=("--chunk", "7"), hit="value")
    expect("malformed-deep101-other",
           doc_sql(bad.replace("Anna", "Beth")), DOC_POL,
           False, depth_warn=False)

    # --- 10: masked JSON column, deep valid vs malformed
    mask_json_pol = pol([("t", "name", "keep"),
                         ("t", "doc", "mask link=doc")])
    deep_doc = "[" * 500 + '"Anna"' + "]" * 500
    r, dst = expect("masked-json-depth500",
                    doc_sql(deep_doc, docdef="json"),
                    mask_json_pol, False, depth_warn=False)
    out = dst.read_bytes() if dst.exists() else b""
    check("masked deep JSON replaced by fake",
          b"m-" in out and out.count(b"[") < 5,
          out[:200].decode(errors="replace"))
    expect("masked-json-malformed",
           doc_sql('{"t":"Anna",}', docdef="json"),
           mask_json_pol, True)

    # --- 11: spill scale (30k distinct long originals) ---
    n = 30000
    spill_base = ("USE `synthetic`;\nCREATE TABLE `t` "
                  "(`email` varchar(100) COLLATE "
                  "utf8mb4_general_ci, "
                  "`name` varchar(50) COLLATE utf8mb4_bin, "
                  "`doc` text) ENGINE=InnoDB;\n")
    rows = ",".join(
        f"('user{i}@example.test','Name {i} Example','{{}}')"
        for i in range(n))
    spill_pol = pol([("t", "email", "mask link=email"),
                     ("t", "name", "mask link=name"),
                     ("t", "doc", "keep")])

    def spill(name, last_name, doc, refuse):
        sql = (spill_base + f"INSERT INTO `t` VALUES {rows},"
               f"('last@example.test',{sqlstr(last_name)},"
               f"{sqlstr(doc)});\n")
        r, dst = mask(name, sql, spill_pol, sentinel=refuse)
        (FIX / (name + ".sql")).unlink()
        ok = (r.returncode == 2
              and dst.read_bytes() == b"SENTINEL") if refuse \
            else (r.returncode == 0 and dst.exists())
        if not refuse and dst.exists():
            dst.unlink()
        check(f"{name} {'refuses' if refuse else 'passes'} "
              "(spill 30k)", ok,
              r.stderr.decode(errors="replace")[-400:])

    spill("spill-log-anna", "Anna",
          shape("log", "\\n", "Anna"), True)
    spill("spill-nested-anna", "Anna",
          shape("nested", "\\n", "Anna"), True)
    spill("spill-log-other", "Anna",
          shape("log", "\\n", "Beth"), False)
    spill("spill-depth500-anna", "Anna",
          "[" * 500 + '"Hello,\\nAnna"' + "]" * 500, True)

    # many kept backslash rows, clean: passes default
    # disk budget with the extra unescape-pass spill
    n2 = 20000
    clean_rows = ",".join(
        "('Anna'," +
        sqlstr(shape("log", "\\n", "Beth")) + ")"
        for _i in range(n2))
    clean_sql = ("USE `synthetic`;\nCREATE TABLE `t` "
                 "(`name` varchar(50) COLLATE utf8mb4_bin, "
                 "`doc` text) ENGINE=InnoDB;\n"
                 f"INSERT INTO `t` VALUES {clean_rows};\n")
    r, dst = mask("clean-backslash-20k", clean_sql, DOC_POL)
    (FIX / "clean-backslash-20k.sql").unlink()
    m = re.search(rb"disk budget=(\d+) estimate=(\d+) "
                  rb"peak_observed=(\d+)", r.stderr)
    check("clean 20k kept backslash rows pass default "
          "budget, peak <= budget",
          r.returncode == 0 and m
          and int(m.group(3)) <= int(m.group(1)),
          r.stderr.decode(errors="replace")[-400:])
    if dst.exists():
        dst.unlink()

    # --- 12: help + README ---
    r = run(["--help"])
    check("help states whole-text unescape + depth",
          b"whole-text JSON-unescaped" in r.stderr
          and b"json_depth_over_limit" in r.stderr
          and b"literal escaped backslash-n" in r.stderr
          and b"hit=member_name" in r.stderr,
          r.stderr.decode(errors="replace")[-400:])
    readme = (ROOT / "README.md").read_text()
    check("README production warning at top",
          "NOT PRODUCTION-SAFE" in readme[:600]
          and "synthetic dumps" in readme[:600])
    check("README no round history / reviewer names",
          not re.search(r"\b(D\157ts|D\165et)\b", readme)
          and not re.search(r"\b[Rr]ound \d", readme)
          and not re.search(r"\bseq \d", readme))
    check("README whole-text shapes + false-refuse",
          "whole-text" in readme and "log prefix" in readme
          and "JSON-lines" in readme
          and "truncated" in readme
          and "form data" in readme
          and "C:\\nanna" in readme
          and "false-refuse" in readme)
    check("README depth over limit distinguished",
          "json_depth_over_limit" in readme
          and "deeper than 100" in readme
          and "malformed" in readme.lower())
    check("README percent still not decoded",
          "percent/HTML" in readme)
    check("README gate16 listed",
          "python3 gate16.py" in readme)

    check("no work-dir leftovers",
          not list(OUT.glob("*.work"))
          and not list(FIX.glob("*.work")))

    passed = sum(1 for _, ok in results if ok)
    print(f"\ngate16: {passed}/{len(results)} checks passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
