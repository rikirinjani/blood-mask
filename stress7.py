#!/usr/bin/env python3
"""blood-mask v7 memory scaling (reviewer seq 804 / reviewer seq 803).

Synthetic only. Isolated child RSS (fresh helper parent --
RUSAGE_CHILDREN in a fat parent carries the parent's own
pages via vfork, which produced the v6 78.9 MiB artifact).

  python3 stress7.py phones 1 2 4 8   # M distinct phones, same table
  python3 stress7.py mixed 4          # GiB mixed dump

Files are generated under stress-work/, measured, verified
(distinct counts, sampled originals absent, no leftovers),
and deleted. Phase VmHWM via BLOOD_MASK_DEBUG_RSS=1.
"""
import os
import pathlib
import re
import shutil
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


def phones(millions):
    n = millions * 1000000
    src = WORK / f"phones{millions}m.sql"
    dst = WORK / f"phones{millions}m.masked.sql"
    pol = WORK / "phones.policy"
    pol.write_text(
        "`shop_made_up`.`accounts`.`id` keep\n"
        "`shop_made_up`.`accounts`.`phone` mask link=phone len=15\n")
    t0 = time.time()
    with open(src, "w") as f:
        f.write("USE `shop_made_up`;\nCREATE TABLE `accounts` "
                "(`id` int NOT NULL, `phone` varchar(15) "
                "DEFAULT NULL, PRIMARY KEY (`id`)) "
                "ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 "
                "COLLATE=utf8mb4_general_ci;\n")
        for start in range(0, n, 10000):
            rows = ",".join(
                f"({i},'555-{i:07d}')"
                for i in range(start, min(start + 10000, n)))
            f.write(f"INSERT INTO `accounts` VALUES {rows};\n")
    gen = time.time() - t0
    size = src.stat().st_size
    rc, wall, rss, phases, err = measure(
        ["--namespace", "shop-made-up", "--mask", str(pol),
         str(src), str(dst)])
    distinct_ok = f"values={n}" in err
    sample_absent = dst.exists() and not contains(
        dst, f"555-{n - 1:07d}")
    print(f"phones {millions}M rows={n} input={size}B gen={gen:.1f}s "
          f"rc={rc} wall={wall:.1f}s isolated_rss={rss:.1f}MiB "
          f"distinct_ok={distinct_ok} "
          f"sample_absent={sample_absent} "
          f"leftovers={leftovers()}")
    print(f"  phases MiB: " + " ".join(
        f"{p}={int(k)/1024:.1f}" for p, k in phases))
    for line in err.splitlines():
        if line.startswith("disk "):
            print(" ", line)
    for p in (src, dst):
        if p.exists():
            p.unlink()
    return rc == 0 and distinct_ok and sample_absent \
        and not leftovers()


NAMES = ["anna", "rose", "mark", "john",
         "mary", "paul", "adam", "lily"]
NOTE = ("the quick brown fox jumps over the lazy dog "
        "pack my box with five dozen liquor jugs " * 3).strip()


def mixed(gib):
    target = gib * 1024 ** 3
    src = WORK / f"mixed{gib}g.sql"
    dst = WORK / f"mixed{gib}g.masked.sql"
    pol = WORK / "mixed.policy"
    pol.write_text(
        "`synthetic`.`people`.`id` keep\n"
        "`synthetic`.`people`.`email` mask link=email\n"
        "`synthetic`.`people`.`phone` mask link=phone len=15\n"
        "`synthetic`.`people`.`first_name` mask link=first_name\n"
        "`synthetic`.`people`.`born` null\n"
        "`synthetic`.`people`.`note` keep\n")
    header = (
        "USE `synthetic`;\nCREATE TABLE `people` "
        "(`id` bigint NOT NULL, `email` varchar(255) COLLATE "
        "utf8mb4_general_ci, `phone` varchar(15) COLLATE "
        "utf8mb4_general_ci, `first_name` varchar(50) COLLATE "
        "utf8mb4_general_ci, `born` date DEFAULT NULL, "
        "`note` varchar(255), PRIMARY KEY (`id`)) "
        "ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\n")
    t0 = time.time()
    rows = 0
    size = 0
    with open(src, "w") as f:
        f.write(header)
        size += len(header)
        while size < target:
            batch = []
            for i in range(rows, rows + 5000):
                batch.append(
                    f"({i},'user{i}@example.test',"
                    f"'555-{i % 10000000:07d}',"
                    f"'{NAMES[i % 8]}',"
                    f"'19{60 + i % 40:02d}-{1 + i % 12:02d}-"
                    f"{1 + i % 28:02d}','{NOTE}')")
            line = ("INSERT INTO `people` VALUES "
                    + ",".join(batch) + ";\n")
            f.write(line)
            size += len(line)
            rows += 5000
    gen = time.time() - t0
    print(f"mixed {gib}GiB rows={rows} input={size}B "
          f"gen={gen:.1f}s disk_free="
          f"{shutil.disk_usage(ROOT).free / 2**30:.0f}GiB",
          flush=True)
    rc, wall, rss, phases, err = measure(
        ["--namespace", "synthetic", "--mask", str(pol),
         str(src), str(dst)])
    distinct_ok = f"email values={rows}" in err
    sample_absent = dst.exists() and not contains(
        dst, f"user{rows - 1}@example.test")
    print(f"mixed {gib}GiB rc={rc} wall={wall:.1f}s "
          f"isolated_rss={rss:.1f}MiB distinct_ok={distinct_ok} "
          f"sample_absent={sample_absent} "
          f"leftovers={leftovers()}")
    print(f"  phases MiB: " + " ".join(
        f"{p}={int(k)/1024:.1f}" for p, k in phases))
    for line in err.splitlines():
        if line.startswith(("disk ", "distinct", "leak_span")):
            print(" ", line)
    for p in (src, dst):
        if p.exists():
            p.unlink()
    return rc == 0 and distinct_ok and sample_absent \
        and not leftovers()


def main():
    WORK.mkdir(exist_ok=True)
    mode = sys.argv[1] if len(sys.argv) > 1 else "phones"
    sizes = [int(a) for a in sys.argv[2:]] or [1]
    ok = True
    for n in sizes:
        ok = (phones(n) if mode == "phones" else mixed(n)) and ok
    print("stress7 done, ok =", ok)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
