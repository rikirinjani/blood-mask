#!/usr/bin/env python3
"""blood-mask v8 gate (reviewer seq 813 / reviewer seq 814).

Synthetic only. fixed:/marker on a PRIMARY/UNIQUE key column
refuse at CREATE naming the key (inline, table-level, composite,
serial, CONSTRAINT form); plain KEY passes; null on a unique
nullable column passes; CHECK naming a fixed column refuses
without check-ok (incl. CHECK referencing another field); FK
child null receipted relationship-removed; HMAC fake matches an
independent Python hmac computation; help/receipt carry the
leak limits and unaudited-crypto label. Both pipelines
(streaming + --chunk diagnostic) agree on the refusal.
"""
import hashlib
import hmac as hmac_mod
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent
FIX = ROOT / "fixtures8"
OUT = ROOT / "out8"
KEY = "synthetic-test-key-not-a-secret-0123456789"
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


def mask(name, sql, pol, extra=(), sentinel=False):
    src = FIX / (name + ".sql"); src.write_text(sql)
    pf = FIX / (name + ".sql.policy"); pf.write_text(pol)
    dst = OUT / (name + ".out.sql")
    if sentinel:
        dst.write_bytes(b"SENTINEL")
    elif dst.exists():
        dst.unlink()
    r = run(list(extra) + ["--mask", str(pf), str(src), str(dst)])
    return r, dst


def pol(entries):
    return "".join(f"`synthetic`.`{t}`.`{c}` {a}\n"
                   for t, c, a in entries)


def main():
    FIX.mkdir(exist_ok=True); OUT.mkdir(exist_ok=True)
    if not (ROOT / "mask").exists():
        print("error: ./mask not built", file=sys.stderr); return 1
    NS = ("--namespace", "synthetic")

    # Reviewer 814 check 1: fixed on UNIQUE single (table-level)
    sql = ("USE `synthetic`;\nCREATE TABLE `t` (`id` int NOT NULL, "
           "`phone` bigint NOT NULL, PRIMARY KEY (`id`), "
           "UNIQUE KEY `uq_phone` (`phone`)) ENGINE=InnoDB;\n"
           "INSERT INTO `t` VALUES (1,111),(2,222);\n")
    r, dst = mask("uq-fixed", sql,
                  pol([("t", "id", "keep"), ("t", "phone", "fixed:0")]),
                  NS, sentinel=True)
    check("fixed on UNIQUE KEY refuses naming key, sentinel kept",
          r.returncode == 2 and b"uq_phone" in r.stderr
          and b"fixed: on key column" in r.stderr
          and dst.read_bytes() == b"SENTINEL",
          r.stderr.decode(errors="replace"))
    # same refusal in the --chunk diagnostic pipeline
    r2, _ = mask("uq-fixed", sql,
                 pol([("t", "id", "keep"), ("t", "phone", "fixed:0")]),
                 ("--chunk", "7") + NS)
    check("fixed on UNIQUE refuses in --chunk pipeline too",
          r2.returncode == 2 and b"uq_phone" in r2.stderr)

    # Reviewer 814 check 2: fixed inside composite UNIQUE (shop, born)
    sql = ("USE `synthetic`;\nCREATE TABLE `t` (`shop` int NOT NULL, "
           "`born` date NOT NULL, UNIQUE KEY `uq_shop_born` "
           "(`shop`,`born`)) ENGINE=InnoDB;\n"
           "INSERT INTO `t` VALUES (1,'1990-01-01'),(1,'1991-01-01');\n")
    r, _ = mask("uq-comp-fixed", sql,
                pol([("t", "shop", "keep"),
                     ("t", "born", "fixed:2000-01-01")]), NS)
    check("fixed in composite UNIQUE refuses naming key",
          r.returncode == 2 and b"uq_shop_born" in r.stderr,
          r.stderr.decode(errors="replace"))

    # fixed on PRIMARY KEY (table-level and inline) + serial
    sql = ("USE `synthetic`;\nCREATE TABLE `t` (`id` bigint NOT NULL, "
           "`n` int, PRIMARY KEY (`id`)) ENGINE=InnoDB;\n"
           "INSERT INTO `t` VALUES (1,1),(2,2);\n")
    r, _ = mask("pk-fixed", sql,
                pol([("t", "id", "fixed:0"), ("t", "n", "keep")]), NS)
    check("fixed on PRIMARY KEY refuses naming it",
          r.returncode == 2 and b"PRIMARY KEY" in r.stderr)
    sql = ("USE `synthetic`;\nCREATE TABLE `t` "
           "(`id` bigint NOT NULL PRIMARY KEY, `n` int) "
           "ENGINE=InnoDB;\nINSERT INTO `t` VALUES (1,1),(2,2);\n")
    r, _ = mask("pk-inline-fixed", sql,
                pol([("t", "id", "fixed:0"), ("t", "n", "keep")]), NS)
    check("fixed on inline PRIMARY KEY refuses",
          r.returncode == 2 and b"PRIMARY KEY" in r.stderr)
    sql = ("USE `synthetic`;\nCREATE TABLE `t` (`id` serial, "
           "`n` int) ENGINE=InnoDB;\n"
           "INSERT INTO `t` VALUES (1,1),(2,2);\n")
    r, _ = mask("serial-fixed", sql,
                pol([("t", "id", "fixed:0"), ("t", "n", "keep")]), NS)
    check("fixed on serial (implicit UNIQUE) refuses",
          r.returncode == 2 and b"serial" in r.stderr,
          r.stderr.decode(errors="replace"))

    # inline UNIQUE, CONSTRAINT form, prefix-length unique
    sql = ("USE `synthetic`;\nCREATE TABLE `t` (`id` int, "
           "`phone` bigint UNIQUE) ENGINE=InnoDB;\n"
           "INSERT INTO `t` VALUES (1,111),(2,222);\n")
    r, _ = mask("uq-inline-fixed", sql,
                pol([("t", "id", "keep"), ("t", "phone", "fixed:0")]), NS)
    check("fixed on inline UNIQUE refuses",
          r.returncode == 2 and b"UNIQUE" in r.stderr)
    sql = ("USE `synthetic`;\nCREATE TABLE `t` (`id` int, "
           "`phone` bigint, CONSTRAINT `uq_p` UNIQUE (`phone`)) "
           "ENGINE=InnoDB;\nINSERT INTO `t` VALUES (1,111),(2,222);\n")
    r, _ = mask("uq-constraint-fixed", sql,
                pol([("t", "id", "keep"), ("t", "phone", "fixed:0")]), NS)
    check("fixed on CONSTRAINT UNIQUE refuses naming key",
          r.returncode == 2 and b"uq_p" in r.stderr,
          r.stderr.decode(errors="replace"))

    # marker constant on unique text: same unloadable shape
    sql = ("USE `synthetic`;\nCREATE TABLE `t` (`id` int, "
           "`email` varchar(50) COLLATE utf8mb4_general_ci, "
           "UNIQUE KEY `uq_email` (`email`)) ENGINE=InnoDB;\n"
           "INSERT INTO `t` VALUES (1,'a@x.test'),(2,'b@x.test');\n")
    r, _ = mask("uq-marker", sql,
                pol([("t", "id", "keep"), ("t", "email", "marker")]), NS)
    check("marker on UNIQUE refuses naming key",
          r.returncode == 2 and b"marker on key column" in r.stderr
          and b"uq_email" in r.stderr)

    # Reviewer 814 check 3: plain KEY passes with fixed
    sql = ("USE `synthetic`;\nCREATE TABLE `t` (`id` int NOT NULL, "
           "`phone` bigint NOT NULL, PRIMARY KEY (`id`), "
           "KEY `idx_phone` (`phone`)) ENGINE=InnoDB;\n"
           "INSERT INTO `t` VALUES (1,111),(2,222);\n")
    r, dst = mask("key-fixed", sql,
                  pol([("t", "id", "keep"), ("t", "phone", "fixed:0")]),
                  NS)
    check("fixed under plain KEY passes, both rows fixed",
          r.returncode == 0
          and dst.read_bytes().count(b"(1,0)") == 1
          and dst.read_bytes().count(b"(2,0)") == 1,
          r.stderr.decode(errors="replace"))

    # null on unique nullable passes (many NULLs); mask on unique ok
    sql = ("USE `synthetic`;\nCREATE TABLE `t` (`id` int NOT NULL, "
           "`phone` bigint DEFAULT NULL, PRIMARY KEY (`id`), "
           "UNIQUE KEY `uq_phone` (`phone`)) ENGINE=InnoDB;\n"
           "INSERT INTO `t` VALUES (1,111),(2,222),(3,NULL);\n")
    r, dst = mask("uq-null", sql,
                  pol([("t", "id", "keep"), ("t", "phone", "null")]), NS)
    check("null on unique nullable passes, all NULL",
          r.returncode == 0
          and dst.read_bytes().count(b"NULL") >= 3,
          r.stderr.decode(errors="replace"))

    # Reviewer 813: CHECK referencing another field + fixed column
    sql = ("USE `synthetic`;\nCREATE TABLE `t` (`born` date, "
           "`hired` date, CHECK (`hired` >= `born`)) ENGINE=InnoDB;\n"
           "INSERT INTO `t` VALUES ('1990-01-01','2020-01-01');\n")
    r, _ = mask("check-fixed", sql,
                pol([("t", "born", "fixed:2000-01-01"),
                     ("t", "hired", "keep")]), NS)
    check("CHECK over fixed column refuses without check-ok",
          r.returncode == 2 and b"CHECK" in r.stderr,
          r.stderr.decode(errors="replace"))
    r, dst = mask("check-fixed-ok", sql,
                  pol([("t", "born", "fixed:2000-01-01 check-ok"),
                       ("t", "hired", "keep")]), NS)
    check("CHECK over fixed passes with named check-ok",
          r.returncode == 0, r.stderr.decode(errors="replace"))

    # FK child null: receipt says relationship-removed (reviewer 813)
    sql = ("USE `synthetic`;\n"
           "CREATE TABLE `p` (`id` bigint NOT NULL, PRIMARY KEY (`id`)) "
           "ENGINE=InnoDB;\n"
           "CREATE TABLE `c` (`id` int NOT NULL, `pid` bigint, "
           "PRIMARY KEY (`id`), CONSTRAINT `fk_c` FOREIGN KEY (`pid`) "
           "REFERENCES `p` (`id`)) ENGINE=InnoDB;\n"
           "INSERT INTO `p` VALUES (10),(20);\n"
           "INSERT INTO `c` VALUES (1,10),(2,20),(3,NULL);\n")
    r, dst = mask("fk-null-receipt", sql,
                  pol([("p", "id", "keep"), ("c", "id", "keep"),
                       ("c", "pid", "null")]), NS)
    check("FK child null passes, receipt relationship-removed",
          r.returncode == 0
          and b"fk_child_null=relationship-removed" in r.stderr,
          r.stderr.decode(errors="replace"))

    # independent Python HMAC fake (reviewer 813): domain for explicit
    # link=email under --namespace synthetic is ns:9:synthetic:email
    sql = ("USE `synthetic`;\nCREATE TABLE `t` (`id` int, "
           "`email` varchar(50) COLLATE utf8mb4_general_ci) "
           "ENGINE=InnoDB;\nINSERT INTO `t` VALUES (1,'Alice@X.test');\n")
    r, dst = mask("hmac-python", sql,
                  pol([("t", "id", "keep"),
                       ("t", "email", "mask link=email")]), NS)
    fake = re.search(rb"m-[0-9a-z]+", dst.read_bytes()) if r.returncode == 0 else None
    msg = b"blood-mask/v6/ns:9:synthetic:email/norm-v1\x00alice@x.test"
    dig = hmac_mod.new(KEY.encode(), msg, hashlib.sha256).digest()
    n = int.from_bytes(dig, "big") % 36 ** 29
    digits = "0123456789abcdefghijklmnopqrstuvwxyz"
    enc = ""
    for _ in range(29):
        enc = digits[n % 36] + enc; n //= 36
    check("fake matches independent Python HMAC-SHA256",
          fake is not None and fake.group(0).decode() == "m-" + enc,
          (fake.group(0).decode() if fake else "none") + " vs m-" + enc)
    check("receipt labels unaudited crypto experimental",
          b"unaudited" in r.stderr and b"not production-safe" in r.stderr)

    # help text carries reviewer 814 limits
    r = run([])
    check("help: leak limits + leak-ok warning + crypto label",
          b"rose1985" in r.stderr and b"please mark as paid" in r.stderr
          and b"unaudited" in r.stderr
          and b"relationship" in r.stderr)

    passed = sum(1 for _, ok in results if ok)
    print(f"gate8: {passed}/{len(results)}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
