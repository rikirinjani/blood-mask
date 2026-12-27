#!/usr/bin/env python3
"""blood-mask v5 gate (reviewer seq 776 / reviewer seq 778).

Synthetic data only. Real-mysqldump-shaped MariaDB 10.11 and
MySQL 8.0 fixtures (hand-written to reviewer's measured forms; no
local server), 0900_ai_ci norm, MariaDB longtext+json_valid JSON,
per-link-group fake length, FOREIGN KEY policy, explicit link
domains, private key file, deterministic len=15 collision pair.
"""
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent
FIX = ROOT / "fixtures5"
OUT = ROOT / "out5"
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
         extra_env=None):
    src = write(sql_name, sql)
    pol = write(sql_name + ".policy", pol_text)
    dst = OUT / out_name
    if dst.exists():
        dst.unlink()
    r = run(list(extra) + ["--mask", str(pol), str(src), str(dst)],
            env_key=env_key, extra_env=extra_env)
    return r, dst


def policy(entries):
    return "".join(f"`{d}`.`{t}`.`{c}` {a}\n" for d, t, c, a in entries)


MARIA_SQL = r"""/*M!999999\- enable the sandbox mode */
-- MariaDB dump 10.19  Distrib 10.11.14-MariaDB, for Linux (x86_64)
--
-- Host: localhost    Database: synthetic
-- ------------------------------------------------------
-- Server version	10.11.14-MariaDB

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!40101 SET NAMES utf8mb4 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

DROP TABLE IF EXISTS `accounts`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!40101 SET character_set_client = utf8mb4 */;
CREATE TABLE `accounts` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `email` varchar(255) DEFAULT NULL,
  `phone` varchar(20) DEFAULT NULL,
  `doc` longtext CHARACTER SET utf8mb4 COLLATE utf8mb4_bin DEFAULT NULL CHECK (json_valid(`doc`)),
  PRIMARY KEY (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=3 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

LOCK TABLES `accounts` WRITE;
/*!40000 ALTER TABLE `accounts` DISABLE KEYS */;
INSERT INTO `accounts` VALUES
(1,'Alice@Example.Test ','+62-812-0000-001','{\"k\":\"v1\"}'),
(2,'alice@example.test','+62-812-0000-002','\"plain\"'),
(3,NULL,NULL,NULL);
/*!40000 ALTER TABLE `accounts` ENABLE KEYS */;
UNLOCK TABLES;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;
/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

-- Dump completed on 2026-12-27 12:00:00
"""

MYSQL_SQL = r"""-- MySQL dump 10.13  Distrib 8.0.46, for Linux (x86_64)
--
-- Host: localhost    Database: synthetic
-- ------------------------------------------------------
-- Server version	8.0.46

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!50503 SET NAMES utf8mb4 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;
SET @MYSQLDUMP_TEMP_LOG_BIN = @@SESSION.SQL_LOG_BIN;
SET @@SESSION.SQL_LOG_BIN= 0;
/*!80000 SET @@session.information_schema_stats_expiry=0 */;

DROP TABLE IF EXISTS `accounts`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `accounts` (
  `id` int NOT NULL AUTO_INCREMENT,
  `email` varchar(255) DEFAULT NULL,
  `phone` varchar(20) DEFAULT NULL,
  `doc` json DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_email` (`email`)
) ENGINE=InnoDB AUTO_INCREMENT=4 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

LOCK TABLES `accounts` WRITE;
/*!40000 ALTER TABLE `accounts` DISABLE KEYS */;
INSERT INTO `accounts` VALUES (1,'Alice@Example.Test','+62-812-0000-001','{\"k\": \"v1\"}'),(2,'alice@example.test ','+62-812-0000-002','\"plain\"'),(3,'bob@example.test','+62-812-0000-003',NULL);
/*!40000 ALTER TABLE `accounts` ENABLE KEYS */;
UNLOCK TABLES;

DROP TABLE IF EXISTS `orders`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `orders` (
  `id` int NOT NULL,
  `email` varchar(255) DEFAULT NULL,
  `amount` decimal(10,2) DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_email` (`email`),
  CONSTRAINT `fk_orders_email` FOREIGN KEY (`email`) REFERENCES `accounts` (`email`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
LOCK TABLES `orders` WRITE;
/*!40000 ALTER TABLE `orders` DISABLE KEYS */;
INSERT INTO `orders` VALUES (10,'alice@EXAMPLE.test',12.50),(11,'bob@example.test',3.25);
/*!40000 ALTER TABLE `orders` ENABLE KEYS */;
UNLOCK TABLES;
SET @@SESSION.SQL_LOG_BIN = @MYSQLDUMP_TEMP_LOG_BIN;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;
/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

-- Dump completed on 2026-12-27 12:00:00
"""

ACCOUNTS_POL = policy([
    ("synthetic", "accounts", "id", "keep"),
    ("synthetic", "accounts", "email", "mask link=email"),
    ("synthetic", "accounts", "phone", "mask link=phone len=20"),
    ("synthetic", "accounts", "doc", "mask link=doc"),
])


def fakes(data):
    return re.findall(rb"m-[0-9a-z]+", data)


def main():
    FIX.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    if not (ROOT / "mask").exists():
        print("error: ./mask not built", file=sys.stderr)
        return 1

    # --- real MariaDB-shaped dump (no USE: --database) ---
    r, dst = mask("maria.sql", MARIA_SQL, ACCOUNTS_POL, "maria.out.sql",
                  extra=("--database", "synthetic"))
    out = dst.read_bytes() if dst.exists() else b""
    fs = fakes(out)
    check("maria: real dump masks (sandbox/saved_cs/LOCK/ALTER)",
          r.returncode == 0, r.stderr.decode().strip())
    check("maria: general_ci join Alice+space == alice, distinct 1",
          len(fs) >= 4 and fs[0] == fs[3]
          and b"distinct domain=email values=1" in r.stderr)
    check("maria: phone len=20 fits varchar(20), m-base36",
          bool(re.search(rb"'m-[0-9a-z]{18}'", out))
          and b"fake_len=20 bits=93" in r.stderr)
    check("maria: longtext json_valid doc gets quoted JSON fake",
          bool(re.search(rb'\'"m-[0-9a-z]{29}"\'', out))
          and b"norm=norm-v1 class5(json)" in r.stderr)
    check("maria: originals absent, NULL stays NULL",
          b"alice@example" not in out.lower()
          and b"+62-812" not in out and b"(3,NULL,NULL,NULL)" in out)
    (FIX / "maria.masked.sql").write_bytes(out)

    # --- real MySQL 8-shaped dump: 0900 + FK same domain ---
    pol = ACCOUNTS_POL + policy([
        ("synthetic", "orders", "id", "keep"),
        ("synthetic", "orders", "email", "mask link=email"),
        ("synthetic", "orders", "amount", "keep"),
    ])
    r, dst = mask("mysql.sql", MYSQL_SQL, pol, "mysql.out.sql",
                  extra=("--database", "synthetic"))
    out = dst.read_bytes() if dst.exists() else b""
    fs = fakes(out)
    check("mysql: real dump masks (0900/json/SQL_LOG_BIN/FK)",
          r.returncode == 0, r.stderr.decode().strip())
    # accounts fakes order: email,phone,doc,email,phone,doc,email,phone
    check("mysql: 0900 alice+space distinct, bob distinct",
          len(fs) >= 7 and fs[3] != fs[0] and fs[6] != fs[0]
          and b"distinct domain=email values=3" in r.stderr)
    check("mysql: orders emails join accounts 1 and 3, 0 orphans",
          len(fs) >= 10 and fs[8] == fs[0] and fs[9] == fs[6])
    check("mysql: receipt norm version/class + len/bits, no key",
          b"norm=norm-v1 class4(0900-ai-ci)" in r.stderr
          and KEY["BLOOD_MASK_KEY"].encode() not in r.stderr
          and KEY["BLOOD_MASK_KEY"].encode() not in out)
    (FIX / "mysql.masked.sql").write_bytes(out)

    # --- FK refusals ---
    fk_sql = (
        "USE `synthetic`;\n"
        "CREATE TABLE `p` (`email` varchar(255) COLLATE utf8mb4_general_ci, PRIMARY KEY (`email`)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\n"
        "CREATE TABLE `c` (`id` int, `email` varchar(255) COLLATE utf8mb4_general_ci, CONSTRAINT `fk` FOREIGN KEY (`email`) REFERENCES `p` (`email`)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\n"
        "INSERT INTO `p` VALUES ('a@example.test');\n"
        "INSERT INTO `c` VALUES (1,'a@example.test');\n")
    base = [("synthetic", "p", "email", "keep"),
            ("synthetic", "c", "id", "keep"),
            ("synthetic", "c", "email", "mask link=email")]
    r, dst = mask("fk-mixed.sql", fk_sql, policy(base), "fk-mixed.out.sql")
    check("fk: child masked / parent kept refuses, named, no output",
          r.returncode != 0 and not dst.exists()
          and b"FOREIGN KEY sides not kept/masked together" in r.stderr
          and b"`synthetic`.`c`.`email`" in r.stderr)
    both_keep = [("synthetic", "p", "email", "keep"),
                 ("synthetic", "c", "id", "keep"),
                 ("synthetic", "c", "email", "keep")]
    r, dst = mask("fk-keep.sql", fk_sql, policy(both_keep),
                  "fk-keep.out.sql")
    check("fk: both kept passes", r.returncode == 0,
          r.stderr.decode().strip())
    diff_dom = [("synthetic", "p", "email", "mask link=parent"),
                ("synthetic", "c", "id", "keep"),
                ("synthetic", "c", "email", "mask link=child")]
    r, dst = mask("fk-diff.sql", fk_sql, policy(diff_dom),
                  "fk-diff.out.sql")
    check("fk: both masked different domains refuses",
          r.returncode != 0 and not dst.exists())
    unknown_sql = fk_sql.replace("REFERENCES `p`", "REFERENCES `ghost`")
    same_dom = [("synthetic", "p", "email", "mask link=email"),
                ("synthetic", "c", "id", "keep"),
                ("synthetic", "c", "email", "mask link=email")]
    r, dst = mask("fk-unknown.sql", unknown_sql, policy(same_dom),
                  "fk-unknown.out.sql")
    check("fk: referenced table not in dump refuses",
          r.returncode != 0 and not dst.exists()
          and b"not in dump" in r.stderr)
    # composite FK, child created before parent
    comp_sql = (
        "USE `synthetic`;\n"
        "CREATE TABLE `c` (`a` varchar(50) COLLATE utf8mb4_general_ci, `b` varchar(50) COLLATE utf8mb4_general_ci, FOREIGN KEY (`a`,`b`) REFERENCES `p` (`x`,`y`)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\n"
        "CREATE TABLE `p` (`x` varchar(50) COLLATE utf8mb4_general_ci, `y` varchar(50) COLLATE utf8mb4_general_ci, PRIMARY KEY (`x`,`y`)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\n"
        "INSERT INTO `p` VALUES ('a@example.test','b@example.test');\n"
        "INSERT INTO `c` VALUES ('A@example.test','b@example.test');\n")
    comp_pol = policy([
        ("synthetic", "c", "a", "mask link=ka"),
        ("synthetic", "c", "b", "mask link=kb"),
        ("synthetic", "p", "x", "mask link=ka"),
        ("synthetic", "p", "y", "mask link=kb")])
    r, dst = mask("fk-comp.sql", comp_sql, comp_pol, "fk-comp.out.sql")
    out = dst.read_bytes() if dst.exists() else b""
    fs = fakes(out)
    check("fk: composite, child-first, same domains join preserved",
          r.returncode == 0 and len(fs) == 4 and fs[0] == fs[2]
          and fs[1] == fs[3], r.stderr.decode().strip())

    # --- link domains (reviewer 776) ---
    one_sql = (
        "USE `synthetic`;\n"
        "CREATE TABLE `t` (`email` varchar(255) COLLATE utf8mb4_general_ci, `backup` varchar(255) COLLATE utf8mb4_general_ci) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\n"
        "INSERT INTO `t` VALUES ('same@example.test','same@example.test'),(NULL,NULL);\n")
    r1, d1 = mask("link-a.sql", one_sql, policy([
        ("synthetic", "t", "email", "mask link=shared"),
        ("synthetic", "t", "backup", "mask link=shared")]),
        "link-a.out.sql")
    fs1 = fakes(d1.read_bytes()) if d1.exists() else []
    check("link: same domain+key same fake, NULL stays NULL",
          r1.returncode == 0 and len(fs1) == 2 and fs1[0] == fs1[1]
          and b"(NULL,NULL)" in d1.read_bytes())
    r2, d2 = mask("link-b.sql", one_sql, policy([
        ("synthetic", "t", "email", "mask link=other"),
        ("synthetic", "t", "backup", "mask link=shared")]),
        "link-b.out.sql")
    fs2 = fakes(d2.read_bytes()) if d2.exists() else []
    check("link: different domain different fake",
          r2.returncode == 0 and len(fs2) == 2 and fs2[0] != fs2[1]
          and fs2[1] == fs1[0])
    r3, d3 = mask("link-c.sql", one_sql, policy([
        ("synthetic", "t", "email", "mask link=shared"),
        ("synthetic", "t", "backup", "mask link=shared")]),
        "link-c.out.sql",
        extra_env={"BLOOD_MASK_KEY": "different-synthetic-key-0123456789abcdef"})
    fs3 = fakes(d3.read_bytes()) if d3.exists() else []
    check("link: different key different fake (rotation breaks joins)",
          r3.returncode == 0 and len(fs3) == 2 and fs3[0] != fs1[0])
    r4, d4 = mask("link-default.sql", one_sql, policy([
        ("synthetic", "t", "email", "mask"),
        ("synthetic", "t", "backup", "mask")]),
        "link-default.out.sql")
    fs4 = fakes(d4.read_bytes()) if d4.exists() else []
    check("link: no domain = qualified column, no correlation",
          r4.returncode == 0 and len(fs4) == 2 and fs4[0] != fs4[1])
    # linked differing normalisation refuses
    mix_sql = (
        "USE `synthetic`;\n"
        "CREATE TABLE `a` (`code` varchar(50) COLLATE utf8mb4_0900_ai_ci) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\n"
        "CREATE TABLE `b` (`code` varchar(50) COLLATE utf8mb4_general_ci) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\n"
        "INSERT INTO `a` VALUES ('x');\nINSERT INTO `b` VALUES ('x');\n")
    r, dst = mask("link-mix.sql", mix_sql, policy([
        ("synthetic", "a", "code", "mask link=code"),
        ("synthetic", "b", "code", "mask link=code")]),
        "link-mix.out.sql")
    check("link: 0900 + general_ci same domain refuses",
          r.returncode != 0 and not dst.exists()
          and b"different collation class" in r.stderr)

    # --- key file ---
    keyfile = FIX / "key.txt"
    keyfile.write_text(KEY["BLOOD_MASK_KEY"] + "\n")
    os.chmod(keyfile, 0o600)
    r, dst = mask("link-a.sql", one_sql, policy([
        ("synthetic", "t", "email", "mask link=shared"),
        ("synthetic", "t", "backup", "mask link=shared")]),
        "keyfile.out.sql", extra=("--key-file", str(keyfile)),
        env_key=False)
    fsk = fakes(dst.read_bytes()) if dst.exists() else []
    check("key-file: 0600 file, same fake as env key, key not logged",
          r.returncode == 0 and fsk[:1] == fs1[:1]
          and KEY["BLOOD_MASK_KEY"].encode() not in r.stderr)
    os.chmod(keyfile, 0o644)
    r, dst = mask("link-a.sql", one_sql, policy([
        ("synthetic", "t", "email", "mask link=shared"),
        ("synthetic", "t", "backup", "mask link=shared")]),
        "keyfile644.out.sql", extra=("--key-file", str(keyfile)),
        env_key=False)
    check("key-file: 0644 refuses, no output",
          r.returncode != 0 and not dst.exists()
          and b"0600 or 0400" in r.stderr)
    os.chmod(keyfile, 0o600)
    r, dst = mask("link-a.sql", one_sql, policy([
        ("synthetic", "t", "email", "mask link=shared"),
        ("synthetic", "t", "backup", "mask link=shared")]),
        "keyboth.out.sql", extra=("--key-file", str(keyfile)),
        env_key=True)
    check("key-file: env + file both set refuses",
          r.returncode != 0 and not dst.exists())

    # --- fake length / collision injection ---
    short_sql = (
        "USE `synthetic`;\n"
        "CREATE TABLE `t` (`phone` varchar(15) COLLATE utf8mb4_general_ci) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\n"
        "INSERT INTO `t` VALUES ('+62-812-0000-001');\n")
    r, dst = mask("len15.sql", short_sql, policy([
        ("synthetic", "t", "phone", "mask link=phone len=15")]),
        "len15.out.sql")
    check("len: varchar(15) phone with len=15 fits exactly",
          r.returncode == 0
          and bool(re.search(rb"'m-[0-9a-z]{13}'",
                             dst.read_bytes()))
          and b"bits=67" in r.stderr)
    r, dst = mask("len20short.sql", short_sql, policy([
        ("synthetic", "t", "phone", "mask link=phone len=20")]),
        "len20short.out.sql")
    check("len: len=20 in varchar(15) refuses at CREATE, named",
          r.returncode != 0 and not dst.exists()
          and b"column too short for fake" in r.stderr
          and b"len=" in r.stderr)
    # v5 deterministic collision pair at len=15 (32 bits):
    # user1760@ and user56420@ both -> masked-df9a5497 in v5;
    # v6 m-base36 len=15 is 67 bits, so the pair is distinct
    coll_sql = (
        "USE `synthetic`;\n"
        "CREATE TABLE `t` (`code` varchar(50) COLLATE utf8mb4_general_ci) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\n"
        "INSERT INTO `t` VALUES ('user1760@example.test'),('user56420@example.test');\n")
    dst = OUT / "collision.out.sql"
    dst.write_bytes(b"SENTINEL")
    src = write("collision.sql", coll_sql)
    pol = write("collision.sql.policy", policy([
        ("synthetic", "t", "code", "mask link=code len=15")]))
    r = run(["--mask", str(pol), str(src), str(dst)])
    coll_out = dst.read_bytes() if dst.exists() else b""
    coll_fs = fakes(coll_out)
    check("collision: v5 len=15 pair distinct under v6 67-bit fake",
          r.returncode == 0 and len(coll_fs) == 2
          and coll_fs[0] != coll_fs[1],
          r.stderr.decode().strip())

    # --- MariaDB json_valid exactness ---
    bad_json_check = (
        "USE `synthetic`;\n"
        "CREATE TABLE `t` (`doc` longtext COLLATE utf8mb4_bin, `other` longtext COLLATE utf8mb4_bin CHECK (json_valid(`doc`))) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\n"
        "INSERT INTO `t` VALUES ('{}','{}');\n")
    r, dst = mask("jsoncheck-other.sql", bad_json_check, policy([
        ("synthetic", "t", "doc", "mask link=doc"),
        ("synthetic", "t", "other", "mask link=other")]),
        "jsoncheck-other.out.sql")
    check("json: json_valid(other column) is not the JSON marker",
          r.returncode != 0 and not dst.exists())
    extra_check = (
        "USE `synthetic`;\n"
        "CREATE TABLE `t` (`doc` longtext COLLATE utf8mb4_bin CHECK (json_valid(`doc`)) CHECK (length(`doc`) > 2)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\n"
        "INSERT INTO `t` VALUES ('{}');\n")
    r, dst = mask("jsoncheck-extra.sql", extra_check, policy([
        ("synthetic", "t", "doc", "mask link=doc")]),
        "jsoncheck-extra.out.sql")
    check("json: extra CHECK beside json_valid still refuses",
          r.returncode != 0 and not dst.exists()
          and b"CHECK constraint on masked column" in r.stderr)

    # --- database collation inheritance ---
    db_sql = (
        "CREATE DATABASE /*!32312 IF NOT EXISTS*/ `synthetic` /*!40100 DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci */;\n"
        "USE `synthetic`;\n"
        "CREATE TABLE `t` (`code` varchar(50)) ENGINE=InnoDB;\n"
        "INSERT INTO `t` VALUES ('AbC'),('abc'),('abc ');\n")
    r, dst = mask("dbinherit.sql", db_sql, policy([
        ("synthetic", "t", "code", "mask link=code")]),
        "dbinherit.out.sql")
    fs = fakes(dst.read_bytes()) if dst.exists() else []
    check("inherit: CREATE DATABASE 0900 collation reaches column",
          r.returncode == 0 and len(fs) == 3 and fs[0] == fs[1]
          and fs[2] != fs[0], r.stderr.decode().strip())

    # --- 0900 non-ASCII / control refuse ---
    for name, val in (("nonascii", "café"), ("tab", "a\\t")):
        sql = (
            "USE `synthetic`;\n"
            "CREATE TABLE `t` (`code` varchar(50) COLLATE utf8mb4_0900_ai_ci) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\n"
            f"INSERT INTO `t` VALUES ('{val}');\n")
        r, dst = mask(f"0900-{name}.sql", sql, policy([
            ("synthetic", "t", "code", "mask link=code")]),
            f"0900-{name}.out.sql")
        check(f"0900: {name} value refuses, column named",
              r.returncode != 0 and not dst.exists()
              and b"`synthetic`.`t`.`code`" in r.stderr)

    passed = sum(1 for _, ok in results if ok)
    print(f"\nround-5 gate: {passed}/{len(results)} checks passed")
    if passed != len(results):
        print("failed:", ", ".join(n for n, ok in results if not ok))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
