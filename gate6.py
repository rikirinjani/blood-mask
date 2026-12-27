#!/usr/bin/env python3
"""blood-mask v6 gate (reviewer seq 788 / reviewer seq 791).

Synthetic only. Real server-written dumps from reviewer (seq
789/790, fixtures6/server-*.sql) masked and checked by exact
pair identity; m-base36 fake (len=15 = 67 bits); collation
class out of the HMAC; --namespace; key >= 32 bytes + key_id
receipt; kept enum/default/comment; GTID refusal naming
--set-gtid-purged=OFF; composite FK tuple + NULL; crafted
disk-budget exceed end to end; 1M distinct phones in
varchar(15) must finish (reviewer check).
"""
import os
import pathlib
import re
import resource
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent
FIX = ROOT / "fixtures6"
OUT = ROOT / "out6"
KEY = {"BLOOD_MASK_KEY": "synthetic-test-key-not-a-secret-0123456789"}
results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name +
          (("  " + detail) if detail and not cond else ""))


def run(args, env_key=True, extra_env=None):
    env = dict(os.environ)
    env.pop("BLOOD_MASK_KEY", None)
    if env_key:
        env.update(KEY)
    if extra_env:
        env.update(extra_env)
    return subprocess.run([str(ROOT / "mask")] + args,
                          capture_output=True, env=env)


def write(name, text):
    p = FIX / name
    p.write_text(text)
    return p


def mask(sql_name, sql, pol_text, out_name, extra=(), env_key=True,
         extra_env=None, sentinel=False):
    src = write(sql_name, sql) if sql is not None else FIX / sql_name
    pol = write(sql_name + ".policy", pol_text)
    dst = OUT / out_name
    if sentinel:
        dst.write_bytes(b"SENTINEL")
    elif dst.exists():
        dst.unlink()
    r = run(list(extra) + ["--mask", str(pol), str(src), str(dst)],
            env_key=env_key, extra_env=extra_env)
    return r, dst


def policy(entries):
    return "".join(f"`{d}`.`{t}`.`{c}` {a}\n" for d, t, c, a in entries)


def fakes(data):
    return re.findall(rb"m-[0-9a-z]+", data)


SERVER_POL = (FIX / "server.policy").read_text()


def main():
    FIX.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    if not (ROOT / "mask").exists():
        print("error: ./mask not built", file=sys.stderr)
        return 1

    # --- real server dumps (reviewer seq 789/790) ---
    masked = {}
    for name in ("server-maria", "server-mysql"):
        r, dst = mask(name + ".sql", None, SERVER_POL,
                      name + ".masked.out.sql",
                      extra=("--database", "shop_made_up",
                             "--namespace", "shop-made-up"))
        out = dst.read_bytes() if dst.exists() else b""
        masked[name] = out
        (FIX / (name + ".masked.sql")).write_bytes(out)
        fs = fakes(out)
        # accounts fakes per row: email,phone,full_name,doc
        # (NULLs skipped); orders email fakes last three
        check(f"{name}: real dump masks, distinct email4 phone2 "
              "full_name2 doc2",
              r.returncode == 0
              and b"distinct domain=ns:12:shop-made-up:email values=4"
              in r.stderr
              and b"distinct domain=ns:12:shop-made-up:phone values=2"
              in r.stderr
              and b"distinct domain=ns:12:shop-made-up:full_name values=2"
              in r.stderr
              and b"distinct domain=ns:12:shop-made-up:doc values=2"
              in r.stderr, r.stderr.decode().strip()[-300:])
        # exact pair identity (reviewer 788): order10->account1,
        # 11->2, 12->1, 13 NULL; orphans 0 by construction
        check(f"{name}: pairs 10->1 11->2 12->1, 13 NULL",
              len(fs) == 16 and fs[13] == fs[0] and fs[14] == fs[4]
              and fs[15] == fs[0] and b"(13,NULL,2.00)" in out)
        check(f"{name}: phone len=15 m-base36, note unchanged, "
              "originals absent",
              bool(re.search(rb"'m-[0-9a-z]{13}'", out))
              and b"bits=67" in r.stderr
              and b"safe_1pct~1.8e9" in r.stderr
              and b"it\\'s a \\\\ test" in out
              and b"row),(looks;like\\na new row" in out
              and b"alice@example" not in out.lower()
              and b"555-010" not in out
              and b"Alice Example" not in out)
        check(f"{name}: receipt key_id, no key, namespace domain",
              b"key_id=" in r.stderr
              and KEY["BLOOD_MASK_KEY"].encode() not in r.stderr
              and KEY["BLOOD_MASK_KEY"].encode() not in out)
    # class out of HMAC (reviewer 791 point 2): Alice fake identical
    # in general_ci (Maria) and 0900_ai_ci (MySQL) files
    fa = fakes(masked["server-maria"])
    fb = fakes(masked["server-mysql"])
    check("cross-collation: same address, one fake (general_ci "
          "== 0900_ai_ci)", fa and fb and fa[0] == fb[0]
          and fa[4] == fb[4])

    # --- kept enum/default/comment (reviewer 791 point 6) ---
    settings = (
        "USE `synthetic`;\n"
        "CREATE TABLE `settings` (`id` int NOT NULL, "
        "`state` enum('new','old') NOT NULL DEFAULT 'new', "
        "`label` varchar(20) DEFAULT 'none' "
        "COMMENT 'shown to staff', PRIMARY KEY (`id`)) "
        "ENGINE=InnoDB;\n"
        "INSERT INTO `settings` VALUES (1,'old','x'),(2,'new','y');\n")
    r, dst = mask("settings.sql", settings, policy([
        ("synthetic", "settings", "id", "keep"),
        ("synthetic", "settings", "state", "keep"),
        ("synthetic", "settings", "label", "keep")]),
        "settings.out.sql", extra=("--namespace", "synthetic"))
    check("kept: enum/default/comment table masks (all keep)",
          r.returncode == 0 and dst.exists()
          and b"enum('new','old')" in dst.read_bytes(),
          r.stderr.decode().strip())
    # masked default / masked enum still refuse
    for name, sql, col in (
        ("masked-default",
         "USE `synthetic`;\nCREATE TABLE `t` (`email` varchar(255) "
         "COLLATE utf8mb4_general_ci DEFAULT 'zed@example.test') "
         "ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\n"
         "INSERT INTO `t` VALUES ('a@example.test');\n", "email"),
        ("masked-enum",
         "USE `synthetic`;\nCREATE TABLE `t` (`email` "
         "enum('zed@example.test','other') "
         "COLLATE utf8mb4_general_ci) ENGINE=InnoDB "
         "DEFAULT CHARSET=utf8mb4;\n"
         "INSERT INTO `t` VALUES ('zed@example.test');\n", "email"),
    ):
        r, dst = mask(name + ".sql", sql, policy([
            ("synthetic", "t", col, "mask link=email")]),
            name + ".out.sql", extra=("--namespace", "synthetic"))
        check(f"kept: {name} still refuses, no output",
              r.returncode != 0 and not dst.exists())
    # v7: COMMENT on a masked column needs keep-meta; with it
    # the metadata passes, but a comment containing the masked
    # original is still caught by leak search
    comment_sql = (
        "USE `synthetic`;\nCREATE TABLE `t` (`email` varchar(255) "
        "COLLATE utf8mb4_general_ci COMMENT 'contact address') "
        "ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\n"
        "INSERT INTO `t` VALUES ('a@example.test');\n")
    r, dst = mask("comment-ok.sql", comment_sql, policy([
        ("synthetic", "t", "email", "mask link=email keep-meta")]),
        "comment-ok.out.sql", extra=("--namespace", "synthetic"))
    check("kept: COMMENT metadata on masked column passes "
          "with keep-meta (v7)",
          r.returncode == 0, r.stderr.decode().strip())
    leak_sql = comment_sql.replace("contact address",
                                   "zed@example.test")
    leak_sql = leak_sql.replace("a@example.test",
                                "zed@example.test")
    r, dst = mask("comment-leak.sql", leak_sql, policy([
        ("synthetic", "t", "email", "mask link=email keep-meta")]),
        "comment-leak.out.sql", extra=("--namespace", "synthetic"))
    check("kept: COMMENT containing masked original refuses "
          "(leak search)", r.returncode != 0 and not dst.exists())

    # --- key length + key_id + namespace (791.4 / 788) ---
    one_sql = (
        "USE `synthetic`;\nCREATE TABLE `t` (`email` varchar(255) "
        "COLLATE utf8mb4_general_ci) ENGINE=InnoDB "
        "DEFAULT CHARSET=utf8mb4;\n"
        "INSERT INTO `t` VALUES ('same@example.test');\n")
    one_pol = policy([("synthetic", "t", "email", "mask link=email")])
    for name, key in (("5-byte", "short"), ("31-byte", "x" * 31)):
        r, dst = mask("keylen.sql", one_sql, one_pol,
                      "keylen.out.sql",
                      extra=("--namespace", "synthetic"),
                      extra_env={"BLOOD_MASK_KEY": key})
        check(f"key: {name} key refuses, no output",
              r.returncode != 0 and not dst.exists()
              and b"under 32 bytes" in r.stderr)
    r1, d1 = mask("ns-a.sql", one_sql, one_pol, "ns-a.out.sql",
                  extra=("--namespace", "shop-a"))
    r2, d2 = mask("ns-b.sql", one_sql, one_pol, "ns-b.out.sql",
                  extra=("--namespace", "shop-b"))
    r3, d3 = mask("ns-none.sql", one_sql, one_pol, "ns-none.out.sql")
    f1 = fakes(d1.read_bytes()) if d1.exists() else []
    f2 = fakes(d2.read_bytes()) if d2.exists() else []
    f3 = fakes(d3.read_bytes()) if d3.exists() else []
    kid = re.findall(rb"key_id=([0-9a-f]{32})", r1.stderr)
    check("namespace: different namespace, different fake; "
          "key_id stable",
          r1.returncode == 0 and r2.returncode == 0
          and f1 and f2 and f1[0] != f2[0]
          and kid and kid == re.findall(rb"key_id=([0-9a-f]{32})",
                                        r2.stderr))
    check("namespace: no namespace warns, fake differs from "
          "namespaced", r3.returncode == 0 and f3
          and f3[0] != f1[0]
          and b"warning: no --namespace" in r3.stderr)

    # --- general_ci vs 0900 separate dumps, same fake ---
    fakes_by_coll = []
    for coll in ("utf8mb4_general_ci", "utf8mb4_0900_ai_ci"):
        sql = ("USE `synthetic`;\nCREATE TABLE `t` (`email` "
               f"varchar(255) COLLATE {coll}) ENGINE=InnoDB "
               "DEFAULT CHARSET=utf8mb4;\n"
               "INSERT INTO `t` VALUES ('Alice@Example.Test');\n")
        r, dst = mask(f"coll-{coll}.sql", sql, one_pol,
                      f"coll-{coll}.out.sql",
                      extra=("--namespace", "synthetic"))
        fakes_by_coll.append(
            fakes(dst.read_bytes()) if dst.exists() else [])
    check("cross-collation: separate dumps, one fake",
          len(fakes_by_coll) == 2 and fakes_by_coll[0]
          and fakes_by_coll[0][0] == fakes_by_coll[1][0])

    # --- composite FK tuple + NULL component (reviewer 788) ---
    comp_sql = (
        "USE `synthetic`;\n"
        "CREATE TABLE `p` (`a` varchar(50) COLLATE utf8mb4_general_ci, "
        "`b` varchar(50) COLLATE utf8mb4_general_ci, "
        "PRIMARY KEY (`a`,`b`)) ENGINE=InnoDB "
        "DEFAULT CHARSET=utf8mb4;\n"
        "CREATE TABLE `c` (`id` int, `a` varchar(50) "
        "COLLATE utf8mb4_general_ci, `b` varchar(50) "
        "COLLATE utf8mb4_general_ci, CONSTRAINT `fk` FOREIGN KEY "
        "(`a`,`b`) REFERENCES `p` (`a`,`b`)) ENGINE=InnoDB "
        "DEFAULT CHARSET=utf8mb4;\n"
        "INSERT INTO `p` VALUES ('alpha','one'),('beta','two');\n"
        "INSERT INTO `c` VALUES (1,'ALPHA','One'),(2,'beta',NULL),"
        "(3,NULL,'two');\n")
    r, dst = mask("fk-comp.sql", comp_sql, policy([
        ("synthetic", "p", "a", "mask link=ka"),
        ("synthetic", "p", "b", "mask link=kb"),
        ("synthetic", "c", "id", "keep"),
        ("synthetic", "c", "a", "mask link=ka"),
        ("synthetic", "c", "b", "mask link=kb")]),
        "fk-comp.out.sql", extra=("--namespace", "synthetic"))
    out = dst.read_bytes() if dst.exists() else b""
    fs = fakes(out)
    # parent tuples (fs0,fs1),(fs2,fs3); child (fs4,fs5),
    # (fs6,NULL),(NULL,fs7): tuple1 == parent1, NULLs stay
    check("fk composite: tuple mapping exact, NULL components "
          "stay NULL", r.returncode == 0 and len(fs) == 8
          and fs[4] == fs[0] and fs[5] == fs[1]
          and fs[6] == fs[2] and fs[7] == fs[3]
          and b",NULL)" in out and b"(3,NULL," in out,
          r.stderr.decode().strip())

    # --- GTID refusal names the way out (791.7) ---
    gtid_sql = (
        "SET @@GLOBAL.GTID_PURGED=/*!80000 '+'*/ "
        "'11111111-2222-3333-4444-555555555555:1-5';\n"
        + one_sql)
    r, dst = mask("gtid.sql", gtid_sql, one_pol, "gtid.out.sql",
                  extra=("--namespace", "synthetic"))
    check("gtid: refuses naming --set-gtid-purged=OFF",
          r.returncode != 0 and not dst.exists()
          and b"--set-gtid-purged=OFF" in r.stderr)

    # --- crafted disk-budget exceed, end to end (reviewer 788) ---
    # 2M single-column 5-char distinct codes: spill per row is
    # fixed-cost, input per row is 9 bytes, live temp+spill
    # passes the preflight estimate mid-run.
    n = 2000000
    rows = ",".join(f"('{i:05d}')" for i in range(n))
    sql = ("USE `s`;\nCREATE TABLE `t` (`code` varchar(50) "
           "COLLATE utf8mb4_general_ci) ENGINE=InnoDB "
           f"DEFAULT CHARSET=utf8mb4;\nINSERT INTO `t` VALUES {rows};\n")
    src = write("disk-exceed.sql", sql)
    size = len(sql.encode())
    est = 6 * size + 8388608 + min(6 * size, 201326592)
    r, dst = mask("disk-exceed.sql", None,
                  "`s`.`t`.`code` mask link=code\n",
                  "disk-exceed.out.sql",
                  extra=("--namespace", "disk-test",
                         "--disk-budget", str(est)),
                  sentinel=True)
    leftovers = list(OUT.glob("disk-exceed.out.sql.blood-mask-*"))
    check("disk: crafted exceed refuses mid-run, sentinel "
          "untouched, no leftovers",
          r.returncode != 0
          and dst.read_bytes() == b"SENTINEL"
          and b"disk budget exceeded" in r.stderr
          and not leftovers, r.stderr.decode().strip()[-200:])
    src.unlink()

    # --- 1M distinct phones varchar(15) must finish (791.3) ---
    n = 1000000
    parts = []
    for start in range(0, n, 10000):
        rows = ",".join(f"({i},'555-{i:07d}')"
                        for i in range(start, min(start + 10000, n)))
        parts.append(f"INSERT INTO `accounts` VALUES {rows};\n")
    sql = ("USE `shop_made_up`;\nCREATE TABLE `accounts` "
           "(`id` int NOT NULL, `phone` varchar(15) DEFAULT NULL, "
           "PRIMARY KEY (`id`)) ENGINE=InnoDB "
           "DEFAULT CHARSET=utf8mb4 "
           "COLLATE=utf8mb4_general_ci;\n" + "".join(parts))
    src = write("phones1m.sql", sql)
    # Isolated RSS: RUSAGE_CHILDREN in this process is the max
    # over every earlier child and, via vfork, can carry this
    # gate's own ~170 MiB (the 2M-row disk fixture strings) --
    # that artifact was the v6 "78.9 MiB phones" number. A
    # fresh helper parent measures the mask child alone.
    pol_path = FIX / "phones1m.sql.policy"
    pol_path.write_text(
        "`shop_made_up`.`accounts`.`id` keep\n"
        "`shop_made_up`.`accounts`.`phone` "
        "mask link=phone len=15\n")
    dst = OUT / "phones1m.out.sql"
    if dst.exists():
        dst.unlink()
    helper = (
        "import resource,subprocess,sys,time,os;"
        "t0=time.time();"
        "r=subprocess.run(sys.argv[1:],capture_output=True,"
        "env={**os.environ,'BLOOD_MASK_KEY':"
        "'synthetic-test-key-not-a-secret-0123456789'});"
        "print(f'rc={r.returncode} wall={time.time()-t0:.2f} "
        "rss_mib={resource.getrusage(resource.RUSAGE_CHILDREN)"
        ".ru_maxrss/1024:.1f}');"
        "sys.stdout.write(r.stderr.decode())")
    t0 = time.time()
    hr = subprocess.run(
        [sys.executable, "-c", helper, str(ROOT / "mask"),
         "--namespace", "shop-made-up", "--mask", str(pol_path),
         str(src), str(dst)], capture_output=True, text=True)
    wall = time.time() - t0
    m = re.search(r"rc=(\d+) wall=([0-9.]+) rss_mib=([0-9.]+)",
                  hr.stdout)
    rss = float(m.group(3)) if m else -1
    class R:  # minimal stand-in for the checks below
        returncode = int(m.group(1)) if m else 2
        stderr = hr.stdout.encode()
    r = R()
    out = dst.read_bytes() if dst.exists() else b""
    fs = re.findall(rb"'(m-[0-9a-z]{13})'", out)
    check("phones: 1M distinct varchar(15) finish, all distinct",
          r.returncode == 0 and len(fs) == n
          and len(set(fs)) == n,
          r.stderr.decode().strip()[-200:])
    print(f"phones1m wall={wall:.1f}s isolated_rss={rss:.1f}MiB "
          f"input={len(sql.encode())}B")
    src.unlink()
    if dst.exists():
        dst.unlink()

    passed = sum(1 for _, ok in results if ok)
    print(f"\nround-6 gate: {passed}/{len(results)} checks passed")
    if passed != len(results):
        print("failed:", ", ".join(n for n, ok in results if not ok))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
