#!/usr/bin/env python3
"""blood-mask v17 gate (estimate/budget semantics updated
for v19).

Synthetic only. Disk estimate: the masked+kept
(keep + non-keep policy) term is 18x input (v19; v17
raised 3x to 12x) -- live temp+spill scales with the
value count, so clean short-row dumps refused on the
default budget (1M short varchar rows + kept note, 1M
accented rows + kept JSON). Gate: exact estimate
formulas (mask keep+nonkeep / no-keep / scoped, copy,
values, snapshot unchanged), an explicit --disk-budget
below the estimate is the hard live cap, never a
preflight refusal (tiny budget refuses on live
temp/spill, estimate-1 passes), and both 1M-row shapes
pass the default budget with room left while their
observed peak exceeds the old 3x estimate, so the
shapes really are the ones that used to refuse. Also
the remaining escaped-copy shapes: Smith & Budi as
\\u0026, O'Example as \\u0027, Jose in JSON-in-JSON under a
log prefix / cutoff / 3-deep, and half-escaped
Jose M\\u00fcller, plain and --chunk, with controls.
"""
import json
import os
import pathlib
import re
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent
FIX = ROOT / "fixtures17"
OUT = ROOT / "out17"
KEY = "synthetic-test-key-not-a-secret-0123456789"
NS = ("--namespace", "gate17")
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


def main():
    FIX.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)

    # --- 1: exact estimate formulas, small input ---
    small = ("USE `synthetic`;\n"
             "CREATE TABLE `t` (`name` varchar(100) COLLATE "
             "utf8mb4_bin, `doc` text) ENGINE=InnoDB;\n"
             "INSERT INTO `t` VALUES ('Anna Example',"
             "'hello');\n")
    in_len = len(small.encode())
    base = 6 * in_len + 8388608 + min(6 * in_len, 201326592)
    keep_pol = pol([("t", "name", "mask link=name"),
                    ("t", "doc", "keep")])
    r, _ = mask("est-keep", small, keep_pol)
    d = disk_line(r.stderr)
    check("estimate mask keep+nonkeep = base + 18x input",
          r.returncode == 0 and d
          and d[0] == d[1] == base + 18 * in_len,
          f"disk={d} base={base} in={in_len}")
    r, _ = mask("est-nokeep", small,
                pol([("t", "name", "mask link=name"),
                     ("t", "doc", "null")]))
    d = disk_line(r.stderr)
    check("estimate mask no-keep = base only (no 18x term)",
          r.returncode == 0 and d and d[1] == base,
          f"disk={d} base={base}")
    r, _ = mask("est-scoped", small,
                pol([("t", "name", "mask link=name"),
                     ("t", "doc",
                      "keep leak-ok=`synthetic`.`t`.`name`")]))
    d = disk_line(r.stderr)
    check("estimate scoped adds per-source term on top of 18x",
          r.returncode == 0 and d
          and d[1] == base + 18 * in_len
          + min(2 * in_len, 134217728),
          f"disk={d} base={base}")
    src, _pf = write("est-modes", small)
    dst = OUT / "est-modes.copy.sql"
    if dst.exists():
        dst.unlink()
    r = run(["--copy", str(src), str(dst)])
    d = disk_line(r.stderr)
    check("estimate copy unchanged (input + 1 MiB)",
          r.returncode == 0 and d
          and d[1] == in_len + 1048576, f"disk={d}")
    r = run(["--values", str(src)])
    d = disk_line(r.stderr)
    check("estimate values unchanged (6x + 16 MiB)",
          r.returncode == 0 and d
          and d[1] == 6 * in_len + 16777216, f"disk={d}")
    r = run(["--snapshot", str(src)])
    d = disk_line(r.stderr)
    check("estimate snapshot unchanged (24x + 16 MiB, "
          "no default budget)",
          r.returncode == 0 and d and d[0] == 0
          and d[1] == 24 * in_len + 16777216, f"disk={d}")
    # snapshot explicit budget below estimate is a live cap,
    # not a preflight refusal: a budget above the tiny peak
    # but far below the estimate passes
    r = run(["--disk-budget", "1048576", "--snapshot",
             str(src)])
    check("snapshot explicit budget below estimate is a "
          "live cap, not a preflight refusal",
          r.returncode == 0
          and b"below preflight estimate" not in r.stderr,
          r.stderr.decode(errors="replace")[-300:])

    # --- 2: explicit budget semantics (mask), v19 ---
    # explicit budget below the estimate = hard live cap,
    # never a preflight refusal: a tiny budget refuses on
    # live temp/spill, estimate-1 passes with the
    # below_estimate_budget=live_cap receipt note
    est = base + 18 * in_len
    r, dst = mask("explicit-tiny", small, keep_pol,
                  extra=("--disk-budget", "100"),
                  sentinel=True)
    check("explicit --disk-budget tiny below estimate "
          "refuses on live cap, sentinel untouched, "
          "no leftovers, no preflight wording",
          r.returncode == 2
          and dst.read_bytes() == b"SENTINEL"
          and b"disk budget exceeded" in r.stderr
          and b"below_estimate_budget=live_cap" in r.stderr
          and b"below preflight estimate" not in r.stderr
          and not leftovers(),
          r.stderr.decode(errors="replace")[-300:])
    r, dst = mask("explicit-estimate-1", small, keep_pol,
                  extra=("--disk-budget", str(est - 1)))
    d = disk_line(r.stderr)
    check("explicit --disk-budget estimate-1 passes as "
          "live cap, receipt below_estimate_budget=live_cap",
          r.returncode == 0 and d and d[0] == est - 1
          and d[1] == est and d[2] <= d[0]
          and b"below_estimate_budget=live_cap" in r.stderr
          and b"below_estimate_opt_in" not in r.stderr,
          r.stderr.decode(errors="replace")[-300:])
    r, dst = mask("explicit-at-estimate", small, keep_pol,
                  extra=("--disk-budget", str(est)))
    d = disk_line(r.stderr)
    check("explicit --disk-budget at estimate passes, "
          "no below-estimate note",
          r.returncode == 0 and d and d[0] == est
          and d[2] <= d[0]
          and b"below_estimate" not in r.stderr,
          r.stderr.decode(errors="replace")[-300:])

    # --- 3: escaped-copy shapes (plain + --chunk) ---
    def doc_sql(doc_text, name_val):
        return ("USE `synthetic`;\n"
                "CREATE TABLE `t` (`name` varchar(100) "
                "COLLATE utf8mb4_bin, `doc` text) "
                "ENGINE=InnoDB;\n"
                f"INSERT INTO `t` VALUES ({sqlstr(name_val)},"
                f"{sqlstr(doc_text)});\n")

    inner = '{"t":"Jos\\u00e9 Example"}'
    outer = json.dumps({"payload": inner})
    deep3 = json.dumps({"payload": json.dumps(
        {"payload": inner})})
    refuse_cases = [
        ("amp-valid", "Smith & Budi",
         '{"t":"Smith \\u0026 Budi"}'),
        ("amp-log", "Smith & Budi",
         'ERROR {"t":"Smith \\u0026 Budi"}'),
        ("amp-jsonlines", "Smith & Budi",
         '{"t":"x"}\n{"t":"Smith \\u0026 Budi"}'),
        ("amp-truncated", "Smith & Budi",
         '{"t":"Smith \\u0026 Budi","more":"abcdefg'),
        ("apos-valid", "O'Example",
         '{"t":"O\\u0027Example"}'),
        ("apos-log", "O'Example",
         'ERROR {"t":"O\\u0027Example"}'),
        ("apos-truncated", "O'Example",
         '{"t":"O\\u0027Example","more":"abcdefg'),
        ("jose-jij-log", "José Example", "ERROR " + outer),
        ("jose-jij-cutoff", "José Example", outer[:-3]),
        ("jose-jij-inner-cutoff", "José Example",
         json.dumps({"payload":
                     '{"t":"Jos\\u00e9 Example'})),
        ("jose-jij-3deep", "José Example", deep3),
        ("jose-jij-3deep-log", "José Example",
         "ERROR " + deep3),
        ("half-valid", "José Müller",
         '{"t":"José M\\u00fcller"}'),
        ("half-log", "José Müller",
         'ERROR {"t":"José M\\u00fcller"}'),
        ("half-jij", "José Müller",
         json.dumps({"payload":
                     '{"t":"José M\\u00fcller"}'})),
    ]
    pass_cases = [
        ("amp-control", "Smith & Budi",
         '{"t":"Smith \\u0026 Other"}'),
        ("apos-control", "O'Example",
         '{"t":"O\\u0027Other"}'),
        ("jose-jij-control", "José Example",
         "ERROR " + json.dumps(
             {"payload": '{"t":"Jos\\u00e9 Other"}'})),
        ("half-control", "José Müller",
         '{"t":"María M\\u00fcller"}'),
    ]
    for label, name_val, doc in refuse_cases:
        for extra, mode in (((), "plain"),
                            (("--chunk", "7"), "chunk")):
            r, dst = mask(f"{label}-{mode}",
                          doc_sql(doc, name_val), keep_pol,
                          extra=extra, sentinel=True)
            check(f"{label} {mode} refuses, sentinel "
                  "untouched, original absent from stderr",
                  r.returncode == 2
                  and dst.read_bytes() == b"SENTINEL"
                  and name_val.encode() not in r.stderr,
                  r.stderr.decode(errors="replace")[-300:])
    for label, name_val, doc in pass_cases:
        for extra, mode in (((), "plain"),
                            (("--chunk", "7"), "chunk")):
            r, dst = mask(f"{label}-{mode}",
                          doc_sql(doc, name_val), keep_pol,
                          extra=extra)
            check(f"{label} {mode} passes",
                  r.returncode == 0 and dst.exists(),
                  r.stderr.decode(errors="replace")[-300:])

    # --- 4: 1M-row shapes on the default budget ---
    def big_shape(label, header, row, pol_text, margin):
        n = 1000000
        src = FIX / (label + ".sql")
        with open(src, "w") as f:
            f.write(header)
            for s0 in range(0, n, 10000):
                rows = ",".join(row(i) for i in range(
                    s0, min(s0 + 10000, n)))
                f.write(f"INSERT INTO `t` VALUES {rows};\n")
        pf = FIX / (label + ".sql.policy")
        pf.write_text(pol_text)
        in_size = src.stat().st_size
        old_est = (6 * in_size + 8388608
                   + min(6 * in_size, 201326592)
                   + 3 * in_size)
        new_est = old_est + 15 * in_size  # 18x term (v19)
        dst = OUT / (label + ".out.sql")
        if dst.exists():
            dst.unlink()
        t0 = time.time()
        r = run(list(NS) + ["--mask", str(pf), str(src),
                            str(dst)])
        wall = time.time() - t0
        d = disk_line(r.stderr)
        if d:
            print(f"{label}: rows={n} input={in_size} "
                  f"budget={d[0]} peak={d[2]} "
                  f"peak/budget={d[2] / d[0]:.1%} "
                  f"peak/input={d[2] / in_size:.2f}x "
                  f"old_estimate={old_est} "
                  f"wall={wall:.1f}s rc={r.returncode}")
        check(f"{label}: 1M rows pass default disk budget "
              f"with room left (peak <= {margin:.0%} of "
              "budget)",
              r.returncode == 0 and d and d[0] == new_est
              and d[2] <= margin * d[0] and dst.exists(),
              r.stderr.decode(errors="replace")[-300:])
        check(f"{label}: observed peak exceeds old 3x "
              "estimate (shape really refused before)",
              bool(d) and d[2] > old_est,
              f"disk={d} old_est={old_est}")
        src.unlink()
        if dst.exists():
            dst.unlink()

    # short varchar id/email/phone/city, distinct kept note
    big_shape(
        "short-1m",
        "USE `synthetic`;\nCREATE TABLE `t` "
        "(`id` varchar(50) COLLATE utf8mb4_bin, "
        "`email` varchar(100) COLLATE utf8mb4_general_ci, "
        "`phone` varchar(50) COLLATE utf8mb4_bin, "
        "`city` varchar(50) COLLATE utf8mb4_general_ci, "
        "`note` varchar(50)) ENGINE=InnoDB;\n",
        lambda i: (f"('i{i:06d}','u{i:06d}@e.t',"
                   f"'0812{i:06d}','C{i:06d}','n{i:06d}')"),
        "".join(f"`synthetic`.`t`.`{c}` mask link={c}\n"
                for c in ("id", "email", "phone", "city"))
        + "`synthetic`.`t`.`note` keep\n",
        margin=0.85)
    # accented masked columns + kept JSON text carrying a
    # literal \u escape (decoded-entry spill on top)
    big_shape(
        "accent-json-1m",
        "USE `synthetic`;\nCREATE TABLE `t` "
        "(`name` varchar(100) COLLATE utf8mb4_bin, "
        "`email` varchar(100) COLLATE utf8mb4_general_ci, "
        "`phone` varchar(50) COLLATE utf8mb4_bin, "
        "`city` varchar(100) COLLATE utf8mb4_bin, "
        "`doc` text) ENGINE=InnoDB;\n",
        lambda i: ('(\'José Müller %06d\',\'u%06d@e.t\','
                   '\'0812%06d\',\'Zürich %06d\','
                   '\'{"n":"h\\\\u00e9llo %06d"}\')'
                   % (i, i, i, i, i)),
        "".join(f"`synthetic`.`t`.`{c}` mask link={c}\n"
                for c in ("name", "email", "phone", "city"))
        + "`synthetic`.`t`.`doc` keep\n",
        margin=0.90)

    # --- 5: README ---
    readme = (ROOT / "README.md").read_text()
    check("README states 18x masked+kept estimate term",
          "plus 18x input (uncapped)" in readme)
    check("README lists gate17",
          "python3 gate17.py" in readme)

    failed = [n for n, ok in results if not ok]
    print(f"gate17: {len(results) - len(failed)}/"
          f"{len(results)} passed")
    if failed:
        print("FAILED: " + "; ".join(failed))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
