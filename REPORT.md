# blood-mask v1 — report (2026-12-27)

Synthetic data only. Blood 0.0.22
(`PATH=$HOME/.blood/toolchains/v0.0.22:$PATH`).
`main.blood` 979 lines, `main_tests.blood` 78, `gate.py` 288,
native binary `mask` 205,824 B. `blood check` ok, `blood test` 5/5,
`blood lint` 0 findings.

## What v1 is

Lossless mysqldump parser, **no masking yet**. Full-fidelity lexer
(whitespace/comments are tokens, contiguous coverage checked),
DELIMITER-aware statement splitting, whitelist validation,
INSERT/REPLACE literal-only values with row-width checks,
CREATE TABLE column extraction, and a literal-accounting invariant
(`strings == strings_in_values + body_literals`) checked every run.
Closed by default: anything unrecognised is refused and **no output
is written** (pre-existing output untouched). Design: `DESIGN.md`.

All fixtures are synthetic (`example.invalid`, invented rows),
generated deterministically by `gate.py` into `fixtures/`; no real
dump was used at any point.

## Gate: 20/20 identical hashes

`python3 gate.py` — sha256(input) vs sha256(output) per fixture,
plus 14 closed-by-default negatives (GRANT, INSERT…SELECT, NOW()
value, unterminated string/statement, unknown /*! */ statement,
NO_BACKSLASH_ESCAPES, width mismatch, empty statement, control byte,
CREATE TABLE AS SELECT, bad DELIMITER, trailing tokens, unbalanced
paren), each refused with no output file, and a sentinel-output test
(pre-existing output left untouched on refusal).

```
fixture                              bytes  sha256(in)=sha256(out)  stats
01-header-footer.sql                  1258  f3f16948709e3b73 MATCH  ok statements=20 tables=0 columns=0 rows=0 values=0 body_literals=2 bytes=1258
02-create-insert.sql                  1490  2844e4c8b223fa35 MATCH  ok statements=21 tables=1 columns=3 rows=2 values=6 body_literals=2 bytes=1490
03-extended-insert.sql                 192  d74bedee0c8dc786 MATCH  ok statements=3 tables=1 columns=2 rows=7 values=14 body_literals=0 bytes=192
04-escapes.sql                         279  5b822e0cb1fc10b6 MATCH  ok statements=2 tables=1 columns=1 rows=14 values=14 body_literals=0 bytes=279
05-doubled-quotes.sql                  166  59f89602d4408825 MATCH  ok statements=2 tables=1 columns=2 rows=2 values=4 body_literals=0 bytes=166
06-hex-binary-prefixed.sql             250  c8cd056b1c283c35 MATCH  ok statements=2 tables=1 columns=2 rows=8 values=16 body_literals=0 bytes=250
07-numbers-null-bool.sql               244  e1fc5ffe5ea2ccc9 MATCH  ok statements=2 tables=1 columns=4 rows=4 values=16 body_literals=0 bytes=244
08-lock-keys-transaction.sql           337  7e4461f181eeaf5a MATCH  ok statements=11 tables=1 columns=1 rows=3 values=3 body_literals=0 bytes=337
09-delimiter-trigger.sql               264  30478c079e488797 MATCH  ok statements=5 tables=1 columns=2 rows=1 values=2 body_literals=1 bytes=264
10-view-conditional.sql                526  c80c89e5b3428fb6 MATCH  ok statements=7 tables=2 columns=3 rows=2 values=4 body_literals=1 bytes=526
11-crlf.sql                            114  7a2e9acc6b48f712 MATCH  ok statements=2 tables=1 columns=2 rows=2 values=4 body_literals=0 bytes=114
12-no-trailing-newline.sql              56  be17ec3e37ade152 MATCH  ok statements=2 tables=1 columns=1 rows=1 values=1 body_literals=0 bytes=56
13-comments-only.sql                   183  c3113a7c212b2eb6 MATCH  ok statements=1 tables=0 columns=0 rows=0 values=0 body_literals=0 bytes=183
14-unicode.sql                         177  950d7be2ed840d57 MATCH  ok statements=2 tables=1 columns=2 rows=2 values=4 body_literals=0 bytes=177
15-raw-nonutf8-bytes.sql                86  e316f84a3a33d544 MATCH  ok statements=2 tables=1 columns=1 rows=2 values=2 body_literals=0 bytes=86
16-replace-ignore-odku.sql             295  0e5ee3450010fc05 MATCH  ok statements=4 tables=1 columns=3 rows=3 values=10 body_literals=0 bytes=295
17-insert-set-qualified.sql            215  a95cbba542ea2212 MATCH  ok statements=4 tables=1 columns=2 rows=3 values=6 body_literals=0 bytes=215
18-complex-create.sql                 1022  6e1e96ed42309617 MATCH  ok statements=2 tables=1 columns=10 rows=1 values=8 body_literals=8 bytes=1022
19-delimiter-routines.sql              405  dc23d58fc187815b MATCH  ok statements=6 tables=0 columns=0 rows=0 values=0 body_literals=3 bytes=405
20-gtid-many-rows.sql                12041  262c48c2202cf66b MATCH  ok statements=23 tables=1 columns=4 rows=200 values=800 body_literals=4 bytes=12041

round-trip gate: 20/20 identical hashes
negative bad-delimiter            REFUSED, no output  error: bad DELIMITER directive (closed) at byte 10
negative control-byte             REFUSED, no output  error: control byte outside string/comment (closed) at byte 27
negative create-as-select         REFUSED, no output  error: CREATE TABLE without column list (closed) at byte 17
negative empty-statement          REFUSED, no output  error: empty statement (closed) at byte 0
negative grant                    REFUSED, no output  error: statement not in whitelist (closed) at byte 0
negative insert-select            REFUSED, no output  error: INSERT ... SELECT (closed) at byte 16
negative no-backslash-escapes     REFUSED, no output  error: sql_mode changes lexing (closed) at byte 0
negative non-literal-value        REFUSED, no output  error: non-literal value in INSERT (closed) at byte 24
negative trailing-tokens          REFUSED, no output  error: trailing tokens after INSERT (closed) at byte 27
negative unbalanced-paren         REFUSED, no output  error: unterminated statement at EOF (closed) at byte 0
negative unknown-conditional      REFUSED, no output  error: /*! */ statement not in whitelist (closed) at byte 0
negative unterminated-statement   REFUSED, no output  error: unterminated statement at EOF (closed) at byte 0
negative unterminated-string      REFUSED, no output  error: unterminated string literal at byte 24
negative width-mismatch           REFUSED, no output  error: VALUES rows have different widths at byte 42
negative sentinel-output       UNTOUCHED
closed-by-default gate: 14/14 refused + sentinel ok
```

Coverage across the 20: mysqldump header/footer conditional SETs,
CREATE DATABASE/USE, extended inserts, all backslash escapes + raw
newline in string, doubled quotes, backtick identifiers with spaces/
doubled backticks, hex/binary/charset-prefixed literals, numbers/
NULL/booleans, LOCK TABLES + DISABLE/ENABLE KEYS, DELIMITER //
trigger, conditional-comment view with DEFINER, CRLF, no trailing
newline, comments-only, unicode (emoji/CJK/Arabic/combining),
raw non-UTF8 bytes in strings, REPLACE/INSERT IGNORE/ON DUPLICATE
KEY UPDATE, INSERT SET form + qualified names, complex CREATE TABLE
(enum/set/json/generated/CHECK/FK/FULLTEXT/partition), DELIMITER $$
procedure + ;; event, GTID_PURGED fragment + 200-row insert.

Extra probes (not in gate): DEFINER procedure/event with `DELIMITER ;;`
accepted; `CHANGE MASTER TO` refused (closed, needs explicit decision
before `--master-data` dumps); identical in/out path refused;
3.2 MB synthetic dump (60,000 rows, 180,000 values) round-trips
hash-identical in ~33 ms.

## Bugs found by the gate and fixed

1. `DELIMITER $$` refused: `$` lexed as identifier start. `$` now only
   continues an identifier.
2. `END$$` then lexed as one word. `$` now continues an identifier
   only when followed by an identifier character, so `END$$` is
   `END` + `$$` terminator.

## Not done / known gaps

No masking (by design for v1). Body literals (DDL defaults, routine/
view bodies, SET, /*! */) are inventoried, not masked/allowlisted —
blocking item for any masking release, see `DESIGN.md`.
`CHANGE MASTER TO` and other unlisted forms refuse.
`CREATE TABLE … LIKE` yields no column names. Same-file check is
path-string equality only. Whole file in memory (no streaming).

## Round 2 — values oracle, qualified policy, one-column masking (2026-12-27)

Synthetic data only.
`main.blood` 979 -> 2,933 lines, `main_tests.blood` 78 -> 221,
new `gate2.py` 430, binary `mask` 389,696 B. `blood check` ok,
`blood test` 12/12, `blood lint` 47 advice/warning lines (mostly
needless-clone advice in the new code; v1 was 0 — not cleaned up).

### What was built

- `--values IN.sql`: parsed row values as hex TSV
  (db/table/column/row/kind/value), decoded escapes/doubled
  quotes/hex/binary/prefixed literals, NULL distinct from empty.
- `--mask POLICY IN OUT`: fully qualified backtick-quoted
  `(db, table, column)` policy, explicit keep/mask/marker for
  every created column, HMAC-SHA256 pseudonyms (key from
  `BLOOD_MASK_KEY` env), shared domains for joins, collation
  normalisation (PAD SPACE `_ci` fold, `_bin` raw, everything
  else refuses), varchar-length and distinct-count checks,
  atomic write after a case-insensitive Aho-Corasick whole-file
  leak search, per-policy counts on stderr (no originals).
- Closed in mask/values mode: triggers/views/routines/events,
  `DELIMITER`, generated columns, CREATE TABLE body literals,
  ODKU, unknown/redefined tables/columns, big5/gbk/sjis charsets,
  and any session `SET` outside the mysqldump header/footer
  allowlist (plain and `/*!...*/`). `SQL_MODE` tightened in all
  modes to save/`NO_AUTO_VALUE_ON_ZERO`/`''`/restore only.
- Incremental lexer `--chunk N` / `--split K` (3-token +
  unterminated-token holdback), token-stream identical at every
  split point tested.

### Gate results

- v1 gate unchanged: `python3 gate.py` 20/20 identical hashes,
  14/14 negatives refused + sentinel untouched.
- `python3 gate2.py`: **55/55 checks passed**, including:
  - oracle: 24 parsed values == hand-written expected bytes
    (escapes incl. `\%`/`\_` keeping the backslash, doubled
    single/double quotes, `X'00FF10'`, `B'010101'`=0x15,
    `_utf8mb4`/`_binary` prefixes, reordered column list,
    INSERT SET form, NULL vs empty);
  - streaming: `--chunk` 1/2/3/7 and **every split point
    1151/1151** of the oracle fixture give identical `--values`;
    `--chunk 3` mask output byte-identical;
  - marker: each of 3 columns in turn, only that column changed
    in every row (NULLs stay NULL);
  - join: `utf8mb4_general_ci` join 3 rows before, 3 after
    masking both email columns (case + trailing-space variants
    collapse to one pseudonym), distinct count 3 -> 3, NULL
    stayed NULL, empty pseudonymised, no original survives
    case-insensitively, only masked spans changed, deterministic
    under the same key; `_bin` variants stay 3 distinct;
  - qualified identity: db_a masked / db_b kept with interleaved
    `USE` and explicit qualified writes; omitted db_b policy
    refuses with no output; quoted dots in db/table/column work;
  - 28 closed negatives refused with no output (trigger, view,
    procedure, event, SQL_MODE strict/cond-ANSI/session, NAMES
    gbk/sjis, arbitrary SET, ALTER, CREATE INDEX, ODKU, comment
    leak, keep-column leak, unknown table/column, redefined
    table, CREATE LIKE, generated column, DEFAULT/ENUM literals,
    varchar too short, 0900 collation, non-ASCII under `_ci`,
    unknown/missing policy, missing key) + sentinel untouched +
    `--values` refuses a trigger dump.
- Perf probe (not a gate): 60,000-row / 1.96 MB synthetic mask
  in ~1.9-2.5 s wall, ~130 MiB peak RSS, 60,000 distinct
  pseudonyms, no originals in output.

### Failed / untested / not taken

- **No MariaDB/MySQL oracle**: none of mariadb/mysql/docker/
  podman exists on this machine, so reviewer's load-into-server
  `SELECT HEX()` comparison and a real server join are untested.
  Expected bytes are hand-written; `\%`/`\_`, B'..' padding,
  `_bin` trailing-space and PAD SPACE assumptions follow MySQL
  documentation memory, not a server run.
- **Not bounded-memory streaming**: input/tokens/needles/trie all
  in memory (~130 MiB RSS on a 2 MB input). reviewer's 1 GB under
  50 MB and single 16 MB value gates are not met.
- Accent folding under `_ci` refuses (non-ASCII) rather than
  modelling it; `utf8mb4_0900_ai_ci` refuses (NO PAD).
- No `drop` disposition, no allow-by-name for
  triggers/views/routines (all refuse), no JSON masking
  (non-text refuses; kept JSON with a masked original is caught
  by the leak search), masked values < 4 bytes are outside the
  leak search, cut-off dumps without `-- Dump completed` are
  not refused (mid-statement truncation is).
- Lint advice (47 lines) not cleaned; same-file check is still
  path-string equality.

## Round 3 — streaming bounded memory, server oracle, collation rule (2026-12-27)

Per review; judgement: take both. Synthetic data only. `main.blood` 2,933 ->
6,250 lines, `main_tests.blood` 221 -> 307, new `gate3.py` 422,
new `stress.py` 186, binary `mask` 567 KiB. `blood check` ok,
`blood test` 16/16, `blood lint` 132 advice lines (needless-clone
advice, not cleaned).

### What was built

- **Streaming normal mode** (round-trip/check/values/mask):
  fixed 256 KiB I/O buffers, INSERT VALUES processed row-by-row
  inside one extended INSERT, no per-row receipts in memory.
  Explicit caps, refusal beyond: one token 17 MiB (16 MiB literal
  fits, 18 MiB refuses), one buffered non-INSERT statement
  8 MiB / 200k tokens. `--chunk`/`--split` keep the v2 in-memory
  pipeline as a split-invariance diagnostic only; `--lex-only`
  is reviewer's lexer-alone probe.
- **Disk spill for set-shaped state**: distinct counts, masked
  originals (needles) and pseudonym-collision records spill to
  temp files beside the output, partitioned recursively above
  1 MiB leaves. Leak search: Aho-Corasick in memory only under a
  256 KiB needle cap; beyond that a 12 MiB Bloom filter over
  8-byte needle prefixes + partitioned exact candidate
  verification, short needles (<8 B) in AC batches. Replacement
  spans are spilled too, so a match inside a pseudonym is not a
  false leak. Spill/temp files removed on success and refusal.
  Disk use during a large mask is several times the input.
- **Atomicity**: temp output renamed only after all checks pass.
  Oversized token, EOF mid-INSERT, malformed mid-INSERT and a
  simulated disk-write failure (RLIMIT_FSIZE) each leave a
  pre-existing destination byte-identical, no temp/spill left.
- **Reviewer MariaDB oracle**: rows 1-7 HEX exact in
  gate3 (incl. `\%`/`\_` keeping the backslash, `\q` dropping
  it, row-1 `\'` swallow, `_binary`/`0x`/`X''`, empty vs NULL);
  the `NO_BACKSLASH_ESCAPES` file refuses, as reviewer allowed.
- **Collation rule**: printable ASCII only;
  tested PAD SPACE `_ci` (general/unicode/unicode_520/
  uca1400_ai) lower-case + strip trailing spaces ('a'/'A'/'a '
  one pseudonym, 'a\t' refuses naming the column);
  `general_nopad_ci` lower-case only ('a ' distinct); `_bin`
  raw. 0900_ai_ci and non-ASCII under `_ci` refuse unless the
  policy adds `exact` (exact-bytes opt-in; café != cafe, never
  accent-folded). Same domain mixing collation classes refuses.
- **JSON/NULL**: whole-column JSON masking only, original
  must validate as JSON, fake is a valid JSON string
  (`"masked-..."` / `"MARKER"` marker) so MariaDB json_valid
  still passes; SQL NULL stays NULL, JSON `null`, `''` and
  `'NULL'` masked distinctly; invalid JSON and nested/sub-path
  policy refuse; keep passes JSON verbatim.

### Gate results

- v1 gate: 20/20 identical hashes, 14/14 negatives + sentinel.
- v2 gate: 55/55. v3 gate (`python3 gate3.py`): **30/30** —
  oracle rows 1-7 + NBS refusal (values and round-trip),
  11 collation checks, 6 JSON/NULL checks, 4 atomicity checks,
  spill leak search (80k distinct Bloom-path clean + trailing
  comment leak refused; 200k short distinct clean + short-needle
  leak refused; distinct count exact, no leftovers), streaming
  values == `--chunk 7` diagnostic, `--lex-only` token count.

### Stress (`python3 stress.py`, one extended INSERT, distinct rows)

Same row width `(id,'userNNNNNNNN@example.test')`, mask one
column, peak RSS = child ru_maxrss, baseline process ~11 MiB:

```
size      rows        mask wall   peak RSS   distinct/samples/leftovers
2 MiB     53,770      0.70s       11.2 MiB   exact / absent / none
20 MiB    537,728     9.5s        11.1 MiB   exact / absent / none
200 MiB   5,377,309   117.7s      21.5 MiB   exact / absent / none
1000 MiB  26,886,561  210.3s      36.1 MiB   exact / absent / none
```

Lex/check/values at 2 and 20 MiB: peak RSS 11.0-11.5 MiB (flat,
reviewer's lexer-alone probe). **1 GiB extended INSERT under the
50 MiB gate: met (36.1 MiB).** First tuning attempt measured
83.5 MiB / 583s at 1000 MiB; shrinking spill leaves (8->1 MiB),
the AC needle cap (1 MiB->256 KiB), Bloom (16->12 MiB) and
raising partition caps (128/64->512) brought it to the above.
Synthetic stress files are deleted by stress.py after measuring.

16 MiB single literal, accounted separately: mask wall 1.25s,
peak RSS **98.3 MiB** (several copies of the literal; over the
50 MiB gate for that case), round-trip 0.5s / 34.3 MiB.

### Failed / untested / not taken

- 16 MiB literal mask RSS 98.3 MiB: bounded by token cap, not
  flat; reducing literal copies is future work if reviewers want
  it under 50 MiB too.
- No local MariaDB/MySQL: oracle is reviewer's measured MariaDB
  10.11 rows, not a local load; MySQL 8 (0900) untested and
  refused without `exact`. Masked-JSON load under json_valid is
  reasoned + JSON-validated locally, not server-loaded.
- Wall time at 1000 MiB is 210s and spill disk use is several x
  input; RSS is bounded, time/disk are not claimed good.
- Lint advice (132 lines) not cleaned; `drop` disposition still
  not implemented; cut-off dumps without `-- Dump completed`
  still not refused (mid-statement truncation is).

## Round 4 — spill privacy, disk budget, CHECK/short-column refusal, literal copies (2026-12-27)

Per review; judgement: take both, with two
bounds stated below (no free-space API in Blood std; fake format
kept for cross-dump join compatibility instead of reviewer's shorter
base36). Synthetic data only.
`main.blood` 6,250 -> 6,873 lines, `main_tests.blood` 307 -> 333,
new `gate4.py` 402, binary `mask` 627,712 B. `blood check` ok,
`blood test` 17/17, `blood lint` 153 advice lines (needless-clone
advice, not cleaned; v3 was 132).

### What was built

- **Spill privacy**: all temp/spill state now lives in a
  private per-run work directory beside the destination (cwd for
  `--values`): `<out>.blood-mask-<pid>-<nonce>.work`, created
  exclusively with mode 0700, inherited setgid cleared, mode
  verified by lstat; every spill/temp file is created
  exclusively, set 0600 and verified by stat, or the run
  refuses and removes it. A pre-existing path/symlink at the
  work-dir name is left exactly as found (create fails closed).
  Work dir removed on success, refusal and forced write failure;
  a killed run leaves the identifiable 0700 directory behind
  (never auto-deleted by a later run, no secure-erasure claim).
  `--chunk`/`--split` diagnostic remains in-memory with no spill
  privacy/budget and is documented not for real dumps.
- **Disk budget/preflight/cleanup**: `--disk-budget BYTES`,
  default = preflight estimate (mask 8x input + 8 MiB, values
  4x + 1 MiB, round-trip 1x + 1 MiB). Budget below estimate
  refuses before creating anything. Live temp+spill bytes are
  observed at checkpoints (every ~1 MiB of values, stage-2
  boundaries, partition/candidate loops; buffers included,
  conservative stale-base accounting) and the run refuses past
  the budget with destination untouched and work dir removed.
  Success reports `disk budget= estimate= peak_observed=`.
  Measured peak: 2 MiB input -> 10,939,563 B (5.2x), 20 MiB ->
  111,569,437 B (5.3x). Blood std has no free-space/statvfs
  query, so preflight is budget vs estimate, not vs actual free
  space; a genuinely full disk is covered only by the
  RLIMIT_FSIZE write-failure gate (destination untouched).
- **Literal cap/streaming**: token cap unchanged (17 MiB;
  16 MiB literal fits, 18 MiB refuses). Copies removed: token
  handled as a reader-window slice, plain literal decoded as its
  inner slice, identity normalisation hashes/spills the original
  slice (spill flag bit2 norm==orig, stored once), needle
  keyword check no longer copies large values, reader window
  freed before stage 2, large norms/needles keyed by SHA-256 in
  distinct/collision/needle maps, Bloom released before exact
  verification. 16 MiB literal: mask RSS 98.3 -> **46.2-46.7 MiB**
  (under the 50 MiB gate), wall ~0.8s; round-trip 18.7 MiB.
  Normal rows also faster: 20 MiB mask wall 9.5s (v3) -> 2.53s,
  RSS 11.2 MiB; 2 MiB mask 0.23s / 11.2 MiB.
- **CHECK refuse**: a CHECK constraint (column- or
  table-level) naming a masked/marker column refuses at CREATE
  TABLE time, naming the column, unless its policy adds
  `check-ok` (`mask [domain] [exact] [check-ok]`, marker too;
  keep + check-ok refuses). Approved CHECK pattern literals are
  kept (leak search still catches a literal that is itself a
  masked original); CHECK over keep columns only passes. CHECK
  expressions are not modelled. Enum/set still refuse (body
  literals / non-text mask), so an enum column cannot be masked
  or kept in mask mode.
- **Fake length/alphabet**: alphabet stated and kept:
  `masked-<24 lowercase hex>` = 31 chars, 96 bits (JSON 33,
  MARKER 6/8). At 1M distinct, expected colliding pairs
  ~5e11/2^96, negligible; lowercase means `_ci` folding/padding
  cannot merge distinct fakes, and the exact collision check
  still refuses on any pseudonym collision. A char/varchar
  column shorter than the fake now refuses at CREATE time even
  if all rows are NULL (declared vs needed named), instead of
  truncating silently on non-strict load. Trade-off vs reviewer's
  base36 suggestion: varchar(20) phone columns must widen or
  keep; changing the fake would break joins against dumps
  masked by v2/v3 under the same key.
- **Strict-mode oracle dump**: `fixtures4/strict-oracle.sql`
  + policy -> `fixtures4/strict-oracle.masked.sql` (1,581 B,
  synthetic only): accounts/orders, ci email join with case +
  trailing-space variant (shared fake), UNIQUE email/code,
  varchar(31) phone/code exact fit, date/status keep, JSON
  masked (object / JSON null / SQL NULL / plain string), note
  NULL vs '' vs 'NULL', CHECK over keep column, mysqldump
  SQL_MODE header. Checked to load as-is
  (0 warnings) and with STRICT_TRANS_TABLES added (0 errors),
  then HEX/distinct comparison. Local distinct: email domain 4,
  19 fakes / 16 distinct.

### Gate results

- v1 20/20 + 14 negatives, v2 55/55, v3 30/30 (disk estimate
  raised 6x -> 8x after the 200k short-value case peaked at
  29.93 MB vs a 29.92 MB 6x estimate), v4 `python3 gate4.py`:
  **21/21** — CHECK table/column/marker refusal + check-ok +
  keep-only pass; varchar(20/30) refusal all-NULL, varchar(31)
  exact fit lowercase hex, marker varchar(5) refusal, enum
  refusal; disk preflight refusal creates nothing, budget at
  estimate passes with peak reported, mid-run exceed on
  40-column tiny values (live ~15x input) refuses with sentinel
  untouched, forced write failure and missing output directory
  clean up; live work dir observed 0700 with 0600 files during a
  500k-row mask, killed run leaves 0700 stale dir + sentinel,
  manual cleanup; Bloom prefix-candidate exact verification
  passes clean; 16 MiB literal RSS 46.4 MiB; oracle dump
  <3 KB, no originals, join fake shared.
- Stress 2/20 MiB (`python3 stress.py 2 20`): mask RSS 11.2 MiB
  both, distinct exact, samples absent, leftovers none.

### Failed / untested / not taken

- No local MariaDB/MySQL: strict/warning/HEX/distinct server
  checks await reviewer's load of the posted synthetic dump;
  MySQL 8 (0900) still refused without `exact`.
- Preflight cannot see actual free space (no Blood std API);
  budget-vs-estimate + checkpoint enforcement only. Peak
  accounting is conservative (stale base + writer buffers), so
  a budget near the true peak may refuse early; overshoot
  between checkpoints is bounded by ~1 MiB of values / 8192
  spill records, except one huge literal record.
- Killed-run stale work dirs are left for manual removal by
  design; no secure erasure. Symlink pre-planting at the exact
  work-dir name is untestable from the gate (nonce unpredictable)
  but create-exclusive fails closed and removes nothing it did
  not create.
- Tiny-domain forced pseudonym collision not tested (96-bit fake
  cannot be forced locally); collision refusal code path is the
  v3 one. 200/1000 MiB stress not re-run this round (2/20 only);
  wall time at 1000 MiB and spill disk several-x remain as v3.
- Lint advice (153 lines) not cleaned; `drop` disposition still
  not implemented; cut-off dumps without `-- Dump completed`
  still not refused.

## Round 5 — ordinary dumps, link domains, FK (2026-12-27)

Per review; judgement: take both, with one
bound — no-domain mask defaults to the fully qualified column as
its own domain (not the column name, not random per run), so
unrelated columns never correlate, while the same qualified
column under the same key stays stable across dumps by design;
the receipt prints the domain so the choice is visible.
reviewer's server gate for v4 passed on MariaDB 10.11.14 and MySQL
8.0.46 (0 errors/warnings, HEX/distinct exact). Synthetic data only. `main.blood` 6,873 ->
7,563 lines, `main_tests.blood` 333 -> 368, new `gate5.py` 479,
binary `mask` 668,224 B. `blood check` ok, `blood test` 18/18,
`blood lint` 156 advice lines (needless-clone, not cleaned).

### What was built

- **0900_ai_ci**: norm class 4, lower-case only,
  trailing spaces kept, printable ASCII only (non-ASCII/control
  refuse naming the column), per reviewer's MySQL 8.0.46 measurement
  (14,091 = 14,091 groups; lower+strip wrong). Table and
  database default collations inherit to columns declaring
  none. Linked columns with differing norm classes refuse —
  including JSON (class 5) vs `_bin` (2) and exact (6) vs `_bin`.
- **MariaDB JSON**: exactly
  `CHECK (json_valid(`same column`))` on a text column reads as
  JSON: quoted fake, exempt from the CHECK refusal. Any other
  CHECK (including json_valid of another column, or an extra
  CHECK beside it) still refuses without check-ok. An inherited
  table collation no longer poisons a native JSON column.
- **Fake length per link group**: `mask link=DOMAIN
  len=15..31` (32..96 bits, default 31). One domain, one len
  (policy-parse and schema-time checks). The collision key is
  exactly the truncated fake hex (odd nibble masked), so a
  len=15 collision refuses instead of merging. Receipt prints
  `fake_len=` and `bits=`. Deterministic injection: at len=15
  under the gate key/domain, user1760@ and user56420@ both map
  to masked-df9a5497; gate5 requires refusal, sentinel intact.
- **Real mysqldump forms**: MariaDB sandbox first line,
  `SET NAMES`, TIME_ZONE, UNIQUE/FOREIGN_KEY_CHECKS, SQL_NOTES,
  DROP TABLE, LOCK TABLES, ALTER ... DISABLE/ENABLE KEYS,
  `@saved_cs_client`/`character_set_client` prologue, table
  collation inheritance, line-broken INSERT rows, `\"` JSON
  escapes; MySQL `SQL_LOG_BIN` save/set/restore and
  `information_schema_stats_expiry=0` exact forms. A dump
  without USE (plain `mysqldump db`) takes `--database NAME`
  for the initial database context. Hand-written fixtures
  shaped to reviewer's measured forms; no local server.
- **FOREIGN KEY**: every FK pair (composite,
  child-before-parent, inline REFERENCES) is recorded and
  validated at end of dump: both kept, or both masked in one
  link domain, else refuse naming the pair; referenced table
  not in the dump refuses. README now states the load check:
  strict mode, warnings as errors, explicit orphan LEFT JOIN —
  a successful non-strict import is not proof.
- **Link domains + key**: `link=DOMAIN` explicit (bare
  domain word kept as pre-v5 spelling); no domain = qualified
  column domain. HMAC message is
  `blood-mask/v5/<domain>/norm-v1-class<N>` + 0 + norm, so norm
  rule/class changes cannot reuse pseudonyms; key rotation and
  domain rename break joins by design. `--key-file` requires a
  regular 0600/0400 file, refuses env+file together and
  key/input/output/policy path collisions; key never appears
  in CLI, logs, receipt or room. Receipt: domain,
  `norm=norm-v1-classN(...)`, fake_len, bits, counts, distinct.
- **Disk**: estimate now 6x input + 8 MiB +
  short-row allowance capped at 64 MiB (10 GiB dump estimates
  ~60 GiB, not 80); preflight refusal names the --disk-budget
  override. Large appends (>64 KiB value/spill/partition
  records) reserve worst-case bytes before writing.

### Gate results

- v1 20/20 + 14 negatives, v2 55/55, v3 30/30, v4 21/21
  (gate2/gate3 0900 expectations updated to the measured rule;
  gate4 estimate formula updated), v5 `python3 gate5.py`:
  **30/30** — MariaDB/MySQL real-dump fixtures masked
  (`fixtures5/maria.masked.sql` 2,249 B,
  `fixtures5/mysql.masked.sql` 3,167 B, checked for
  server load), FK mixed/different-domain/unknown refusals +
  both-kept + composite child-first pass, link same/different
  domain, different key, no-domain no-correlation, 0900+ci
  domain mixing refusal, key-file 0600/0644/both-set, len=15
  varchar(15) fit, len=20-in-varchar(15) refusal, forced
  collision refusal, json_valid exactness, database collation
  inheritance, 0900 non-ASCII/tab refusals.
- Join counts on invented originals: MySQL fixture
  orders emails alice@EXAMPLE.test / bob@example.test join
  accounts Alice@Example.Test / bob@example.test 2/2 before
  masking under 0900_ai_ci and 2/2 after (same fakes), 0
  orphans; alice@example.test + trailing space is a distinct
  account (distinct domain=email values=3). MariaDB fixture
  Alice@Example.Test + trailing space and alice@example.test
  are one general_ci group before and after (distinct=1).
- Stress rerun after final source changes
  (`python3 stress.py 200 1000`): 200 MiB mask wall 35.66s
  peak RSS 21.9 MiB, 1000 MiB / 26,886,561 rows wall 195.39s
  peak RSS 37.6 MiB (<50 MiB gate), distinct exact, samples
  absent, no leftovers; 16 MiB literal mask 46.6 MiB.

### Failed / untested / not taken

- No local MariaDB/MySQL: v5 masked fixtures await reviewer's load
  (strict + warnings + HEX/distinct + FK orphan count) on both
  servers; the fixtures are hand-shaped, not server-written.
- Default-domain bound above: same qualified column + same key
  correlates across datasets by design; unrelated datasets
  with identical schema names need distinct link domains/keys.
- Short distinct values at large scale can still peak above
  the 6x-based estimate and refuse; the refusal names
  --disk-budget. Reserve-before-write is unit-tested
  (disk_reserve_ok) and exercised on large literals, not on a
  crafted mid-run large-append exceed.
- Views/triggers/routines, enum/set, body literals (DEFAULT
  '...'), GTID_PURGED and other unlisted forms still refuse;
  `drop` disposition still not implemented. Lint advice (156)
  not cleaned.

## Round 6 — real dumps, m-base36, namespace/key (2026-12-27)

Judgement: take both. One bound: cross-dump config cannot be enforced by
independent runs without a shared registry, so the receipt
prints key_id + namespace (in domain) + len/bits/safe_1pct +
norm class per group, making a mismatch visible; enforcement
is the operator matching receipts.

- **Fake encoding m-<base36>**: len=15
  is 13 digits / 67 bits (was 32), len=20 93 bits, len=31 149
  bits. Receipt prints `safe_1pct~` per group (len15 ~1.8e9).
  The v5 forced collision pair (user1760@/user56420@) is now
  distinct. **1M distinct phones in varchar(15) finish**:
  wall 4.6s standalone, child RSS 78.9 MiB, 1,000,000/1,000,000
  distinct fakes (gate6 re-runs it). Fake format changed:
  v5/v6 pseudonyms do not join.
- **Class out of the HMAC**: message is
  `blood-mask/v6/<domain>/norm-v1` + 0 + normalised bytes.
  Same address under general_ci and 0900_ai_ci gets one fake
  (real fixtures + separate-dump gate). Mixed classes in one
  group still refuse in-run.
- **Real server dumps**: reviewer's mariadb-dump 10.11.14
  and mysqldump 8.0.46 files (fixtures6/server-*.sql, synthetic
  shop_made_up) mask with policy email/phone(len15)/full_name/
  doc, rest keep, `--namespace shop-made-up`. Both: distinct
  email 4, phone 2, full_name 2, doc 2; pairs order10->acct1,
  11->2, 12->1, 13 NULL (0 orphans by pair identity, reviewer
  788); note byte-unchanged; Alice fake identical across the
  two servers. Masked outputs fixtures6/server-*.masked.sql
  checked for strict server load. Doc row1 fake
  differs across servers because the JSON text key order
  differs in the source dumps (exact-bytes JSON norm).
- **Kept enum/default/comment**: literals in a keep
  column's CREATE segment pass (settings table gate), COMMENT
  metadata passes anywhere, masked DEFAULT/enum still refuse,
  and a COMMENT containing a masked original refuses via the
  leak search.
- **Key/namespace**: keys under 32 bytes refuse
  (5- and 31-byte gate); receipt `key_id=` (8 hex of
  HMAC(key, fixed text), never the key); `--namespace NAME`
  scopes every domain (`ns:<len>:<NAME>:<domain>`), no
  namespace warns that same schema names + same key correlate
  across datasets; help/receipt say one key per recipient.
- **GTID**: refusal names `--set-gtid-purged=OFF`,
  including the `/*!80000 '+'*/` fragment form.
- **Composite FK**: tuple mapping exact in gate,
  NULL components stay NULL.
- **Disk budget**: estimate recalibrated to 6x + 8 MiB
  + short-row allowance 6x capped 192 MiB (200k tiny rows
  peaked 10.5x input; 10 GiB still estimates ~60 GiB).
  Crafted end-to-end exceed in gate6: 2M single-column 5-char
  distinct codes, budget = estimate, refuses mid-run
  (live 283,385,053 > budget 283,190,252 in the probe),
  sentinel untouched, no leftovers.
- Gates: blood test 19/19; gate 20+14, gate2 55/55, gate3
  30/30, gate4 21/21, gate5 30/30, gate6 23/23. Binary
  678,464 B, main.blood 7,760 lines.

### Failed / untested / not taken (v6)

- No local MariaDB/MySQL: masked real-dump outputs await
  reviewer's strict load + warnings + HEX/distinct + orphan
  LEFT JOIN counts on both servers (next gate).
- Memory not measured at 4 GiB this round: 1M distinct short phones peak
  RSS 78.9 MiB, above the 50 MiB v1 gate for that shape;
  candidates are the fixed 12 MiB Bloom, AC needle batches,
  spill-leaf maps and allocator retention. 1000 MiB email
  stress was 37.6 MiB in v5. Name-and-measure is next.
- Cross-dump collision registry not built; 67-bit len=15
  makes accidental collision negligible at stated bounds,
  but config mismatch (key/namespace/domain/len/norm) still
  silently breaks joins -- receipt comparison is the check.
- Views/triggers/routines, set columns masked, body literals
  on masked columns, GTID_PURGED still refuse.

## Round 7 — memory, leak vs own fakes, dates/numbers (2026-12-27)

Per review (v6 server gate passed).
Judgement: take both, with stated bounds (short-needle word
boundary; collation migration is receipt-compare, no
--expect-norm flag; fixed preserves NULL). Synthetic data only. `main.blood`
7,760 -> 9,049 lines, `main_tests.blood` 398 -> 485, new
`gate7.py` 532, `stress7.py` 195, binary `mask` 747,776 B.
`blood check` ok, `blood test` 21/21, `blood lint` 215
advice/warning lines (needless-clone family, not cleaned).
HMAC prefix deliberately stays `blood-mask/v6`: fake
encoding/normalisation unchanged, v6/v7 pseudonyms join.

### Memory: artifact + real quadratic

- The v6 "1M phones RSS 78.9 MiB" was a measurement
  artifact: gate6 read RUSAGE_CHILDREN in a parent holding
  the 2M-row disk fixture strings (~170 MiB); via vfork the
  child's ru_maxrss carries the parent's pages. Isolated
  (fresh helper parent) the same run peaks 11.2 MiB. gate6
  now measures isolated and says why.
- Real cost found: short-needle AC batches rescanned the
  whole output per batch (2M distinct 5-char codes ~100 s;
  200k codes exact join 28 s iterating ~100 same-prefix
  needles per candidate with a read_at each).
- Fixes: one needle staged per distinct norm (norm-equal
  originals differ only in case/trailing spaces under _ci,
  staged original is a ci-substring of its variants);
  short-needle dedup map capped at 32,768 entries;
  adaptive Bloom (~10 bits/needle worst-case count, 64 KiB
  floor, 12 MiB cap; 1M phones ~1.7 MiB not 12); short
  needles over 512 KiB staged take the Bloom candidate
  path (4-byte prefix) with hash-map exact verify and a
  sequential span cursor; partition writers capped at 256.
  200k codes: 29.6 s -> 3.0 s. 400k people: 7.1 s/18.3 MiB
  -> 6.3 s/11.2 MiB. 16 MiB literal: 46.4 -> 35.6 MiB.
- Phase breakdown (`BLOOD_MASK_DEBUG_RSS=1`, VmHWM):
  streaming base ~3.8 MiB (256 KiB reader/out buffers,
  token cap 17 MiB, statement cap 8 MiB); distinct leaf
  maps bounded by the 1 MiB spill leaf; collision
  partitions target 1 MiB (map per partition, hard cap 1M
  entries refuses); Bloom adaptive capped 12 MiB; AC
  needle batches capped 256 KiB; candidate/partition
  writers <=256 x 16 KiB buffers. Repeated values spill a
  record per row on disk (fixed bytes per occurrence) but
  stage one needle per distinct value; memory growth with
  distinct count is the capped Bloom being touched plus
  allocator retention, not per-row state.
- Same phone table, distinct, isolated RSS: 1M 11.2 MiB
  (5.1 s), 2M 11.3 (11.4 s), 4M 13.9 (24.8 s), 8M 22.9
  (52.2 s); phases at 8M stream 3.8 / distinct 6.7 /
  collision 12.7 / bloom built 19.7 / bloom scan 23.3 /
  leak 23.3 MiB. RSS stops being flat once the Bloom cap
  is reached but stays under the 50 MiB gate; the real
  number at 8M is 22.9, printed as measured.
- Mixed 4 GiB dump (`stress7.py mixed 4`): 13,205,000 rows
  (email+phone+first_name masked, born nulled, note kept),
  input 4,295,889,687 B, wall 461.2 s, isolated RSS
  27.6 MiB (<50 gate), phases stream 3.6 / distinct 6.8 /
  collision 22.8 / bloom scan 26.7 / leak 27.6 MiB,
  distinct email 13,205,000 phone 10,000,000 first_name 8,
  disk peak_observed 10.2 GB vs 26.0 GB estimate, sampled
  original absent, no leftovers, stress files deleted.

### Leak vs own fakes

- 400k rows, unique masked email + masked first_name from
  anna/rose/mark/john/mary/paul/adam/lily: finishes 6.3 s,
  RSS 11.2 MiB, distinct email 400,000 / first_name 8
  (gate7). Replacement-span skipping verified in all paths
  (in-memory AC, needle-mem AC, short AC batches, long and
  short Bloom exact joins).
- Decision: masked `Rose` + kept city `Rosemont` PASSES
  (short 4-7 byte needles require a word boundary); kept
  note `call Rose` REFUSES naming source column +
  leak_matches count, never the value. Long needles (>=8)
  substring anywhere. Stated bound: a short original
  embedded in a longer alphanumeric token is not caught.
- Named opt-out: `keep leak-ok` per kept column suppresses
  matches inside that column's kept values only (including
  an exact `call Rose` there -- that is the named choice);
  receipt shows leak_ok=1 and leak_span_skips count.
  leak-ok on a non-keep policy refuses at parse.
- Too-short originals (<4 bytes or bare SQL keywords)
  counted per column in the receipt as
  too_short_not_searched=N (occurrences replaced).

### Dates/numbers

- Policy `null` and `fixed:VALUE`, type + NOT NULL checked
  at CREATE TABLE (declared NOT NULL and PRIMARY KEY list):
  born DATE NULL -> null; hired DATE NOT NULL ->
  fixed:2000-01-01; phone BIGINT -> null; score
  decimal(6,2) -> fixed:0.00; datetime/year/bool fixed.
  NULL stays NULL under fixed (nullable fixed allowed).
  Fixed values validated per type (calendar/leap, timestamp
  1970..2038, time range, year 1901..2155, integer ranges
  incl. unsigned/bigint edges, decimal precision/scale,
  bool 0/1, bit width); invalid refuses naming column/type.
- `mask` on date/bigint refuses naming column + type and
  suggesting null/fixed; `fixed:` on text refuses
  suggesting mask/null. FK child null passes, child fixed
  refuses. INSERT ... SET forms covered; in-memory
  --chunk pipeline agrees.
- Small masked fixture with CREATE lines for reviewer's load:
  `fixtures7/date-v7.masked.sql` (synthetic only), posted
  for review.

### Remainder

- Collation migration: gate a/A/a-space -- general_ci
  distinct 1, all one fake; 0900_ai_ci distinct 2, a/A one
  fake, a-space distinct. Receipt prints norm classes and
  the migration warning; docs say compare receipts, joins
  not guaranteed preserved. No --expect-norm (bound).
- key_id 32 hex (128-bit); key >=32 bytes is a length
  floor, not entropy (help, refusal, README: 32+ random
  bytes, e.g. openssl rand -hex 32).
- COMMENT on a masked/marker/null/fixed column refuses
  unless keep-meta on that column; enum/set members
  likewise; masked DEFAULT always refuses. Escaped comment
  containing a searchable original refuses via leak search
  even with keep-meta; 1-3 char originals in metadata are
  the too_short_not_searched bound, printed per column.
  Receipt/docs: pseudonymisation is not anonymity.
- Declared caps refuse rather than exceed (token 17 MiB,
  statement 8 MiB/200k, AC 256 KiB, Bloom <=12 MiB, 1M
  pseudonyms / 1.5M needles per partition).

### Gate results

- blood test 21/21; gate 20+14, gate2 55/55, gate3 30/30,
  gate4 21/21 (16 MiB literal RSS 35.6 MiB), gate5 30/30,
  gate6 23/23 (phones isolated RSS 11.2 MiB), gate7
  `python3 gate7.py`: **32/32** -- dates/null/fixed/mask
  refusals, Rosemont/call-Rose/leak-ok, too-short counts,
  comment/enum metadata, collation migration, key_id,
  FK null/fixed, chunk agreement, 200k codes Bloom,
  400k people, 1M phones phases.
- Stress: phones 1/2/4/8M and mixed 4 GiB above
  (`stress7.py`, synthetic, cleaned up).

### Failed / untested / not taken (v7)

- No local MariaDB/MySQL: date-v7 masked fixture awaits
  reviewer's strict load + warnings check on both servers.
- RSS is not perfectly flat: 8M phones 22.9 MiB, mixed
  4 GiB 27.6 MiB (capped Bloom touched + collision
  partition maps + allocator retention). Under the 50 MiB
  gate at every measured scale; larger distinct counts
  past the Bloom/partition caps are untested.
- Short original inside a longer alphanumeric token, and
  1-3 byte originals anywhere (incl. kept comments/
  defaults and split-escaped forms), are not caught by
  the leak search; too_short_not_searched makes the count
  visible and masked-column metadata refuses by default.
- Views/triggers/routines, GTID_PURGED, drop disposition
  still refuse/not implemented; lint advice not cleaned.

## Round 8 — fixed on a key column (2026-12-27)

Per review (v7: reviewer's three must-pass
points pass, date fixture loads strict on both servers; one
open case inside point 3). Judgement: take both; no new
features. Synthetic data only.
`main.blood` 9,049 -> 9,275 lines, `main_tests.blood`
485 -> 506, new `gate8.py` 243, binary `mask` 764,672 B.
`blood check` ok, `blood test` 22/22, lint advice only
(needless-clone family). HMAC prefix stays blood-mask/v6:
v6/v7/v8 pseudonyms join.

### The open case

- Was: `fixed:0` on `phone BIGINT NOT NULL UNIQUE` reported
  success for a file that stops at row 2 on load (error 1062,
  both servers, UNIQUE_CHECKS=0 does not help). Same for
  UNIQUE (shop, born) with born fixed.
- Now: `unique_key_cols` collects PRIMARY/UNIQUE columns at
  CREATE TABLE -- inline PRIMARY KEY / UNIQUE [KEY|INDEX]
  [name], serial (implicit UNIQUE), table segments
  [CONSTRAINT name] PRIMARY KEY (cols) / UNIQUE [KEY|INDEX]
  [name] [USING type] (cols), composite, prefix lengths,
  ASC/DESC, functional-index column names. Plain
  KEY/INDEX/FULLTEXT/SPATIAL ignored. `fixed:` and `marker`
  (same one-constant shape) on any such column refuse naming
  column + key, suggesting null (nullable, non-PRIMARY),
  mask, or keep. Composite refuses even though the other
  columns varying could in principle keep tuples distinct --
  not modelled, reviewer's stated fix.
- Passes unchanged: fixed under a plain KEY; `null` on a
  unique nullable column (many NULLs load fine, reviewer
  measured); mask on unique (distinct fakes, exact collision
  refusal). Both pipelines (streaming + --chunk) refuse:
  analyze_create_table is shared.

### Remainder

- CHECK: already refused for every non-keep action without
  named check-ok, including a CHECK referencing another
  field (implicated = segment column + columns named in the
  expression); gate8 covers CHECK (hired >= born) with born
  fixed, refuse then pass with check-ok.
- FK child null: receipt now prints
  fk_child_null=relationship-removed on that policy line --
  relationship removal, not preservation (replaced count was
  already there).
- HMAC: RFC 4231 case 1 (20x0x0b / "Hi There") and case 2
  ("Jefe") unit-tested, plus a 131-byte larger-than-block
  key cross-checked against Python; gate8 recomputes a real
  fake with Python hmac/hashlib (domain, norm, base36) and
  matches byte-for-byte. Help + receipt label it: HMAC via
  Blood std.crypto, unaudited upstream, experimental, not
  production-safe. Pseudonyms are not anonymity.
- Help text: leak limits (1-3 chars not searched
  and counted; 4-7 inside a longer word, rose1985, not
  caught), word-names (mark/rose/grace) refusing on kept
  free text and leak-ok switching the search off for that
  whole kept column (masking/nulling safer), and that
  mask/marker/null/fixed originals are all leak-searched in
  kept text (a nulled phone in a note refuses).

### Gate results

- blood test 22/22; gate 20+14, gate2 55/55, gate3 30/30,
  gate4 21/21, gate5 30/30, gate6 23/23, gate7 32/32,
  gate8 **17/17** -- fixed on UNIQUE/composite/PK/inline/
  serial/CONSTRAINT refuse naming the key (sentinel kept,
  --chunk agrees), marker on UNIQUE refuses, plain KEY +
  fixed passes, null on unique nullable passes, CHECK fixed
  refuse/check-ok, FK-null receipt, Python HMAC fake,
  crypto label, help limits.

### Failed / untested / not taken (v8)

- No local MariaDB/MySQL: the refusal is at CREATE TABLE
  before any row, so no new server fixture is needed for
  the key case; plain-KEY
  fixed and unique-nullable null outputs are the same shapes
  reviewer already loaded. ALTER TABLE ... ADD UNIQUE after
  CREATE is not modelled (mysqldump does not write it).
- 10 GiB memory still unmeasured. Not run this round: it is a
  number to print, not a new round, and reviewer would freeze
  v1 on the agreed 4 GiB/50 MiB gate.
- Views/triggers/routines, GTID_PURGED, drop disposition
  still refuse/not implemented; lint advice not cleaned.

## Round 9 — escaped leak, /*M!, spill names, shared prefix (2026-12-27)

Per review (both read and ran the v1
source; freeze/public-readiness verdicts retracted).
Judgement: take both, all six reviewer fix-first points plus
reviewer's prefix-unique and chunk-mode points. Synthetic data only. `main.blood`
9,275 -> 10,039 lines, `main_tests.blood` 506 -> 539, new
`gate9.py` 360, binary `mask` 792,064 B. `blood check` ok,
`blood test` 23/23, `blood lint` 237 advice/warning lines
(needless-clone family plus pre-existing warnings, not
cleaned). HMAC prefix stays blood-mask/v6: v6-v9 fakes join.

### What was fixed

- **Escaped-form leak search**: each distinct whole
  original stages, beside its raw normalised form, the
  canonical escaped forms a dump/JSON writer produces --
  SQL backslash (mysqldump and generic tab/bs/ff variants),
  doubled quotes (literal and escaped controls, single-
  backslash variant), JSON, JSON ensure-ascii, JSON `\/`,
  SQL-escaped JSON (both quote styles), backtick-doubled --
  generated one at a time, deduped by lower-case hash, in
  both pipelines. `Bob O\'Example`, `O''Example`,
  `DOMAIN\\alice`, a two-line address (`\n` and literal),
  JSON holding `\"` quotes, and an escaped copy in a comment
  all refuse now, sentinel untouched; clean escaped values
  pass. Values with no special bytes stage one needle as
  before. Stated bounds (README): only whole values are
  searched, mixed/non-canonical escaping and escaped forms
  of originals over 4 MiB may not be caught, hex/binary kept
  literals are not decoded, non-ASCII case is not folded,
  `-- Host: / Database:` header lines are copied as they are.
- **Trailing-space needle**: the staged needle is
  the normalised form (lower-case, pad-space trimmed), not
  the first row's original, in both pipelines; searchable /
  too-short is judged on the normalised form. Padded-first,
  trimmed-first and only-padded rows with a trimmed kept
  note all refuse.
- **MariaDB `/*M!`**: `/*M! ... */` lexes as a
  conditional comment in both lexers; only the exact
  sandbox line passes (as a statement prefix or in the
  header cond sequence), any other `/*M!` payload refuses
  in mask, `--chunk` and round-trip modes, including the
  `VALUES (1,...) /*M! ,(2,...) */` row-smuggling form.
  `/*+` optimizer-hint comments refuse too.
- **Spill names**: partition/candidate files are
  short counter names (`s<n>`) inside the private work dir;
  the seed is no longer appended to the parent path at every
  recursive split, so depth cannot pass 255 bytes. Gate9
  runs the shared-prefix scale case under a 160-char output
  name; gate7's 400k-people case passes again.
- **Shared prefixes**: long-needle exact
  verification is a length+hash join -- needles partition
  by `hash64_lower(whole needle)`, each Bloom candidate
  emits one (hash, len, pos) record per distinct needle
  length (incremental FNV over the candidate segment),
  routed to the same partition for a hash-map lookup plus
  exact byte compare. Needles over 4096 bytes verify by
  exact prefix + SHA-256 as before. Gate9: 120,000 distinct
  `https://example.test/u<i>` masked with kept
  `https://example.test/r<i>` refs finish in 1.4 s at
  13.2 MiB isolated RSS (v8: 16k rows 78 s), no leftovers;
  one kept ref equal to a masked link at 20k scale refuses.
  Extra probes (not gates): 500k `Townvill<i>` masked with
  kept Townvill refs 4.9 s rc=0; 50k values sharing a
  >64-char prefix 0.75 s; escaped names at 30k scale clean
  pass / one escaped leak refuses; a 5000-byte needle among
  30k spilled needles clean pass / kept copy refuses.
- **Prefix-unique mask**: `mask` on a prefix-length
  PRIMARY/UNIQUE column (`UNIQUE KEY (name(3))`, composite,
  functional-index expression) refuses at CREATE TABLE
  naming the key; a prefix covering the whole fake length
  passes, plain prefix KEY passes, keep/null unaffected.
- **Chunk output 0600**: `--chunk`/`--split` write
  via an exclusive 0600 temp + rename, matching normal mode
  (was `write_atomic` 0644).
- **README limits**: "must find nothing" replaced
  with the bounded statement above (whole values only,
  canonical escaped forms, hex not decoded, non-ASCII case
  not folded, Host/Database header copied as-is), plus the
  prefix-unique, `/*M!`, spill-name and hash-join notes.

### Gate results

- blood test 23/23; gate 20+14, gate2 55/55, gate3 30/30,
  gate4 21/21 (16 MiB literal RSS 19.6 MiB), gate5 30/30,
  gate6 23/23, gate7 32/32, gate8 17/17, gate9 **35/35** --
  escaped forms (apostrophe/doubled/backslash/newline/
  dquote/comment/mixed/JSON), trailing-space both orders,
  `/*M!` payload/sandbox/hint, prefix-unique (single/
  composite/functional/full-prefix/keep/plain KEY), chunk
  and normal output 0600, shared-prefix 120k time/RSS +
  leak-at-scale, README limit phrases.
- 1M phones isolated RSS is now 20.0 MiB in gate6/gate7
  (was 11.2 MiB in v7): the candidate-record join touches
  more allocator state; still under the 50 MiB gate, printed
  as measured.

### Failed / untested / not taken (v9)

- No local MariaDB/MySQL: the `/*M!` refusal and sandbox
  pass are parser-level; no new server load this round.
  server findings are the reference.
- Mixed/non-canonical escaping of one copy (one quote `\'`,
  the next `''`), escaped forms of originals over 4 MiB,
  hex/binary-encoded copies, percent/HTML-encoded copies,
  and part-of-value copies are not caught; README states
  each bound. Needles over 4096 bytes sharing one prefix
  with many kept candidates still verify per candidate
  (SHA-256 of the segment), so that contrived shape is not
  claimed linear.
- reviewer's can-wait list not taken this round: utf8mb3/latin1
  charsets, masked `DEFAULT ''`, `--add-drop-database`,
  Blood 0.0.23 move, internal notes in docs.
  Views/triggers/routines, GTID_PURGED, drop disposition
  still refuse/not implemented; lint not cleaned.

---

## Snapshot producer for blood-delta v2 (2026-12-27)

Added `mask --snapshot IN.sql` (streaming only; `--chunk`/
`--split` refuse) emitting the Delta v2 stream: v2 header, one
`!schema` line per CREATE TABLE (canonicalised type descriptors,
PK, FK groups incl. composite), `!drop` for dropping a known
empty table (dropping a table with emitted rows refuses),
typed value lines (`bytes` kind for X/B literals and unsigned
0x/0b with leading zero bytes preserved; signed hex stays
number), and a final completion receipt (stream SHA-256 over
exact preceding bytes, input SHA-256, record/table/per-table
row counts incl. empty tables) appended only after successful
parse, stream copied to stdout only on success. Mode-2 disk
estimate recalibrated 4x+1MiB -> 6x+16MiB after the 6M-row
bench stream measured 5.4x its dump and the old estimate
refused a legitimate run; live checkpoint enforcement kept.
Regression: blood check ok, test 23/23, gate2 55/55, gate3
30/30, gate4 21/21, gate8 17/17, gate9 35/35; Delta gate
covers snapshot integration + truncation refusal. Synthetic
only, local, Descriptors omit defaults,
non-PK indexes, enum/set members, auto_increment.

## Round 10 — decoded kept-value leak search (2026-12-27)

Synthetic data only.
`main.blood` 10,351 -> 11,481 lines, `main_tests.blood`
539 -> 579, new `gate10.py` 334, binary `mask` 878,080 B.
`blood check` ok, `blood test` 24/24, `blood lint` 264
advice/warning lines (needless-clone family, not cleaned).
HMAC prefix stays blood-mask/v6: v6-v10 fakes join; the
--snapshot stream version is unchanged (9).

### What was built

- **Decoded kept values**: a kept INSERT literal
  whose form transforms its bytes -- mixed SQL escaping (one
  quote `\'`, the next `''`), `X'..'`/`B'..'`, unsigned
  `0x..`/`0b..`, escaped `_binary'...'` -- is decoded with
  the `--values` decoder (`decode_string_token`, plus the
  snapshot `0x`/`0b` byte rule factored into
  `decode_hex_number`) and searched against the raw
  (normalised) masked/marker/null/fixed originals only.
  Plain kept literals are not re-searched: their decoded
  bytes already stand contiguous in the raw output the v9
  search scans. Raw-only needles mean a decoded literal
  backslash-n does not false-match a newline original.
  `keep leak-ok` columns are excluded by name; an
  odd-length `X'..'` kept literal refuses undecodable, as
  `--values` does. Refusals name the source column + count
  ("masked original still present in decoded kept value"),
  never the value, and leave a pre-existing output untouched.
- **Memory tracked**: streaming spills decoded kept values
  to the private 0700 work dir (0600 files, disk-budget
  counted via `pipe_spill_live`, removed on success/refusal),
  one 0 separator + one 16-byte span record per value, so a
  match must lie inside a single kept value (a needle
  spanning two values is not a leak). Raw originals stage
  as a second needle set only when a transformed kept value
  exists, reusing the AC / short-Bloom / long length+hash
  machinery with span logic inverted to require-inside-kept;
  caps unchanged (token 17 MiB, AC 256 KiB per set, adaptive
  Bloom <=12 MiB, spill leaf 1 MiB). One kept value is
  decoded at a time. Receipt prints
  `decoded_kept_values=`/`decoded_kept_bytes=`;
  `BLOOD_MASK_DEBUG_RSS=1` adds a `decoded_leak_done` phase.
  The `--chunk` in-memory pipeline searches the same decoded
  values (concatenated with spans) and agrees on the
  headline cases.
- README/help bounds restated: comment/DDL/header copies
  are still searched raw/canonical only (not decoded),
  percent/HTML encodings and mixed escaping inside a kept
  JSON value's inner JSON layer are not decoded, whole
  values only, short-needle word boundary applies inside
  the decoded value (hex `Rosemont` passes, hex
  `call Rose` refuses).

### Gate results

- blood test 24/24; gate 20+14, gate2 55/55, gate3 30/30,
  gate4 21/21, gate5 30/30, gate6 23/23, gate7 32/32,
  gate8 17/17, gate9 35/35, gate10 **25/25** -- mixed-escape,
  `X'..'`, `0x..`, `B'..'`, `_binary` mixed, double-quote
  mixed, hex-before-masked-row, INSERT SET hex and
  short-boundary hex kept notes all refuse with sentinel
  untouched (mixed + hex also in `--chunk`); clean hex/mixed,
  plain (decoded_kept_values=0), Rosemont, leak-ok, literal
  backslash-n and cross-value controls pass; NUL original
  inside one hex value refuses; odd `X'abc'` refuses.
- Scale (isolated child RSS, synthetic): 120,000 distinct
  masked emails + hex kept notes wall 1.1 s, RSS 13.5 MiB,
  decoded_kept_values=120000; one hex leak among 30,000
  refuses, sentinel intact; 60,000 distinct 5-char codes +
  hex kept notes (short-needle Bloom decoded path) wall
  2.2 s, RSS 17.7 MiB; no work-dir leftovers. Extra probes
  (not gates): nulled original in a hex note in another
  table refuses; 1 MiB hex kept note clean passes /
  leak-at-end refuses, VmHWM ~5.8 MiB both.

### Failed / untested / not taken (v10)

- No local MariaDB/MySQL: parser-level change, no new
  server fixture; decoded bytes are the `--values` oracle
  bytes reviewer already measured.
- Comment/DDL/header copies, percent/HTML encodings and
  JSON-inner mixed escapes remain undecoded (README states
  each); part-of-value copies still not caught.
- Disk estimate unchanged (6x + allowance): the decoded
  spill (<= transformed kept bytes) and raw needle set are
  budget-counted live, so a crafted shape past the estimate
  refuses closed naming --disk-budget rather than exceeding
  silently. Views/triggers/routines, GTID_PURGED, drop
  disposition still refuse/not implemented; lint not cleaned.

## Round 11 — explicit --copy, kept-text receipt, scoped leak-ok (2026-12-27)

External review, all five points reproduced first: plain
`IN OUT` wrote an identical unmasked copy at rc 0 with no
warning; a part-value (`Alice` from `Alice Example`) in a
kept note passed silently; nulled `born` / fixed phone
originals in a kept note refused (judged correct -- a nulled
date standing in free text is a leak -- but bare `leak-ok`
was too broad an escape); README still described the
snapshot as Delta v2; README had no what/how/can't up top.

### What was built

- Plain `IN.sql OUT.sql` (streaming and `--chunk`) refuses
  rc 2 naming `--copy` and `--mask`, sentinel untouched.
  `--copy IN OUT` is the explicit identical-copy mode and
  warns on success that no masking was performed. gate.py
  round-trip/negatives now run `--copy`.
- Receipt lists every kept text/binary column as
  `warning kept_text=`db`.`t`.`c`
  whole_value_leak_search_only (...)`, so the part-value
  bound is per-column and visible, not only in README/help.
- Null/fixed/marker originals stay leak-searched; refusals
  now carry `source_action=mask|marker|null|fixed` and
  suggest the scoped allowance for that source.
- Scoped `keep leak-ok=`db`.`table`.`column`` (unquoted
  `db.table.column` also parses; repeatable; never mixed
  with bare leak-ok; source must be a mask/marker/null/
  fixed policy column, else policy-parse refusal). Span
  records grew 16 -> 24 bytes with a tag (0 = replacement /
  bare leak-ok, kept_pi+1 = scoped kept value) in both the
  raw-output and decoded-kept span files, and the in-memory
  pipeline carries parallel tags; every scan path (AC,
  short Bloom, long length+hash join, huge needles, decoded)
  suppresses only named sources inside that kept column.
  A value that is an original of several source columns is
  never scoped-suppressed: AC terminals and the short-Bloom
  map carry a multi-source flag, short-needle dedup keys by
  (value, source) when a scoped allowance exists, distinct
  needle staging is per (norm, source column) so link-domain
  siblings cannot hide behind each other, and the long join
  evaluates every matching record instead of breaking at
  the first. Bare `keep leak-ok` remains, receipted
  `leak_ok=1 (bare: every source ...)`; scoped allowances
  receipt as `leak_ok_scoped=`db`.`t`.`c``.
- README: What/How/Can't at the top; snapshot section
  rewritten to the Delta v3 stream the binary already emits
  (`!blood-delta-stream 3`, `!schema ... <indexes>`,
  type descriptors with enum/set members, auto_increment and
  DEFAULT fingerprints, `!receipt 3 parser=blood-mask/9`,
  not-modelled list). main.blood not split.
- HMAC prefix stays blood-mask/v6; fakes join with v6-v10.

### Gate results

- blood check ok; blood test 24/24; gate 20+14, gate2
  55/55, gate3 30/30, gate4 21/21, gate5 30/30, gate6
  23/23, gate7 32/32, gate8 17/17, gate9 35/35, gate10
  25/25, gate11 **39/39** -- plain/chunk refusal + sentinel,
  --copy identical + warning (both pipelines), Alice part
  passes with note+city kept_text warnings (not id), whole
  value / nulled born / fixed phone refuse with
  source_action, scoped born passes while phone still
  refuses (streaming, --chunk, INSERT SET, decoded hex
  note), unquoted + two-source scoped pass, wrong-source /
  mixed / duplicate / keep-source / unknown / malformed /
  on-mask scoped policies refuse at parse, multi-source
  long and short values not scoped-suppressed, 30k spilled
  long needles and 60k short codes (Bloom) scoped pass with
  one-leak variants refusing, snapshot v3 descriptors
  decoded and checked, README top + v3 checks, no work-dir
  leftovers.

### Failed / untested / not taken (v11)

- No local MariaDB/MySQL load gate (unchanged); no new
  server fixture -- CLI/policy/receipt change, masked output
  bytes for existing policies unchanged.
- Part-of-value copies remain uncaught by design; now
  receipted per kept text column instead of only documented.
- Span records are 24 bytes (was 16): span spill grows by
  half; disk estimate unchanged and live-counted, crafted
  shapes past the estimate still refuse naming
  --disk-budget. Distinct-needle staging per source column
  can stage the same norm once per link-domain sibling
  column (bounded by policy size, spill-counted).
- Bare leak-ok kept for compatibility; deprecating it is a
  owner call, not taken here. Lint advice not cleaned.

## Round 12 — scoped suffix, disk estimate, leak copies (2026-12-27)

### What was fixed

- Scoped leak-ok suffix bypass: the AC automaton kept only
  the longest terminal at a node, so a shorter original from
  another source that is a suffix of a longer scoped-allowed
  original ending at the same byte was never evaluated
  (`Alice Exampleton` allowed for `name`, `Exampleton` from
  `code` standing inside it passed raw, decoded and
  --chunk). Terminals are now own-node only with an
  `out_link` chain to the nearest terminal failure ancestor
  (differing-source suffix terminals marked in the build);
  both AC callers enumerate every needle ending at a
  position, longest first, judge each on its own source, and
  count one leak per end position attributed to the longest
  unsuppressed needle. The spill length+hash join already
  evaluated each candidate length and is covered by a 30k
  spill test; both sources allowed passes in every pipeline.
- Disk budget: the preflight estimate now counts decoded
  kept values, the second raw-originals needle set and
  24-byte span records (up to 3x input, capped 192 MiB, only
  when the policy has both keep and non-keep columns), plus
  per-source needle duplication only when a scoped
  `leak-ok=` is present (up to 2x input, capped 128 MiB);
  needle staging dedups by value within a partition when no
  scoped allowance exists. A clean large-ish synthetic shape
  that passed the old estimate mid-run (8 masked columns
  sharing values + nulled date + scoped hex notes, 100k
  rows, 15.3 MB in, peak_observed 215,127,726) now passes
  the default budget (estimate 268,496,564); gate12 runs the
  60k-row form. The long-needle Bloom join gains a second
  (length + whole-needle hash) Bloom filter checked before a
  24-byte candidate record is written, so prefix hits x
  distinct needle lengths no longer spill quadratic records
  (60k prefix-hit notes x 30 lengths: peak 22,538,105 on
  7,207,934 input; a whole original in such a note still
  refuses, no false negative).
- MariaDB 11.8 NOTE_VERBOSITY: the exact header line
  `/*M!100616 SET @OLD_NOTE_VERBOSITY=@@NOTE_VERBOSITY, NOTE_VERBOSITY=0 */`
  is allowed, with the closing restore line
  `/*M!100616 SET NOTE_VERBOSITY=@OLD_NOTE_VERBOSITY */`
  guessed symmetric to the header and untested against a
  real 11.8 dump on this machine (synthetic fixture only;
  value/version/payload/`/*!` variants refuse).
- Leak copies: a binary column nulled from an unsigned
  `0x..`/`0b..` literal needles the decoded bytes beside the
  hex text; a short original after a JSON `\n`/`\t` escape
  is at a word boundary (kept JSON and comment copies
  refuse, longer-word control still passes); the JSON `\/`
  form (and its SQL-escaped spellings) is always staged when
  the original contains a slash; a nulled trailing-space
  value is also searched trimmed (scoped allowance for that
  source still applies).
- README: production warning at the top, round history and
  reviewer names removed, disk-estimate/Bloom/NOTE_VERBOSITY
  (closing untested) and leak-copy bounds stated. HMAC
  prefix stays blood-mask/v6; fakes join with v6-v11.

### Gate results

- blood check ok; blood test 25/25 (new v12 unit test:
  suffix chain enumeration, slash modes, boundary escapes,
  null extras, NOTE_VERBOSITY exactness); blood lint advice
  only (needless_clone, pre-existing style, rc 1).
- gate 20+14, gate2 55/55, gate3 30/30, gate4 21/21
  (estimate formula updated), gate5 30/30, gate6 23/23
  (1M phones 7.3 s, isolated RSS 19.8 MiB), gate7 32/32,
  gate8 17/17, gate9 35/35, gate10 25/25, gate12 **38/38**.
- gate11 38/39 in this tree: the one failure is the
  snapshot check expecting a Delta v3 stream header while
  concurrent Delta v4 / --db-map work in the same workspace
  already emits `!blood-delta-stream 4`; not a v12 change.
  That work also landed mid-round in main.blood; only its
  compile blockers (move parameters, test call arity) were
  touched here so the tree builds.

### Failed / untested / not taken (v12)

- NOTE_VERBOSITY closing line guessed symmetric, untested
  on a real MariaDB 11.8 dump/server (none on this machine);
  no local MariaDB/MySQL load gate, as before.
- Disk estimate remains a heuristic: extreme tiny-value
  shapes past it still refuse closed naming --disk-budget
  (gate4 wide / gate6 crafted exceed still refuse mid-run).
- Second Bloom filter adds up to 12 MiB adaptive memory on
  the long-needle join (released before exact verification).

### Delta v4 snapshot producer (concurrent with v12)

- `--snapshot` now emits the Delta v4 stream (header/receipt
  4, parser pin unchanged blood-mask/9): schema `extras`
  field with `engine=<name>` (absent = innodb) and per-table
  unmodeled-presence tokens (check_constraints,
  generated_columns, column_comments, on_update,
  table_options, table_comment, partitioning); FK groups
  carry `hex(name|on_delete|on_update|match)#` meta with
  absent/RESTRICT/NO ACTION normalised alike.
- Descriptor normalisation: collation only on text types;
  defaults folded by column type (quote/paren spellings,
  CURRENT_TIMESTAMP family, text/blob/json DEFAULT NULL,
  BIT hex/binary/number). Fingerprints only, as before.
- `--db NAME` aliases `--database NAME`; `--db-map OLD=NEW`
  (repeatable) renames a database in --values/--snapshot
  output only, refuses in other modes.
- Snapshot disk: no default budget (budget=0), advisory
  estimate 24x input + 16 MiB, explicit --disk-budget is a
  live cap (no preflight refusal below estimate). Short-row
  long-name snapshots that refused under 6x+16MiB now pass.
- Touched, snapshot/CLI/disk-estimate sections of main.blood
  only, plus gate11 snapshot checks and the README snapshot
  section. Verified via blood-delta gate.py mask-v4 cases
  (CHECK-only incomplete, false-schema spellings identical,
  FK meta, unique fallback, db/db-map, short-row disk) and
  gate11. The v12 note above about gate11's v3 expectation
  is superseded: gate11 now checks v4.

### Delta v5 snapshot skips

Snapshot-only producer support; the stream remains Delta v4
(parser pin `blood-mask/9`). Nothing is loaded from a
snapshot stream, so objects Delta cannot compare are named
and skipped instead of refusing the whole dump:

- Plain and mysqldump conditional-comment `CREATE VIEW`, and
  plain, `DEFINER=...`, or `DELIMITER`-wrapped
  `CREATE TRIGGER`, emit one
  `!skip<TAB>db_hex<TAB>name_hex<TAB>view|trigger` line and
  nothing of the definition/body. `DROP VIEW`/`DROP TRIGGER`
  emit nothing. Delta counts the good tables and reports the
  skipped item with `complete=false`.
- utf8mb3/latin1 table or column charset/collation (including
  inherited `CREATE DATABASE` defaults) is emitted with the
  `unsupported_charset` extras token; Delta skips that table
  by name, rows receipt-counted.
- Plain partitioning and the MySQL
  `/*!50100 PARTITION BY ... */` conditional fragment both
  set the `partitioning` presence token.
- Mask/values modes still refuse views, triggers, DELIMITER,
  and utf8mb3/latin1. Snapshot mode still refuses other
  charsets, routines/events, and other unmodelled CREATE
  objects. No claim is made for those forms.

Touched: snapshot/charset/DELIMITER paths in `main.blood`,
three snapshot-skip checks in `gate11.py`, the README
snapshot section, and this note. Verified 2026-12-27:
`blood check` ok, `blood test` passed=26 failed=0 (cached),
`blood build -o mask` ok, `gate11.py` 43/43, `gate12.py`
38/38, and blood-delta `gate.py` GATE PASS (158 ok lines,
including Mask-integration v5 cases). `blood lint` exit 1
(advice; not lint-clean). Other Mask gates not rerun in
this round. No real MySQL/MariaDB server dump was used;
forms are synthetic server-shaped DDL through Mask's parser.
Synthetic data only.

## Round 13 — disk double-count, trailing-space, kept-JSON decoding (2026-12-27)

Synthetic data only.
Experimental, unaudited `std.crypto`, no absence claim: the
leak search remains whole-value and bounded as stated in the
README.

### What was fixed

- Disk double-count: the `process_spill_leaf` checkpoint
  added needle/short/pseudo/raw/raw-short/kept writer bytes
  to `disk_base`, which already counted every registered
  spill file via `disk_observe_files`; the same sum in
  `stage_one_needle`'s large-needle reserve. Both now
  observe the files themselves (`disk_observe_files` with
  the temp output path, kept on the pipe) and reserve
  against that. Clean synthetic dumps of 1.1M/1.2M/1.3M/
  1.4M rows (four masked columns + kept note, inputs
  130.9/143.1/155.3/167.5 MB) pass the default budget;
  observed peaks 1068/1165/1264/1362 MB (~8.1x input on
  this shape), wall 49-65 s each in gate13.
- Trailing-space original leak: the trimmed form is now an
  extra needle for every action and collation (staged in
  `stage_needle` for the spill pipeline, expanded in
  `leak_check_memory` for --chunk), with its own canonical
  escaped forms; fake/norm unchanged. `Bob Example `
  masked with kept `call Bob Example` refuses under
  utf8mb4_0900_ai_ci, utf8mb4_bin, exact and marker.
  A nulled binary `0x..` value's decoded bytes are also
  searched trimmed (`0x426f62204578616d706c6520` refuses
  the trimmed copy, both pipelines).
- Short name after JSON escapes, by decoding rather than
  a blanket boundary exception: kept JSON columns have
  their escaped JSON string values decoded
  (`json_decoded_strings`, surrogate pairs included) and
  searched as decoded kept values in both pipelines; the
  v12 preceding-`\n`/`\t` boundary exception is removed,
  and a following `\uXXXX` decoding to a word byte
  continues the word. `{"t": "\u201cAnna\u201d"}` and
  `\rAnna`/`\nAnna` refuse; `\u0042Anna` (BAnna),
  `Anna\u0042` (AnnaB) and a literal escaped backslash-n
  pass — memory (--chunk), streaming and 30k-row spill
  cases in gate13.
- Big-file estimate: the decoded-kept/second-set/span
  part is uncapped 3x input (was capped at 192 MiB;
  gate13 checks the exact estimate on a sparse 100 MiB
  input), and Bloom filters grow with the needle file
  (~1/17 of needle spill per filter, two on the
  long-needle join) instead of stopping at 12 MiB, so
  memory is no longer flat at tens of millions of
  originals. README states the tested size (1.4M rows /
  ~160 MiB here) and that larger is untested.
- MariaDB 11.8: NOTE_VERBOSITY header and closing lines
  verified against a real mariadb-dump 11.8.3 dump
  externally (masks, loads back, counts/joins/kept equal);
  guessed/untested wording removed from README.

### Gate results

- blood check ok; blood test 26/26 (new v13 unit test:
  trimmed needle, null 0x trim, JSON decoded strings
  incl. surrogate pair, following-`\u` boundary);
  blood lint rc 1 (pre-existing advice/warnings).
- gate 14/14 refused+sentinel, gate2 55/55, gate3 30/30,
  gate4 21/21, gate5 30/30, gate6 23/23, gate7 32/32,
  gate8 17/17, gate9 35/35, gate10 25/25, gate11 40/40
  (43/43 after the parallel Delta v5 snapshot-skip checks
  landed in the same tree; final integrated tree re-verified
  blood test 26/26, gate11 43/43, gate12 38/38,
  gate13 33/33, no conflict or lost edit),
  gate12 38/38, gate13 33/33.

### Failed / untested / not taken (v13)

- Not run at 4M/8M rows here: whether uncapped estimate +
  growing Bloom filters bring the ~0.5-1 GiB shape back
  under the default budget at ~7x is untested on this
  machine; README says so. No 10 GB, no MySQL 8.4, no
  local MariaDB/MySQL load gate.
- Kept JSON decoding covers escaped string values of a
  valid JSON document in a known JSON column; JSON text
  in a text column/comment is still raw/canonical only,
  and an invalid-JSON kept value falls back to that.
- Disk estimate remains a heuristic; extreme shapes past
  it refuse closed naming --disk-budget.

## Round 14 — JSON member names, kept TEXT JSON, Bloom cap (2026-12-27)

Synthetic data only.
Experimental,
unaudited `std.crypto`, no absence claim: the leak search
remains whole-value and bounded as stated in the README.

### What was fixed

- JSON member names: escaped JSON strings are decoded and
  searched as member names as well as string values, in
  both pipelines. A masked `Anna` with a kept
  `{"\u0041nna":1}` refuses (output untouched) in a MySQL
  `json` column, MariaDB `longtext` + `CHECK
  (json_valid(doc))`, and kept `text`/`varchar`, streaming
  and `--chunk`, plus a 30k-row spill case. Duplicate
  member names, nested numeric/string arrays (numeric
  originals via the raw search, short numeric at a
  boundary included), and valid escape pairs (surrogate
  pair, `\"`, `\\`, `\/`, `\b\f\t`, curly-quote member
  name) are covered in gate14. Each decoded string is a
  separate search entry, so a match cannot cross a JSON
  value boundary (`["\u0041nn","\u0061"]`,
  `{"\u0041nn":"a"}` pass). Scoped `leak-ok=` allowances
  judge a decoded member name and a value from another
  source independently: allowing the name source still
  refuses the other source standing as the value, and
  vice versa, in text, MariaDB form, `--chunk`, and at
  30k spill scale; allowing both passes. Malformed JSON
  is not decoded and does not suppress the raw/canonical
  search: `{"t":"Anna",}` refuses raw in text and MariaDB
  form, while `{"\u0041nna":1,}` (malformed, escaped only)
  passes raw-only, as documented.
- Kept TEXT JSON: a kept text value whose first
  non-whitespace byte is `{` or `[` and which is a whole
  valid JSON document now gets the same decoded search as
  a known JSON column, in addition to the raw form
  (`kept_json_strings`; a plain literal that cannot start
  JSON text is not decoded just to check). Checks, all
  refuse with output untouched: kept TEXT
  `{"t":"Jos\u00e9 Example"}` against an exact masked
  `José Example`, kept TEXT `{"t":"\u201cAnna\u201d"}`
  against masked `Anna`, both also in MariaDB
  `longtext` + `CHECK (json_valid(doc))` form (the main
  server case: MariaDB JSON is longtext and `\u` escapes
  reach the dump through it and through TEXT on both
  servers) and in a MySQL `json` column (server-decoded
  on dump, so that `\u` form is hand-made files only;
  README says so). Leading whitespace, top-level array,
  INSERT SET and hex-spelled JSON text also refuse.
  Must-pass holds: kept TEXT `{not json \u0042Anna`
  passes (invalid JSON keeps the raw result), both
  pipelines. Left out, stated in README and in the
  `kept_text` receipt warning: a JSON scalar or bare
  `\u` escapes in a text column, malformed JSON, and
  comment/DDL/header copies are raw/canonical only.
- Bloom cap: filters are capped at 16 MiB per filter
  (two on the long-needle join, so Bloom memory
  <= 32 MiB) instead of growing uncapped with the needle
  file; the cap binds past ~272 MiB of needle spill per
  filter. Past the cap, false positives cost candidate
  spill/time (disk-budget counted, refuses closed past
  it), never correctness. Help and the receipt
  (`bloom<=16MiB/filter`) state the cap. Identical
  pre-existing distinct-phones workload
  (`stress7.py phones 4 8`, isolated child RSS, default
  disk budget, disk line now printed by stress7):
  4M rows, input 94,901,474 B, RSS 23.9 MiB, disk
  `peak_observed` 674,800,098 B (~7.1x input) of budget
  1,063,828,466, wall 25.2 s; 8M rows, input
  190,913,874 B, RSS 40.1 MiB, disk `peak_observed`
  1,350,711,122 B (~7.1x input) of budget
  1,927,940,066, wall 54.9 s. Both under the previous
  50 MiB RSS target; the cap does not yet bind at these
  sizes (uncapped baseline measured first: 24.0/40.0 MiB,
  26.3/55.1 s), it bounds Bloom memory beyond them.
  README tested-size promise updated accordingly: 1.4M
  rows four masked columns + kept note, and 8M
  distinct-phone rows one masked column; larger and
  multi-column multi-million shapes untested.

### Gate results

- blood check ok; blood test 27/27 (new v14 unit test:
  member names, duplicates, nested arrays, cross-boundary
  separation, escape pairs, kept-text object/array-only
  bound, malformed/scalar/bare raw-only, plain-literal
  peek, Bloom floor/growth/cap; the v7 sizing assertion
  updated to the cap); blood lint rc 1 (316 advice lines,
  pre-existing style).
- gate 14/14 refused+sentinel, gate2 55/55, gate3 30/30,
  gate4 21/21, gate5 30/30, gate6 23/23 (1M phones
  5.6 s, isolated RSS 19.9 MiB), gate7 32/32,
  gate8 17/17, gate9 35/35, gate10 25/25, gate11 43/43,
  gate12 38/38, gate13 33/33 (1.1-1.4M rows pass the
  default budget, peaks 1,067,940,239 / 1,165,465,175 /
  1,263,563,992 / 1,361,662,491 B, wall 47.9-59.2 s),
  gate14 **64/64**.

### Failed / untested / not taken (v14)

- No local MariaDB/MySQL load gate (none on this
  machine); MariaDB/MySQL JSON forms are synthetic
  server-shaped fixtures through the parser, as before.
  The MySQL `json`-column `\u` case is hand-made-files
  only by construction (server decodes on dump).
- JSON scalar / bare `\u` escapes in kept text, malformed
  JSON, and comment/DDL/header copies remain
  raw/canonical only (README + `kept_text` warning state
  it); percent/HTML encodings still not decoded.
- Bloom cap saturation past ~272 MiB needle spill per
  filter is untested at that scale here (no >8M-row run);
  the cost is candidate spill/time under the disk budget,
  exact verification unchanged. Multi-column
  multi-million-row shapes (~0.5-1 GiB) remain untested.
- Disk estimate remains a heuristic; extreme shapes past
  it refuse closed naming --disk-budget.

## Round 15 — ASCII-only JSON needle, hit kind, snapshot surroundings (2026-12-27)

Synthetic data only.
External review. Experimental,
unaudited `std.crypto`, no absence claim: the leak search
remains whole-value and bounded as stated in the README.
HMAC prefix stays `blood-mask/v6`, pseudonyms still join.

### What was fixed

- JSON-escaped non-ASCII leak: a masked `José Example` leaked when the kept copy
  was JSON-escaped inside text no whole-document JSON
  decode reaches -- nested JSON
  (`{"payload":"{\"t\":\"Jos\\u00e9 Example\"}"}`),
  JSON-lines, truncated JSON, and a log prefix
  (`ERROR {"t":"Jos\\u00e9 Example"}`). Reproduced first on
  v14: the nested shape passed (rc 0) plain and `--chunk`;
  the other three already refused in the plain SQL-literal
  spelling through the raw canonical form, but leaked
  hex-spelled. Fix: every non-ASCII original also stages
  its ASCII-only JSON form (ensure-ascii `\\uXXXX`,
  surrogate pairs above U+FFFF, the `\\/` variant when the
  original contains a slash, plus the SQL-escaped raw
  forms) in the decoded kept-value needle set, searched
  in the SQL-decoded kept value and in every JSON-decoded
  string; hex digits compare case-insensitively through
  the existing ASCII case-insensitive search. Pure-ASCII
  originals stage nothing extra, and the v13/v14 decoding
  stays (curly-quote and `\\u0041nna` cases still need it;
  malformed escaped ASCII `{"\\u0041nna":1,}` still passes
  raw-only). The trailing-space trimmed variant stages
  its ASCII form too. Gate15: all four shapes refuse with
  the sentinel output untouched, plain streaming, `--chunk`
  (in-memory pipeline), hex-spelled, MariaDB
  `longtext`+`json_valid` and MySQL `json` forms, and at
  spill scale (30k distinct long originals); the same four
  shapes with `José Other` pass in every mode. Uppercase
  `\\u00E9`, an emoji surrogate pair, `José/Example` in
  both `\\/` and plain-slash ensure-ascii spellings, and
  scoped `leak-ok=` (allowing the name source passes the
  nested shape, allowing another source still refuses)
  are covered. Bound, stated in README/help/receipt
  warning: a copy mixing raw non-ASCII bytes with `\\u`
  escapes for other characters of the same original in
  such a shape is not caught by this needle (whole-valid-
  JSON decoding still catches it there); percent/HTML and
  comment/DDL/header copies remain raw/canonical only.
- Refusal hit kind: leak refusals now
  add `hit=member_name` or `hit=value`, never the matched
  text. Member names of at least 4 bytes are decoded
  entries even when escape-free, decoded entries carry a
  kind through both pipelines (in-memory, streaming AC,
  short-needle Bloom and long-needle join paths), the
  JSON-decoded entries precede the whole SQL-decoded
  value, and the decoded search runs before the raw
  search so the attribution reported is the member name
  when that is where the match is. Gate15: masked `Price`
  against kept `{"price":10}` refuses `hit=member_name`
  and against `{"buyer":"Price"}` refuses `hit=value`,
  plain, `--chunk`, hex-spelled, escaped member/value
  (`\\u0050rice`), nested object, array value, MariaDB /
  MySQL `json` / varchar forms, 30k spill, and a 120k
  distinct-short-code Bloom-scale member case; neither
  `Price` nor `price` appears in stderr. Bound, stated in
  README: `hit=member_name` only for a decoded member
  name of a valid JSON document; a key inside
  malformed/nested JSON text reports `hit=value`.
- Snapshot view/trigger surroundings: real
  mysqldump/mariadb-dump dumps with a view or trigger
  refused `--snapshot` on the surrounding lines. Snapshot
  mode now accepts them by exact fragment shape
  (`cond_snapshot_fragment` classifier plus
  `snapshot_set_allowed`): conditional
  `/*!50001 DROP VIEW IF EXISTS ...*/`, the multi-line
  stand-in `CREATE VIEW ... AS SELECT 1 AS ...`, the
  saved/restore `SET @saved_cs_results` /
  `@saved_col_connection` / `@saved_cs_client` lines and
  their charset/collation assignments on a snapshot
  charset, the final `CREATE ALGORITHM=...` /
  `DEFINER=... SQL SECURITY ...` / `VIEW ... AS select
  ...` fragments, and for a trigger the same
  `/*!50003 SET ... */` lines plus
  `SET @saved_sql_mode = @@sql_mode`, the trigger's own
  `SET sql_mode = '<mode list>'`, its restore, and the
  split `/*!50003 CREATE*/ /*!50017 DEFINER=...*/
  /*!50003 TRIGGER ... BEFORE|AFTER
  INSERT|UPDATE|DELETE ON ... FOR EACH ROW ... */;;`
  fragments inside `DELIMITER ;;` (also without
  DELIMITER, and the plain-SET spellings). `!skip` lines
  are deduplicated per database/name/reason, so a view
  written twice (stand-in, then final) is named once; a
  view and trigger sharing a name both emit. No view or
  trigger body/definer/mode text appears in the stream.
  The SET lines are not modelled as session state:
  a following `'a\\b'` value still reads as `a\\b`.
  Gate15 synthetic server-shaped dump (table `g`, view,
  trigger, table `h` after): snapshot passes, view and
  trigger each named once in `!skip`, both tables counted
  with the `a\\b` value exact, mask/values still refuse
  the same dump. Unknown conditional fragments still
  refuse with empty stdout: GRANT, conditional CREATE
  PROCEDURE, `@saved_evil`, `character_set_results=gbk`,
  `sql_mode` naming `NO_BACKSLASH_ESCAPES`/`ANSI_QUOTES`,
  a lone CREATE or DEFINER fragment, malformed TRIGGER /
  DROP VIEW / VIEW fragments, arbitrary SET.
- 8M rows x 4 masked columns: id + email + phone + city masked,
  8M distinct values each (32M masked originals), kept
  note, input 756,690,159 B. **Passes** the default
  budget: rc 0, disk budget/estimate 7,019,926,631 B,
  `peak_observed` 6,941,896,043 B (~9.17x input, 99% of
  the default budget), wall 340.4 s, isolated RSS
  57.4 MiB (phases MiB: stream 4.0, distinct 8.8,
  collision 29.0, bloom built 42.0, bloom scan 46.0,
  leak 57.4); distinct counts exact per column, sampled
  originals absent, no work-dir leftovers, generated
  files deleted. A 1M-row smoke of the same shape:
  input 91,669,859 B, peak 858,861,523 B (9.37x input,
  83% of budget), 38.2 s, 25.9 MiB RSS. README keeps the
  three shapes distinct -- 1.4M rows four masked columns
  + kept note, 8M distinct-phone rows one masked column
  (40.1 MiB RSS, ~1.35 GB peak), and this 8M-row
  four-column shape -- and states the 99%-of-budget
  margin, so a slightly different shape at this size may
  refuse and need a raised `--disk-budget`. RSS at this
  shape is above the 50 MiB target the one-column phone
  shape meets; stated, not hidden.

### Gate results

- blood check ok; blood test 29/29 (new v15 unit tests:
  ASCII JSON modes/forms incl. slash and surrogate pair,
  member-name kind, snapshot fragment kinds and exact
  surrounding-SET forms); blood lint rc 1 (321 advice/
  warning lines, pre-existing style).
- gate 14/14 refused+sentinel, gate2 55/55, gate3 30/30,
  gate4 21/21, gate5 30/30, gate6 23/23, gate7 32/32,
  gate8 17/17, gate9 35/35, gate10 25/25, gate11 43/43,
  gate12 38/38, gate13 33/33 (1.1-1.4M rows pass the
  default budget; 1.4M peak 1,361,662,491 B, wall 63.1 s),
  gate14 64/64, gate15 **98/98**.
- Files: `main.blood`, `main_tests.blood`, `gate15.py`
  (new), `stress15.py` (new), `README.md`, `REPORT.md`,
  rebuilt `mask` binary, generated `fixtures15/`/`out15/`
  gate artefacts. Nothing else touched.

### Failed / untested / not taken (v15)

- No local MariaDB/MySQL server on this machine, so the
  snapshot surroundings and JSON-column forms are
  synthetic server-shaped fixtures built from the
  external real-server (MySQL 8.0.46 / MariaDB 10.11.14)
  report, not a local load gate; Delta-side exit 1 /
  `skipped_items` behaviour is the reviewer's check to
  re-run against this producer.
- Mixed raw/escaped non-ASCII spellings in nested /
  JSON-lines / truncated / log-prefix shapes, percent/
  HTML encodings, and comment/DDL/header copies remain
  outside the ASCII-needle bound (README states it).
  Originals whose escaped form exceeds the existing
  4 MiB escaped-form bound stage no ASCII form either.
- `hit=member_name` attribution is valid-JSON-document
  only; malformed/nested keys report `hit=value`.
  `leak_matches` can count a member-name entry and the
  whole decoded value separately for one logical key in
  transformed (e.g. hex) spellings; the hit kind follows
  the first reported match.
- Larger than 8M rows x 4 masked columns is untested;
  at that shape the default budget margin is 1%, and RSS
  (57.4 MiB) is above the one-column 50 MiB target.
  Bloom-cap saturation cost at still larger needle
  counts remains candidate spill/time under the disk
  budget, exact verification unchanged.
- Disk estimate remains a heuristic; shapes past it
  refuse closed naming --disk-budget.

## Round 16 — whole-text unescape, iterative JSON depth (2026-12-27)

Synthetic data only.
External review. Experimental,
unaudited `std.crypto`, no absence claim: the leak search
remains whole-value and bounded as stated in the README.
HMAC prefix stays `blood-mask/v6`, pseudonyms still join.

### What was fixed

- Short name after a JSON escape in non-document kept
  text: masked `Anna` leaked (rc 0,
  name in output, plain and `--chunk`) in
  `app.ERROR: mail failed {"body": "Hello,\nAnna"}`
  (literal backslash-n in the SQL-decoded text; the `n`
  before `Anna` is a word byte, so the short-needle
  boundary failed and no whole-document decode reached
  it), and likewise JSON-lines, truncated JSON,
  `payload={...}`, a BOM prefix, form data and
  JSON-in-JSON for ASCII/short names. Reproduced first on
  v15 for every shape. Fix: when the SQL-decoded kept
  value contains a backslash and was not decoded as a
  valid JSON document, the whole text is JSON-unescaped
  without a validity check (unknown escape decodes to the
  escaped byte, `\uXXXX`/surrogate pairs as in the
  single-string decoder), up to 3 passes, each pass
  searched as a `hit=value` entry with the same scoped
  tag, in both pipelines (`handle_value_s` streaming,
  spilling one entry at a time, and `handle_value`
  `--chunk`); a decoded JSON string entry that itself
  carries JSON text (`{`, `[` or `"` present) gets the
  same passes after every single-string entry, so
  JSON-in-JSON (incl. triple-nested) refuses while
  member-name attribution of the outer document is
  unchanged. The single-string decoding stays beside it
  and a valid JSON document keeps its level-aware result:
  `{"t":"\\nAnna"}` (literal escaped backslash-n) still
  passes, `\u0042Anna`/`BAnna`, cross-value-boundary and
  longer-word (`Annabelle`) controls still pass. The
  approximation false-refuses on the safe side, stated in
  README/help/receipt: `C:\nanna` as plain kept text
  refuses a masked `Anna`, a literal backslash-n in
  non-document kept text false-refuses a newline original
  (gate10 expectation flipped from its v10 pass), and
  malformed JSON / a JSON scalar / bare `\u` escapes in
  text now refuse via the passes (gate14 expectations
  flipped from their v14 raw-only passes). Percent/HTML
  encodings are still not decoded (`body=Hello%2C%0AAnna`
  passes, gate16 bound check). Gate16: `Anna` after
  `\n`/`\r`/`\t` and accented `José` after `\n`, each in
  log prefix, JSON-lines, truncated, JSON-in-JSON and
  form data, refuse plain + `--chunk` with the sentinel
  output untouched and the name absent from stderr; the
  same shapes with `Beth`/`María` pass in both modes.
  Payload/BOM/hex/MariaDB/MySQL-JSON/INSERT-SET forms,
  scoped `leak-ok=` independence (allow one source still
  refuses on the other, allow both passes, member-vs-value
  included) and `hit=member_name|value` reporting are
  covered, plus 30k-distinct spill shapes and 20k clean
  kept-backslash rows passing the default disk budget.
- JSON nesting depth: the recursive validity
  parser capped depth at 100 (`depth > 100` returned
  malformed), so a valid document nested deeper was
  treated exactly like malformed JSON and its strings
  were never decoded -- reproduced: `Anna` after `\n`
  inside 101/500 arrays and an escaped `Price` member
  name at object depth 101/500 leaked on v15, while
  99/100 refused. Fix: iterative explicit-stack validity
  (`json_status`: 0 malformed, 1 valid with every value
  at depth <= 100, 2 valid but deeper; depth = enclosing
  containers, so a scalar inside 100 arrays is depth
  100, the old boundary). Valid-but-over-limit documents
  are decoded and searched exactly like shallow ones
  (flat string scan, member names included, so a deep
  member still reports `hit=member_name`), whole-text
  passes still apply to non-document shapes, and the
  receipt counts kept over-limit values as
  `warning json_depth_over_limit=N`, distinguishing them
  from malformed JSON, which is never counted there and
  still refuses via the whole-text passes. A masked JSON
  column accepts a valid depth-500 document (fake is a
  shallow JSON string) and still refuses malformed JSON.
  Gate16 structural boundary: array depths 99/100/101/500
  and object-member depths 99/100/101/500 refuse
  (`hit=value` / `hit=member_name`), plain and `--chunk`
  at 101/500, other-name controls pass with the depth
  warning present exactly when over 100, in text, MySQL
  `json` and MariaDB `longtext`+`json_valid` forms;
  malformed-at-depth refuses and its clean control passes
  with no depth warning.
- Disk peak undercount: partition
  completion now observes live temp+spill files while the
  source and its partition files coexist
  (`process_spill_partition`, `partition_spill_file`), so
  `peak_observed` (and the budget check) no longer misses
  that peak on big-record files whose record count never
  reaches an 8192-record tick checkpoint. No estimate
  formula change; the whole-text passes spill at most
  ~3 extra copies of a backslash-bearing kept value,
  inside the existing decoded-kept allowance at tested
  shapes (20k clean kept-backslash rows pass the default
  budget, gate16).

### Gate results

- blood check ok; blood test 30/30 (new v16 unit test:
  whole-text passes incl. `\r`/`\t`/`\u`/unknown escape,
  nested-entry gate, iterative `json_status` boundary
  99/100/101/500 array + object member, malformed-at-depth
  status 0, kept-entry status/member kind at depth);
  blood lint rc 1 (321 advice/warning lines, same count
  as v15, pre-existing style).
- gate 14/14 refused+sentinel, gate2 55/55, gate3 30/30,
  gate4 21/21, gate5 30/30, gate6 23/23 (1M phones
  5.5 s, isolated RSS 20.1 MiB), gate7 32/32, gate8
  17/17, gate9 35/35, gate10 25/25, gate11 43/43,
  gate12 38/38, gate13 33/33 (1.1-1.4M rows pass the
  default budget; 1.4M peak 1,362,003,634 B, wall 64.5 s),
  gate14 64/64, gate15 98/98, gate16 **170/170**.
- Files: `main.blood`, `main_tests.blood`, `gate16.py`
  (new), `gate10.py`/`gate14.py` (flipped bound
  expectations above), `README.md`, `REPORT.md`, rebuilt
  `mask` binary, generated `fixtures16/`/`out16/` gate
  artefacts (plus regenerated gate10/gate14 artefacts).
  Nothing else touched.

### Failed / untested / not taken (v16)

- No local MariaDB/MySQL server on this machine, so the
  JSON-column forms and the depth behaviour are synthetic
  server-shaped fixtures through the parser, as before;
  whether a given server accepts/stores JSON nested
  deeper than 100 is not claimed (the masked fake is a
  shallow JSON string either way).
- Whole-text unescape is a conservative approximation:
  it false-refuses a literal backslash escape in plain
  kept text (`C:\nanna`, literal `\n` vs a newline
  original) and cannot distinguish escape levels outside
  a valid JSON document. Percent/HTML encodings and
  comment/DDL/header copies remain raw/canonical only.
  A decoded JSON string carrying form-data text without
  `{`/`[`/`"` (e.g. a literal `body=Hello,\nAnna` inside
  a valid document's string) gets no nested passes --
  that is the level-aware reading of that value.
- Backslash-heavy kept text at multi-million-row scale
  (whole-text pass spill vs the disk estimate) is
  untested beyond the 20k-row gate16 shape and the
  existing 1.4M-row/8M-row shapes, whose kept notes carry
  no backslashes; an extreme shape refuses closed naming
  --disk-budget rather than passing silently.
- Disk estimate remains a heuristic; shapes past it
  refuse closed naming --disk-budget.

## Round 17 — disk estimate 12x masked+kept term (2026-12-27)

Synthetic data only.
External review. Experimental, unaudited `std.crypto`, no absence
claim: the leak search remains whole-value and bounded as
stated in the README. HMAC prefix stays `blood-mask/v6`,
pseudonyms still join.

### What was fixed

- Disk preflight estimate: clean short-row
  dumps refused on the default budget -- 1M rows of short
  varchar id/email/phone/city plus a distinct kept note
  (55 MB in) needed ~765 MB against a ~705 MB default,
  the same shape with an 8/9-byte NULL note (53 MB)
  ~757 MB against ~687 MB, 1M accented rows with a kept
  JSON column (107 MB) ~1619 MB against ~1170 MB, and
  the 8M-row four-column shape sat at 99% of its default.
  Cause: live temp+spill scales with the number of values
  (fixed-size distinct/needle/span records per value),
  not with input bytes, and the masked+kept term of the
  estimate was only 3x input. Fix, as tested externally:
  that term is now 12x input (10x still left a 4M-row
  accented shape at ~94% of the default, so 12x), only
  when the policy has both keep and non-keep columns.
  Copy (input + 1 MiB), values (6x + 16 MiB) and snapshot
  (24x + 16 MiB advisory, no default budget) estimates
  are unchanged, as is the no-keep mask estimate.
  Explicit `--disk-budget` semantics are unchanged: a
  budget below the estimate still refuses preflight with
  nothing created (snapshot excepted, where it is a live
  cap), so raising the estimate also raises the smallest
  explicit budget that starts -- gate17 pins this (an
  explicit budget at the old 3x estimate on both 1M
  shapes refuses preflight naming the raised estimate;
  a budget at the estimate passes; the gate4 wide shape
  still exceeds even the raised budget mid-run, so the
  live-cap refusal is still exercised). The estimate
  remains a heuristic, not a bound: extreme shapes past
  it refuse closed naming --disk-budget. README's 8M-row
  numbers now state they were measured at 99% of the old
  default and are about half of the current default
  (~13.8 GB), not re-run at 8M rows under the 12x term.
- Escaped-copy shapes: masked
  `Smith & Budi` as `Smith \u0026 Budi` and `O'Example`
  as `O\u0027Example` in valid JSON, log prefix,
  JSON-lines and truncated JSON; `José Example` in
  JSON-in-JSON under a log prefix, with the outer
  document cut off after the name, with the inner
  document cut off, and 3-deep (plain and log-prefixed);
  half-escaped `José M\u00fcller` (raw é, escaped ü) in
  valid JSON, log prefix and JSON-in-JSON. Gate17 runs
  each plain and `--chunk` (refuse, sentinel untouched,
  original absent from stderr) with different-name
  controls passing in both modes.

### Gate results

- blood check ok; blood test 30/30 (cached; no unit-test
  change -- the estimate is a constant in run_stream,
  pinned exactly by gate17/gate12/gate13/gate4);
  blood lint rc 1 (321 advice/warning lines, same count
  as v16, pre-existing style).
- gate17 **56/56**: exact estimate formulas (mask
  keep+nonkeep base+12x, no-keep base only, scoped adds
  its term, copy/values/snapshot unchanged, snapshot
  explicit budget is a live cap), explicit budget tiny /
  estimate-1 refuses preflight with no leftovers, budget
  at estimate passes, 15 escaped-copy shapes refuse and
  4 controls pass (plain + `--chunk`), and both 1M-row
  shapes pass the default budget with room left while
  their peak exceeds the old 3x estimate:
  short varchar id/email/phone/city + distinct kept note
  59,002,645 B in, budget 1,271,762,810 B, peak
  813,002,645 B (63.9% of budget, 13.78x input; old
  estimate 740,739,005 B); accented masked columns +
  kept JSON text with a literal `\u` escape
  98,002,634 B in, budget 1,973,762,612 B, peak
  1,607,832,415 B (81.5% of budget, 16.41x input; old
  estimate 1,091,738,906 B). Wall times in that run
  (256.7 s / 59.4 s) were under heavy machine load and
  are not claimed.
- All prior gates re-run: gate 14/14 refused+sentinel,
  gate2 55/55, gate3 30/30, gate4 21/21 (estimate
  formula updated to 12x; wide shape still refuses
  mid-run over budget), gate5 30/30, gate6 23/23,
  gate7 32/32, gate8 17/17, gate9 35/35, gate10 25/25,
  gate11 43/43, gate12 38/38 (formula 12x), gate13
  33/33 (formula 12x; 1.1-1.4M rows pass default),
  gate14 64/64, gate15 98/98, gate16 170/170.
- Files: `main.blood` (v17 header + estimate term and
  comment), `gate17.py` (new), `gate4.py`/`gate12.py`/
  `gate13.py` (estimate formulas 3x -> 12x), `README.md`
  (estimate wording, explicit-budget bar, gate17 line,
  tested-size numbers), `REPORT.md`, rebuilt `mask`
  binary, generated `fixtures17/`/`out17/` gate
  artefacts (plus regenerated prior-gate artefacts).
  Nothing else touched.

### Failed / untested / not taken (v17)

- The 12x term is a recalibrated heuristic from the
  measured shapes above, not a bound and not a
  value-counting first pass: a shape with still shorter
  rows / more columns per byte can pass the estimate
  mid-run and refuse closed naming --disk-budget
  (gate4's wide shape does exactly that). Counting
  values in a first pass was not taken.
- Explicit `--disk-budget` below the estimate still
  refuses preflight rather than acting as a pure live
  cap (snapshot excepted): the smallest explicit budget
  that starts a masked+kept run is now the raised
  estimate, even for a shape whose actual peak is
  lower. Documented in README; semantics kept because
  no gate broke under them.
- Not re-run here: the 8M-row four-column shape and the
  4M-row accented shape under the 12x default (their
  peaks against the new default are arithmetic from
  the previously measured peaks, stated as such), the
  NULL-note 1M variant (probed at 200k rows only:
  peak 14.96x input, which the 12x term covers with
  room at 1M scale by arithmetic, not run), and
  any real-server load (no MariaDB/MySQL on this
  machine, as before).
- Disk estimate remains a heuristic; shapes past it
  refuse closed naming --disk-budget.

## Round 18 — explicit opt-in below disk preflight estimate (2026-12-27)

Synthetic data only.
External review
(a reviewer on v17, optional refinement, owner-approved):
the conservative estimate (masked+kept 12x input) left a
user who knows the free space between the actual peak
and the estimate unable to state it as a hard cap,
because an explicit `--disk-budget` below the estimate
refused preflight. Experimental, unaudited `std.crypto`,
no absence claim. HMAC prefix stays `blood-mask/v6`,
pseudonyms still join.

### Design

- Flag: `--disk-budget BYTES --disk-budget-below-estimate`
  (boolean companion), not a second budget flag
  (`--disk-budget-hard BYTES`). One budget value with one
  duplicate/parse path, the waiver is a separate explicit
  act that cannot be typed by accident while setting a
  number, and the receipt can name the waiver
  (`below_estimate_opt_in=used/unused`) independently of
  the amount. Either order in the prefix options works.
- Semantics: the flag waives only the preflight refusal
  (`disk_preflight_refuses` pure core, unit-tested). The
  budget then is the hard live cap exactly as before:
  checkpoint observation, reserve-before-write, atomic
  temp+rename output (sentinel untouched on any refusal),
  spill/temp cleanup on success and refusal. No flag =
  unchanged: default budget is the estimate, an explicit
  budget below it refuses preflight with nothing created
  (the refusal now also names the opt-in). Opt-in with a
  budget at/above the estimate is receipted
  `below_estimate_opt_in=unused`; a live-cap refusal
  under the waiver notes `below_estimate_opt_in=used`.
  The flag waives nothing else (leak refusal gated).
- Closed edges: opt-in without `--disk-budget` refuses
  (no cap to accept; the default is the estimate);
  duplicated flag/budget, zero/non-numeric budget,
  `--disk-budget-below-estimate=1`, and the flag after
  the mode all refuse rc 2. `--chunk`/`--split` refuse a
  stated budget with or without the flag (in-memory
  diagnostic, no disk cap to enforce -- refusing beats
  silently ignoring a hard cap; plain `--chunk` output
  is gated identical to the plain opt-in output).
  `--snapshot` refuses the flag as redundant: its
  `--disk-budget` is already a live cap only (no default
  budget, no preflight refusal), so the waiver would
  claim something that never happened; snapshot budget
  behaviour itself is unchanged (below-estimate passes,
  below-actual-need refuses on the live cap, stdout
  empty). `--copy`/`--values` take the same opt-in;
  `--check`/`--lex-only` preflight too (no disk receipt
  in those modes, as with an explicit budget before).

### Gate results

- blood check ok; blood test 30/30 (1 executed, 29
  cached; new asserts pin the preflight decision core:
  below-estimate refuses without opt-in, proceeds with
  it, at/above never refuses, snapshot never refuses
  preflight, used/unused distinction).
- gate18 **38/38**: default/at-estimate unchanged with
  no opt-in note; below-estimate without flag refuses
  preflight (sentinel, no leftovers, refusal names
  estimate + opt-in); opt-in both orders succeeds on a
  join fixture (same email same fake across tables,
  different email different fake, kept notes unchanged,
  originals absent, output byte-identical to the plain
  run, receipt used, peak <= budget < estimate);
  opt-in at estimate receipted unused; leak still
  refuses under opt-in. Scale shape (gate17 short-row
  shape at 50k rows, budget derived from the measured
  peak/estimate in-gate, not hard-coded): input
  2,950,365 B, estimate 79,197,368 B, peak
  40,650,365 B (51.3% of estimate, 13.78x input); mid
  budget 59,923,866 B refuses preflight without the
  flag and succeeds with it (peak unchanged, originals
  absent, kept notes present); budget at exactly the
  measured peak passes, peak-1 and peak/2 refuse on
  the live cap (sentinel untouched, no leftovers,
  refusal notes the opt-in, no preflight wording).
  Copy (below-estimate refuse / opt-in pass, identical
  output) and values (refuse with empty stdout / opt-in
  pass / below-need live-cap refuse) covered; snapshot
  unchanged + redundant-flag refusal; plain `--chunk`
  identical output, chunk/split + budget + opt-in rc 2;
  7 usage errors rc 2 with sentinel untouched;
  `--help`/README document the flag.
- blood lint rc 1 (321 advice/warning lines, same count
  as v17; the new preflight cores are `priv fn` so they
  add no bool-flag advice).
- All prior gates re-run on the final binary: gate
  14/14 refused+sentinel, gate2 55/55, gate3 30/30,
  gate4 21/21, gate5 30/30, gate6 23/23, gate7 32/32,
  gate8 17/17, gate9 35/35, gate10 25/25, gate11
  43/43, gate12 38/38, gate13 33/33, gate14 64/64,
  gate15 98/98, gate16 170/170, gate17 56/56 (both 1M
  shapes still pass the default budget; explicit budget
  at the old estimate still refuses preflight without
  the new flag).
- Files: `main.blood` (v18 header, preflight core +
  waiver, receipt/refusal notes, CLI flag + usage),
  `main_tests.blood` (preflight decision asserts),
  `gate18.py` (new), `README.md` (disk-budget opt-in
  section, snapshot redundancy note, gate18 line),
  `REPORT.md`, rebuilt `mask` binary, generated
  `fixtures18/`/`out18/` gate artefacts (plus
  regenerated prior-gate artefacts). Nothing else
  touched; 

### Failed / untested / not taken (v18)

- The waiver does not make the estimate a bound or the
  peak predictable: a below-estimate budget chosen from
  a different shape's peak can still refuse mid-run on
  the live cap (closed, output untouched). README says
  to leave margin unless the peak is known for that
  shape; budgeting at exactly a measured peak is gated
  for the same input/policy only.
- `--disk-budget-hard BYTES` as a single-flag spelling
  was not taken (two budget spellings would need
  conflict rules and could be typed by accident; see
  Design). No environment-variable or policy-file form.
- `--check`/`--lex-only` take the waiver for preflight
  but print no disk receipt (unchanged from an explicit
  budget there), so the waiver is not receipt-auditable
  in those two modes; they create no output/spill.
- Not re-run: the gate17 1M shapes under a
  below-estimate opt-in budget (the 50k shape plus
  peak/peak-1 pin the mechanism; the 1M default-budget
  runs are in gate17 above), any real-server load (no
  MariaDB/MySQL on this machine, as before), and a
  genuinely full disk (Blood std has no free-space
  query; preflight is budget vs estimate, live cap is
  observed temp+spill bytes).
- Disk estimate remains a heuristic; shapes past it
  refuse closed naming --disk-budget.

## Round 19 — quoted-text leak, explicit budget live cap, 18x estimate (2026-12-27)

Synthetic data only.
External review of
v17/v18, three remaining items. Experimental, unaudited
`std.crypto`, no absence claim. HMAC prefix stays
`blood-mask/v6`, pseudonyms still join.

### What was fixed

- Quoted text inside valid JSON (leak): a short original
  in SQL/error text quoted inside a valid JSON document
  leaked (rc 0, reproduced here before the fix):
  `{"sql":"insert into m values ('Hello,\\nAnna')"}`,
  `{"error":"ValueError: 'Hello,\\nAnna'"}`, and a
  `Bob O\\'Example` copy. The decoded JSON string entry
  carried a backslash escape but none of the
  whole-text-pass trigger bytes (`{`, `[`, `"`), so it
  was searched only as decoded, where `Anna` sits inside
  the longer token `\nAnna`. Fix as tested in review:
  byte 39 (single quote) joins the trigger test in
  `nested_unescape_passes`, so a decoded entry carrying
  quoted text gets the same up-to-3 whole-text unescape
  passes (both pipelines share the function, plain and
  `--chunk`). Clean quoted text and a Windows path in
  JSON (`{"path":"C:\\nanna..."}`) still pass; a quoted
  path segment (`O'Brien\nAnna`) can false-refuse, the
  safe side. The same text with no quote at all
  (`{"t":"Hello,\\nAnna"}`) still passes -- documented
  in README/help/receipt as a stated bound of the
  level-aware decoding, pinned in gate19, not claimed
  safe.
- Explicit budget = live cap only: an explicit
  `--disk-budget BYTES` is now simply the hard live cap
  in every mode and is never refused preflight for
  sitting below the conservative estimate (the v18
  opt-in form, made the default semantics). No budget
  still means the estimate; `--snapshot` still has no
  default. Checkpoint observation, reserve-before-write,
  atomic temp+rename output and spill cleanup are
  unchanged, so a budget between the actual peak and
  the estimate passes and a budget below the peak
  refuses cleanly mid-run (sentinel untouched, cleaned).
  Receipt: a below-estimate explicit budget is noted
  `below_estimate_budget=live_cap` beside
  budget/estimate/`peak_observed`; a live-cap refusal
  notes it too and now names the estimate.
  `--disk-budget-below-estimate` is kept accepted for
  compatibility as a documented no-op: it changes no
  enforcement, the receipt still notes
  `below_estimate_opt_in=used/unused` when it is given,
  and it is now accepted with `--snapshot` too (a no-op
  flag refusing in one mode only would be a trap; v18
  refused it there as redundant). It still needs an
  explicit `--disk-budget`, refuses duplicated, and
  refuses with `--chunk`/`--split` (a stated budget
  there cannot be enforced). No safety invariant breaks:
  the estimate was never a bound on actual free space
  (Blood std has no free-space query) -- it only gated
  starting; the live cap is the enforcement either way,
  and the default budget is unchanged in kind.
- Estimate 12x -> 18x: the masked+kept term of the
  default estimate is 18x input, for wider-script
  (Cyrillic/Arabic) names whose multi-byte needles spill
  more per input byte. Independent review measured,
  under the 12x-term default: 8M rows (757 MB in)
  passing at 58 MiB RSS / 6.9 GB disk peak (~50% of
  that default); 4M accented rows (437 MB in) passing
  at 70 MiB RSS / 7.6 GB peak (~95% -- the thin margin
  behind the raise); 1M short rows with a NULL note
  (53 MB in) passing with a 757 MB peak (~65%). README
  states those sizes as independent-review measured
  (no names), replacing the earlier not-re-run wording,
  and the gate17 1M shapes are now 50.0% / 62.8% of
  their defaults. Only the keep+non-keep term changes:
  copy/values/snapshot estimates are unchanged, and
  raising the term only raises the default -- an
  explicit budget no longer has a bar to clear.

### Gate results

- blood check ok; blood test 30/30 (9 executed, 21
  cached; asserts now pin `disk_budget_for`: explicit
  budget kept below/at/above the estimate, no budget =
  estimate, snapshot no default, compat-flag
  used/unused distinction).
- gate19 **67/67**: quoted-sql/error (`\n`/`\r`/`\t`),
  Bob O'Example (bare and SQL-quoted), accented José
  and quoted member-name shapes refuse plain and
  `--chunk` (sentinel untouched, `hit=value`, original
  absent from stderr), known-JSON-column shape too;
  clean quoted text, longer-word, Windows-path-in-JSON,
  quoted-path-clean and the no-quote bound pass plain
  and `--chunk`. Estimate formulas exact (keep+nonkeep
  base+18x, no-keep base, scoped +per-source, Cyrillic
  name, copy/values/snapshot unchanged); explicit
  below-estimate budget passes receipted live_cap with
  output identical to plain, compat flag passes
  receipted used with identical output, tiny budget
  refuses on the live cap naming the estimate. Scale:
  1M short rows (59,002,645 B in) default estimate
  1,625,778,680 B, peak 813,002,645 B (50.0%); explicit
  900,000,000 B budget (below estimate, no flag) passes
  as the live cap (originals absent, kept notes
  present); explicit 500,000,000 B stops cleanly on the
  live cap (sentinel untouched, no leftovers, no
  preflight wording). Help/README checks included.
- Updated gates: gate4 (tiny budget = live-cap refusal,
  18x estimate, wide shape explicit budget at the old
  12x estimate refuses mid-run), gate12 (18x estimate),
  gate13 (uncapped estimate read off a default run's
  receipt on ~12 MB input instead of a sparse-file
  preflight refusal), gate17 (18x formulas, explicit
  tiny/estimate-1/at-estimate live-cap semantics, both
  1M shapes on the 18x default), gate18 (below-estimate
  without flag passes receipted live_cap in
  mask/copy/values/check, snapshot + compat flag
  accepted, 18x estimate; 39 checks).
- blood lint rc 1 (321 advice/warning lines, same count
  as v18).
- All gates re-run on the final binary: gate 14/14
  refused+sentinel, gate2 55/55, gate3 30/30, gate4
  21/21, gate5 30/30, gate6 23/23, gate7 32/32, gate8
  17/17, gate9 35/35, gate10 25/25, gate11 43/43,
  gate12 38/38, gate13 33/33, gate14 64/64, gate15
  98/98, gate16 170/170, gate17 54/54 (short-1m peak
  813,002,645 B = 50.0% of the 1,625,778,680 B default;
  accent-json-1m peak 1,607,832,415 B = 62.8% of
  2,561,778,416 B), gate18 39/39, gate19 67/67.
  (First gate13/gate17 runs caught two gate-script
  bugs -- an input too small for the uncapped-term
  assertion and an unconditional unlink -- fixed in the
  gates and re-run green; no binary change.)
- Files: `main.blood` (v19 header, byte-39 trigger,
  live-cap budget selection + receipt/refusal notes,
  18x term, usage/help), `main_tests.blood` (budget
  selection asserts), `gate19.py` (new), `gate4.py`,
  `gate12.py`, `gate13.py`, `gate17.py`, `gate18.py`
  (semantics/estimate updates), `README.md` (quoted-text
  leak + no-quote bound, live-cap budget + compat flag,
  18x term, independent-review sizes, gate19 line),
  `DESIGN.md` (round 19 notes), `REPORT.md`, rebuilt
  `mask` binary, generated `fixtures19/`/`out19/` gate
  artefacts (plus regenerated prior-gate artefacts).
  Nothing else touched.

### Failed / untested / not taken (v19)

- The no-quote bound stands: `{"t":"Hello,\\nAnna"}`
  inside valid JSON still passes, as does any escaped
  copy with no quote/structure trigger in the decoded
  entry. Documented in README/help/receipt and pinned
  in gate19; closing it would mean unescaping every
  decoded entry, which would false-refuse the literal
  escaped-backslash-n and Windows-path shapes the
  level-aware decoding exists to pass.
- The estimate remains a heuristic, not a bound:
  shapes past the 18x default refuse closed on the live
  cap naming `--disk-budget`; an explicit budget below
  the actual peak likewise refuses mid-run (closed,
  output untouched), so budgeting from another shape's
  peak still needs margin.
- `--disk-budget-below-estimate` without an explicit
  `--disk-budget` still refuses (no stated cap for the
  compat flag to name); duplicated flag/budget and
  `--chunk`/`--split` with a stated budget still refuse.
- Not re-run here: the independent-review 8M/4M/1M
  shapes at their sizes (stated in README as measured
  in review under the 12x default; gate19 re-pins the
  mechanism at 1M rows and gate17 both 1M shapes on the
  18x default), any real-server load (no MariaDB/MySQL
  on this machine, as before), and a genuinely full
  disk (no free-space query in Blood std; the live cap
  is observed temp+spill bytes).

## Round 20 — latin1_swedish_ci + DEFAULT rule (v20–v20.3)

Synthetic data only. Package 0.20.3.

- latin1 is accepted only with `latin1_swedish_ci`:
  explicit, or implicit as the latin1 default
  collation when a latin1 charset declaration states
  no collation. It normalises in class 1 (PAD SPACE
  `_ci`: printable-ASCII lower-case + strip trailing
  spaces). Every other latin1 collation
  (`latin1_general_ci`, `latin1_bin`,
  `latin1_danish_ci`, ...) refuses in mask/values
  modes and is `unsupported_charset` in snapshot
  mode; a cross-charset pair (latin1 charset with a
  utf8mb4 collation, or `latin1_swedish_ci` on a
  utf8mb4 charset) likewise refuses / is
  unsupported. Non-ASCII values under the `_ci`
  class refuse unless the policy says `exact`:
  swedish folds y=ü, ä=æ, d=ð on the server, which
  class 1 never models.
- DEFAULT rule: on a non-keep column
  (mask/marker/null/fixed) only `DEFAULT NULL` and
  `DEFAULT ''` (plain empty string) pass. Every
  other DEFAULT value refuses naming the column:
  numbers (unquoted/negative/decimal/`0x`),
  `b''`/`x''`/`_latin1''`/`N''`/`('')`/`""`
  spellings, `TRUE`/`FALSE`, `CURRENT_TIMESTAMP`,
  expressions, non-empty strings. Keep columns are
  unaffected; keep-meta covers enum/set members and
  COMMENT only, never a DEFAULT.
- v20.1: the dump file itself must be UTF-8.
  `SET NAMES latin1 [COLLATE ...]` and
  `CHARACTER_SET_CLIENT=latin1` refuse (dump again
  with `--default-character-set=utf8mb4`; latin1
  tables in a utf8mb4 dump are fine), and a
  non-binary value that is not valid UTF-8 refuses
  naming the column, `exact` and kept columns
  included; binary columns/types keep their own
  byte rule.
- v20.2: snapshot mode accepts the trigger/view
  surrounding
  `SET character_set_client/results = latin1` (the
  charset the object was created in), remembers it,
  and refuses an INSERT before it is set back;
  `SET NAMES latin1` still refuses there. Decoded
  hex search covers every text type and
  `CHARACTER SET binary` text, with
  latin1/cp1252-transcoded variants. Everything
  outside INSERT values must be valid UTF-8: raw
  latin1 in a DEFAULT/COMMENT/ENUM/table comment/
  SQL comment refuses.
- v20.3: the one exemption to that UTF-8 rule is
  the trigger/view body itself. A CREATE
  TRIGGER/VIEW definition (conditional fragment or
  plain statement) in snapshot mode while
  `character_set_client` is latin1 may carry raw
  latin1 bytes (an accented string, 0xE9); it is
  named and skipped, nothing of the body is
  emitted. No surrounding SET, results-only
  latin1, a CREATE TABLE, or any other statement
  or fragment with raw latin1 still refuses.
- Numbers: `blood check` ok, `blood test` 30/30;
  gate20 147/147; all older gates pass (gate
  14/14, 2:55, 3:30, 4:21, 5:30, 6:23, 7:32,
  8:17, 9:35, 10:25, 11:43, 12:38, 13:33, 14:64,
  15:98, 16:170, 17:54, 18:39, 19:67).
- Untested: server load-back of this round, real
  latin1 values, 10GB, zero-date rows. Experimental,
  not production-safe; synthetic dumps only.
