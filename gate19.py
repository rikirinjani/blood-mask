#!/usr/bin/env python3
"""blood-mask v19 gate.

Synthetic only. Three external-review fixes:

1. Short-name leak in quoted text inside valid JSON: a
   decoded JSON string entry carrying a single quote now
   gets the whole-text unescape passes (byte 39 joins
   {, [ and " as a trigger), so SQL/error text quoting
   'Hello,\\nAnna' and a Bob O\\'Example copy refuse,
   plain and --chunk, sentinel untouched. Clean quoted
   text and a Windows path in JSON pass; the same text
   with no quote at all still passes (stated bound,
   pinned here and in README, not a safety claim).

2. An explicit --disk-budget is the hard live cap in
   every mode, never refused preflight below the
   estimate: at 1M short rows a 900 MB budget passes
   and a 500 MB budget stops cleanly on the live cap
   (measured peak between them, well under the
   estimate), receipted below_estimate_budget=live_cap.
   --disk-budget-below-estimate stays accepted as a
   compatibility no-op (receipted used/unused).

3. The masked+kept estimate term is 18x input, not
   12x (wider-script names; independent review measured
   a 4M-row accented shape at ~95% of the 12x default):
   exact formulas for keep+nonkeep / no-keep / scoped,
   copy/values/snapshot unchanged.
"""
import os
import pathlib
import re
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent
FIX = ROOT / "fixtures19"
OUT = ROOT / "out19"
KEY = "synthetic-test-key-not-a-secret-0123456789"
NS = ("--namespace", "gate19")
OPT = "--disk-budget-below-estimate"
results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name +
          (("  " + detail) if detail and not cond else ""))


def run(args, cwd=None):
    env = dict(os.environ)
    env["BLOOD_MASK_KEY"] = KEY
    return subprocess.run([str(ROOT / "mask")] + args,
                          capture_output=True, env=env, cwd=cwd)


def write(name, sql, pol_text=None):
    src = FIX / (name + ".sql")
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


def sqlstr(s):
    return "'" + s.replace("\\", "\\\\").replace(
        "'", "\\'") + "'"


def disk_line(stderr):
    m = re.search(rb"disk budget=(\d+) estimate=(\d+) "
                  rb"peak_observed=(\d+)", stderr)
    return tuple(int(g) for g in m.groups()) if m else None


def leftovers():
    return sorted(p.name for p in OUT.iterdir()
                  if ".blood-mask-" in p.name)


DOC_POL = pol([("t", "name", "mask link=name"),
               ("t", "doc", "keep")])


def doc_sql(doc_text, name_val="Anna", docdef="text"):
    return ("USE `synthetic`;\n"
            "CREATE TABLE `t` (`name` varchar(50) COLLATE "
            f"utf8mb4_bin, `doc` {docdef}) ENGINE=InnoDB;\n"
            f"INSERT INTO `t` VALUES ({sqlstr(name_val)},"
            f"{sqlstr(doc_text)});\n")


def expect(name, sql, refuse, extra=()):
    r, dst = mask(name, sql, DOC_POL, extra=extra,
                  sentinel=refuse)
    if refuse:
        ok = (r.returncode == 2
              and dst.read_bytes() == b"SENTINEL"
              and b"hit=value" in r.stderr
              and not leftovers())
    else:
        ok = r.returncode == 0 and dst.exists() \
            and not leftovers()
    check(f"{name} {'refuses' if refuse else 'passes'}",
          ok, r.stderr.decode(errors="replace")[-300:])
    return r, dst


def main():
    FIX.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    modes = [("", ()), ("-chunk", ("--chunk", "7"))]

    # --- 1: quoted text inside valid JSON refuses ---
    refuse_cases = [
        ("quoted-sql", "Anna",
         '{"sql":"insert into m values '
         '(\'Hello,\\\\nAnna\')"}'),
        ("quoted-error", "Anna",
         '{"error":"ValueError: \'Hello,\\\\nAnna\'"}'),
        ("quoted-sql-r", "Anna",
         '{"sql":"insert into m values '
         '(\'Hello,\\\\rAnna\')"}'),
        ("quoted-error-t", "Anna",
         '{"error":"ValueError: \'Hello,\\\\tAnna\'"}'),
        ("quoted-bob", "Bob O'Example",
         '{"t":"Bob O\\\\\'Example"}'),
        ("quoted-bob-sql", "Bob O'Example",
         '{"sql":"insert into m values '
         '(\'Bob O\\\\\'Example\')"}'),
        ("quoted-jose", "José",
         '{"error":"ValueError: \'Hello,\\\\nJosé\'"}'),
        ("quoted-member", "Anna",
         '{"\'Hello,\\\\nAnna\'":1}'),
    ]
    for label, name_val, doc in refuse_cases:
        for suffix, extra in modes:
            r, _dst = expect(
                f"{label}{suffix}",
                doc_sql(doc, name_val), True, extra=extra)
            check(f"{label}{suffix} original absent "
                  "from stderr",
                  name_val.encode() not in r.stderr)
    # known JSON column, same quoted shape
    for suffix, extra in modes:
        expect(f"quoted-sql-jsoncol{suffix}",
               doc_sql(refuse_cases[0][2], "Anna",
                       docdef="json"),
               True, extra=extra)

    # --- 1b: clean / bound shapes pass ---
    pass_cases = [
        ("quoted-clean-sql", "Anna",
         '{"sql":"insert into m values '
         '(\'Hello,\\\\nBeth\')"}'),
        ("quoted-clean-error", "Anna",
         '{"error":"ValueError: \'Hello,\\\\nBeth\'"}'),
        ("quoted-clean-bob", "Bob O'Example",
         '{"t":"Bob O\\\\\'Other"}'),
        ("quoted-longer-word", "Anna",
         '{"error":"ValueError: '
         '\'Hello,\\\\nAnnabelle\'"}'),
        # Windows path in JSON: no quote/structure, so no
        # extra pass and the literal \n segment passes
        ("windows-path-json", "Anna",
         '{"path":"C:\\\\nanna\\\\readme.txt"}'),
        # quoted Windows path with a different name: the
        # passes run and find nothing
        ("windows-path-quoted-clean", "Anna",
         '{"path":"C:\\\\Users\\\\O\'Brien\\\\nBeth"}'),
        # stated bound: same text with no quote at all
        # still passes (level-aware decoding); README and
        # help say so -- pinned, not claimed safe
        ("no-quote-bound", "Anna",
         '{"t":"Hello,\\\\nAnna"}'),
        ("no-quote-bound-error", "Anna",
         '{"error":"ValueError: Hello,\\\\nAnna"}'),
    ]
    for label, name_val, doc in pass_cases:
        for suffix, extra in modes:
            expect(f"{label}{suffix}",
                   doc_sql(doc, name_val), False,
                   extra=extra)

    # --- 2+3: estimate formulas + explicit live cap ---
    small = doc_sql("hello", "Anna Example")
    in_len = len(small.encode())
    base = 6 * in_len + 8388608 + min(6 * in_len, 201326592)
    est = base + 18 * in_len
    r, dst = mask("est-keep", small, DOC_POL)
    d = disk_line(r.stderr)
    check("estimate keep+nonkeep = base + 18x input, "
          "default budget = estimate, no note",
          r.returncode == 0 and d
          and d[0] == d[1] == est
          and b"below_estimate" not in r.stderr,
          f"disk={d} est={est}")
    plain_out = dst.read_bytes() if dst.exists() else b""
    r, _ = mask("est-nokeep", small,
                pol([("t", "name", "mask link=name"),
                     ("t", "doc", "null")]))
    d = disk_line(r.stderr)
    check("estimate no-keep = base only (no 18x term)",
          r.returncode == 0 and d and d[1] == base,
          f"disk={d} base={base}")
    r, _ = mask("est-scoped", small,
                pol([("t", "name", "mask link=name"),
                     ("t", "doc",
                      "keep leak-ok=`synthetic`.`t`.`name`")]))
    d = disk_line(r.stderr)
    check("estimate scoped adds per-source term on 18x",
          r.returncode == 0 and d
          and d[1] == est + min(2 * in_len, 134217728),
          f"disk={d} est={est}")
    # wider-script name, same formula, default passes
    cyr = doc_sql("hello", "Анна Пример")
    r, _ = mask("est-cyrillic", cyr, DOC_POL)
    d = disk_line(r.stderr)
    cyr_len = len(cyr.encode())
    check("cyrillic name passes default, 18x estimate",
          r.returncode == 0 and d
          and d[1] == (6 * cyr_len + 8388608
                       + min(6 * cyr_len, 201326592)
                       + 18 * cyr_len),
          f"disk={d}")
    src, _pf = write("est-modes", small)
    dst = OUT / "est-modes.copy.sql"
    if dst.exists():
        dst.unlink()
    r = run(["--copy", str(src), str(dst)])
    d = disk_line(r.stderr)
    check("estimate copy unchanged (input + 1 MiB)",
          r.returncode == 0 and d
          and d[1] == in_len + 1048576, f"disk={d}")
    r = run(["--values", str(src)], cwd=OUT)
    d = disk_line(r.stderr)
    check("estimate values unchanged (6x + 16 MiB)",
          r.returncode == 0 and d
          and d[1] == 6 * in_len + 16777216, f"disk={d}")
    r = run(["--snapshot", str(src)], cwd=OUT)
    d = disk_line(r.stderr)
    check("estimate snapshot unchanged (24x + 16 MiB, "
          "no default budget)",
          r.returncode == 0 and d and d[0] == 0
          and d[1] == 24 * in_len + 16777216, f"disk={d}")

    below = 1048576
    assert below < est
    r, dst = mask("below-no-flag", small, DOC_POL,
                  extra=("--disk-budget", str(below)))
    d = disk_line(r.stderr)
    check("explicit budget below estimate, no flag: "
          "passes as live cap, receipt live_cap, output "
          "identical to plain",
          r.returncode == 0 and d and d[0] == below
          and d[1] == est and d[2] <= below
          and b"below_estimate_budget=live_cap" in r.stderr
          and b"below_estimate_opt_in" not in r.stderr
          and dst.read_bytes() == plain_out
          and not leftovers(),
          r.stderr.decode(errors="replace")[-300:])
    r, dst = mask("below-flag", small, DOC_POL,
                  extra=("--disk-budget", str(below), OPT))
    d = disk_line(r.stderr)
    check("compat flag below estimate: passes, receipt "
          "used, output identical (no-op enforcement)",
          r.returncode == 0 and d and d[0] == below
          and b"below_estimate_opt_in=used" in r.stderr
          and dst.read_bytes() == plain_out
          and not leftovers(),
          r.stderr.decode(errors="replace")[-300:])
    r, dst = mask("below-tiny", small, DOC_POL,
                  extra=("--disk-budget", "100"),
                  sentinel=True)
    check("tiny explicit budget refuses on live cap, "
          "sentinel untouched, refusal notes live_cap "
          "and estimate, no preflight wording",
          r.returncode == 2
          and dst.read_bytes() == b"SENTINEL"
          and b"disk budget exceeded" in r.stderr
          and b"below_estimate_budget=live_cap" in r.stderr
          and f"estimate={est}".encode() in r.stderr
          and b"below preflight estimate" not in r.stderr
          and not leftovers(),
          r.stderr.decode(errors="replace")[-300:])

    # --- 2 scale: 1M short rows, 900 MB passes, 500 MB
    # stops cleanly (peak between, estimate above both) ---
    n = 1000000
    src = FIX / "short-1m.sql"
    with open(src, "w") as f:
        f.write("USE `synthetic`;\nCREATE TABLE `t` "
                "(`id` varchar(50) COLLATE utf8mb4_bin, "
                "`email` varchar(100) COLLATE "
                "utf8mb4_general_ci, "
                "`phone` varchar(50) COLLATE utf8mb4_bin, "
                "`city` varchar(50) COLLATE "
                "utf8mb4_general_ci, "
                "`note` varchar(50)) ENGINE=InnoDB;\n")
        for s0 in range(0, n, 10000):
            rows = ",".join(
                f"('i{i:06d}','u{i:06d}@e.t',"
                f"'0812{i:06d}','C{i:06d}','n{i:06d}')"
                for i in range(s0, min(s0 + 10000, n)))
            f.write(f"INSERT INTO `t` VALUES {rows};\n")
    pf = FIX / "short-1m.sql.policy"
    pf.write_text("".join(
        f"`synthetic`.`t`.`{c}` mask link={c}\n"
        for c in ("id", "email", "phone", "city"))
        + "`synthetic`.`t`.`note` keep\n")
    in_size = src.stat().st_size
    dst = OUT / "short-1m.out.sql"
    if dst.exists():
        dst.unlink()
    t0 = time.time()
    r = run(list(NS) + ["--mask", str(pf), str(src),
                        str(dst)])
    wall = time.time() - t0
    d = disk_line(r.stderr)
    if d:
        print(f"short-1m default: rows={n} input={in_size} "
              f"estimate={d[1]} peak={d[2]} "
              f"peak/estimate={d[2] / d[1]:.1%} "
              f"wall={wall:.1f}s rc={r.returncode}")
    check("short-1m default passes, peak between "
          "500 MB and 900 MB, estimate above 900 MB",
          r.returncode == 0 and d and d[0] == d[1]
          and 500_000_000 < d[2] < 900_000_000 < d[1]
          and not leftovers(),
          r.stderr.decode(errors="replace")[-300:])
    if d:
        peak, estimate = d[2], d[1]
        if dst.exists():
            dst.unlink()
        r = run(["--disk-budget", "900000000"] + list(NS) +
                ["--mask", str(pf), str(src), str(dst)])
        d2 = disk_line(r.stderr)
        out = dst.read_bytes() if dst.exists() else b""
        check("short-1m explicit 900 MB budget (below "
              "estimate, no flag) passes as live cap, "
              "receipt live_cap, originals absent, kept "
              "notes present",
              r.returncode == 0 and d2
              and d2[0] == 900_000_000
              and d2[1] == estimate and d2[2] == peak
              and b"below_estimate_budget=live_cap"
              in r.stderr
              and b"below_estimate_opt_in" not in r.stderr
              and b"u000000@e.t" not in out
              and b"u999999@e.t" not in out
              and b"'n000000'" in out
              and b"'n999999'" in out
              and out.count(b"INSERT INTO") == 100
              and not leftovers(),
              r.stderr.decode(errors="replace")[-300:])
        dst.write_bytes(b"SENTINEL")
        r = run(["--disk-budget", "500000000"] + list(NS) +
                ["--mask", str(pf), str(src), str(dst)])
        check("short-1m explicit 500 MB budget stops "
              "cleanly on live cap, sentinel untouched, "
              "no leftovers, no preflight wording",
              r.returncode == 2
              and dst.read_bytes() == b"SENTINEL"
              and b"disk budget exceeded" in r.stderr
              and b"below_estimate_budget=live_cap"
              in r.stderr
              and b"below preflight estimate"
              not in r.stderr
              and not leftovers(),
              r.stderr.decode(errors="replace")[-300:])
    src.unlink()
    if dst.exists():
        dst.unlink()

    # --- help / README ---
    r = run(["--help"])
    check("--help: live-cap budget, compat no-op flag, "
          "quoted-text trigger + no-quote bound",
          b"never refused preflight" in r.stderr
          and b"compatibility no-op" in r.stderr
          and b"below_estimate_budget=live_cap" in r.stderr
          and b"quoted text" in r.stderr
          and b"no quote at all is a stated bound"
          in r.stderr)
    readme = (ROOT / "README.md").read_text()
    check("README lists gate19, states 18x term + "
          "live-cap receipt",
          "python3 gate19.py" in readme
          and "plus 18x input (uncapped)" in readme
          and "below_estimate_budget=live_cap" in readme
          and "compatibility no-op" in readme)
    check("README quoted-text leak + no-quote bound + "
          "Windows path",
          "quoted text" in readme
          and "no quote at all" in readme
          and "Windows path in JSON" in readme)
    check("README independent-review sizes, no names",
          "Independent review" in readme
          and "757 MB" in readme and "437 MB" in readme
          and "53 MB" in readme and "95%" in readme
          and not re.search(r"\b(D\157ts|D\165et)\b", readme))

    failed = [n for n, ok in results if not ok]
    print(f"gate19: {len(results) - len(failed)}/"
          f"{len(results)} passed")
    if failed:
        print("FAILED: " + "; ".join(failed))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
