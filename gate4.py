#!/usr/bin/env python3
"""blood-mask v4 gate (reviewer seq 756 / reviewer seq 762).

Synthetic data only. Checks: spill privacy (0700 work dir /
0600 files observed live, killed run leaves private stale dir,
cleanup on success/refusal/write failure), disk budget
(explicit budget is a live cap, mid-run exceed refuses,
peak reported), 16 MiB literal RSS under 50 MiB, CHECK
constraint refusal by name with check-ok opt-out, fake
length/alphabet short-column refusal at CREATE time, Bloom
candidate exact verification, and the strict-mode synthetic
oracle dump for reviewer (<3 KB masked CREATE/INSERT, no originals).
"""
import os
import pathlib
import re
import resource
import shutil
import signal
import stat
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent
FIX = ROOT / "fixtures4"
OUT = ROOT / "out4"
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


def policy(entries):
    return "".join(f"`{db}`.`{t}`.`{c}` {action}\n"
                   for db, t, c, action in entries)


def mask(sql_name, sql, pol_text, out_name, env_key=True, extra=()):
    src = write(sql_name, sql)
    pol = write(sql_name + ".policy", pol_text)
    dst = OUT / out_name
    if dst.exists() and dst.is_file():
        dst.unlink()
    r = run(list(extra) + ["--mask", str(pol), str(src), str(dst)],
            env_key=env_key)
    return r, dst


def leftovers(directory):
    return sorted(p.name for p in directory.iterdir()
                  if ".blood-mask-" in p.name)


SMALL_SQL = """USE `synthetic`;
CREATE TABLE `t` (`id` int, `email` varchar(255) COLLATE utf8mb4_general_ci) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `t` VALUES (1,'zed@example.test'),(2,'other@example.test');
"""
SMALL_POL = policy([("synthetic", "t", "id", "keep"),
                    ("synthetic", "t", "email", "mask email")])


def main():
    FIX.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    if not (ROOT / "mask").exists():
        print("error: ./mask not built", file=sys.stderr)
        return 2
    sentinel = b"sentinel-do-not-touch"

    # ---------- CHECK constraints (reviewer 762) ----------
    check_sql = """USE `synthetic`;
CREATE TABLE `t` (`id` int, `phone` varchar(50) COLLATE utf8mb4_general_ci, CONSTRAINT `c1` CHECK (`phone` REGEXP '^08[0-9]+$')) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `t` VALUES (1,'08123456789');
"""
    pol = policy([("synthetic", "t", "id", "keep"),
                  ("synthetic", "t", "phone", "mask phone")])
    r, dst = mask("check-table.sql", check_sql, pol, "check-table.out.sql")
    check("check: table CHECK on masked column refuses by name, no output",
          r.returncode != 0 and not dst.exists()
          and b"CHECK constraint on masked column `synthetic`.`t`.`phone`"
          in r.stderr and not leftovers(OUT),
          r.stderr.decode().strip().splitlines()[-1] if r.stderr else "")
    pol_ok = policy([("synthetic", "t", "id", "keep"),
                     ("synthetic", "t", "phone", "mask phone check-ok")])
    r, dst = mask("check-ok.sql", check_sql, pol_ok, "check-ok.out.sql")
    check("check: check-ok opt-out passes, pattern literal kept, fake in",
          r.returncode == 0 and b"m-" in dst.read_bytes()
          and b"'^08[0-9]+$'" in dst.read_bytes()
          and b"08123456789" not in dst.read_bytes(),
          r.stderr.decode().strip().splitlines()[-1] if r.stderr else "")
    col_sql = check_sql.replace(
        ", CONSTRAINT `c1` CHECK (`phone` REGEXP '^08[0-9]+$')",
        " CHECK (`phone` <> '')")
    r, dst = mask("check-col.sql", col_sql, pol, "check-col.out.sql")
    check("check: column-level CHECK on masked column refuses",
          r.returncode != 0 and not dst.exists()
          and b"CHECK constraint" in r.stderr)
    keep_sql = """USE `synthetic`;
CREATE TABLE `t` (`id` int, `email` varchar(255) COLLATE utf8mb4_general_ci, `age` int, CHECK (`age` >= 0)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `t` VALUES (1,'zed@example.test',42);
"""
    pol_keep = policy([("synthetic", "t", "id", "keep"),
                       ("synthetic", "t", "email", "mask email"),
                       ("synthetic", "t", "age", "keep")])
    r, dst = mask("check-keep.sql", keep_sql, pol_keep, "check-keep.out.sql")
    check("check: CHECK over keep columns only passes",
          r.returncode == 0 and b"zed@example.test" not in dst.read_bytes())
    r, dst = mask("check-marker.sql", check_sql,
                  policy([("synthetic", "t", "id", "keep"),
                          ("synthetic", "t", "phone", "marker")]),
                  "check-marker.out.sql")
    check("check: CHECK on marker column refuses",
          r.returncode != 0 and not dst.exists())

    # ---------- fake length / alphabet (reviewer 762) ----------
    def short_case(name, decl, action, row="(1,NULL)"):
        sql = (f"USE `synthetic`;\nCREATE TABLE `t` (`id` int, "
               f"`code` {decl}) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\n"
               f"INSERT INTO `t` VALUES {row};\n")
        return mask(name + ".sql", sql,
                    policy([("synthetic", "t", "id", "keep"),
                            ("synthetic", "t", "code", action)]),
                    name + ".out.sql")

    r, dst = short_case("short20", "varchar(20) COLLATE utf8mb4_general_ci",
                        "mask code")
    check("fake: varchar(20) mask refuses at CREATE even all-NULL, named",
          r.returncode != 0 and not dst.exists()
          and b"column too short for fake: `synthetic`.`t`.`code` "
              b"declared 20 needs 31" in r.stderr,
          r.stderr.decode().strip().splitlines()[-1] if r.stderr else "")
    r, dst = short_case("short30", "varchar(30) COLLATE utf8mb4_general_ci",
                        "mask code", "(1,'abc@example.test')")
    check("fake: varchar(30) mask refuses (needs 31)",
          r.returncode != 0 and not dst.exists())
    r, dst = short_case("fit31", "varchar(31) COLLATE utf8mb4_general_ci",
                        "mask code", "(1,'abc@example.test')")
    out = dst.read_bytes() if dst.exists() else b""
    fakes = re.findall(rb"'(m-[0-9a-z]{29})'", out)
    check("fake: varchar(31) fits exactly, lowercase base36 alphabet, 31 chars",
          r.returncode == 0 and len(fakes) == 1 and len(fakes[0]) == 31
          and fakes[0] == fakes[0].lower())
    r, dst = short_case("marker5", "varchar(5) COLLATE utf8mb4_general_ci",
                        "marker", "(1,'abcde')")
    check("fake: varchar(5) marker refuses (needs 6)",
          r.returncode != 0 and not dst.exists()
          and b"declared 5 needs 6" in r.stderr)
    r, dst = short_case("enum-mask", "enum('a','b')", "mask code",
                        "(1,'a')")
    check("fake: mask on enum refuses at CREATE (non-text, body literal)",
          r.returncode != 0 and not dst.exists())

    # ---------- disk budget (reviewer 756) ----------
    src = write("budget.sql", SMALL_SQL)
    polp = write("budget.sql.policy", SMALL_POL)
    dst = OUT / "budget.out.sql"
    dst.write_bytes(sentinel)
    before = leftovers(OUT)
    r = run(["--disk-budget", "100", "--mask", str(polp), str(src), str(dst)])
    check("disk: explicit budget below estimate is a live cap "
          "(tiny budget refuses on live temp/spill, dest untouched)",
          r.returncode != 0 and dst.read_bytes() == sentinel
          and leftovers(OUT) == before
          and b"disk budget exceeded" in r.stderr
          and b"below_estimate_budget=live_cap" in r.stderr,
          r.stderr.decode().strip())
    _in = len(SMALL_SQL.encode())
    est = (6 * _in + 8388608 + min(6 * _in, 201326592)
           + 18 * _in)  # keep+mask allowance (v19: 18x)
    r = run(["--disk-budget", str(est), "--mask", str(polp), str(src),
             str(dst)])
    m = re.search(rb"disk budget=(\d+) estimate=(\d+) peak_observed=(\d+)",
                  r.stderr)
    check("disk: budget at estimate passes, peak reported within budget",
          r.returncode == 0 and m and int(m.group(3)) <= int(m.group(1))
          and int(m.group(2)) == est and not leftovers(OUT),
          r.stderr.decode().strip().splitlines()[0] if r.stderr else "")
    # mid-run exceed: many tiny masked values, live temp+spill is
    # ~27x input; an explicit budget at the old v17 12x-term
    # estimate is a live cap below the v19 18x estimate and
    # still refuses mid-run (not preflight)
    ncols, nrows = 40, 20000
    cols = ", ".join(f"`c{i}` varchar(50) COLLATE utf8mb4_general_ci"
                     for i in range(ncols))
    row = "(" + ",".join(["%d"] + ["'a'"] * ncols) + ")"
    rows = ",".join(row % i for i in range(nrows))
    wide_sql = (f"USE `synthetic`;\nCREATE TABLE `w` (`id` int, {cols}) "
                f"ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\n"
                f"INSERT INTO `w` VALUES {rows};\n")
    wide_pol = policy([("synthetic", "w", "id", "keep")] +
                      [("synthetic", "w", f"c{i}", f"mask c{i}")
                       for i in range(ncols)])
    src = write("wide.sql", wide_sql)
    polp = write("wide.sql.policy", wide_pol)
    dst = OUT / "wide.out.sql"
    dst.write_bytes(sentinel)
    _win = len(wide_sql.encode())
    budget = (6 * _win + 8388608 + min(6 * _win, 201326592)
              + 12 * _win)  # explicit live cap at old 12x estimate
    r = run(["--disk-budget", str(budget), "--mask", str(polp), str(src),
             str(dst)])
    check("disk: mid-run live spill over budget refuses, dest untouched",
          r.returncode != 0 and dst.read_bytes() == sentinel
          and b"disk budget exceeded" in r.stderr
          and not leftovers(OUT),
          r.stderr.decode().strip().splitlines()[-1] if r.stderr else "")

    # forced write failure: destination untouched, work dir removed
    def limit_fsize():
        signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
        resource.setrlimit(resource.RLIMIT_FSIZE, (4096, 4096))

    many = ",".join(f"({i},'user{i}@example.test')" for i in range(5000))
    fail_sql = SMALL_SQL.replace(
        "(1,'zed@example.test'),(2,'other@example.test')", many)
    src = write("write-fail.sql", fail_sql)
    polp = write("write-fail.sql.policy", SMALL_POL)
    dst = OUT / "write-fail.out.sql"
    dst.write_bytes(sentinel)
    r = run(["--mask", str(polp), str(src), str(dst)],
            preexec_fn=limit_fsize)
    check("disk: forced write failure, dest untouched, work dir removed",
          r.returncode != 0 and dst.read_bytes() == sentinel
          and not leftovers(OUT),
          r.stderr.decode().strip().splitlines()[-1] if r.stderr else "")
    # invalid destination directory
    r = run(["--mask", str(polp), str(src),
             str(OUT / "no-such-dir" / "out.sql")])
    check("disk: output in missing directory refuses, nothing left",
          r.returncode != 0 and not leftovers(OUT))

    # ---------- spill privacy live + killed run (reviewer 756) ----------
    n = 500000
    rows = ",".join(f"({i},'user{i}@example.test')" for i in range(n))
    big_sql = SMALL_SQL.replace(
        "(1,'zed@example.test'),(2,'other@example.test')", rows)
    src = write("big.sql", big_sql)
    polp = write("big.sql.policy", SMALL_POL)
    dst = OUT / "big.out.sql"
    dst.write_bytes(sentinel)
    env = dict(os.environ)
    env.update(KEY)
    proc = subprocess.Popen([str(ROOT / "mask"), "--mask", str(polp),
                             str(src), str(dst)],
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, env=env)
    work = None
    deadline = time.time() + 30
    while time.time() < deadline and proc.poll() is None:
        for p in OUT.iterdir():
            if p.name.endswith(".work") and p.is_dir():
                work = p
                break
        if work is not None:
            break
        time.sleep(0.005)
    modes_ok = False
    detail = "work dir not observed"
    if work is not None:
        # let spill files appear, then inspect modes live
        for _ in range(200):
            if any(work.iterdir()):
                break
            time.sleep(0.005)
        dmode = stat.S_IMODE(work.stat().st_mode)
        fmodes = [stat.S_IMODE(p.stat().st_mode)
                  for p in work.iterdir() if p.is_file()]
        modes_ok = dmode == 0o700 and fmodes and all(
            m == 0o600 for m in fmodes)
        detail = f"dir={oct(dmode)} files={[oct(m) for m in fmodes[:4]]}"
    check("privacy: live work dir 0700, spill/temp files 0600",
          modes_ok, detail)
    if proc.poll() is None:
        proc.kill()
    proc.wait()
    stale = [p for p in OUT.iterdir() if p.name.endswith(".work")]
    stale_ok = (len(stale) == 1
                and stat.S_IMODE(stale[0].stat().st_mode) == 0o700
                and dst.read_bytes() == sentinel)
    check("privacy: killed run leaves identifiable 0700 stale dir, "
          "dest untouched", stale_ok,
          f"stale={[p.name for p in stale]}")
    for p in stale:  # gate cleans up its own stale dir manually
        shutil.rmtree(p)
    check("privacy: no leftovers after manual stale cleanup",
          not leftovers(OUT))

    # ---------- Bloom candidates exact-verified (reviewer 756) ----------
    n2 = 80000
    rows = ",".join(f"({i},'user{i}@example.test')" for i in range(n2))
    spill_sql = SMALL_SQL.replace(
        "(1,'zed@example.test'),(2,'other@example.test')", rows)
    # comment full of 8-byte needle prefixes (Bloom hits) but no
    # full original: exact verification must not reject
    prefixes = " ".join(f"user{i:04d}"[:8] for i in range(0, n2, 80))
    r, dst = mask("bloom-cand.sql",
                  spill_sql + f"-- prefixes {prefixes}\n",
                  SMALL_POL, "bloom-cand.out.sql")
    check("bloom: prefix candidates exact-verified, clean run passes",
          r.returncode == 0 and not leftovers(OUT),
          r.stderr.decode().strip().splitlines()[-1] if r.stderr else "")

    # ---------- 16 MiB literal RSS (reviewer 756) ----------
    body = "a" * (16 * 1024 * 1024)
    lit_sql = ("USE `synthetic`;\nCREATE TABLE `t` (`id` int, "
               "`body` longtext COLLATE utf8mb4_general_ci) "
               "ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\n"
               f"INSERT INTO `t` VALUES (1,'{body}');\n")
    src = write("literal.sql", lit_sql)
    polp = write("literal.sql.policy",
                 policy([("synthetic", "t", "id", "keep"),
                         ("synthetic", "t", "body", "mask body")]))
    dst = OUT / "literal.out.sql"
    if dst.exists():
        dst.unlink()
    t0 = time.time()
    helper = ("import resource,subprocess,sys,os;"
              "r=subprocess.run(sys.argv[1:],capture_output=True,"
              "env={**os.environ,'BLOOD_MASK_KEY':"
              "'synthetic-test-key-not-a-secret-0123456789'});"
              "print(r.returncode,"
              "resource.getrusage(resource.RUSAGE_CHILDREN)"
              ".ru_maxrss/1024)")
    hr = subprocess.run([sys.executable, "-c", helper, str(ROOT / "mask"),
                         "--mask", str(polp), str(src), str(dst)],
                        capture_output=True, text=True)
    rc_s, rss_s = hr.stdout.strip().split()
    rss = float(rss_s)
    check("literal: 16 MiB single literal mask RSS under 50 MiB",
          int(rc_s) == 0 and rss < 50
          and dst.exists() and b"m-" in dst.read_bytes()
          and not leftovers(OUT),
          f"rss={rss:.1f}MiB wall={time.time()-t0:.2f}s")

    # ---------- strict-mode oracle dump for reviewer (762) ----------
    oracle_sql = """/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
USE `synthetic`;
CREATE TABLE `accounts` (`id` int NOT NULL, `email` varchar(255) COLLATE utf8mb4_general_ci, `phone` varchar(31) COLLATE utf8mb4_general_ci, `code` varchar(31) COLLATE utf8mb4_general_ci, `status` varchar(10), `joined` date, `doc` json, `note` text COLLATE utf8mb4_general_ci, `age` int, PRIMARY KEY (`id`), UNIQUE KEY `uq_email` (`email`), UNIQUE KEY `uq_code` (`code`), CHECK (`age` >= 0)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `accounts` VALUES (1,'zed@example.test','08123456789','CODE-ONE','a','2024-01-02','{"k":1}','hello note',42),(2,'other@example.test','08987654321','code-two','b','2024-02-03','null','NULL',7),(3,NULL,NULL,NULL,'a','2024-03-04',NULL,'',0),(4,'third@example.test','08111111111','CODE-THREE','b','2024-04-05','"plain"','',9);
CREATE TABLE `orders` (`id` int NOT NULL, `email` varchar(255) COLLATE utf8mb4_general_ci, `amount` decimal(10,2), PRIMARY KEY (`id`), KEY `idx_email` (`email`)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `orders` VALUES (10,'Zed@Example.test ',12.50),(11,'other@example.test',3.25),(12,'nobody@example.test',1.00);
"""
    oracle_pol = policy([
        ("synthetic", "accounts", "id", "keep"),
        ("synthetic", "accounts", "email", "mask email"),
        ("synthetic", "accounts", "phone", "mask phone"),
        ("synthetic", "accounts", "code", "mask code"),
        ("synthetic", "accounts", "status", "keep"),
        ("synthetic", "accounts", "joined", "keep"),
        ("synthetic", "accounts", "doc", "mask doc"),
        ("synthetic", "accounts", "note", "mask note"),
        ("synthetic", "accounts", "age", "keep"),
        ("synthetic", "orders", "id", "keep"),
        ("synthetic", "orders", "email", "mask email"),
        ("synthetic", "orders", "amount", "keep"),
    ])
    src = write("strict-oracle.sql", oracle_sql)
    polp = write("strict-oracle.sql.policy", oracle_pol)
    dst = FIX / "strict-oracle.masked.sql"
    if dst.exists():
        dst.unlink()
    r = run(["--mask", str(polp), str(src), str(dst)])
    masked = dst.read_bytes() if dst.exists() else b""
    originals = [b"zed@example.test", b"other@example.test",
                 b"third@example.test", b"nobody@example.test",
                 b"08123456789", b"CODE-ONE", b"hello note"]
    # join preservation locally: orders row 10 email fake must
    # equal accounts row 1 email fake (ci + trailing space fold)
    fakes = re.findall(rb"m-[0-9a-z]{29}", masked)
    check("oracle: strict synthetic masked dump <3KB, no originals, "
          "join fake shared",
          r.returncode == 0 and 0 < len(masked) < 3072
          and all(o.lower() not in masked.lower() for o in originals)
          and len(fakes) == 19 and len(set(fakes)) == 16
          and b"distinct domain=email values=4" in r.stderr,
          f"bytes={len(masked)} fakes={len(fakes)} "
          + r.stderr.decode().strip().splitlines()[-1] if r.stderr else "")

    print(f"\nround-4 gate: {checks - len(failures)}/{checks} checks passed")
    if failures:
        print("failed:", ", ".join(failures))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
