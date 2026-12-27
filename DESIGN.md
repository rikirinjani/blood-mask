# blood-mask design — closed by default

Status: v1 was a **lossless parser only**; round 2 (below) adds
closed-by-default masking of one text column under a qualified
policy. Local only,
nothing published. All development and testing uses synthetic dumps;
never develop or test against a real dump.

## Why closed by default

The eventual tool masks sensitive values (emails, names, …) in a
mysqldump before the dump leaves the owner's hands. For that tool the
catastrophic failure is not crashing — it is **emitting a value it did
not understand, unmasked**. So the parser is built the other way round
from a typical SQL parser:

1. **Whitelist, not blacklist.** A statement is accepted only if it is
   one of the forms mysqldump is known to emit and this code explicitly
   validates. Everything else — `GRANT`, `CHANGE MASTER TO` (from
   `--master-data`), `FLUSH`, `CREATE TABLESPACE`, `BINLOG`, a bare
   `SELECT`, … — is a hard error, even if it is probably harmless.
   Adding a form is a deliberate, reviewed change, not a fallback.
2. **No partial output.** On any error nothing is written; a
   pre-existing output file is left byte-for-byte untouched. There is
   no "best effort" mode and no warn-and-continue: a warning on stderr
   does not stop an unmasked file from being shared.
3. **Every literal is accounted.** Each string literal in the input is
   classified exactly once: an INSERT/REPLACE value (maskable later) or
   a *body literal* (DDL defaults, enum members, routine/view bodies,
   `SET` values, literals inside `/*!…*/`). The invariant
   `strings == strings_in_values + body_literals` is checked on every
   run. Masking may only ship when body literals are either masked,
   allowlisted by rule, or cause refusal — they must never be silently
   passed through just because they were not in an INSERT.
4. **INSERT values must be literals.** Strings, prefixed literals
   (`_binary'…'`, `_utf8mb4'…'`, `X'…'`, `B'…'`, `N'…'`), numbers,
   `NULL`/`TRUE`/`FALSE`/`DEFAULT`, signed numbers. Function calls
   (`NOW()`), column references, expressions and `INSERT … SELECT` are
   refused: a masker cannot mask what it cannot see as a literal.
   Row widths must be consistent and match the column list if present.
5. **Lexing-changing sql_modes are refused.** If a `SET` (plain or in
   `/*!…*/`) mentions `NO_BACKSLASH_ESCAPES` or `ANSI_QUOTES`, the dump
   is refused, because those modes change what a string literal is.
   Guessing would risk mis-splitting values.
6. **Input ≠ output.** The CLI refuses identical input/output paths
   (string equality; different spellings of the same file are a known
   gap — see below). The original dump is never the thing overwritten.
7. **Local, no network, no telemetry.** One native binary, stdlib only.

## Lossless round-trip (the v1 gate)

The lexer is full-fidelity: whitespace and comments are tokens, every
input byte belongs to exactly one token, token spans must cover
`[0, len)` contiguously (checked), and the emitter concatenates token
slices in order. Before writing, the tool also byte-compares its own
re-emit against the input and refuses on any difference. So
"parsed OK" implies "re-emits byte-for-byte", which is what makes
future masking safe to diff: only masked value spans may change.

Statement splitting is `DELIMITER`-aware (`//`, `$$`, `;;`, …) and
parenthesis-aware; conditional comments `/*!40101 … */` are validated
(inner statement must start with `SET`/`CREATE`/`ALTER`/`DROP`/
`DEFINER`/`DEFAULT`/`IF`, or be a bare literal fragment like the GTID
`/*!80000 '+'*/`) and their inner literals are inventoried as body
literals. `CREATE TABLE` column names are extracted (constraint/index
segments excluded) so masking rules can later key on table.column.

## Accepted statement forms (v1)

`SET`, `USE`, `CREATE`/`DROP` of TABLE/VIEW/TRIGGER/PROCEDURE/
FUNCTION/EVENT/DATABASE/SCHEMA/INDEX, `ALTER` of the same family,
`LOCK TABLES`/`UNLOCK TABLES`, `START TRANSACTION`, `COMMIT`,
`BEGIN`, `ROLLBACK`, `INSERT`/`REPLACE` (VALUES/VALUE rows, SET form,
`ON DUPLICATE KEY UPDATE` with literal/`VALUES(col)`/column-ref
assignments), `DELIMITER` directives, and `/*!…*/` fragments of the
above. `CREATE TABLE … LIKE` is accepted (no columns known — masking
must treat its INSERTs by column list or refuse); `CREATE TABLE …
AS SELECT` is refused.

## Known gaps / refusals to revisit before masking

- `CHANGE MASTER TO …` (`--master-data`) and other unlisted mysqldump
  options refuse. Each needs an explicit decision, not a blanket pass.
- Body literals (routine/view/DDL/`SET`) are counted, not yet masked
  or allowlisted. A trigger body containing a real email would
  currently round-trip untouched — fine for v1 (no masking claim),
  blocking for any masking release.
- `CREATE TABLE … LIKE` gives no column names; INSERTs without a
  column list into such a table cannot be keyed by column.
- Same-file check is path-string equality only (no canonicalisation,
  no symlink/hardlink detection).
- Whole file is read into memory; no streaming yet. (3.2 MB / 60k-row
  synthetic insert round-trips in ~33 ms, so this is not urgent.)
- Double-quoted strings are lexed as strings (mysqldump's default
  mode); `ANSI_QUOTES` dumps refuse rather than reinterpret.
- Identifiers starting with `$` refuse (so `DELIMITER $$` lexes);
  `$` inside an identifier is fine.

## Masking roadmap (not in v1)

Per table.column rules; deterministic pseudonyms so joins/FKs stay
consistent across tables; only value token spans are rewritten, all
other bytes identical; refusal if a rule names a table/column not
found, if body_literals > 0 without an allowlist decision, or if any
INSERT targets a table with no known columns and no column list.
Gate before any real use: round-trip gate still 20/20, plus masked
fixtures where every non-value byte is unchanged and every targeted
value is gone.

## Round 2 (reviewer seq 708 / reviewer seq 709): values, policy, one column

Judged critiques, taken unless noted:

- **Parsed values, not bytes (reviewer check 1).** `--values` prints
  db/table/column/row/kind/value in hex, decoded (escapes, doubled
  quotes, hex/binary/prefixed). No MariaDB/MySQL/docker exists on
  this machine, so `gate2.py` compares against hand-written
  expected bytes from MySQL literal semantics. That is an
  independent oracle but weaker than loading into MariaDB and
  comparing `SELECT HEX()`; the server check remains untested.
- **Marker test (reviewer check 2).** Policy action `marker` replaces
  a whole column (`MARKER`, numeric `0`); gate2 repeats it for
  every column of a 3-column table (reordered INSERT column list)
  and diffs `--values` before/after: only that column changes.
- **Originals outside rows (reviewer A).** Mask/values mode refuses
  triggers, views, routines, events, `DELIMITER`, DEFINER/conditional
  fragments, generated columns, and any body literal in CREATE
  TABLE (DEFAULT/ENUM/COMMENT/partition). JSON columns cannot be
  masked (non-text refuses); kept JSON containing a masked
  original is caught by the final search. That search is
  Aho-Corasick, ASCII case-insensitive, whole output file, before
  the atomic write. Values shorter than 4 bytes are not searched
  (false positives) — a stated gap.
- **Collation (reviewer B, reviewer).** Normalisation follows the column
  collation: known PAD SPACE `_ci` folds ASCII case + trailing
  spaces, `_bin` is raw. `utf8mb4_0900_ai_ci` (NO PAD), unknown
  collations, unresolved collation, mixed normalisation classes
  in one domain, and non-ASCII under `_ci` all refuse instead of
  approximating accent folding. Pseudonym length vs `varchar(n)`
  and distinct counts per domain are checked; collisions refuse.
- **Qualified policy identity (reviewer).** Policy keys are
  backtick-quoted `(database, table, column)` triples, never bare
  names split on dots. Current database is tracked through `USE`;
  qualified writes interleaved across databases resolve by
  identity. Every created column needs an explicit disposition
  and every policy must name a real column, else refusal with no
  output. Counts are reported without original values. A `drop`
  disposition is **not** implemented (it would need DDL rewrite);
  unknown actions refuse.
- **Session state (reviewer).** `SET` in mask/values mode is an
  allowlist of the exact mysqldump header/footer forms, plain and
  inside executable `/*!...*/` comments. `SQL_MODE` is tightened
  in every mode: only save / `'NO_AUTO_VALUE_ON_ZERO'` / `''` /
  restore are accepted, so `NO_BACKSLASH_ESCAPES`, `ANSI_QUOTES`,
  SESSION/GLOBAL forms and other modes refuse before any output.
  `SET NAMES` accepts utf8mb4/utf8 only; big5/gbk/sjis character
  sets refuse in DDL too (0x5c trail bytes).
- **Streaming split tests (reviewer C), partially.** The lexer is
  incremental (`--chunk N`, `--split K`): pieces are lexed with a
  3-token holdback (widest merge is number+`e`+sign) and
  unterminated-token holdback, producing the identical token
  stream for chunk sizes 1/2/3/7 and every split point of the
  oracle fixture (1151 splits), plus a Blood unit test over a
  tricky corpus at every split. This is split-invariance, **not**
  bounded-memory streaming: input, tokens, needles and the
  Aho-Corasick trie are all in memory (60k-row / 2 MB synthetic
  mask: ~130 MiB peak RSS). reviewer's 1 GB under 50 MB and single
  16 MB value gates are not met and remain the next round.
- **Output (reviewer D).** Mask output is `write_atomic`
  (temp + rename) after the leak search; refusal writes nothing
  and leaves a pre-existing output untouched.
- **Not taken:** refusing dumps without a `-- Dump completed`
  line. A footer comment is not an integrity proof and
  `--skip-comments` dumps legitimately lack it; a cut-off dump
  that ends mid-statement already refuses. Revisit if a real
  dump source is ever in scope.
- **Key handling.** HMAC key comes from `BLOOD_MASK_KEY` in the
  environment; no key, no mask action. Pseudonyms are
  pseudonymised, not anonymous.

## Round 3 — streaming, server oracle, collation rule (2026-12-27)

Per reviewer seq 719 / reviewer seq 721. Judgement: take both.

- **Streaming normal mode.** Fixed 256 KiB I/O buffers; INSERT
  VALUES rows are processed one row at a time inside a single
  extended INSERT (no per-row receipts kept); other statements
  are buffered with explicit caps (8 MiB / 200k tokens, refusal
  beyond). One token is capped at 17 MiB, so a 16 MiB literal
  fits and an 18 MiB one refuses. `--chunk`/`--split` retain the
  v2 in-memory pipeline purely as a split-invariance diagnostic;
  `--lex-only` counts streaming tokens (reviewer's lexer-alone probe).
- **Spill, not RAM, for set-shaped state.** Distinct-value,
  needle (masked-original) and pseudonym-collision records are
  appended to temp spill files beside the output and partitioned
  recursively above 1 MiB leaves. The final leak search is
  Aho-Corasick in memory only under a 256 KiB needle cap; beyond
  it, a 12 MiB Bloom filter over needle prefixes produces
  candidates that are verified exactly against the output, and
  short needles (<8 bytes) are searched in AC batches. All spill
  and temp files are removed on success and on refusal.
- **Atomicity.** Output is a temp file renamed only after every
  check passes. Oversized token, EOF/malformed mid-INSERT and a
  simulated disk-write failure (RLIMIT_FSIZE) all leave a
  pre-existing destination byte-identical with no temp/spill
  leftovers (gate3).
- **Server oracle.** reviewer's MariaDB 10.11 measured rows (seq 721)
  are a gate3 fixture: rows 1-7 HEX exact, including `\%`/`\_`
  keeping the backslash while `\q` drops it, the `\'` swallow in
  row 1, `_binary`/`0x`/`X''` decoding and empty-vs-NULL. The
  `NO_BACKSLASH_ESCAPES` file refuses (closed), as reviewer allowed.
  Still no local server; MySQL 8 behaviour is untested.
- **Collation rule (reviewer measured).** Printable ASCII only:
  tested PAD SPACE `_ci` (general/unicode/unicode_520/
  uca1400_ai) = lower-case + strip trailing spaces;
  `general_nopad_ci` = lower-case only; `_bin` = raw bytes.
  Everything else — 0900_ai_ci, non-ASCII/non-printable under
  `_ci` (trailing tab included) — refuses naming the column,
  unless the policy adds `exact` for exact-bytes normalisation.
  Accent folding is never approximated; café != cafe under exact.
- **JSON / NULL distinctions (reviewer).** Whole-column JSON masking
  only; original must validate as JSON, fake is a JSON string so
  MariaDB's json_valid check still passes. SQL NULL stays NULL,
  JSON `null`, `''` and `'NULL'` are masked distinctly. Nested
  JSON policy refuses.


## Round 5 notes (reviewer seq 776 / reviewer seq 778)

Server gate passed (MariaDB 10.11.14 + MySQL 8.0.46). Link
domains are explicit for correlation: no domain means the
qualified column is its own domain; the HMAC message carries
domain + normalisation version/class; key via private
--key-file or env, never CLI/logs/receipt. Fake length is a
per-link-group policy choice (len=15..31) with exact truncated
collision refusal. FOREIGN KEY pairs must be kept together or
masked in one domain, validated at end of dump. 0900_ai_ci is
lower-case-only norm; MariaDB longtext+json_valid(same column)
is JSON. See REPORT.md round 5.

## Round 6 notes (reviewer seq 788 / reviewer seq 791)

Fake is m-<base36> (len15=67 bits); collation class is not in
the HMAC message (normalised bytes only, mixed classes still
refuse in-run); --namespace scopes domains, keys >=32 bytes,
receipt key_id + safe_1pct per group; kept enum/default/
comment literals pass, masked ones refuse; GTID refusal names
--set-gtid-purged=OFF. See REPORT.md round 6.

## Round 7 notes (reviewer seq 804 / reviewer seq 803)

Memory was a measurement artifact plus one real quadratic:
isolated 1M phones peak 11.2 MiB (gate parents inflated
RUSAGE_CHILDREN via vfork); short-needle AC batches rescanned
the output per batch. v7 stages one needle per distinct
value, dedups short needles, sizes the Bloom adaptively
(12 MiB cap), takes the Bloom candidate path for short
needles at scale with hash-map exact verify, and prints
phase VmHWM under BLOOD_MASK_DEBUG_RSS=1. Leak search skips
replacement and named leak-ok kept spans, requires a word
boundary for 4-7 byte needles (Rosemont passes, 'call Rose'
refuses), attributes refusals by column+count, and counts
too-short originals per column. `null`/`fixed:VALUE` cover
date/number columns with type + NOT NULL checked at CREATE
TABLE; mask on non-text refuses by name. key_id is 32 hex;
key length is not entropy. COMMENT/enum metadata on a
masked column refuses without keep-meta. Collation
migration is receipt-compare: norm classes printed, joins
not guaranteed preserved. HMAC prefix stays blood-mask/v6.
See REPORT.md round 7.

## Round 8 notes (reviewer seq 813 / reviewer seq 814)

Constraint completeness for constant dispositions: fixed:/
marker refuse at CREATE TABLE on any PRIMARY/UNIQUE key
column (inline, table-level, CONSTRAINT form, composite,
serial implicit unique), naming the key; plain KEY passes;
null on a unique nullable column passes (many NULLs). CHECK
over any non-keep column (incl. fixed, incl. referencing
another field) already required named check-ok. FK child
null is receipted fk_child_null=relationship-removed.
HMAC-SHA256: RFC 4231 cases 1/2 + larger-than-block key in
unit tests, fake cross-checked against Python hmac in gate8;
Blood std.crypto unaudited upstream, labelled experimental /
not production-safe in help and receipt. Leak limits and the
leak-ok whole-column switch-off are in the help text.
See REPORT.md round 8.

## Round 19 notes

Quoted text inside valid JSON: a decoded JSON string entry
carrying a single quote gets the same whole-text unescape
passes as one carrying JSON structure (`{`, `[`, `"`), so
SQL/error text quoting `'Hello,\nAnna'` and a
`Bob O\'Example` copy refuse. The trigger stays a byte
test on the decoded entry, not a SQL parser: clean quoted
text and a Windows path in JSON pass, a quoted path
segment can false-refuse (safe side), and the same escaped
text with no quote or structure around it still passes --
a stated bound of the level-aware decoding.

Disk budget: an explicit `--disk-budget` is the hard live
cap in every mode and is never refused preflight for
sitting below the conservative estimate; the estimate is
only the default when no budget is stated (snapshot: no
default). The v18 `--disk-budget-below-estimate` flag is
kept as a documented compatibility no-op (same receipt
note, no enforcement change) so older command lines keep
working; a below-estimate budget without it is receipted
`below_estimate_budget=live_cap`. The masked+kept term of
the default estimate is 18x input (was 12x) for
wider-script names and the thin margin independent review
measured on an accented shape. See REPORT.md round 19.
