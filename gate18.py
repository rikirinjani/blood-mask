#!/usr/bin/env python3
"""blood-mask v18 gate (budget semantics updated for v19).

Synthetic only. v18 added --disk-budget-below-estimate
as an opt-in below the disk estimate; v19 makes an
explicit --disk-budget simply the hard live cap in
every mode (never refused preflight below the
estimate, masked+kept estimate term now 18x input) and
keeps the flag as a documented compatibility no-op.
Gate: default unchanged (budget = estimate, no note);
explicit budget below the estimate WITHOUT the flag
passes as the live cap with a
below_estimate_budget=live_cap receipt; with the flag
the same budget passes receipted
below_estimate_opt_in=used (at/above estimate:
=unused), output identical either way; budget at
exactly the measured peak passes, peak-1 / peak/2
refuse on the live cap (sentinel untouched, cleaned);
copy/values/check/lex-only take the same live cap;
snapshot budget is a live cap and the compat flag is
accepted there too; --chunk refuses a stated budget
rather than ignoring it, plain --chunk output matches;
usage errors (flag without budget, duplicates,
zero/non-numeric budget, =value form, flag after the
mode) refuse rc 2. Scale shape is gate17's short-row
shape at 50k rows; budgets are derived from the
measured peak/estimate in this gate, not hard-coded.
"""
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent
FIX = ROOT / "fixtures18"
OUT = ROOT / "out18"
KEY = "synthetic-test-key-not-a-secret-0123456789"
NS = ("--namespace", "gate18")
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

    # join fixture: same email in two tables must take the
    # same fake (link=email), a different email a different
    # fake, kept note unchanged, originals absent
    join_sql = (
        "USE `synthetic`;\n"
        "CREATE TABLE `a` (`email` varchar(100) COLLATE "
        "utf8mb4_general_ci, `note` varchar(50)) "
        "ENGINE=InnoDB;\n"
        "CREATE TABLE `b` (`email` varchar(100) COLLATE "
        "utf8mb4_general_ci, `note` varchar(50)) "
        "ENGINE=InnoDB;\n"
        "INSERT INTO `a` VALUES "
        "('anna@example.invalid','keep-a'),"
        "('bob@example.invalid','keep-b');\n"
        "INSERT INTO `b` VALUES "
        "('anna@example.invalid','keep-c');\n")
    join_pol = pol([("a", "email", "mask link=email"),
                    ("a", "note", "keep"),
                    ("b", "email", "mask link=email"),
                    ("b", "note", "keep")])
    in_len = len(join_sql.encode())
    est = (6 * in_len + 8388608 + min(6 * in_len, 201326592)
           + 18 * in_len)  # v19 18x term
    # 1 MiB: far below the ~8.4 MB estimate, far above the
    # tiny actual peak of this fixture
    below = 1048576
    assert below < est

    def join_ok(dst):
        if not dst.exists():
            return False
        out = dst.read_bytes()
        fakes = re.findall(rb"'(m-[0-9a-z]+)'", out)
        return (len(fakes) == 3 and fakes[0] == fakes[2]
                and fakes[0] != fakes[1]
                and b"anna@example.invalid" not in out
                and b"bob@example.invalid" not in out
                and b"'keep-a'" in out and b"'keep-b'" in out
                and b"'keep-c'" in out)

    # --- 1: default unchanged, no flag ---
    r, dst = mask("default", join_sql, join_pol)
    d = disk_line(r.stderr)
    check("default budget = estimate, no opt-in note, "
          "join output correct",
          r.returncode == 0 and d and d[0] == d[1] == est
          and b"below_estimate_opt_in" not in r.stderr
          and join_ok(dst),
          r.stderr.decode(errors="replace")[-300:])
    plain_out = dst.read_bytes() if dst.exists() else b""
    r, dst = mask("below-no-flag", join_sql, join_pol,
                  extra=("--disk-budget", str(below)))
    d = disk_line(r.stderr)
    check("explicit budget below estimate without flag "
          "passes as hard live cap (v19), receipt "
          "below_estimate_budget=live_cap, join output "
          "identical to plain, no leftovers",
          r.returncode == 0 and d and d[0] == below
          and d[1] == est and d[2] <= below < est
          and b"below_estimate_budget=live_cap" in r.stderr
          and b"below_estimate_opt_in" not in r.stderr
          and b"below preflight estimate" not in r.stderr
          and join_ok(dst)
          and dst.read_bytes() == plain_out
          and not leftovers(),
          r.stderr.decode(errors="replace")[-300:])
    r, dst = mask("at-estimate-no-flag", join_sql, join_pol,
                  extra=("--disk-budget", str(est)))
    check("explicit budget at estimate without flag "
          "passes, no below-estimate note",
          r.returncode == 0
          and b"below_estimate" not in r.stderr
          and join_ok(dst),
          r.stderr.decode(errors="replace")[-300:])

    # --- 2: compat flag succeeds between peak and estimate ---
    for label, extra in (
            ("budget-then-flag",
             ("--disk-budget", str(below), OPT)),
            ("flag-then-budget",
             (OPT, "--disk-budget", str(below)))):
        r, dst = mask(f"optin-{label}", join_sql, join_pol,
                      extra=extra)
        d = disk_line(r.stderr)
        check(f"compat flag {label}: below-estimate budget "
              "passes as hard cap, receipt "
              "below_estimate_opt_in=used, peak <= budget "
              "< estimate, join output identical to plain",
              r.returncode == 0 and d and d[0] == below
              and d[1] == est and d[2] <= below < est
              and b"below_estimate_opt_in=used" in r.stderr
              and join_ok(dst)
              and dst.read_bytes() == plain_out
              and not leftovers(),
              r.stderr.decode(errors="replace")[-300:])
    r, dst = mask("optin-unused", join_sql, join_pol,
                  extra=("--disk-budget", str(est), OPT))
    check("compat flag with budget at estimate passes, "
          "receipt below_estimate_opt_in=unused",
          r.returncode == 0
          and b"below_estimate_opt_in=unused" in r.stderr
          and join_ok(dst),
          r.stderr.decode(errors="replace")[-300:])
    # the compat flag waives nothing: a leak still
    # refuses, sentinel untouched
    leak_sql = join_sql.replace("'keep-c'",
                                 "'anna@example.invalid'")
    r, dst = mask("optin-leak", leak_sql, join_pol,
                  extra=("--disk-budget", str(below), OPT),
                  sentinel=True)
    check("compat flag does not waive leak refusal, sentinel "
          "untouched, no leftovers",
          r.returncode == 2
          and dst.read_bytes() == b"SENTINEL"
          and b"still present" in r.stderr
          and not leftovers(),
          r.stderr.decode(errors="replace")[-300:])

    # --- 3: scale shape, budget derived from measured
    # peak/estimate (gate17 short-row shape, 50k rows) ---
    n = 50000
    src = FIX / "short-50k.sql"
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
    pf = FIX / "short-50k.sql.policy"
    pf.write_text("".join(
        f"`synthetic`.`t`.`{c}` mask link={c}\n"
        for c in ("id", "email", "phone", "city"))
        + "`synthetic`.`t`.`note` keep\n")
    in_size = src.stat().st_size
    dst = OUT / "short-50k.out.sql"
    if dst.exists():
        dst.unlink()
    r = run(list(NS) + ["--mask", str(pf), str(src),
                        str(dst)])
    d = disk_line(r.stderr)
    check("short-50k default run measures peak/estimate "
          "with a real gap (peak < 75% of estimate)",
          r.returncode == 0 and d and d[0] == d[1]
          and d[2] < 0.75 * d[1],
          r.stderr.decode(errors="replace")[-300:])
    if d:
        _budget, estimate, peak = d
        mid = peak + (estimate - peak) // 2
        print(f"short-50k: rows={n} input={in_size} "
              f"estimate={estimate} peak={peak} "
              f"peak/estimate={peak / estimate:.1%} "
              f"mid_budget={mid}")
        # without the flag the mid budget passes as the
        # live cap (v19), receipted live_cap
        if dst.exists():
            dst.unlink()
        r = run(["--disk-budget", str(mid)] + list(NS) +
                ["--mask", str(pf), str(src), str(dst)])
        d2 = disk_line(r.stderr)
        check("short-50k mid budget without flag passes "
              "as live cap, receipt live_cap, peak "
              "unchanged, no leftovers",
              r.returncode == 0 and d2
              and d2[0] == mid and d2[1] == estimate
              and d2[2] == peak and peak <= mid < estimate
              and b"below_estimate_budget=live_cap"
              in r.stderr
              and b"below_estimate_opt_in" not in r.stderr
              and not leftovers(),
              r.stderr.decode(errors="replace")[-300:])
        # with the flag it succeeds, same peak, correct rows
        dst.unlink()
        r = run(["--disk-budget", str(mid), OPT] + list(NS) +
                ["--mask", str(pf), str(src), str(dst)])
        d2 = disk_line(r.stderr)
        out = dst.read_bytes() if dst.exists() else b""
        check("short-50k compat-flag mid budget succeeds, "
              "receipt used, peak unchanged and <= budget "
              "< estimate, originals absent, kept notes "
              "present",
              r.returncode == 0 and d2
              and d2[0] == mid and d2[1] == estimate
              and d2[2] == peak and peak <= mid < estimate
              and b"below_estimate_opt_in=used" in r.stderr
              and b"u000000@e.t" not in out
              and b"u049999@e.t" not in out
              and b"'n000000'" in out
              and b"'n049999'" in out
              and out.count(b"INSERT INTO") == 5
              and not leftovers(),
              r.stderr.decode(errors="replace")[-300:])
        # budget at exactly the measured peak: the cap is
        # hard but not padded, so this still passes
        if dst.exists():
            dst.unlink()
        r = run(["--disk-budget", str(peak), OPT]
                + list(NS) +
                ["--mask", str(pf), str(src), str(dst)])
        d3 = disk_line(r.stderr)
        check("short-50k compat-flag budget at exactly the "
              "measured peak passes (cap not padded)",
              r.returncode == 0 and d3 and d3[0] == peak
              and d3[2] == peak
              and b"below_estimate_opt_in=used" in r.stderr
              and not leftovers(),
              r.stderr.decode(errors="replace")[-300:])
        # one byte under the peak and well under it: live
        # cap refuses, sentinel untouched, cleaned up
        for label, budget in (("peak-1", peak - 1),
                              ("peak-half", peak // 2)):
            dst.write_bytes(b"SENTINEL")
            r = run(["--disk-budget", str(budget), OPT]
                    + list(NS) +
                    ["--mask", str(pf), str(src), str(dst)])
            check(f"short-50k compat-flag budget {label} "
                  "refuses on live cap, sentinel "
                  "untouched, no leftovers, refusal "
                  "notes the flag",
                  r.returncode == 2
                  and dst.read_bytes() == b"SENTINEL"
                  and b"disk budget exceeded" in r.stderr
                  and b"below_estimate_opt_in=used"
                  in r.stderr
                  and b"below preflight estimate"
                  not in r.stderr
                  and not leftovers(),
                  r.stderr.decode(errors="replace")[-300:])
    src.unlink()
    if dst.exists():
        dst.unlink()

    # --- 4: copy / values take the same live cap ---
    src, _pf = write("modes", join_sql)
    copy_est = in_len + 1048576
    copy_below = in_len + 524288
    dst = OUT / "modes.copy.sql"
    if dst.exists():
        dst.unlink()
    r = run(["--disk-budget", str(copy_below),
             "--copy", str(src), str(dst)])
    d = disk_line(r.stderr)
    check("copy budget below estimate without flag "
          "passes as live cap, receipt live_cap, output "
          "identical to input, no leftovers",
          r.returncode == 0 and d and d[0] == copy_below
          and d[1] == copy_est and d[2] <= copy_below
          and b"below_estimate_budget=live_cap" in r.stderr
          and dst.read_bytes() == join_sql.encode()
          and not leftovers(),
          r.stderr.decode(errors="replace")[-300:])
    dst.unlink()
    r = run(["--disk-budget", str(copy_below), OPT,
             "--copy", str(src), str(dst)])
    d = disk_line(r.stderr)
    check("copy compat flag below estimate passes, "
          "receipt used, output identical to input",
          r.returncode == 0 and d and d[0] == copy_below
          and d[1] == copy_est and d[2] <= copy_below
          and b"below_estimate_opt_in=used" in r.stderr
          and dst.read_bytes() == join_sql.encode()
          and not leftovers(),
          r.stderr.decode(errors="replace")[-300:])
    # copy budget below actual need refuses on live cap
    dst.write_bytes(b"SENTINEL")
    r = run(["--disk-budget", "100",
             "--copy", str(src), str(dst)])
    check("copy tiny budget refuses on live cap, "
          "sentinel untouched, no leftovers",
          r.returncode == 2
          and dst.read_bytes() == b"SENTINEL"
          and b"disk budget exceeded" in r.stderr
          and not leftovers(),
          r.stderr.decode(errors="replace")[-300:])
    # values: work dir lands in cwd, so run inside OUT and
    # check leftovers there; refusal prints nothing
    r = run(["--disk-budget", str(below), "--values",
             str(src)], cwd=OUT)
    d = disk_line(r.stderr)
    check("values budget below estimate without flag "
          "passes as live cap, receipt live_cap, stdout "
          "non-empty, no leftovers",
          r.returncode == 0 and r.stdout != b""
          and d and d[0] == below
          and d[1] == 6 * in_len + 16777216
          and b"below_estimate_budget=live_cap" in r.stderr
          and not leftovers(),
          r.stderr.decode(errors="replace")[-300:])
    r = run(["--disk-budget", str(below), OPT, "--values",
             str(src)], cwd=OUT)
    d = disk_line(r.stderr)
    check("values compat flag below estimate passes, "
          "receipt used, stdout non-empty, no leftovers",
          r.returncode == 0 and r.stdout != b""
          and d and d[0] == below
          and d[1] == 6 * in_len + 16777216
          and b"below_estimate_opt_in=used" in r.stderr
          and not leftovers(),
          r.stderr.decode(errors="replace")[-300:])
    r = run(["--disk-budget", "100", "--values",
             str(src)], cwd=OUT)
    check("values budget below actual need refuses on "
          "live cap without flag, stdout empty, "
          "no leftovers",
          r.returncode == 2 and r.stdout == b""
          and b"disk budget exceeded" in r.stderr
          and b"below_estimate_budget=live_cap" in r.stderr
          and not leftovers(),
          r.stderr.decode(errors="replace")[-300:])

    # --- 5: snapshot live cap, compat flag accepted ---
    r = run(["--disk-budget", str(below), "--snapshot",
             str(src)], cwd=OUT)
    check("snapshot budget below estimate without flag "
          "passes (live cap), receipt live_cap",
          r.returncode == 0 and r.stdout != b""
          and b"below_estimate_budget=live_cap" in r.stderr
          and b"below_estimate_opt_in" not in r.stderr
          and not leftovers(),
          r.stderr.decode(errors="replace")[-300:])
    r = run(["--disk-budget", str(below), OPT,
             "--snapshot", str(src)], cwd=OUT)
    check("snapshot with compat flag passes (no-op, "
          "v19), receipt used, stdout non-empty, "
          "no leftovers",
          r.returncode == 0 and r.stdout != b""
          and b"below_estimate_opt_in=used" in r.stderr
          and not leftovers(),
          r.stderr.decode(errors="replace")[-300:])
    r = run(["--disk-budget", "100", "--snapshot",
             str(src)], cwd=OUT)
    check("snapshot budget below actual need still "
          "refuses on live cap, stdout empty",
          r.returncode == 2 and r.stdout == b""
          and b"disk budget exceeded" in r.stderr
          and not leftovers(),
          r.stderr.decode(errors="replace")[-300:])

    # --- 6: --chunk path ---
    r, dst = mask("chunk-plain", join_sql, join_pol,
                  extra=("--chunk", "7"))
    check("plain --chunk mask passes, output identical "
          "to plain output",
          r.returncode == 0 and join_ok(dst)
          and dst.read_bytes() == plain_out,
          r.stderr.decode(errors="replace")[-300:])
    for label, extra in (
            ("chunk-budget-optin",
             ("--chunk", "7", "--disk-budget", str(below),
              OPT)),
            ("chunk-optin-budget",
             (OPT, "--disk-budget", str(below),
              "--chunk", "7")),
            ("split-budget-optin",
             ("--split", "123", "--disk-budget",
              str(below), OPT))):
        r, dst = mask(label, join_sql, join_pol,
                      extra=extra, sentinel=True)
        check(f"{label} refuses rc 2 (in-memory "
              "diagnostic has no disk budget to enforce), "
              "sentinel untouched",
              r.returncode == 2
              and dst.read_bytes() == b"SENTINEL"
              and not leftovers(),
              r.stderr.decode(errors="replace")[-300:])

    # check/lex-only: explicit budget is a live cap there
    # too (no disk receipt in those modes, as before); a
    # tiny budget does not refuse preflight -- those modes
    # create no temp/spill to cap
    r = run(["--disk-budget", "100", "--check", str(src)])
    check("check tiny budget without flag passes "
          "(live cap, nothing to cap, no preflight)",
          r.returncode == 0
          and b"below preflight estimate" not in r.stderr,
          r.stderr.decode(errors="replace")[-300:])
    r = run(["--disk-budget", "100", OPT, "--check",
             str(src)])
    check("check compat flag below estimate passes",
          r.returncode == 0,
          r.stderr.decode(errors="replace")[-300:])
    r = run(["--disk-budget", "100", OPT, "--lex-only",
             str(src)])
    check("lex-only compat flag below estimate passes",
          r.returncode == 0,
          r.stderr.decode(errors="replace")[-300:])

    # --- 7: usage errors ---
    src, pf = write("usage", join_sql, join_pol)
    usage_cases = [
        ("optin-without-budget", [OPT]),
        ("optin-duplicate",
         ["--disk-budget", str(below), OPT, OPT]),
        ("budget-duplicate-with-optin",
         ["--disk-budget", str(below), OPT,
          "--disk-budget", str(below)]),
        ("budget-zero-with-optin",
         ["--disk-budget", "0", OPT]),
        ("budget-nonnumeric-with-optin",
         ["--disk-budget", "12x", OPT]),
        ("optin-equals-value",
         ["--disk-budget", str(below), OPT + "=1"]),
        ("optin-after-mode", None),  # built below
    ]
    for label, extra in usage_cases:
        dst = OUT / f"usage-{label}.out.sql"
        dst.write_bytes(b"SENTINEL")
        if extra is None:
            args = (["--disk-budget", str(below)]
                    + list(NS) +
                    ["--mask", str(pf), str(src), str(dst),
                     OPT])
        else:
            args = (extra + list(NS) +
                    ["--mask", str(pf), str(src), str(dst)])
        r = run(args)
        check(f"usage {label} refuses rc 2, sentinel "
              "untouched, no leftovers",
              r.returncode == 2
              and dst.read_bytes() == b"SENTINEL"
              and not leftovers(),
              r.stderr.decode(errors="replace")[-300:])
    r = run(["--help"])
    check("--help documents live-cap budget + compat flag",
          OPT.encode() in r.stderr
          and b"below_estimate_opt_in" in r.stderr
          and b"below_estimate_budget=live_cap" in r.stderr
          and b"never refused preflight" in r.stderr
          and b"compatibility no-op" in r.stderr)

    # --- 8: README ---
    readme = (ROOT / "README.md").read_text()
    check("README documents live-cap budget + compat flag",
          OPT in readme
          and "below_estimate_opt_in=used" in readme
          and "below_estimate_budget=live_cap" in readme)
    check("README lists gate18",
          "python3 gate18.py" in readme)

    failed = [n for n, ok in results if not ok]
    print(f"gate18: {len(results) - len(failed)}/"
          f"{len(results)} passed")
    if failed:
        print("FAILED: " + "; ".join(failed))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
