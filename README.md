# blood-mask

> **WARNING -- NOT PRODUCTION-SAFE.** Experimental tool. Blood `std.crypto` is unaudited upstream, pseudonyms
> are deterministic under the key (not anonymity), and the
> leak search is bounded (whole values only, see Can't).
> Develop and test only on synthetic dumps, never a real one,
> and do not share a masked dump on the strength of this
> tool alone.

## What

A lossless mysqldump parser in Blood 0.0.22 with a
closed-by-default masking mode: given a mysqldump and a fully
qualified per-column policy, it writes a masked dump (HMAC
pseudonyms that keep joins, `null`/`fixed:` for dates and
numbers, explicit `keep` for the rest), or refuses and writes
nothing. It also emits a parsed-value oracle (`--values`) and
a Delta v4 snapshot stream (`--snapshot`) for blood-delta.
Synthetic dumps only in development; experimental,
not production-safe (unaudited Blood std.crypto).

Status: v20.3 (Blood package `mask` 0.20.3, entry
`mask.main`) gated on wholly synthetic data. v20 adds
latin1_swedish_ci (class 1, below) and the DEFAULT rule
for non-keep columns (below); v20.1 refuses a
latin1-encoded dump file (below); v20.2 restores the
snapshot trigger/view latin1 surrounding SET, widens
decoded hex search to text types, and requires valid
UTF-8 outside INSERT values (below); v20.3 exempts
only a snapshot CREATE TRIGGER/VIEW definition body
from that UTF-8 rule while `character_set_client` is
latin1 (below). No compatibility with any real schema is
claimed: structure-only trials with synthetic rows
are not a server load.

## How

```
./mask --mask POLICY IN.sql OUT.sql   # mask under policy (key via --key-file or BLOOD_MASK_KEY)
./mask --copy IN.sql OUT.sql          # explicit identical UNMASKED copy (parse + re-emit, warns)
./mask --check IN.sql                 # parse only, write nothing
./mask --values IN.sql                # parsed row values, hex TSV
./mask --snapshot IN.sql              # Delta v4 stream
```

Plain `./mask IN.sql OUT.sql` refuses: an identical
unmasked copy must be asked for with `--copy`, so a forgotten
`--mask` cannot silently ship the original. Every column needs
an explicit policy disposition; after masking, a whole-file
leak search looks for every distinct masked/nulled/fixed
original outside replacement spans and refuses on a hit. The
stderr receipt lists counts, key/domain configuration, any
`leak-ok` allowances, and a `whole_value_leak_search_only`
warning for every kept text column.

## Can't

- It is not an anonymity proof: pseudonyms are deterministic
  under the key (anyone with the key can test a guess), and
  the leak search finds whole values only -- a part of a
  masked value (`Alice` from `Alice Example`) standing in a
  kept column is not caught, which is why every kept text
  column is receipted with that warning. Mask or null free
  text if parts matter.
- It refuses, closed by default, anything outside its
  mysqldump whitelist (triggers/views/routines in mask mode,
  generated columns, unsupported charsets/collations, GTID,
  unknown tables/columns, CHECK/COMMENT cases without an
  explicit opt-in, oversized tokens/statements). A refusal
  writes nothing and leaves an existing output untouched.
- Short originals (1-3 bytes) cannot be searched (counted
  `too_short_not_searched=`); 4-7 byte originals inside a
  longer word are not caught; percent/HTML encodings are
  not decoded and some comment/DDL copies are searched
  raw/canonical only. Kept text that is not a whole valid
  JSON document is whole-text JSON-unescaped and searched,
  which can false-refuse a literal backslash escape in
  plain or quoted text (`C:\nanna` against a masked
  `Anna`). Inside valid JSON, a decoded string carrying
  JSON or quoted text (a single quote in it) gets the
  same passes; the same escaped text with no quote or
  structure around it (`{"t":"Hello,\\nAnna"}`) still
  passes -- a stated bound, not a claim.
  Header lines naming the source host/database are copied
  as they are -- check them before sharing.
- `--chunk`/`--split` are an in-memory split-invariance
  diagnostic, not for real dumps. No MariaDB/MySQL load gate
  is included in the gates below (see Known limits).

Normal mode streams with bounded memory (fixed buffers,
token/statement caps, disk spill for distinct/needle records
in a private 0700 work directory with 0600 files, an explicit
disk budget (explicit budget = hard live cap), temp-file output renamed
only on success). Fakes are `m-<base36>` under an HMAC prefix
of blood-mask/v6, so pseudonyms join across dumps under the
same key, namespace, domain, length and normalisation
configuration. HMAC-SHA256 is checked against RFC 4231
vectors and an independent Python computation, but Blood
std.crypto is unaudited upstream. `--chunk`/`--split` keep an
in-memory pipeline as a split-invariance diagnostic (not for
real dumps: in memory, no spill privacy or disk budget;
output is still 0600). See `DESIGN.md` and `REPORT.md`.

## Quickstart (synthetic example)

Requires the Blood 0.0.22 toolchain on `PATH`
(`export PATH=$HOME/.blood/toolchains/v0.0.22:$PATH` if that is
where it is installed). Project name is blood-mask; the Blood
package and the built binary are both named `mask`
(package `mask` 0.20.3, entry `mask.main`).

```
blood check && blood test
blood build -o mask
cat > in.sql <<'SQL'
USE `synthetic`;
CREATE TABLE `users` (`id` int NOT NULL, `email` varchar(255) COLLATE utf8mb4_0900_ai_ci NOT NULL, PRIMARY KEY (`id`)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `users` VALUES (1,'alice@example.invalid'),(2,'bob@example.invalid');
SQL
cat > policy.txt <<'POL'
`synthetic`.`users`.`id` keep
`synthetic`.`users`.`email` mask link=email
POL
export BLOOD_MASK_KEY="$(openssl rand -hex 32)"   # demo key; use your own, one per recipient
./mask --mask policy.txt in.sql out.sql
grep -c example.invalid out.sql || true   # expect 0: both emails replaced by m-... pseudonyms
./mask --check out.sql                    # parse only, write nothing
```

The explicit `COLLATE utf8mb4_0900_ai_ci` matters: a masked
column with no known collation refuses (closed by default)
unless the policy says `exact`. Every column needs a policy
line; a missing or unknown column refuses and writes nothing.
Synthetic data only -- see the warning at the top.

## Use

```
export PATH=$HOME/.blood/toolchains/v0.0.22:$PATH
blood check && blood test
blood build -o mask
# blood lint   # advisory only: currently reports findings and exits 1, so it is not chained above
./mask --copy IN.sql OUT.sql          # parse + re-emit; OUT identical to IN (UNMASKED, warns)
./mask --check IN.sql                 # parse only, write nothing
./mask --values IN.sql                # parsed row values, hex TSV (below)
./mask --snapshot IN.sql              # Delta v4 stream (below)
BLOOD_MASK_KEY=... ./mask --mask POLICY IN.sql OUT.sql
./mask --chunk 7 --values IN.sql      # incremental lexer, 7-byte pieces
./mask --split 123 --values IN.sql    # incremental lexer, one split point
python3 gate.py                       # 20 round-trip + 14 negatives
python3 gate2.py                      # oracle/marker/policy/join
python3 gate3.py                      # MariaDB oracle/collation/JSON/atomicity/spill
python3 gate4.py                      # spill privacy/disk budget/CHECK/short column/literal RSS
python3 gate5.py                      # server-shaped Maria/MySQL fixtures (synthetic)/0900/FK/link/key-file/len
python3 gate6.py                      # real server dumps of made-up rows/base36/namespace/key/kept-enum/GTID/disk/1M phones
python3 gate7.py                      # memory phases/leak boundary+leak-ok/null+fixed/collation migration/key_id/comment
python3 gate8.py                      # fixed/marker on PK/UNIQUE refuse, CHECK/FK-null receipt, Python HMAC
python3 gate9.py                      # escaped/trailing-space leak, /*M! whitelist, spill names, shared-prefix join, prefix-unique, chunk 0600
python3 gate10.py                     # decoded kept-value leak (mixed-escape + hex X'' kept note refuse, sentinel, scale RSS)
python3 gate11.py                     # plain IN OUT refuses/--copy, kept-text receipt warnings, null/fixed leak source_action, scoped leak-ok=, snapshot v4 descriptors
python3 gate12.py                     # scoped suffix bypass, disk estimate/Bloom second filter, NOTE_VERBOSITY, leak copies
python3 gate13.py                     # disk double-count 1.1-1.4M rows, trailing-space trimmed all actions, kept-JSON decoded strings, uncapped estimate
python3 gate14.py                     # JSON member names, kept TEXT JSON object/array decoding, scoped independence, Bloom cap
python3 gate15.py                     # ASCII-only JSON needle (nested/JSON-lines/truncated/log-prefix), hit=member_name|value, snapshot view/trigger surrounding lines
python3 gate16.py                     # whole-text JSON unescape (log/JSON-lines/truncated/JSON-in-JSON/form, short+accented), iterative JSON depth 99/100/101/500 + json_depth_over_limit receipt
python3 gate17.py                     # disk estimate 18x masked+kept term, 1M short-row + 1M accented/kept-JSON default budget, explicit-budget live cap, escaped-copy shapes
python3 gate18.py                     # explicit --disk-budget = hard live cap below estimate, --disk-budget-below-estimate compat no-op, receipt notes, copy/values/snapshot/chunk, usage errors
python3 gate19.py                     # quoted text in valid JSON leak, explicit-budget live cap at 1M rows (900 MB passes / 500 MB stops), 18x estimate
python3 gate20.py                     # latin1_swedish_ci class1 (other latin1 collations refuse, non-ASCII refuse/exact), DEFAULT NULL/'' only on non-keep columns, latin1 dump file / invalid UTF-8 refuse (v20.1), snapshot trigger/view latin1 SET + decoded hex text + UTF-8 outside values (v20.2), latin1 trigger/view body 0xE9 snapshot-only (v20.3)
python3 stress7.py phones 1 2 4 8     # distinct-phone RSS scaling, isolated child
python3 stress7.py mixed 4            # 4 GiB mixed dump RSS (slow)
python3 stress15.py 8                 # 8M rows x 4 masked distinct columns + kept note, default disk budget (slow)
BLOOD_MASK_DEBUG_RSS=1 ./mask ...     # phase VmHWM to stderr
./mask --database synthetic --mask POLICY IN.sql OUT.sql  # dump without USE
./mask --key-file KEYFILE --mask POLICY IN.sql OUT.sql    # 0600/0400 key file
./mask --namespace NAME --mask POLICY IN.sql OUT.sql       # scope domains to one dataset
python3 stress.py                     # 2/20/200/1000 MiB extended INSERT + RSS (slow, ~15 min)
./mask --lex-only IN.sql              # streaming lexer token count
```

Exit codes: 0 ok; 2 usage / unreadable input / refusal / unwritable
output. On refusal **nothing is written** and an existing output
file is left untouched (mask output is written atomically,
temp + rename, only after the final leak search passes). Input,
output and policy paths must all differ.

## --values (parsed-value oracle)

One line per INSERT/REPLACE row value, tab-separated, identifiers
and values hex-encoded so dots/backticks cannot be mis-split:

```
db_hex  table_hex  column_hex  row  kind  value_hex
```

`row` is per-table, in file order. `kind` is `string` (decoded
bytes: escapes, doubled quotes, `X'..'`/`B'..'`/prefixed literals
all decoded), `number` (raw token text), `bool` (`31`/`30`),
`null` (value `-`) or `default` (value `-`). Empty string is
`string` with an empty value field — distinct from NULL.

## --snapshot (Delta v4 stream)

Producer for blood-delta v4. Streaming only (`--chunk`/`--split`
with `--snapshot` refuses). Output is a versioned, schema-bearing,
receipt-sealed stream (tab-separated; identifiers and descriptors
hex-encoded):

```
!blood-delta-stream<TAB>4<TAB>blood-mask<TAB>9
!schema<TAB>db_hex<TAB>table_hex<TAB>cols<TAB>pk<TAB>fks<TAB>indexes<TAB>extras
!drop<TAB>db_hex<TAB>table_hex
!skip<TAB>db_hex<TAB>name_hex<TAB>view|trigger
db_hex<TAB>table_hex<TAB>column_hex<TAB>row<TAB>kind<TAB>value_hex
!receipt<TAB>4<TAB>parser=blood-mask/9<TAB>input_sha256=...<TAB>stream_sha256=...<TAB>records=N<TAB>tables=T<TAB>rows=dbhex.tablehex:N,...
```

One `!schema` line per `CREATE TABLE`, in declaration order:
`cols` is `name_hex:type_desc_hex,...`, `pk` is `name_hex,...`
or `-`, `fks` groups pairs
`child_hex>refdb_hex.reftable_hex.refcol_hex` joined by `,`
(groups separated by `;`, a multi-pair group is one composite
FK, or `-`; each FK group is prefixed `hex(meta)#` with
meta `name_hex|on_delete|on_update|match`, actions normalised
so absent / RESTRICT / NO ACTION read alike), `indexes` is
hex(index descriptor) joined by `;` or `-` (UNIQUE / INDEX /
FULLTEXT / SPATIAL, inline and table-level, duplicates kept;
the PRIMARY KEY is the `pk` field, not repeated there), and
`extras` is comma tokens: `engine=<name>` (absent ENGINE
reads as innodb) plus per-table unmodeled-presence tokens
(`check_constraints`, `generated_columns`, `column_comments`,
`on_update`, `table_options`, `table_comment`,
`partitioning`, `unsupported_charset`). Presence only -- Delta reports
`complete=false` / `full_schema_unknown=true` for such a
table instead of an unqualified identical, and its
`--strict` refuses. Column order is the `cols` order and is
compared.

Type descriptors are canonicalised only where the server treats
spellings as the same type (integer display width dropped,
bool/integer/numeric/serial aliases folded) and carry, in order:
the type, enum/set `members=N:sha256:...`, length/scale where
the type keeps it (char/varchar/binary/varbinary/bit/decimal/
float/double), `unsigned`, `notnull`, `collate=...` (text
types only -- an inherited table collation on an int/blob
column is not carried), `auto_increment`, and the DEFAULT
descriptor (`default=null`, `default=number:<canonical>`,
`default=current_timestamp[(fsp)]`, or
`default=string:sha256:...` /
`default=expr:sha256:...` / `default=unknown`). Defaults are
normalised by column type so server-equal spellings do not
false-diff: `DEFAULT '7'` = `DEFAULT 7` on varchar and int,
`DEFAULT ('abc')` = `DEFAULT 'abc'`,
`CURRENT_TIMESTAMP` = `CURRENT_TIMESTAMP()` =
`CURRENT_TIMESTAMP(0)` = `now()`, text/blob/json
`DEFAULT NULL` reads as no default, and BIT defaults
`b'101'` = `X'05'` = `0b101` = `5`. Index
descriptors are `kind:name_hex_or_-:parts` with optional
`:using=<engine>`, `:invisible`, and
`:options=sha256:...`; functional index parts are
`expr:sha256:...`. Literal-bearing parts (enum/set members,
string/bytes/expression defaults, functional index
expressions, index options) are SHA-256 fingerprints of the
decoded/normalised form, never the literal itself, so the
stream carries no original schema literals while
equal-rows-but-different-constraint snapshots still differ.
CHECK contents, generated expressions, comment text,
ON UPDATE expressions, table-option values and partitioning
are NOT modelled, only their per-table presence (`extras`
above); engine and FK names/actions ARE modelled.

Snapshot-only skips (Delta v5; the stream stays v4): nothing
is loaded from a snapshot stream, so objects Delta cannot
compare are named and skipped instead of refusing the whole
dump. A plain or mysqldump conditional-comment
`CREATE VIEW`, and a plain, `DEFINER=...`, or
`DELIMITER`-wrapped `CREATE TRIGGER`, emit one
`!skip<TAB>db_hex<TAB>name_hex<TAB>view|trigger` line and
nothing of the definition/body; `DROP VIEW`/`DROP TRIGGER`
emit nothing (the final CREATE, if any, carries the skip).
The real mysqldump/mariadb-dump surroundings are accepted
in snapshot mode by exact shape: the conditional
`/*!50001 DROP VIEW IF EXISTS ...*/`, the multi-line
stand-in `CREATE VIEW ... AS SELECT 1 AS ...`, the saved/
restore `SET @saved_cs_results` / `@saved_col_connection`
(and `@saved_cs_client`) lines with their
`character_set_results` / `collation_connection` /
`character_set_client` assignments on a snapshot charset,
the final `CREATE ALGORITHM=...` / `DEFINER=... SQL
SECURITY ...` / `VIEW ... AS select ...` fragments, and
for a trigger the same `/*!50003 SET ... */` lines plus
`SET @saved_sql_mode = @@sql_mode`, the trigger's own
`SET sql_mode = '<mode list>'` and its restore, and the
split `/*!50003 CREATE*/ /*!50017 DEFINER=...*/
 /*!50003 TRIGGER ... BEFORE|AFTER INSERT|UPDATE|DELETE
ON ... FOR EACH ROW ... */;;` fragments inside
`DELIMITER ;;`. A view written twice (stand-in, then final
definition) is named once -- one `!skip` per
database/name/reason -- and no view or trigger body text
appears anywhere in the stream. Those SET lines are not
modelled as session state (nothing is loaded): later rows
are read exactly as before them, so a following `'a\\b'`
value still reads as `a\b`; a `sql_mode` naming
`NO_BACKSLASH_ESCAPES` or `ANSI_QUOTES` still refuses, as
does any other conditional fragment, a lone
`CREATE`/`DEFINER` fragment with no view/trigger after it,
and any other SET assignment. Delta counts the good
tables and reports the item with `complete=false`. A table whose table/column charset or
collation is utf8mb3, or latin1 under a collation other
than latin1_swedish_ci (including inherited database
defaults), is emitted normally plus the `unsupported_charset`
extras token, and Delta skips that table by name; its rows
are still receipt-counted. A latin1_swedish_ci table
(explicit, or `CHARSET=latin1` with no collation, which
reads as the latin1 default collation) is modelled in
every mode since v20 and is not skipped. Plain partitioning and the MySQL
`/*!50100 PARTITION BY ... */` conditional fragment both set
the `partitioning` presence token. This is snapshot-only:
mask/values modes still refuse views, triggers, DELIMITER,
utf8mb3 and non-swedish latin1 collations, and snapshot
mode still refuses other charsets, routines/events, and
other unmodelled CREATE objects.

An empty created table is present in the schema and in the
receipt row counts with 0 rows, so empty is distinguishable
from dropped. `!drop` is emitted only when dropping a known
empty table; dropping a table that already emitted rows
refuses in snapshot mode (the stream cannot represent that
incarnation unambiguously), and `DROP TABLE IF EXISTS` of an
unknown table emits nothing.

Value kinds match `--values` plus `bytes`: `X'..'`/`B'..'` and
unsigned `0x..`/`0b..` literals emit exact decoded bytes with
leading zero bytes preserved (`0x64` is byte `64`, `0x0064` is
bytes `0064`); signed hex stays `number`. Plain strings stay
`string`, including `_binary'...'`.

The final `!receipt` line seals the stream: SHA-256 of every
preceding byte exactly, the input dump's SHA-256, value-record
count, schema-table count, and per-table row counts. It is
appended only after the whole dump parsed successfully, and the
stream is copied to stdout only then -- a refusal prints nothing,
so a truncated or failed production cannot be mistaken for a
complete snapshot. Disk budget: `--snapshot` has NO default
budget (`budget=0` in the stderr receipt) -- short rows in
long-named tables expand the hex stream without a size-only
bound (measured ~16x input; the advisory estimate printed is
24x input + 16 MiB), so a default cap refused legitimate
short-row snapshots. An explicit `--disk-budget BYTES` is a
live cap on temp bytes, checkpoint-enforced closed, and is
not refused preflight for sitting below the estimate --
the same live-cap rule as every other mode (below), so
`--disk-budget-below-estimate` is accepted with
`--snapshot` as the same compatibility no-op.
`--values` keeps its 6x + 16 MiB default. `--db NAME` is the
short form of `--database NAME` (current database for a dump
without `USE`, also for `--snapshot`); `--db-map OLD=NEW`
(repeatable) renames a database in `--values`/`--snapshot`
output only and refuses in mask/copy/check modes.

## --mask POLICY

Policy file, one disposition per line, fully qualified and
backtick-quoted (identifiers may contain dots; `` `` `` is an
escaped backtick):

```
`synthetic`.`a`.`id` keep
`synthetic`.`a`.`email` mask link=email
`synthetic`.`b`.`email` mask link=email
`synthetic`.`a`.`phone` mask link=phone len=20
`synthetic`.`m`.`note` marker
`synthetic`.`a`.`born` null
`synthetic`.`a`.`hired` fixed:2000-01-01
`synthetic`.`a`.`city` keep leak-ok
`synthetic`.`a`.`note` keep leak-ok=`synthetic`.`a`.`born`
`synthetic`.`a`.`email2` mask link=email keep-meta
```

- Every column of every created table needs an explicit
  `keep`/`mask`/`marker`/`null`/`fixed:VALUE` disposition; a
  policy naming an unknown table/column, or a missing
  disposition, refuses with no output.
- `null` replaces every non-NULL value with NULL (refuses on
  a NOT NULL / PRIMARY KEY column, naming it); `fixed:VALUE`
  replaces every non-NULL value with one validated constant
  and keeps NULL as NULL (allowed on nullable columns too:
  the NULL pattern is preserved, as under mask). These are
  the date/number dispositions: date/datetime/timestamp/
  time/year and integer/decimal/float/bool/bit types, with
  the fixed value checked against the type at CREATE TABLE
  time (real calendar dates, timestamp 1970..2038, integer
  ranges incl. unsigned, decimal precision/scale). `mask`
  on a non-text column refuses naming the column and type
  and suggesting null/fixed; `fixed:` on text refuses
  suggesting mask/null. Replaced originals still enter the
  leak search. A FOREIGN KEY child may be `null` (NULL
  references nothing; the receipt marks it
  fk_child_null=relationship-removed, not preservation);
  fixed/marker children refuse. `fixed:` and `marker` on a
  PRIMARY/UNIQUE key column (inline, table-level, composite,
  serial) refuse at CREATE TABLE naming the key: one constant
  for every row fails the load at row 2 (error 1062) even with
  UNIQUE_CHECKS=0. A plain KEY is fine. `mask` on a
  prefix-length PRIMARY/UNIQUE column (`UNIQUE KEY (name(3))`,
  composite and functional-index forms included) likewise
  refuses at CREATE TABLE naming the key: distinct full fakes
  share the `m-` prefix and can collide in the indexed prefix
  on load. A prefix covering the whole fake length passes;
  `keep` and `null` are unaffected.
- `mask [link=DOMAIN] [len=15..31]`: deterministic HMAC-SHA256
  pseudonym, key from `--key-file` (regular file, mode 0600 or
  0400) or the `BLOOD_MASK_KEY` environment variable — never a
  CLI value, the policy file, the dump, logs or the receipt.
  Keys under 32 bytes refuse -- a length floor, not entropy:
  use 32+ random bytes (e.g. `openssl rand -hex 32`), not a
  passphrase. Use one key per recipient (dumps sharing a
  receipt `key_id`, 32 hex / 128 bits, can be matched row
  for row).
  `--namespace NAME` scopes every link domain to one dataset;
  without it, same schema names under the same key correlate
  across datasets (the run warns).
  Columns sharing a link domain pseudonymise identically, so
  joins/FKs survive, including across dumps under the same key;
  rotating the key or renaming the domain breaks joins by
  design. With no domain the fully qualified column is its own
  domain, so unrelated columns never correlate by accident (a
  bare `mask DOMAIN` is the pre-v5 spelling of `link=DOMAIN`).
  The HMAC message carries the domain and the normalisation
  version (not the collation class: the same normalised
  address under general_ci and 0900_ai_ci gets one fake);
  the receipt records key_id, domain, norm version/class,
  fake length, bits and a safe-up-to count at 1% collision
  risk, never the key. Cross-dump joins need the same key +
  namespace + domain + len + norm config; compare receipts.
  Pseudonymised is not anonymous: anyone with the key can
  test a guessed original.
- Fake is `m-<base36>` (default 31 chars, 149 bits; JSON
  wrapped +2; `MARKER` 6, JSON 8). `len=` sets the fake length
  for the whole link group (15..31, 67..149 bits; e.g. len=20
  for varchar(20) phones, len=15 for varchar(15) at 67 bits);
  every column in one domain must agree on len and
  normalisation class, and the exact collision check refuses
  on any fake collision. Collation migration is a
  receipt-compare step: the receipt prints each group's norm
  class (class1 ci-pad-space, class3 nopad-ci, class4
  0900-ai-ci, ...); migrating collation can merge or split
  groups (`a`/`A`/`a ` merge under general_ci, `a ` stays
  distinct under 0900), so joins are not guaranteed
  preserved across a collation change -- compare receipts
  and distinct counts before joining dumps. A column shorter than the fake
  refuses at CREATE TABLE time, even if every row is NULL: a
  too-long fake is cut silently on non-strict load and
  distinct fakes can merge after the cut. Lowercase base36
  means `_ci` folding cannot merge distinct fakes.
- A FOREIGN KEY pair must be kept on both sides or masked in
  one link domain (composite and child-before-parent included);
  anything else, or a referenced table not in the dump, refuses
  at end of dump — the header's FOREIGN_KEY_CHECKS=0 would
  otherwise load the orphans silently. Before loading a masked
  dump, check orphans explicitly (LEFT JOIN child to parent,
  count NULLs) and load strict with warnings treated as errors:
  a successful non-strict import is not proof.
- A CHECK constraint naming a masked/marker column refuses by
  name (the fake will usually fail a format CHECK on load),
  unless the policy adds `check-ok` for that column
  (mask/marker/null/fixed). CHECK over keep columns
  only passes. Kept enum/default/comment literals pass.
  A COMMENT on a masked/marker/null/fixed column refuses
  unless that column's policy adds `keep-meta` (metadata
  can carry a 1-3 byte original the leak search cannot
  search; keep-meta is still leak-searched, so a comment
  containing a searchable original refuses). Enum/set
  members on a non-keep column likewise need keep-meta.
  A DEFAULT on a non-keep (mask/marker/null/fixed) column
  is a value, not metadata: only DEFAULT NULL and DEFAULT ''
  (plain empty string) pass, and every other DEFAULT value
  refuses naming the column with the way out -- unquoted,
  negative or decimal numbers, `0x..`, `b''`/`x''`,
  TRUE/FALSE, CURRENT_TIMESTAMP, expressions such as
  `(5551234)`/`(uuid())`, non-empty strings, and the
  `_latin1''`/`N''`/`('')`/`""` spellings (deliberately
  refused: one canonical empty form, no introducer or
  collation semantics to model). Keep columns are
  unaffected by any DEFAULT, keep-meta never exempts a
  DEFAULT, and a `DEFAULT CHARSET=...` table option, a
  column named `default`, a COMMENT string mentioning
  DEFAULT, and `ON DELETE/UPDATE SET DEFAULT` do not
  trigger the rule. Masking an enum column refuses.
- Collation drives normalisation before the HMAC, per rules
  measured on MariaDB 10.11 and MySQL 8.0.46:
  tested PAD SPACE `_ci` collations
  (general/unicode/unicode_520/uca1400_ai) fold printable-ASCII
  case and trailing spaces; `general_nopad_ci` and MySQL 8's
  default `utf8mb4_0900_ai_ci` (NO PAD) fold case only and keep
  trailing spaces; `_bin` keeps raw bytes. Since v20,
  `latin1_swedish_ci` (explicit, or implicit from
  `CHARSET=latin1` with no collation -- the latin1 default
  collation on both servers) is class 1 like general_ci;
  every other latin1 collation (`latin1_general_ci`,
  `latin1_bin`, `latin1_danish_ci`, ...) refuses in
  mask/values modes. Swedish folds non-ASCII letters on
  the server (y=ü, ä=æ, d=ð), which class 1 never models:
  non-ASCII values under it refuse unless the policy says
  `exact`, exactly as under the other `_ci` classes. The
  dump file itself must be UTF-8: `SET NAMES latin1`
  (with or without COLLATE) and
  `CHARACTER_SET_CLIENT=latin1` refuse -- dump again with
  `--default-character-set=utf8mb4` (latin1 tables in a
  utf8mb4 dump are fine) -- and in `--mask` mode any
  non-binary value that is not valid UTF-8 refuses naming
  the column, `exact` and kept columns included;
  `--snapshot` and `--values` pass such a value through.
  Binary columns/types keep
  their own byte rule -- and that rule has a cost: a
  name standing in a BLOB (or other binary type) in a
  different encoding than the masked copy is not found,
  in either direction. Mask or null such a column if
  that matters. (A hex literal in a *text* column,
  `CHARACTER SET binary` text included, is searched
  decoded and latin1/cp1252-transcoded to UTF-8, and a
  null/fixed text column given as `0x..` needles its
  decoded bytes the same way.) Everything outside
  INSERT values must be valid UTF-8: raw latin1 bytes
  in a DEFAULT, COMMENT, ENUM member, table comment or
  SQL comment refuse. In snapshot mode the
  trigger/view surrounding
  `SET character_set_client/results = latin1` (the
  charset the object was created in) passes and is
  remembered -- an INSERT before it is set back
  refuses; `SET NAMES latin1` still refuses there.
  Since v20.3 the one exemption to the UTF-8 rule
  above is that object's own body: a CREATE
  TRIGGER/VIEW definition (conditional fragment or
  plain statement) in snapshot mode while
  `character_set_client` is latin1 may carry raw
  latin1 bytes (an accented string, 0xE9) -- it is
  named and skipped, nothing of the body is
  emitted. No surrounding SET, results-only
  latin1, a CREATE TABLE, or any other statement
  or fragment with raw latin1 still refuses.
  Table and database
  default collations are inherited by columns that declare
  none. Anything else, and non-printable/non-ASCII values under
  `_ci` (e.g. a trailing tab), refuses, naming the column,
  unless the policy opts into exact bytes for that column:
  `mask link=DOMAIN exact`. Accents are never folded. Mixing
  normalisation classes in one domain refuses (JSON and exact
  are their own classes). Distinct-value counts per domain are
  reported and collisions refuse.
- `marker` replaces a text column with `MARKER` (numeric with
  `0`); it exists for the marker test, not for real masking.
- NULL stays NULL; empty string and the string `'NULL'` are
  pseudonymised (distinct pseudonyms). JSON columns mask
  whole-column only: the original must be valid JSON (else
  refusal; validity is checked iteratively, so a valid
  document nested deeper than 100 masks like any other and
  is not mistaken for malformed), the fake is a valid JSON
  string (`"m-..."`, or
  `"MARKER"`), SQL NULL stays NULL and JSON `null` is masked.
  MariaDB's dump form (`longtext ... CHECK (json_valid(col))`,
  exactly that CHECK on its own column) is read as JSON and
  gets the quoted fake; any other CHECK still refuses without
  check-ok. Nested/sub-path JSON policy refuses.
- Closed by default in mask/values mode: triggers, views,
  routines, events, `DELIMITER`, generated columns, body literals
  on masked columns (ENUM members and any DEFAULT other than
  DEFAULT NULL / DEFAULT '' in CREATE TABLE; kept-column
  and COMMENT literals pass, leak search still applies),
  GTID_PURGED (re-dump with `--set-gtid-purged=OFF`),
  `ON DUPLICATE KEY UPDATE`, unknown/redefined tables and columns,
  unsupported character sets (big5/gbk/sjis/…), and any session
  `SET` outside the exact mysqldump header/footer forms
  (including executable `/*!... SET SQL_MODE=... */` comments)
  all refuse. MariaDB executable comments `/*M! ... */` are
  conditional too: only the exact mariadb-dump sandbox line
  (`/*M!999999\- enable the sandbox mode */`) and the exact
  MariaDB 11.8 NOTE_VERBOSITY header line
  (`/*M!100616 SET @OLD_NOTE_VERBOSITY=@@NOTE_VERBOSITY, NOTE_VERBOSITY=0 */`)
  with its closing restore line
  (`/*M!100616 SET NOTE_VERBOSITY=@OLD_NOTE_VERBOSITY */`)
  pass; both lines were verified against a real
  mariadb-dump 11.8.3 dump (masks, loads back into 11.8.3
  with no warnings; counts, joins and kept values equal). Any other `/*M!` payload refuses
  in every mode, and `/*+` optimizer-hint comments refuse. After masking, a
  case-insensitive (ASCII only) whole-file leak search looks
  for every distinct masked/marker/nulled/fixed original
  outside replacement spans and refuses, writing nothing, on
  a hit; the refusal names the source column, match count,
  `source_action=` (mask/marker/null/fixed) and
  `hit=member_name` or `hit=value`, never the value itself.
  `hit=member_name` means the match was in a decoded object
  member name of a valid JSON document (a masked surname
  `Price` meeting a kept `{"price":10}` key, so the shape of
  the data is visible before choosing a scoped allowance);
  every other hit -- a JSON string value
  (`{"buyer":"Price"}`), plain kept text, a comment/DDL copy,
  or a key inside malformed/nested JSON text that was not
  decoded as a document -- says `hit=value`. A member name
  in a valid document nested deeper than 100 still says
  `hit=member_name` (see the depth receipt below).
  Null/fixed/marker originals are searched on purpose: a
  nulled birth date or a fixed phone number still standing in
  a kept note is a leak, and common values are handled with
  the scoped allowance below, not by not searching. That
  search is bounded, not a proof:
  only whole values are searched (a part of a masked value -- `Alice` from
  `Alice Example` -- standing in a kept column is not caught;
  the receipt therefore lists every kept text column as
  `warning kept_text=... whole_value_leak_search_only`), in their raw form and in canonical escaped forms
  (SQL backslash escapes, doubled quotes, JSON escapes and
  JSON-inside-SQL), and with the trailing-space trimmed form
  for every action and collation (a kept `call Bob Example`
  refuses a masked `Bob Example ` under `0900_ai_ci`, `_bin`,
  `exact` and `marker` alike; the fake is unchanged; the
  JSON `\/` form is always staged when the original contains
  a slash, and a non-ASCII original containing a slash also
  stages the combined ensure-ascii + `\/` form). A binary
  column nulled from an unsigned
  `0x..`/`0b..` literal is searched by its decoded bytes as
  well as the hex text, trimmed included. Kept INSERT
  values are also searched
  decoded: a transformed kept literal (mixed SQL escaping,
  `X'..'`/`B'..'`, unsigned `0x..`/`0b..`, escaped
  `_binary'...'`) is decoded with the `--values` decoder and
  the decoded kept value is searched against the raw
  originals plus, for a non-ASCII original, its ASCII-only
  JSON form (ensure-ascii `\uXXXX`, surrogate pairs above
  U+FFFF, hex digits compared without case, plus the `\/`
  variant when the original contains a slash; a pure-ASCII
  original stages nothing extra), so a mixed-escape or hex
  kept note spelling an original refuses; a match must lie
  inside one kept value. (In non-document kept text the
  whole-text unescape below can false-match a literal
  backslash-n against a newline original -- safe side.) That
  ASCII-only needle is searched in the SQL-decoded kept
  value and in every JSON-decoded string, so a JSON-escaped
  non-ASCII copy refuses however the surrounding text is
  shaped -- JSON inside JSON
  (`{"payload":"{\"t\":\"Jos\\u00e9 Example\"}"}`), one
  JSON document per line, JSON truncated by the column
  length, or a log prefix (`ERROR {"t":"Jos\u00e9 Example"}`)
  -- with no JSON parser having to succeed on the whole
  value; the same four shapes with a different name
  (`José Other` against a masked `José Example`) pass. JSON
  strings are also decoded and searched as their decoded
  values -- object member names (at least 4 bytes, even when
  escape-free, which is what makes `hit=member_name`
  possible) as well as escaped string values, duplicate
  member names and nested numeric/string arrays included, each
  decoded string searched separately so a match cannot
  cross a JSON value boundary (`["\u0041nn","\u0061"]`
  does not make `Anna`), and a scoped `leak-ok=` allowance
  judges a decoded member name and a value from another
  source independently (allowing the member name's source
  does not allow the value's). This applies to a known JSON
  column (MariaDB `longtext` + `CHECK (json_valid(col))`
  is the main server form, since MariaDB JSON is longtext
  and `\u` escapes reach the dump through it and through
  TEXT on both servers; a MySQL JSON column is
  server-decoded on dump, so its `\u` form is kept for
  hand-made files only) and to a kept text value whose
  first non-whitespace byte is `{` or `[` and which is a
  whole valid JSON document, searched in addition to the
  raw form, at any nesting depth: the JSON validity check
  is iterative, so a valid document nested deeper than 100
  (a value inside 101 or 500 arrays, a member name that
  deep) is decoded and searched exactly like a shallow
  one, member-name attribution included, and the receipt
  counts such kept values as
  `warning json_depth_over_limit=N` -- valid-but-deep is
  distinguished from malformed JSON, which is never
  counted there. Escape levels inside a valid document
  are distinguished: a short original after a `\u201c` or
  `\r` escape refuses, while `\u0042Anna` (decodes to the
  longer word `BAnna`) and a literal escaped backslash-n
  (`{"t":"\\nAnna"}`) pass. Kept text that is not such a
  document -- a log prefix
  (`app.ERROR: mail failed {"body": "Hello,\nAnna"}`), one
  JSON document per line (JSON-lines), JSON truncated by
  the column length, `payload={...}`, a BOM prefix,
  form data (`body=Hello,\nAnna&x=1`), malformed JSON, or a
  JSON scalar / bare `\u` escapes in a text column -- is
  not decoded as a document either, but its SQL-decoded
  text is whole-text JSON-unescaped without a validity
  check (up to 3 passes, each searched as `hit=value`),
  and a decoded JSON string that itself carries JSON text
  (JSON-in-JSON) or quoted text -- a single quote in it,
  as in SQL or error text inside valid JSON
  (`{"sql":"insert into m values ('Hello,\\nAnna')"}`,
  `{"error":"ValueError: 'Hello,\\nAnna'"}`, a
  `Bob O\\'Example` copy) -- gets the same whole-text
  passes, so a short original (4-7 bytes, accented names
  included) after a `\n`, `\r` or `\t` escape refuses in
  all of those shapes, plain and `--chunk`, while the
  same shapes with a different name pass, as does a
  Windows path in JSON (`{"path":"C:\\nanna..."}` --
  no quote or structure, so no extra pass). The same
  escaped text with no quote at all
  (`{"t":"Hello,\\nAnna"}`) still passes: that is a
  stated bound of the level-aware decoding, not a claim
  that such a copy is safe to share. That approximation
  can false-refuse: `C:\nanna` as plain kept text
  unescapes to a newline before `anna` and refuses a
  masked `Anna`, and so can a quoted path segment
  (`O'Brien\nAnna` inside valid JSON) (the safe side;
  scope it with `leak-ok=` or mask/null the column). The `kept_text` receipt
  warning states this bound. A copy that mixes raw
  non-ASCII bytes with `\u` escapes for other characters
  of the same original in such a shape is caught by the
  whole-text unescape when the escape creates the
  boundary, and by the whole-valid-JSON decoding in a
  valid document; the ASCII-only needle alone still does
  not catch that mix. Bare `keep leak-ok` columns are
  excluded by name, scoped `leak-ok=` columns are searched
  with only their named sources suppressed. An odd-length `X'..'` kept literal
  refuses undecodable, as `--values` does. Still not decoded:
  comment/DDL/header copies (searched raw/canonical only;
  an original over 4 MiB in escaped form there may not be
  caught) and percent/HTML encodings; non-ASCII case is not folded
  (`É` does not match `é`; accents are never folded). Short originals (4-7 bytes) need
  a word boundary (masked `Rose` with kept city `Rosemont`
  passes; kept note `call Rose` refuses); long originals
  (>=8 bytes) match anywhere. A short original embedded in a
  longer alphanumeric token is not caught. Bare
  `keep leak-ok` names one kept column whose values may
  legitimately contain any masked original; matches inside
  that column's kept values are suppressed and the receipt
  shows `leak_ok=1` (bare: every source) plus a span-skip
  count. Scoped `keep leak-ok=`db`.`table`.`column`` (the
  unquoted `db.table.column` spelling also parses; repeat for
  several sources; never mixed with bare leak-ok, and the
  source must be a mask/marker/null/fixed policy column)
  suppresses only that source column's originals inside this
  kept column -- every other source still refuses, in the raw
  and decoded searches alike, including a shorter original
  from another source that is a suffix of an allowed longer
  original ending at the same byte, and a value that is an
  original of several source columns is never
  scoped-suppressed. Allowing both sources passes. The
  receipt shows `leak_ok_scoped=`db`.`table`.`column`` per
  allowance. Prefer the scoped form: bare leak-ok switches
  the search off for the whole kept column. Originals under 4 bytes or bare SQL
  keywords cannot be searched; they are counted per column as
  `too_short_not_searched=` in the receipt. Header/comment
  lines are copied as they are -- including the
  `-- Host: ... Database: ...` lines, which name the source
  host and database; check them (and any kept comments)
  before sharing a masked dump. Per-policy counts (never
  original values) go to stderr. Pseudonymisation is not
  anonymity.

The `--copy` round-trip mode remains a parser only and makes
no masking claim (it warns that the copy is unmasked); it
still accepts e.g. trigger bodies so the round-trip gate
keeps covering them. Plain `IN.sql OUT.sql` without `--copy`
or `--mask` refuses.

## Known limits

Normal mode streams with explicit caps: one token at most
17 MiB (a 16 MiB literal fits; larger refuses), one buffered
non-INSERT statement at most 8 MiB / 200k tokens. Distinct,
needle and collision records spill inside a private per-run
work directory beside the output (`<out>.blood-mask-<pid>-<nonce>.work`,
0700 exclusive and verified, files 0600 verified; removed on
success and on refusal, destination untouched on any error
including simulated disk-write failure). A killed run leaves
that 0700 directory behind, identifiable by name; a later run
never auto-deletes it and no secure-erasure claim is made.
Disk budget: an explicit `--disk-budget BYTES` is the
hard live cap on temp+spill bytes in every mode
(`--mask`/`--copy`/`--values`/`--snapshot`, and
`--check`/`--lex-only` where there is nothing to cap).
It is never refused preflight for sitting below the
conservative estimate: state the free space you actually
have, and a budget between the real peak and the
estimate passes, while a budget below the peak refuses
cleanly on the live cap mid-run (output untouched,
temp/spill cleaned, large appends reserve worst-case
bytes before writing). The disk receipt notes
`below_estimate_budget=live_cap` beside
budget/estimate/`peak_observed` when the stated budget
sat below the estimate, so the choice is auditable; a
live-cap refusal notes it too, with the estimate.
With no `--disk-budget`, the budget is the estimate
(mask 6x input + 8 MiB + a short-row allowance capped
at 192 MiB, plus 18x input (uncapped) for decoded kept
values, the second raw-originals needle set, 24-byte
span records and the other per-value spill when the
policy has both keep and non-keep columns -- live spill
scales with the value count, not input bytes, so clean
short-row dumps need far more than the old 3x term
allowed, and the term is 18x rather than 12x to leave
margin for wider-script (Cyrillic/Arabic) names, whose
multi-byte needles spill more per input byte -- plus up
to 2x input capped at 128 MiB for per-source needle
duplication only when a scoped `leak-ok=` is present;
`--snapshot` alone has no default budget, above).
The estimate is conservative (a 50k short-row shape
peaks at ~42% of it, gate17's 1M shapes at ~50% and
~63%), which is exactly why an explicit budget below it
is a live cap and not a preflight refusal.
`--disk-budget-below-estimate` is retained for
compatibility as a documented no-op: older command
lines that spell the budget that way keep working, it
changes no enforcement, and the receipt notes
`below_estimate_opt_in=used` (`=unused` when the budget
was at/above the estimate anyway) instead of
`below_estimate_budget=live_cap`. It still needs an
explicit `--disk-budget` (without one there is no stated
cap for it to name) and refuses duplicated and with
`--chunk`/`--split` (the in-memory diagnostic has no
disk budget to enforce, so a stated budget there refuses
rather than being ignored); it is accepted with
`--snapshot`. Neither spelling waives anything else --
leak and every other refusal still refuse. Budgeting at
exactly a previously measured `peak_observed` for the
same input/policy is enough (gate18 pins peak and
peak-1; gate19 pins 900 MB passing and 500 MB stopping
cleanly on 1M short rows); a different shape can peak
higher and will refuse closed mid-run, so leave margin
unless the peak is known for that shape.
Blood std has no free-space query, so the estimate is
not checked against actual free space; an explicit
budget is enforced against observed temp+spill bytes. Measured peak at 20 MiB input is ~5.3x
input. Memory (isolated child RSS): streaming base
~3.8 MiB; distinct/collision leaf maps bounded by the 1 MiB
spill leaf; Bloom adaptive (~10 bits/needle worst-case,
64 KiB floor, capped at 16 MiB per filter -- it grows with
the needle file at ~1/17 of the needle spill per filter
until the cap binds past ~272 MiB of needle spill; the
long-needle join runs a second length+hash Bloom filter,
checked before a candidate record is written, so prefix
hits do not spill quadratic records, and Bloom memory on
that join is at most 32 MiB. Past the cap the filter
saturates and false positives cost candidate spill/time,
disk-budget counted, never correctness: exact verification
decides every candidate);
AC needle batches capped at
256 KiB; partition writers capped at 256 (16 KiB buffers);
spill partition files are short counter names (`s<n>`) inside
the work dir, so recursive splits cannot grow a name past
the filesystem limit; long-needle exact verification is a
length+hash join partitioned by whole-needle hash, so many
values sharing an 8-byte prefix spread across partitions
instead of concentrating in one (needles over 4096 bytes
verify by exact prefix + SHA-256).
Distinct phones same table (`stress7.py phones 4 8`,
isolated child RSS, default disk budget): 4M rows
(94,901,474 B in) 23.9 MiB RSS, disk `peak_observed`
674,800,098 B (~7.1x input), 25.2 s; 8M rows
(190,913,874 B in) 40.1 MiB RSS, disk `peak_observed`
1,350,711,122 B (~7.1x input), 54.9 s -- under the
50 MiB RSS target at 8M, with the 16 MiB Bloom cap not
yet binding at these sizes (it bounds Bloom memory as
originals grow past them, at candidate-spill cost). The
multi-column shape at the same row count
(`stress15.py 8`, isolated child RSS, default disk
budget): 8M rows with four masked columns (id, email,
phone, city -- 8M distinct values each, 32M masked
originals) plus a kept note, 756,690,159 B in, passes
the default disk budget with disk `peak_observed`
6,941,896,043 B (~9.2x input) against a budget/estimate
of 7,019,926,631 B -- 99% of the then-default budget
(3x masked+kept estimate term) -- at 57.4 MiB RSS in
340.4 s. A separate measurement of the same 8M-row
shape (757 MB in) passed at 58 MiB RSS with a 6.9 GB
disk peak, about 50% of the 12x-term default it was
measured under; under the current 18x term that shape's
default budget is ~18.4 GB and the same peak is ~38%
of it. That is a different shape from the 8M
distinct-phone rows in one masked column above and from
the 1.4M-row four-column dump below; none of the three
numbers stands in for the others.
Repeated values spill a record per row on disk but stage
one needle per distinct value. A single 16 MiB literal masks at ~36 MiB
RSS. Declared caps refuse rather than exceed: token 17 MiB,
statement 8 MiB/200k tokens, 1M pseudonyms or 1.5M needles
per spill partition. `BLOOD_MASK_DEBUG_RSS=1` prints phase
VmHWM (stream/distinct/collision/bloom/leak).
The gates in this repo do not load a server. Masked
synthetic dumps have been loaded on MariaDB 10.11.14 and
MySQL 8.0.46 with 0 errors/warnings and exact
HEX/distinct/pairs, including the masked outputs of the real server
dumps of made-up rows in `fixtures6/`. The date fixture
`fixtures7/date-v7.masked.sql` (synthetic only, CREATE lines
included, generated by gate7.py) has not had the same load. The MariaDB 11.8
NOTE_VERBOSITY header and closing lines were verified
against a real mariadb-dump 11.8.3 dump (see above).
Tested sizes (synthetic): clean synthetic dumps up to 1.4M rows
(~160 MiB, four masked columns plus a kept note), 8M
distinct-phone rows in one masked column (~191 MiB in,
40.1 MiB RSS, ~1.35 GB disk peak), and 8M rows with four
masked distinct columns plus a kept note (756,690,159 B
in, 57.4 MiB RSS, 6,941,896,043 B disk peak, 340.4 s;
99% of the old 3x-term default budget, ~38% of the
current 18x-term default) pass the default disk budget.
Separate measurements under the 12x-term default: the 8M-row shape above (757 MB in) passing at
58 MiB RSS / 6.9 GB disk peak (~50% of that default);
4M accented rows (437 MB in) passing at 70 MiB RSS /
7.6 GB disk peak (~95% of that default -- the thin
margin behind the 18x term); and 1M short rows with a
NULL note (53 MB in) passing with a 757 MB disk peak
(~65% of that default). Short-row shapes that refused
under the old estimate pass under the current term
(gate17, 1M rows each): short varchar id/email/phone/city
plus a distinct kept note (59,002,645 B in, disk peak
813,002,645 B, 50.0% of the 1,625,778,680 B default; the
old 3x estimate was 740,739,005 B), and accented masked
columns plus kept JSON text carrying a literal `\u`
escape (98,002,634 B in, peak 1,607,832,415 B, 62.8% of
the 2,561,778,416 B default; old estimate
1,091,738,906 B). Larger inputs are untested and
may need a raised `--disk-budget` -- the
estimate is a heuristic, not a bound, and live
checkpoints refuse closed past it.

## License

MIT — see LICENSE.
