#!/usr/bin/env python3
"""blood-mask v7 gate (reviewer seq 804 / reviewer seq 803).

Synthetic only. Memory: isolated-RSS 1M phones + phase VmHWM
(the v6 78.9 MiB was a cumulative/vfork child-RSS artifact).
Leak vs own fakes: 400k unique masked emails + first_name
from 8 short names must finish; Rosemont passes (word
boundary), 'call Rose' refuses naming column+count, never
the value; keep leak-ok suppresses by named kept column;
too-short originals counted per column. Dates/numbers:
null / fixed:VALUE with type + NOT NULL checked, mask on
date/bigint refuses by name. Collation migration a/A/a-space
under general_ci vs 0900. key_id 32 hex, key length is not
entropy. COMMENT on a masked column refuses without
keep-meta. Small date fixture written for reviewer's server load.
"""
import os
import pathlib
import re
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent
FIX = ROOT / "fixtures7"
OUT = ROOT / "out7"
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


HELPER = (
    "import resource,subprocess,sys,time,os;"
    "t0=time.time();"
    "r=subprocess.run(sys.argv[1:],capture_output=True,"
    "env={**os.environ,'BLOOD_MASK_KEY':"
    "'synthetic-test-key-not-a-secret-0123456789'});"
    "print(f'rc={r.returncode} wall={time.time()-t0:.2f} "
    "rss_mib={resource.getrusage(resource.RUSAGE_CHILDREN)"
    ".ru_maxrss/1024:.1f}');"
    "sys.stdout.write(r.stderr.decode())")


def measure(args, extra_env=None):
    """Run mask under a fresh small parent: isolated child RSS."""
    env = dict(os.environ)
    if extra_env:
        env.update(extra_env)
    hr = subprocess.run([sys.executable, "-c", HELPER,
                         str(ROOT / "mask")] + args,
                        capture_output=True, text=True, env=env)
    m = re.search(r"rc=(\d+) wall=([0-9.]+) rss_mib=([0-9.]+)",
                  hr.stdout)
    if not m:
        return 2, 0.0, -1.0, hr.stdout + hr.stderr
    return int(m.group(1)), float(m.group(2)), float(m.group(3)), \
        hr.stdout


def main():
    FIX.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    if not (ROOT / "mask").exists():
        print("error: ./mask not built", file=sys.stderr)
        return 1
    NS = ("--namespace", "synthetic")

    # --- dates/numbers: null + fixed (reviewer 803 check 3) ---
    date_sql = (
        "USE `synthetic`;\n"
        "CREATE TABLE `people` (`id` int NOT NULL, "
        "`born` date DEFAULT NULL, `hired` date NOT NULL, "
        "`phone` bigint DEFAULT NULL, "
        "`score` decimal(6,2) NOT NULL, "
        "`at` datetime NOT NULL, `yr` year DEFAULT NULL, "
        "`flag` tinyint(1) NOT NULL, "
        "PRIMARY KEY (`id`)) ENGINE=InnoDB "
        "DEFAULT CHARSET=utf8mb4;\n"
        "INSERT INTO `people` VALUES "
        "(1,'1990-05-17','2015-03-01',5550101234,87.50,"
        "'2020-01-02 03:04:05',1999,1),"
        "(2,NULL,'2016-06-15',NULL,0.00,"
        "'2021-12-31 23:59:59',NULL,0);\n")
    date_pol = policy([
        ("synthetic", "people", "id", "keep"),
        ("synthetic", "people", "born", "null"),
        ("synthetic", "people", "hired", "fixed:2000-01-01"),
        ("synthetic", "people", "phone", "null"),
        ("synthetic", "people", "score", "fixed:0.00"),
        ("synthetic", "people", "at", "fixed:2000-01-01T00:00:00"),
        ("synthetic", "people", "yr", "fixed:2000"),
        ("synthetic", "people", "flag", "fixed:0")])
    r, dst = mask("date-v7.sql", date_sql, date_pol,
                  "date-v7.masked.sql", extra=NS)
    out = dst.read_bytes() if dst.exists() else b""
    # fixture for reviewer's server load (synthetic only)
    (FIX / "date-v7.masked.sql").write_bytes(out)
    check("dates: born DATE NULL->null, hired NOT NULL->fixed, "
          "phone BIGINT->null, NULL stays NULL under fixed",
          r.returncode == 0
          and b"(1,NULL,'2000-01-01',NULL,0.00,"
              b"'2000-01-01 00:00:00',2000,0)" in out
          and b"(2,NULL,'2000-01-01',NULL,0.00,"
              b"'2000-01-01 00:00:00',NULL,0)" in out
          and b"1990-05-17" not in out
          and b"5550101234" not in out
          and b"action=null" in r.stderr
          and b"action=fixed:2000-01-01" in r.stderr,
          r.stderr.decode().strip()[-300:])
    # mask on date/bigint refuses by name suggesting null/fixed
    for col, typ in (("born", b"type=date"), ("phone", b"type=bigint")):
        bad_pol = date_pol.replace(
            f"`{col}` null", f"`{col}` mask")
        r, dst = mask("date-mask.sql", date_sql, bad_pol,
                      "date-mask.out.sql", extra=NS)
        check(f"dates: mask on {col} refuses naming type + "
              "null/fixed", r.returncode != 0 and not dst.exists()
              and typ in r.stderr and b"null or fixed" in r.stderr,
              r.stderr.decode().strip()[-200:])
    # null on NOT NULL (declared + PRIMARY KEY list) refuses
    r, dst = mask("date-null-nn.sql", date_sql,
                  date_pol.replace("`hired` fixed:2000-01-01",
                                   "`hired` null"),
                  "date-null-nn.out.sql", extra=NS)
    check("dates: null on NOT NULL refuses",
          r.returncode != 0 and not dst.exists()
          and b"null on NOT NULL column" in r.stderr)
    r, dst = mask("date-null-pk.sql", date_sql,
                  date_pol.replace("`id` keep", "`id` null"),
                  "date-null-pk.out.sql", extra=NS)
    check("dates: null on PRIMARY KEY column refuses",
          r.returncode != 0 and not dst.exists()
          and b"null on NOT NULL column" in r.stderr)
    # invalid fixed values refuse at CREATE time
    for name, pol in (
            ("bad-date", date_pol.replace("fixed:2000-01-01\n",
                                          "fixed:2001-02-29\n")),
            ("bad-decimal", date_pol.replace("fixed:0.00",
                                             "fixed:12345.00")),
            ("bad-year", date_pol.replace("fixed:2000\n",
                                          "fixed:1800\n"))):
        r, dst = mask(f"date-{name}.sql", date_sql, pol,
                      f"date-{name}.out.sql", extra=NS)
        check(f"dates: {name} fixed refuses, no output",
              r.returncode != 0 and not dst.exists()
              and b"invalid for column" in r.stderr,
              r.stderr.decode().strip()[-200:])
    # fixed on text refuses; null on text works
    text_sql = (
        "USE `synthetic`;\nCREATE TABLE `t` (`note` varchar(50) "
        "COLLATE utf8mb4_general_ci) ENGINE=InnoDB;\n"
        "INSERT INTO `t` VALUES ('secret note');\n")
    r, dst = mask("fixed-text.sql", text_sql,
                  policy([("synthetic", "t", "note", "fixed:0")]),
                  "fixed-text.out.sql", extra=NS)
    check("dates: fixed on text refuses suggesting mask/null",
          r.returncode != 0 and not dst.exists())
    r, dst = mask("null-text.sql", text_sql,
                  policy([("synthetic", "t", "note", "null")]),
                  "null-text.out.sql", extra=NS)
    check("dates: null on text replaces with NULL",
          r.returncode == 0 and dst.exists()
          and b"VALUES (NULL)" in dst.read_bytes())

    # --- leak vs own fakes: Rosemont / call Rose / leak-ok ---
    rose_sql = (
        "USE `synthetic`;\nCREATE TABLE `t` (`first_name` "
        "varchar(50) COLLATE utf8mb4_general_ci, `city` "
        "varchar(50), `note` varchar(100)) ENGINE=InnoDB;\n"
        "INSERT INTO `t` VALUES ('Rose','Rosemont','hello');\n")
    rose_pol = policy([
        ("synthetic", "t", "first_name", "mask link=first_name"),
        ("synthetic", "t", "city", "keep"),
        ("synthetic", "t", "note", "keep")])
    r, dst = mask("rose.sql", rose_sql, rose_pol, "rose.out.sql",
                  extra=NS)
    check("leak: masked Rose + kept Rosemont passes "
          "(word boundary)", r.returncode == 0 and dst.exists()
          and b"Rosemont" in dst.read_bytes(),
          r.stderr.decode().strip()[-200:])
    r, dst = mask("rose-leak.sql",
                  rose_sql.replace("'hello'", "'call Rose'"),
                  rose_pol, "rose-leak.out.sql", extra=NS)
    check("leak: kept note 'call Rose' refuses, column+count, "
          "never the value",
          r.returncode != 0 and not dst.exists()
          and b"`synthetic`.`t`.`first_name`" in r.stderr
          and b"leak_matches=1" in r.stderr
          and b"Rose" not in r.stderr,
          r.stderr.decode().strip()[-200:])
    leakok_pol = rose_pol.replace("`note` keep", "`note` keep leak-ok")
    r, dst = mask("rose-leakok.sql",
                  rose_sql.replace("'hello'", "'call Rose'"),
                  leakok_pol, "rose-leakok.out.sql", extra=NS)
    check("leak: keep leak-ok on note suppresses by name, "
          "receipt shows it",
          r.returncode == 0 and dst.exists()
          and b"leak_ok=1" in r.stderr
          and b"leak_span_skips=" in r.stderr
          and b"leak_span_skips=0 " not in r.stderr,
          r.stderr.decode().strip()[-200:])
    r, dst = mask("rose-badmod.sql", rose_sql,
                  rose_pol.replace("mask link=first_name",
                                   "mask link=first_name leak-ok"),
                  "rose-badmod.out.sql", extra=NS)
    check("leak: leak-ok on mask policy refuses (parse)",
          r.returncode != 0 and not dst.exists())
    # INSERT ... SET forms of null/fixed/leak-ok
    set_sql = (
        "USE `synthetic`;\nCREATE TABLE `t` (`born` date, "
        "`note` varchar(50)) ENGINE=InnoDB;\n"
        "INSERT INTO `t` SET `born`='1990-05-17', "
        "`note`='call Rose';\n")
    # (note kept leak-ok, born nulled; no Rose original masked
    # here, so this also covers SET null alone)
    r, dst = mask("set-null.sql", set_sql, policy([
        ("synthetic", "t", "born", "null"),
        ("synthetic", "t", "note", "keep leak-ok")]),
        "set-null.out.sql", extra=NS)
    check("leak: INSERT SET null + leak-ok kept span",
          r.returncode == 0 and dst.exists()
          and b"`born`=NULL" in dst.read_bytes(),
          r.stderr.decode().strip()[-200:])

    # --- too-short counted per column; metadata rules ---
    short_sql = (
        "USE `synthetic`;\nCREATE TABLE `t` (`first_name` "
        "varchar(50) COLLATE utf8mb4_general_ci, `label` "
        "varchar(20) COMMENT 'ada was here') ENGINE=InnoDB;\n"
        "INSERT INTO `t` VALUES ('ada','x'),('bo','y'),"
        "('null','z');\n")
    r, dst = mask("too-short.sql", short_sql, policy([
        ("synthetic", "t", "first_name", "mask link=first_name"),
        ("synthetic", "t", "label", "keep")]),
        "too-short.out.sql", extra=NS)
    check("leak: 1-3 char + keyword originals counted "
          "too_short_not_searched=3 per column",
          r.returncode == 0
          and b"too_short_not_searched=3" in r.stderr,
          r.stderr.decode().strip()[-300:])
    comment_sql = (
        "USE `synthetic`;\nCREATE TABLE `t` (`email` varchar(255) "
        "COLLATE utf8mb4_general_ci COMMENT 'contact address') "
        "ENGINE=InnoDB;\nINSERT INTO `t` VALUES ('a@example.test');\n")
    r, dst = mask("comment-refuse.sql", comment_sql, policy([
        ("synthetic", "t", "email", "mask link=email")]),
        "comment-refuse.out.sql", extra=NS)
    check("meta: COMMENT on masked column refuses without "
          "keep-meta, naming column",
          r.returncode != 0 and not dst.exists()
          and b"COMMENT on masked column" in r.stderr
          and b"keep-meta" in r.stderr)
    esc_sql = comment_sql.replace("contact address",
                                  "call \\'a@example.test\\'")
    r, dst = mask("comment-esc.sql", esc_sql, policy([
        ("synthetic", "t", "email", "mask link=email keep-meta")]),
        "comment-esc.out.sql", extra=NS)
    check("meta: escaped COMMENT containing original refuses "
          "(leak search, keep-meta does not suppress)",
          r.returncode != 0 and not dst.exists()
          and b"leak_matches=" in r.stderr,
          r.stderr.decode().strip()[-200:])
    enum_sql = (
        "USE `synthetic`;\nCREATE TABLE `t` (`state` "
        "enum('new','old') DEFAULT NULL) ENGINE=InnoDB;\n"
        "INSERT INTO `t` VALUES ('new'),(NULL);\n")
    r, dst = mask("enum-null.sql", enum_sql, policy([
        ("synthetic", "t", "state", "null")]),
        "enum-null.out.sql", extra=NS)
    check("meta: enum members on nulled column refuse "
          "without keep-meta",
          r.returncode != 0 and not dst.exists())
    r, dst = mask("enum-null-meta.sql", enum_sql, policy([
        ("synthetic", "t", "state", "null keep-meta")]),
        "enum-null-meta.out.sql", extra=NS)
    check("meta: enum + null + keep-meta passes, values NULL",
          r.returncode == 0 and dst.exists()
          and b"VALUES (NULL),(NULL)" in dst.read_bytes(),
          r.stderr.decode().strip()[-200:])
    r, dst = mask("masked-default-meta.sql",
                  "USE `synthetic`;\nCREATE TABLE `t` (`email` "
                  "varchar(255) COLLATE utf8mb4_general_ci "
                  "DEFAULT 'x@example.test') ENGINE=InnoDB;\n"
                  "INSERT INTO `t` VALUES ('a@example.test');\n",
                  policy([("synthetic", "t", "email",
                           "mask link=email keep-meta")]),
                  "masked-default-meta.out.sql", extra=NS)
    check("meta: masked DEFAULT still refuses even with "
          "keep-meta", r.returncode != 0 and not dst.exists())

    # --- collation migration: a / A / a-space ---
    for coll, want_distinct, merge_space in (
            ("utf8mb4_general_ci", b"values=1", True),
            ("utf8mb4_0900_ai_ci", b"values=2", False)):
        coll_sql = (
            "USE `synthetic`;\nCREATE TABLE `t` (`code` "
            f"varchar(50) COLLATE {coll}) ENGINE=InnoDB;\n"
            "INSERT INTO `t` VALUES ('a'),('A'),('a ');\n")
        r, dst = mask(f"coll-{coll}.sql", coll_sql, policy([
            ("synthetic", "t", "code", "mask link=code")]),
            f"coll-{coll}.out.sql", extra=NS)
        out = dst.read_bytes() if dst.exists() else b""
        fs = fakes(out)
        check(f"collation: a/A/a-space under {coll} "
              f"distinct={want_distinct.decode()}",
              r.returncode == 0 and want_distinct in r.stderr
              and len(fs) == 3 and fs[0] == fs[1]
              and (fs[0] == fs[2]) == merge_space
              and b"migrating collation can merge or split"
                  in r.stderr,
              r.stderr.decode().strip()[-200:])

    # --- key_id 32 hex + entropy wording ---
    one_sql = (
        "USE `synthetic`;\nCREATE TABLE `t` (`email` varchar(255) "
        "COLLATE utf8mb4_general_ci) ENGINE=InnoDB;\n"
        "INSERT INTO `t` VALUES ('same@example.test');\n")
    one_pol = policy([("synthetic", "t", "email", "mask link=email")])
    r, dst = mask("keyid.sql", one_sql, one_pol, "keyid.out.sql",
                  extra=NS)
    kid = re.findall(rb"key_id=([0-9a-f]{32})\b", r.stderr)
    check("key: key_id is 32 hex (128-bit)",
          r.returncode == 0 and len(kid) == 1)
    r, dst = mask("keylen.sql", one_sql, one_pol, "keylen.out.sql",
                  extra=NS, extra_env={"BLOOD_MASK_KEY": "x" * 31})
    check("key: short key refusal says length is not entropy",
          r.returncode != 0 and not dst.exists()
          and b"length is not entropy" in r.stderr)

    # --- FK: child null ok, child fixed refuses ---
    fk_sql = (
        "USE `synthetic`;\n"
        "CREATE TABLE `p` (`id` bigint NOT NULL, "
        "PRIMARY KEY (`id`)) ENGINE=InnoDB;\n"
        "CREATE TABLE `c` (`pid` bigint DEFAULT NULL, "
        "FOREIGN KEY (`pid`) REFERENCES `p` (`id`)) "
        "ENGINE=InnoDB;\n"
        "INSERT INTO `p` VALUES (5550101234);\n"
        "INSERT INTO `c` VALUES (5550101234),(NULL);\n")
    # parent masked (kept parent would itself carry the
    # child original and the leak search would rightly refuse)
    r, dst = mask("fk-null.sql", fk_sql.replace(
        "`id` bigint NOT NULL", "`id` varchar(50) COLLATE utf8mb4_general_ci NOT NULL").replace(
        "VALUES (5550101234);\n", "VALUES ('5550101234');\n"),
        policy([
        ("synthetic", "p", "id", "mask link=pid len=15"),
        ("synthetic", "c", "pid", "null")]),
        "fk-null.out.sql", extra=NS)
    check("fk: child null passes (orphan-free)",
          r.returncode == 0 and dst.exists()
          and b"VALUES (NULL),(NULL)" in dst.read_bytes(),
          r.stderr.decode().strip()[-200:])
    r, dst = mask("fk-fixed.sql", fk_sql, policy([
        ("synthetic", "p", "id", "keep"),
        ("synthetic", "c", "pid", "fixed:0")]),
        "fk-fixed.out.sql", extra=NS)
    check("fk: child fixed refuses",
          r.returncode != 0 and not dst.exists()
          and b"FOREIGN KEY" in r.stderr)

    # --- in-memory diagnostic pipeline agrees ---
    for name, sql, pol in (("rose", rose_sql, rose_pol),
                           ("date-v7", date_sql, date_pol)):
        src = FIX / f"{name}.sql"
        polp = FIX / f"{name}.sql.policy"
        dst2 = OUT / f"{name}.chunk.out.sql"
        if dst2.exists():
            dst2.unlink()
        r = run(["--chunk", "7"] + list(NS) +
                ["--mask", str(polp), str(src), str(dst2)])
        check(f"chunk: {name} in-memory pipeline passes",
              r.returncode == 0 and dst2.exists(),
              r.stderr.decode().strip()[-200:])

    # --- short distinct codes: Bloom path at scale ---
    n = 200000
    rows = ",".join(f"('{i:05d}','note{i}')" for i in range(n))
    codes_sql = (
        "USE `s`;\nCREATE TABLE `t` (`code` varchar(50) "
        "COLLATE utf8mb4_general_ci, `note` varchar(50)) "
        "ENGINE=InnoDB;\n"
        f"INSERT INTO `t` VALUES {rows};\n")
    src = write("codes200k.sql", codes_sql)
    polp = write("codes200k.sql.policy",
                 "`s`.`t`.`code` mask link=code\n"
                 "`s`.`t`.`note` keep\n")
    dst = OUT / "codes200k.out.sql"
    rc, wall, rss, err = measure(
        ["--namespace", "synthetic", "--mask", str(polp),
         str(src), str(dst)])
    check("memory: 200k distinct 5-char codes finish via "
          "short-needle Bloom, RSS<50MiB",
          rc == 0 and rss < 50 and "values=200000" in err,
          f"rc={rc} wall={wall} rss={rss} {err[-200:]}")
    print(f"codes200k wall={wall:.1f}s isolated_rss={rss:.1f}MiB")
    src.unlink()
    if dst.exists():
        dst.unlink()

    # --- 400k people: unique email + 8 short first names ---
    names = ["anna", "rose", "mark", "john",
             "mary", "paul", "adam", "lily"]
    n = 400000
    parts = []
    for start in range(0, n, 10000):
        rows = ",".join(
            f"({i},'user{i}@example.test','{names[i % 8]}')"
            for i in range(start, min(start + 10000, n)))
        parts.append(f"INSERT INTO `people` VALUES {rows};\n")
    people_sql = (
        "USE `synthetic`;\nCREATE TABLE `people` (`id` int "
        "NOT NULL, `email` varchar(255) COLLATE "
        "utf8mb4_general_ci, `first_name` varchar(50) COLLATE "
        "utf8mb4_general_ci) ENGINE=InnoDB "
        "DEFAULT CHARSET=utf8mb4;\n" + "".join(parts))
    src = write("people400k.sql", people_sql)
    polp = write("people400k.sql.policy", policy([
        ("synthetic", "people", "id", "keep"),
        ("synthetic", "people", "email", "mask link=email"),
        ("synthetic", "people", "first_name",
         "mask link=first_name")]))
    dst = OUT / "people400k.out.sql"
    rc, wall, rss, err = measure(
        ["--namespace", "synthetic", "--mask", str(polp),
         str(src), str(dst)])
    out = dst.read_bytes() if dst.exists() else b""
    check("leak: 400k unique emails + 8 short first names "
          "finish, distinct exact, RSS<50MiB",
          rc == 0 and rss < 50
          and "distinct domain=ns:9:synthetic:email values=400000"
              in err
          and "first_name values=8" in err
          and b"'anna'" not in out and b"'rose'" not in out
          and b"user1@example.test" not in out,
          f"rc={rc} wall={wall} rss={rss} {err[-200:]}")
    print(f"people400k wall={wall:.1f}s isolated_rss={rss:.1f}MiB")
    src.unlink()
    if dst.exists():
        dst.unlink()

    # --- 1M phones isolated RSS + phase breakdown ---
    n = 1000000
    parts = []
    for start in range(0, n, 10000):
        rows = ",".join(f"({i},'555-{i:07d}')"
                        for i in range(start, min(start + 10000, n)))
        parts.append(f"INSERT INTO `accounts` VALUES {rows};\n")
    phones_sql = (
        "USE `shop_made_up`;\nCREATE TABLE `accounts` "
        "(`id` int NOT NULL, `phone` varchar(15) DEFAULT NULL, "
        "PRIMARY KEY (`id`)) ENGINE=InnoDB "
        "DEFAULT CHARSET=utf8mb4 "
        "COLLATE=utf8mb4_general_ci;\n" + "".join(parts))
    src = write("phones1m.sql", phones_sql)
    polp = write("phones1m.sql.policy",
                 "`shop_made_up`.`accounts`.`id` keep\n"
                 "`shop_made_up`.`accounts`.`phone` "
                 "mask link=phone len=15\n")
    dst = OUT / "phones1m.out.sql"
    rc, wall, rss, err = measure(
        ["--namespace", "shop-made-up", "--mask", str(polp),
         str(src), str(dst)],
        extra_env={"BLOOD_MASK_DEBUG_RSS": "1"})
    phases = re.findall(r"rss phase=(\w+) vmhwm_kib=(\d+)", err)
    check("memory: 1M phones isolated RSS<50MiB, phase "
          "breakdown printed",
          rc == 0 and rss < 50
          and [p for p, _ in phases] ==
              ["stream_done", "distinct_done", "collision_done",
               "bloom_long_built", "bloom_long_scan", "leak_done"],
          f"rc={rc} wall={wall} rss={rss} phases={phases}")
    print(f"phones1m wall={wall:.1f}s isolated_rss={rss:.1f}MiB "
          f"phases={phases}")
    src.unlink()
    if dst.exists():
        dst.unlink()

    passed = sum(1 for _, ok in results if ok)
    print(f"\nround-7 gate: {passed}/{len(results)} checks passed")
    if passed != len(results):
        print("failed:", ", ".join(nm for nm, ok in results
                                   if not ok))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
