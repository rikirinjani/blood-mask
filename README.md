# blood-mask

## What

A lossless mysqldump parser in Blood 0.0.22 with a
closed-by-default masking mode: given a mysqldump and a fully
qualified per-column policy, it writes a masked dump (HMAC
pseudonyms that keep joins, `null`/`fixed:` for dates and
numbers, explicit `keep` for the rest), or refuses and writes
nothing. It also emits a parsed-value oracle (`--values`) and
a Delta v3 snapshot stream (`--snapshot`) for blood-delta.
Local only, synthetic dumps only in development; experimental,
not production-safe (unaudited Blood std.crypto).

## How

```
./mask --mask POLICY IN.sql OUT.sql   # mask under policy (key via --key-file or BLOOD_MASK_KEY)
./mask --copy IN.sql OUT.sql          # explicit identical UNMASKED copy (parse + re-emit, warns)
./mask --check IN.sql                 # parse only, write nothing
./mask --values IN.sql                # parsed row values, hex TSV
./mask --snapshot IN.sql              # Delta v3 stream
```

Plain `./mask IN.sql OUT.sql` refuses (round 11): an identical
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
  longer word are not caught; percent/HTML encodings and
  some comment/DDL copies are searched raw/canonical only.
  Header lines naming the source host/database are copied
  as they are -- check them before sharing.
- `--chunk`/`--split` are an in-memory split-invariance
  diagnostic, not for real dumps. No MariaDB/MySQL load gate
  runs on this machine (see Known limits).

Round 11 (external review) makes plain `IN OUT` refuse in
favour of explicit `--copy`, receipts every kept text column
with the whole-value-only warning, keeps null/fixed/marker
originals in the leak search with `source_action=` in the
refusal, and adds scoped `keep leak-ok=`db`.`table`.`column``
(originals of that one source column may stand in this kept
column; every other source still refuses, and a value that is
an original of several source columns is never
scoped-suppressed). Bare `keep leak-ok` remains and is
receipted as allowing every source. HMAC prefix stays
blood-mask/v6, so fakes still join.
Round 3 is streaming/bounded-memory in normal mode (fixed buffers,
token/statement caps, disk spill for distinct/needle records,
temp-file output renamed only on success); round 4 adds a private
0700 work directory with 0600 spill/temp files, an explicit disk
budget with preflight estimate, CHECK-constraint and too-short-
column refusal, and a 16 MiB literal mask under 50 MiB RSS.
Round 5 (server gate passed on MariaDB 10.11 + MySQL 8.0.46)
fixes ordinary-dump refusals: utf8mb4_0900_ai_ci normalisation,
MariaDB longtext+json_valid JSON columns, per-link-group fake
length, real mysqldump header/table forms, FOREIGN KEY policy
checks, explicit link domains, and a private --key-file.
Round 6 masks Duet's real server-written dumps, switches the
fake to m-<base36> (len=15 carries 67 bits), takes the
collation class out of the HMAC, and adds --namespace, a
32-byte minimum key, and a key_id receipt. Round 7 measures
memory per phase (the v6 78.9 MiB was a cumulative child-RSS
artifact; isolated 1M phones peak 11.2 MiB, 8M 22.9 MiB),
fixes leak-vs-own-fakes (span skipping, word boundary for
short needles, column+count attribution, `keep leak-ok`),
adds `null` / `fixed:VALUE` date/number dispositions, a
32-hex key_id, and COMMENT refusal on masked columns
without `keep-meta`. The HMAC prefix stays blood-mask/v6,
so v6/v7 pseudonyms join. Round 8 closes the last
constraint case: `fixed:`/`marker` on a PRIMARY/UNIQUE key
column refuse at CREATE TABLE naming the key (one constant
cannot load past row 2); `null` on a unique nullable column
passes. Round 9 (source read and run by both reviewers)
fixes the leak search's escaped-form blind spot (canonical
escaped forms of each whole original are searched, and the
trimmed normalised form for pad-space `_ci`), treats MariaDB
`/*M! ... */` as executable (only the exact sandbox line
passes; `/*+` hints refuse), gives spill partitions short
counter names, makes long-needle verification a length+hash
join partitioned by whole-needle hash (shared prefixes are
neither quadratic nor one huge partition), refuses `mask`
on a prefix-length PRIMARY/UNIQUE column at CREATE TABLE,
and writes `--chunk`/`--split` output 0600 like normal mode.
Round 10 closes the remaining kept-value encoding blind spot:
a kept INSERT literal whose form transforms its bytes (mixed
SQL escaping -- one quote `\'`, the next `''` -- `X'..'`/
`B'..'`, unsigned `0x..`/`0b..`) is decoded with the `--values`
decoder and the decoded kept values are searched against the
raw masked originals, spilled to the private work directory
under the same memory caps and disk budget; plain kept
literals already stand contiguous in the raw output, so they
need no second pass. The receipt counts
`decoded_kept_values=`/`decoded_kept_bytes=`.
HMAC-SHA256 is checked against RFC 4231 vectors and
an independent Python computation, but Blood std.crypto is
unaudited upstream: experimental, not production-safe.
HMAC prefix stays blood-mask/v6, v6-v10 fakes join.
`--chunk`/`--split` keep the v2 in-memory pipeline as a
split-invariance diagnostic (not for real dumps: in memory, no
spill privacy or disk budget; output is still 0600).
Local only; develop/test only on synthetic dumps, never a real
one. See `DESIGN.md` and `REPORT.md`.

## Use

```
export PATH=$HOME/.blood/toolchains/v0.0.22:$PATH
blood check && blood test && blood lint
blood build -o mask
./mask --copy IN.sql OUT.sql          # parse + re-emit; OUT identical to IN (UNMASKED, warns)
./mask --check IN.sql                 # parse only, write nothing
./mask --values IN.sql                # parsed row values, hex TSV (below)
./mask --snapshot IN.sql              # Delta v3 stream (below)
BLOOD_MASK_KEY=... ./mask --mask POLICY IN.sql OUT.sql
./mask --chunk 7 --values IN.sql      # incremental lexer, 7-byte pieces
./mask --split 123 --values IN.sql    # incremental lexer, one split point
python3 gate.py                       # v1: 20 round-trip + 14 negatives
python3 gate2.py                      # round 2: oracle/marker/policy/join
python3 gate3.py                      # round 3: MariaDB oracle/collation/JSON/atomicity/spill
python3 gate4.py                      # round 4: spill privacy/disk budget/CHECK/short column/literal RSS
python3 gate5.py                      # round 5: real Maria/MySQL dumps/0900/FK/link/key-file/len
python3 gate6.py                      # round 6: real server dumps/base36/namespace/key/kept-enum/GTID/disk/1M phones
python3 gate7.py                      # round 7: memory phases/leak boundary+leak-ok/null+fixed/collation migration/key_id/comment
python3 gate8.py                      # round 8: fixed/marker on PK/UNIQUE refuse, CHECK/FK-null receipt, Python HMAC
python3 gate9.py                      # round 9: escaped/trailing-space leak, /*M! whitelist, spill names, shared-prefix join, prefix-unique, chunk 0600
python3 gate10.py                     # round 10: decoded kept-value leak (mixed-escape + hex X'' kept note refuse, sentinel, scale RSS)
python3 gate11.py                     # round 11: plain IN OUT refuses/--copy, kept-text receipt warnings, null/fixed leak source_action, scoped leak-ok=, snapshot v3 descriptors
python3 stress7.py phones 1 2 4 8     # distinct-phone RSS scaling, isolated child
python3 stress7.py mixed 4            # 4 GiB mixed dump RSS (slow)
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

## --snapshot (Delta v3 stream)

Producer for blood-delta v3. Streaming only (`--chunk`/`--split`
with `--snapshot` refuses). Output is a versioned, schema-bearing,
receipt-sealed stream (tab-separated; identifiers and descriptors
hex-encoded):

```
!blood-delta-stream<TAB>3<TAB>blood-mask<TAB>9
!schema<TAB>db_hex<TAB>table_hex<TAB>cols<TAB>pk<TAB>fks<TAB>indexes
!drop<TAB>db_hex<TAB>table_hex
db_hex<TAB>table_hex<TAB>column_hex<TAB>row<TAB>kind<TAB>value_hex
!receipt<TAB>3<TAB>parser=blood-mask/9<TAB>input_sha256=...<TAB>stream_sha256=...<TAB>records=N<TAB>tables=T<TAB>rows=dbhex.tablehex:N,...
```

One `!schema` line per `CREATE TABLE`, in declaration order:
`cols` is `name_hex:type_desc_hex,...`, `pk` is `name_hex,...`
or `-`, `fks` groups pairs
`child_hex>refdb_hex.reftable_hex.refcol_hex` joined by `,`
(groups separated by `;`, a multi-pair group is one composite
FK, or `-`), and `indexes` is hex(index descriptor) joined by
`;` or `-` (UNIQUE / INDEX / FULLTEXT / SPATIAL, inline and
table-level, duplicates kept; the PRIMARY KEY is the `pk`
field, not repeated there).

Type descriptors are canonicalised only where the server treats
spellings as the same type (integer display width dropped,
bool/integer/numeric/serial aliases folded) and carry, in order:
the type, enum/set `members=N:sha256:...`, length/scale where
the type keeps it (char/varchar/binary/varbinary/bit/decimal/
float/double), `unsigned`, `notnull`, `collate=...`,
`auto_increment`, and the DEFAULT descriptor
(`default=null`, `default=bool:true/false`,
`default=number:<canonical>`, or
`default=string:sha256:...` / `default=bytes:sha256:...` /
`default=expr:sha256:...` / `default=unknown`). Index
descriptors are `kind:name_hex_or_-:parts` with optional
`:using=<engine>`, `:invisible`, and
`:options=sha256:...`; functional index parts are
`expr:sha256:...`. Literal-bearing parts (enum/set members,
string/bytes/expression defaults, functional index
expressions, index options) are SHA-256 fingerprints of the
decoded/normalised form, never the literal itself, so the
stream carries no original schema literals while
equal-rows-but-different-constraint snapshots still differ.
CHECK constraints, generated columns, comments, ON UPDATE, FK
names/actions, table options and partitioning are NOT modelled
(Delta states `schema_scope=modeled_only`).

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
complete snapshot. Disk budget: mode-2 (values/snapshot)
preflight estimate is 6x input + 16 MiB (a 6M-row 4-column
snapshot stream measured 5.4x its dump), `--disk-budget BYTES`
overrides, live temp bytes are checkpoint-enforced closed.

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
  members on a non-keep column likewise need keep-meta;
  a DEFAULT on a non-keep column always refuses, and
  masking an enum column refuses.
- Collation drives normalisation before the HMAC, per Duet's
  measured rules (seq 721 MariaDB, seq 778 MySQL 8.0.46):
  tested PAD SPACE `_ci` collations
  (general/unicode/unicode_520/uca1400_ai) fold printable-ASCII
  case and trailing spaces; `general_nopad_ci` and MySQL 8's
  default `utf8mb4_0900_ai_ci` (NO PAD) fold case only and keep
  trailing spaces; `_bin` keeps raw bytes. Table and database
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
  refusal), the fake is a valid JSON string (`"m-..."`, or
  `"MARKER"`), SQL NULL stays NULL and JSON `null` is masked.
  MariaDB's dump form (`longtext ... CHECK (json_valid(col))`,
  exactly that CHECK on its own column) is read as JSON and
  gets the quoted fake; any other CHECK still refuses without
  check-ok. Nested/sub-path JSON policy refuses.
- Closed by default in mask/values mode: triggers, views,
  routines, events, `DELIMITER`, generated columns, body literals
  on masked columns (DEFAULT/ENUM in CREATE TABLE; kept-column
  and COMMENT literals pass, leak search still applies),
  GTID_PURGED (re-dump with `--set-gtid-purged=OFF`),
  `ON DUPLICATE KEY UPDATE`, unknown/redefined tables and columns,
  unsupported character sets (big5/gbk/sjis/…), and any session
  `SET` outside the exact mysqldump header/footer forms
  (including executable `/*!... SET SQL_MODE=... */` comments)
  all refuse. MariaDB executable comments `/*M! ... */` are
  conditional too: only the exact mariadb-dump sandbox line
  (`/*M!999999\- enable the sandbox mode */`) passes, any
  other `/*M!` payload refuses in every mode, and `/*+`
  optimizer-hint comments refuse. After masking, a
  case-insensitive (ASCII only) whole-file leak search looks
  for every distinct masked/marker/nulled/fixed original
  outside replacement spans and refuses, writing nothing, on
  a hit; the refusal names the source column, match count and
  `source_action=` (mask/marker/null/fixed), never the value.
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
  JSON-inside-SQL), with the trimmed normalised form for
  pad-space `_ci`. Kept INSERT values are also searched
  decoded: a transformed kept literal (mixed SQL escaping,
  `X'..'`/`B'..'`, unsigned `0x..`/`0b..`, escaped
  `_binary'...'`) is decoded with the `--values` decoder and
  the decoded kept value is searched against the raw
  originals only, so a mixed-escape or hex kept note spelling
  an original refuses, while a decoded literal backslash-n
  does not false-match a newline original; a match must lie
  inside one kept value; bare `keep leak-ok` columns are
  excluded by name, scoped `leak-ok=` columns are searched
  with only their named sources suppressed. An odd-length `X'..'` kept literal
  refuses undecodable, as `--values` does. Still not decoded:
  comment/DDL/header copies (searched raw/canonical only;
  an original over 4 MiB in escaped form there may not be
  caught), percent/HTML encodings, and mixed escaping inside
  a kept JSON value's inner JSON layer (canonical JSON forms
  are searched in the raw output); non-ASCII case is not folded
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
  and decoded searches alike, and a value that is an original
  of several source columns is never scoped-suppressed. The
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
still accepts e.g. trigger bodies so the v1 round-trip gate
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
Disk budget: `--disk-budget BYTES` (default = preflight
estimate, mask 6x input + 8 MiB + a short-row allowance capped
at 192 MiB) refuses before creating anything if below the
estimate (the refusal names the --disk-budget override), then
live temp+spill bytes are observed at checkpoints, large
appends reserve worst-case bytes before writing, and the run
refuses past the budget; `peak_observed` is reported. Blood std has no
free-space query, so preflight is budget vs estimate, not vs
actual free space. Measured peak at 20 MiB input is ~5.3x
input. Memory (isolated child RSS, v7): streaming base
~3.8 MiB; distinct/collision leaf maps bounded by the 1 MiB
spill leaf; Bloom adaptive (~10 bits/needle worst-case,
64 KiB floor, 12 MiB cap); AC needle batches capped at
256 KiB; partition writers capped at 256 (16 KiB buffers);
spill partition files are short counter names (`s<n>`) inside
the work dir, so recursive splits cannot grow a name past
the filesystem limit; long-needle exact verification is a
length+hash join partitioned by whole-needle hash, so many
values sharing an 8-byte prefix spread across partitions
instead of concentrating in one (needles over 4096 bytes
verify by exact prefix + SHA-256).
Distinct phones same table: 1M 11.2 MiB, 2M 11.3, 4M 13.9,
8M 22.9 (growth is the capped Bloom being touched plus
allocator retention, not per-row state: repeated values
spill a record per row on disk but stage one needle per
distinct value). A single 16 MiB literal masks at ~36 MiB
RSS. Declared caps refuse rather than exceed: token 17 MiB,
statement 8 MiB/200k tokens, 1M pseudonyms or 1.5M needles
per spill partition. `BLOOD_MASK_DEBUG_RSS=1` prints phase
VmHWM (stream/distinct/collision/bloom/leak).
No MariaDB/MySQL is available on this machine; Duet loaded
the v4/v5 dumps on MariaDB 10.11.14 and MySQL 8.0.46 (0
errors/warnings, HEX/distinct/pairs exact, seq 778/791).
The v6 masked real-dump outputs in `fixtures6/` passed
Duet's server gate (seq 803). The v7 date fixture
`fixtures7/date-v7.masked.sql` (synthetic only, CREATE lines
included) awaits the same load. See `REPORT.md` round 7.
