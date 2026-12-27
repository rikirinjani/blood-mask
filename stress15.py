#!/usr/bin/env python3
"""blood-mask v15 scale measurement.

Synthetic only. 8M rows x four masked columns (id, email,
phone, city -- all distinct) plus a kept note, at the
default disk budget. Isolated child RSS (fresh helper
parent, as stress7.py), phase VmHWM via
BLOOD_MASK_DEBUG_RSS=1. The generated dump and masked
output are verified (distinct counts, sampled originals
absent, no work-dir leftovers) and deleted.

  python3 stress15.py            # 8M rows
  python3 stress15.py 1          # 1M rows (smoke)

A refusal at the default disk budget is a measurement
result, not a script failure: rc, budget, estimate,
peak_observed, wall and RSS are printed either way.
"""
import os
import pathlib
import re
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent
WORK = ROOT / "stress-work"
HELPER = (
    "import resource,subprocess,sys,time,os;"
    "t0=time.time();"
    "r=subprocess.run(sys.argv[1:],capture_output=True,"
    "env={**os.environ,'BLOOD_MASK_KEY':"
    "'synthetic-test-key-not-a-secret-0123456789',"
    "'BLOOD_MASK_DEBUG_RSS':'1'});"
    "print(f'rc={r.returncode} wall={time.time()-t0:.2f} "
    "rss_mib={resource.getrusage(resource.RUSAGE_CHILDREN)"
    ".ru_maxrss/1024:.1f}');"
    "sys.stdout.write(r.stderr.decode())")


def measure(args):
    hr = subprocess.run([sys.executable, "-c", HELPER,
                         str(ROOT / "mask")] + args,
                        capture_output=True, text=True)
    m = re.search(r"rc=(\d+) wall=([0-9.]+) rss_mib=([0-9.]+)",
                  hr.stdout)
    phases = re.findall(r"rss phase=(\w+) vmhwm_kib=(\d+)",
                        hr.stdout)
    return (int(m.group(1)), float(m.group(2)),
            float(m.group(3)), phases, hr.stdout)


def leftovers():
    return [p.name for p in WORK.iterdir()
            if ".blood-mask-" in p.name]


def contains(path, needle):
    data = needle.encode()
    tail = b""
    with open(path, "rb") as f:
        while True:
            chunk = f.read(1 << 20)
            if not chunk:
                return False
            if data in tail + chunk:
                return True
            tail = chunk[-len(data):]


def four(millions):
    n = millions * 1000000
    src = WORK / f"four{millions}m.sql"
    dst = WORK / f"four{millions}m.masked.sql"
    pol = WORK / "four.policy"
    pol.write_text(
        "`synthetic`.`people`.`id` mask link=id\n"
        "`synthetic`.`people`.`email` mask link=email\n"
        "`synthetic`.`people`.`phone` mask link=phone len=15\n"
        "`synthetic`.`people`.`city` mask link=city\n"
        "`synthetic`.`people`.`note` keep\n")
    t0 = time.time()
    with open(src, "w") as f:
        f.write(
            "USE `synthetic`;\nCREATE TABLE `people` "
            "(`id` varchar(50) COLLATE utf8mb4_general_ci, "
            "`email` varchar(255) COLLATE "
            "utf8mb4_general_ci, `phone` varchar(15) "
            "COLLATE utf8mb4_general_ci, `city` varchar(50) "
            "COLLATE utf8mb4_general_ci, `note` varchar(255)) "
            "ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\n")
        for start in range(0, n, 10000):
            rows = ",".join(
                f"('id{i}example','user{i}@example.test',"
                f"'555-{i:07d}','City{i}Example','note text')"
                for i in range(start, min(start + 10000, n)))
            f.write(f"INSERT INTO `people` VALUES {rows};\n")
    gen = time.time() - t0
    size = src.stat().st_size
    rc, wall, rss, phases, err = measure(
        ["--namespace", "synthetic", "--mask", str(pol),
         str(src), str(dst)])
    disk = re.search(
        r"disk budget=(\d+) estimate=(\d+) "
        r"peak_observed=(\d+)", err)
    distinct_ok = all(
        f"{col} values={n}" in err
        for col in ("id", "email", "phone", "city"))
    samples = [f"id{n - 1}example",
               f"user{n - 1}@example.test",
               f"555-{n - 1:07d}", f"City{n - 1}Example"]
    sample_absent = dst.exists() and not any(
        contains(dst, s) for s in samples)
    print(f"four {millions}M rows={n} masked_cols=4 "
          f"distinct_each={n} input={size}B gen={gen:.1f}s "
          f"rc={rc} wall={wall:.1f}s "
          f"isolated_rss={rss:.1f}MiB "
          f"distinct_ok={distinct_ok} "
          f"sample_absent={sample_absent} "
          f"leftovers={leftovers()}", flush=True)
    if disk:
        budget, estimate, peak = (int(disk.group(i))
                                  for i in (1, 2, 3))
        print(f"  disk budget={budget} estimate={estimate} "
              f"peak_observed={peak} "
              f"peak/input={peak / size:.2f}x "
              f"peak/budget={peak / budget:.2f}x")
    print("  phases MiB: " + " ".join(
        f"{p}={int(k) / 1024:.1f}" for p, k in phases))
    for line in err.splitlines():
        if line.startswith(("disk ", "distinct", "error:",
                            "leak", "warning")):
            print(" ", line)
    for p in (src, dst):
        if p.exists():
            p.unlink()
    return rc, distinct_ok, sample_absent, leftovers()


def main():
    WORK.mkdir(exist_ok=True)
    millions = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    rc, distinct_ok, sample_absent, left = four(millions)
    print(f"stress15 done rc={rc} distinct_ok={distinct_ok} "
          f"sample_absent={sample_absent} leftovers={left}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
