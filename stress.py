#!/usr/bin/env python3
"""blood-mask v3 stress: same-row-width synthetic dumps, one
extended INSERT with distinct small rows, at increasing sizes.
Reports peak RSS (child ru_maxrss) and wall time per size/mode,
verifies distinct count + sampled originals absent + no temp
leftovers, and cleans up each synthetic after measuring.
Synthetic data only.
"""
import os
import pathlib
import shutil
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent
WORK = ROOT / "stress-work"
KEY = {"BLOOD_MASK_KEY": "synthetic-test-key-not-a-secret-0123456789"}
HEADER = ("USE `synthetic`;\n"
          "CREATE TABLE `t` (`id` int, `email` varchar(255) "
          "COLLATE utf8mb4_general_ci) ENGINE=InnoDB "
          "DEFAULT CHARSET=utf8mb4;\n"
          "INSERT INTO `t` VALUES ")
POLICY = "`synthetic`.`t`.`id` keep\n`synthetic`.`t`.`email` mask email\n"

HELPER = """
import resource, subprocess, sys, time, os
t0 = time.time()
r = subprocess.run(sys.argv[1:], capture_output=True,
                   env={**os.environ, "BLOOD_MASK_KEY":
                        "synthetic-test-key-not-a-secret-0123456789"})
wall = time.time() - t0
rss = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024
sys.stdout.write(r.stderr.decode())
print(f"MEASURE rc={r.returncode} wall={wall:.2f} rss_mib={rss:.1f}")
"""


def row(i):
    return f"({i:08d},'user{i:08d}@example.test')"


def generate(path, target_bytes):
    rows = 0
    with open(path, "w") as f:
        f.write(HEADER)
        size = len(HEADER)
        first = True
        buf = []
        buf_len = 0
        while size < target_bytes:
            r = ("" if first else ",") + row(rows)
            first = False
            buf.append(r)
            buf_len += len(r)
            size += len(r)
            rows += 1
            if buf_len > 1 << 20:
                f.write("".join(buf))
                buf = []
                buf_len = 0
        f.write("".join(buf))
        f.write(";\n")
    return rows


def measure(args):
    r = subprocess.run([sys.executable, "-c", HELPER, str(ROOT / "mask")]
                       + args, capture_output=True, text=True)
    lines = r.stdout.strip().splitlines()
    info = {}
    for line in lines:
        if line.startswith("MEASURE"):
            for part in line.split()[1:]:
                k, v = part.split("=")
                info[k] = float(v) if k != "rc" else int(v)
    return info, "\n".join(lines[:-1])


def leftovers():
    return [p.name for p in WORK.iterdir() if ".blood-mask-" in p.name
            or ".spill" in p.name or ".needle" in p.name
            or ".span" in p.name or ".short" in p.name
            or ".pseudo" in p.name]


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


def stress_size(mib, modes):
    target = mib * 1024 * 1024
    src = WORK / f"stress-{mib}.sql"
    dst = WORK / f"stress-{mib}.masked.sql"
    pol = WORK / "stress.policy"
    pol.write_text(POLICY)
    t0 = time.time()
    rows = generate(src, target)
    gen_s = time.time() - t0
    size = src.stat().st_size
    print(f"== {mib} MiB target: rows={rows} bytes={size} "
          f"gen={gen_s:.1f}s")
    results = {}
    for mode in modes:
        if mode == "mask":
            args = ["--mask", str(pol), str(src), str(dst)]
        elif mode == "lex":
            args = ["--lex-only", str(src)]
        elif mode == "check":
            args = ["--check", str(src)]
        elif mode == "values":
            args = ["--values", str(src)]
        info, stderr = measure(args)
        ok = info.get("rc") == 0
        extra = ""
        if mode == "mask" and ok:
            distinct_ok = f"distinct domain=email values={rows}" in stderr
            sample_absent = not contains(dst, "user00000001@example.test") \
                and not contains(dst, f"user{rows - 1:08d}@example.test")
            extra = (f"distinct_ok={distinct_ok} "
                     f"samples_absent={sample_absent} "
                     f"out_bytes={dst.stat().st_size}")
            ok = ok and distinct_ok and sample_absent
        print(f"   {mode}: rc={info.get('rc')} wall={info.get('wall')}s "
              f"peak_rss={info.get('rss_mib')}MiB {extra}")
        results[mode] = (info, ok)
        if dst.exists():
            dst.unlink()
    left = leftovers()
    print(f"   leftovers={left}")
    src.unlink()
    return results, not left


def literal_case():
    print("== 16 MiB single literal")
    src = WORK / "literal.sql"
    dst = WORK / "literal.masked.sql"
    pol = WORK / "literal.policy"
    pol.write_text("`synthetic`.`t`.`id` keep\n"
                   "`synthetic`.`t`.`body` mask body\n")
    body = "a" * (16 * 1024 * 1024)
    src.write_text(
        "USE `synthetic`;\nCREATE TABLE `t` (`id` int, `body` longtext "
        "COLLATE utf8mb4_general_ci) ENGINE=InnoDB "
        "DEFAULT CHARSET=utf8mb4;\n"
        f"INSERT INTO `t` VALUES (1,'{body}');\n")
    print(f"   bytes={src.stat().st_size}")
    for mode, args in [("mask", ["--mask", str(pol), str(src), str(dst)]),
                       ("roundtrip", [str(src), str(dst)])]:
        info, stderr = measure(args)
        print(f"   {mode}: rc={info.get('rc')} wall={info.get('wall')}s "
              f"peak_rss={info.get('rss_mib')}MiB")
        if dst.exists():
            dst.unlink()
    src.unlink()
    print(f"   leftovers={leftovers()}")


def main():
    sizes = [int(a) for a in sys.argv[1:]] or [2, 20, 200, 1000]
    WORK.mkdir(exist_ok=True)
    free = shutil.disk_usage(ROOT).free
    print(f"disk free: {free / 2**30:.1f} GiB")
    all_ok = True
    for mib in sizes:
        modes = ["lex", "check", "values", "mask"] if mib <= 20 \
            else ["mask"]
        _, ok = stress_size(mib, modes)
        all_ok = all_ok and ok
    literal_case()
    print("stress done, ok =", all_ok)
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
