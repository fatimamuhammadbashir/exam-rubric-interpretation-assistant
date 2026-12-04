# Exam Rubric Interpretation Assistant

A deterministic Python prototype that accepts an exam rubric, extracts its criteria, drafts student-facing explanations from rubric evidence, generates a human reviewer checklist, and flags internal rubric mismatches for review.

The assistant **never scores student work and never assigns a final grade**. Every explanation is a draft until a named human reviewer approves it, and even an approved analysis contains no grade.

This is the Project 6 FIP Beginner capstone. It uses only the Python standard library, makes no network calls, and requires no paid API or API key.

## What It Does

- **Rubric upload** - loads `.json`, `.md`, `.markdown`, or `.txt` rubric files with UTF-8 validation and a file-size limit.
- **Criteria extraction** - normalizes criterion IDs, titles, descriptions, points, declared weights, scoring levels, examples, and common errors without repairing contradictory values.
- **Explanation drafts** - creates one student-facing draft per criterion using the rubric's own description, every scoring level, examples, and common errors.
- **Reviewer checklist** - generates global and criterion-level checks for a qualified human reviewer; nothing is auto-checked by analysis.
- **Mismatch flags** - detects point, weight, duplicate-ID, missing-evidence, and scoring-level contradictions.
- **Human review gate** - critical mismatches block approval; warnings require an acknowledging note; approval covers explanatory wording only.
- **No-grade policy** - no student submission is accepted, no score is calculated, and `final_grade` remains `null` before and after review.
- **Sample data, tests, and demo** - includes two clean rubrics, one mismatched rubric, 185 automated tests, and a deterministic demo transcript.

## FIP Requirements

| Requirement | Implementation |
| --- | --- |
| Rubric upload | `src/loader.py` loads JSON and structured Markdown/plain text with extension, UTF-8, and size checks. |
| Criteria extraction | `src/criteria.py` extracts and normalizes all rubric fields while preserving declared values. |
| Explanation drafts with examples without changing rubric rules | `src/explanations.py` quotes descriptions, level descriptors, examples, and common errors verbatim. Missing examples are flagged, never invented. |
| Reviewer checklist | `src/checklist.py` creates six global checks plus four checks per criterion. |
| Flag rubric mismatches for human review | `src/validator.py` reports critical and warning flags with evidence; nothing is auto-corrected. |
| Never assign final grades without human review | `src/review.py` enforces a named human decision, blocks critical mismatches, and still leaves `final_grade` as `null`. |
| Sample data | `data/rubrics/` contains clean JSON, clean Markdown, and intentionally mismatched JSON rubrics. |
| Tests | 185 tests cover loading, extraction, validation, explanations, checklist, review, storage, rendering, CLI, and demo. |
| Demo | `python demo.py` runs the full flow and writes `outputs/demo_transcript.md`. |
| README | This document explains setup, decisions, safety rules, and limitations. |

## Live demo

**Rubric Lens:** https://fip-rubric-lens.vercel.app

The deployment is a static Vite build plus one Vercel Python function. Vercel functions use ephemeral `/tmp` storage, so analyses and reviews on the live site may reset when a function instance recycles. Use the local browser server for persistent data.

## Browser application (Rubric Lens)

The React client covers rubric input, sample rubrics, criterion and flag evidence, explanatory drafts, the reviewer checklist and the human review gate.

```bash
cd frontend
npm install
npm run build
cd ..
python rubrics.py serve-ui
```

Open `http://127.0.0.1:8000`. For frontend development, run the API in one terminal and `npm run dev` in `frontend/` (port 5177).

## Quick Start

Requires Python 3.10 or newer. The project was verified with Python 3.15.2.

```bash
# From the project folder
python -m unittest discover -s tests -v
python demo.py
```

The demo prints a deterministic transcript and writes the same content to `outputs/demo_transcript.md`. It uses no runtime files under `var/`.

Analyze the clean sample rubric:

```bash
python rubrics.py analyze data/rubrics/sample_rubric.json
```

Or use the module entry point:

```bash
python -m src analyze data/rubrics/sample_rubric.json
```

## Commands

| Command | Purpose |
| --- | --- |
| `python rubrics.py extract RUBRIC` | Show extracted criteria and source fields. |
| `python rubrics.py flags RUBRIC` | Show validation flags. Exits `1` when critical flags exist. |
| `python rubrics.py explain RUBRIC` | Print explanation drafts as Markdown. |
| `python rubrics.py checklist RUBRIC` | Print the human reviewer checklist. |
| `python rubrics.py analyze RUBRIC` | Run everything and save the analysis JSON. |
| `python rubrics.py review ANALYSIS --reviewer NAME --decision DECISION` | Record a human decision on a saved analysis. |

Useful options:

- `--json` prints machine-readable JSON.
- `--out PATH` writes an analysis, reviewed analysis, or Markdown artifact.
- `--markdown PATH` writes a full Markdown report from `analyze`.
- `--no-save` prevents the default runtime file from being written.
- `--root PATH` overrides the runtime directory for saved analyses and reviews.
- `--config PATH` loads a different configuration file.

Example review flow:

```bash
python rubrics.py analyze data/rubrics/sample_rubric.json --out var/analyses/biology.json
python rubrics.py review var/analyses/biology.json \
  --reviewer "Dr. Maya Chen" \
  --decision approved \
  --note "Checked points, weights, descriptors and examples against the department copy."
```

`--decision` accepts `approved`, `changes_requested`, or `rejected`.

Exit codes:

- `0` - command completed.
- `1` - `flags` found at least one critical mismatch.
- `2` - invalid input, blocked approval, or another expected error.

`analyze` still exits `0` for a mismatched rubric because it successfully produces a reviewable draft. Use `flags` when a non-zero validation exit code is needed.

## Rubric Upload Formats

### JSON

The canonical schema is:

```json
{
  "schema_version": "1.0",
  "exam": {
    "exam_id": "BIO-101-MID",
    "title": "Biology 101 Midterm",
    "subject": "Biology",
    "grade_level": "Grade 10",
    "total_points": 100,
    "passing_points": 60,
    "instructions": "Answer all sections.",
    "source": "Science Department"
  },
  "criteria": [
    {
      "criterion_id": "C1",
      "title": "Cell Structure and Function",
      "description": "Explains cell structures and their functions.",
      "max_points": 30,
      "weight_percent": 30,
      "levels": [
        {
          "label": "Exemplary",
          "points": 30,
          "descriptor": "Explains every required structure accurately."
        },
        {
          "label": "Developing",
          "points": 18,
          "descriptor": "Explains some structures with gaps."
        }
      ],
      "examples": [
        "A response might connect mitochondria to energy release."
      ],
      "common_errors": [
        "Naming an organelle without explaining its function."
      ]
    }
  ]
}
```

Required for useful analysis: an `exam` object and a `criteria` list. Each criterion should provide a title, description, maximum points, scoring levels, and at least one example. IDs and weights are optional; a missing ID receives a generated display ID and a warning, while a missing weight is computed for information only.

### Markdown or Plain Text

The structured Markdown format is:

```markdown
# Persuasive Essay

Exam ID: ENG-210
Subject: English
Grade Level: Grade 11
Total Points: 100
Passing Points: 60

## Thesis and Position
Criterion ID: E1
Max Points: 25
Weight Percent: 25
Description: States a clear, arguable position.
Example: A strong thesis argues for a specific change.
### Scoring Levels
- Exemplary (25): States a precise, arguable position.
- Proficient (20): States a clear position with a brief preview.
```

Rules:

- The first `# ` heading becomes the exam title.
- Metadata and criterion fields use `Label: value` lines.
- Each `## ` heading starts a criterion; an optional `Criterion:` prefix is removed.
- `Description:` may continue on following non-field lines.
- Repeat `Example:` for multiple examples, or use an `Examples:` section with bullets.
- Scoring levels use `- Label (points): descriptor` or `- Label | points | descriptor`.
- `.txt` files use the same parser as Markdown.

## Processing Pipeline

1. **Load** the file, verify extension, UTF-8 decoding, and size.
2. **Extract** metadata and criteria into a normalized internal record. Declared weights and points are preserved, not corrected.
3. **Validate** totals, weights, IDs, descriptions, levels, examples, and passing thresholds.
4. **Draft** one explanation per criterion using only rubric content.
5. **Build** a reviewer checklist with explicit action items.
6. **Gate** approval behind a named human decision. Critical flags block approval; warnings require a note.

The pipeline is deterministic. It does not call an LLM, make network requests, or generate free-form requirements.

## Criteria Extraction

Extraction preserves:

- Criterion IDs, titles, and descriptions.
- Maximum points.
- Declared weight percentages.
- Every scoring level and descriptor.
- Every rubric-supplied example.
- Common errors explicitly named in the rubric.

It also computes a points share (`max_points / total_points * 100`) for comparison. The computed share never replaces a declared weight. If the declared and computed values disagree, validation raises a flag.

A rubric without explicit criterion IDs gets display IDs such as `C1`, but the missing ID is reported as a warning. Duplicate declared IDs are preserved and flagged rather than silently renamed.

## Explanation Drafts

Each draft contains:

- A clear `DRAFT — HUMAN REVIEW REQUIRED` notice.
- The criterion ID, title, points, and weight information.
- The rubric description quoted as the requirement.
- Every scoring level and descriptor.
- The full-credit descriptor when one matches the criterion maximum.
- The rubric-supplied examples.
- Common errors only when the rubric supplies them.
- A rule-fidelity note confirming that the draft does not add requirements or change scoring.

The assistant does not invent examples. If a criterion has no example, the draft contains a reviewer placeholder and validation raises `missing_example`. If no level matches full credit, the draft says so and validation raises `no_full_credit_level`.

The draft's narrative framing is produced by fixed templates. All substantive requirements and examples come from the rubric.

## Rubric Mismatch Checks

Every flag includes a code, severity, scope, criterion reference where relevant, an explanation, evidence, and `requires_human_review: true`.

**Critical flags** block approval:

- `empty_rubric` - no criteria.
- `invalid_total_points` - total is missing, zero, or not numeric.
- `total_points_mismatch` - criteria do not sum to the declared total.
- `weight_sum_mismatch` - complete declared weights do not sum to 100% within tolerance.
- `weight_points_mismatch` - a declared weight disagrees with the points share.
- `invalid_weight_percent` - a declared weight is not numeric.
- `duplicate_criterion_id` - the same criterion ID appears more than once.
- `missing_criterion_title` - a criterion has no title.
- `missing_description` - a faithful explanation cannot be drafted.
- `invalid_criterion_points` - maximum points are missing or not positive.
- `invalid_level_points` - a scoring level has no valid point value.
- `level_points_out_of_range` - a level exceeds the criterion maximum or is negative.

**Warnings** require an acknowledging note before approval:

- `missing_exam_id`, `missing_exam_title`, `unsupported_schema_version`.
- `passing_points_out_of_range`.
- `incomplete_weights` - only some criteria declare weights.
- `duplicate_criterion_title`.
- `missing_criterion_id`.
- `missing_levels`.
- `duplicate_level_label`, `duplicate_level_points`.
- `no_full_credit_level`.
- `missing_level_descriptor`.
- `missing_example`.

The default weight tolerance is `0.1` percentage points in `config.json`.

Validation is structural and arithmetic. It does not attempt to detect contradictory claims buried in prose; that remains a human reading task.

## Reviewer Checklist

The checklist contains:

- Six global checks: points total, weights, examples, mismatch review, no-grade confirmation, and human approval.
- Four checks per criterion: point/weight consistency, description fidelity, example quality, and level/full-credit accuracy.

Every item starts with `checked: false` and no reviewer. Generating or viewing the checklist does not complete review.

The CLI `review` command records one decision for the whole analysis. When the decision is `approved`, the checklist items are marked checked under that reviewer's name because the command is the reviewer's explicit confirmation that the checklist was completed. The exported Markdown checklist remains available for item-by-item notes during the review.

## Human Review and No-Grade Policy

The assistant has no grading command and accepts no student submissions. It cannot produce a score or final grade.

The analysis contains:

```json
"grading": {
  "final_grade": null,
  "grades_assigned": false,
  "human_review_required": true,
  "policy": "This assistant interprets rubrics and drafts explanations only..."
}
```

Review rules:

- `approved` requires zero critical flags.
- Before recording any decision, the review gate recomputes validation from the stored rubric and compares flag counts, codes, and the content fingerprint. A stale or edited analysis is rejected; re-run `analyze` first.
- If warnings remain, approval requires a reviewer note acknowledging them.
- `changes_requested` and `rejected` always require a note.
- A reviewer's name is required and recorded with a UTC timestamp.
- Approval covers the explanation drafts only. It never authorizes a grade.
- An already-reviewed analysis cannot be reviewed again; re-analyze a corrected rubric.
- Even after approval, `final_grade` is `null`, `grades_assigned` is `false`, and grading remains a human responsibility.

The review record and history are stored in the reviewed analysis JSON. Reviewer identity is self-declared; this prototype has no authentication or signature infrastructure.

## Output Files

Runtime output is written under `var/` by default:

- `var/analyses/<analysis-id>.json`
- `var/reviews/<analysis-id>-review.json`

`var/` is ignored by Git. Use `--out` to choose an explicit path, `--markdown` for a full report, and `--no-save` for read-only inspection.

The demo writes only `outputs/demo_transcript.md`.

## Sample Data

| File | Purpose |
| --- | --- |
| `data/rubrics/sample_rubric.json` | Clean four-criterion Biology midterm, 100 points, 100% weights, eight examples. |
| `data/rubrics/sample_rubric.md` | Clean four-criterion persuasive essay in the Markdown format. |
| `data/rubrics/mismatch_rubric.json` | History rubric with five critical flags and three warnings for demonstrating the gate. |

The mismatch sample intentionally includes a 90-point criteria total against a declared 100, weights summing to 110%, a duplicate criterion ID, an out-of-range level, a mismatched weight, a missing example, no full-credit level, and an invalid passing threshold.

## Demo

```bash
python demo.py
```

The demo covers:

1. Uploading and extracting the clean JSON rubric.
2. Validating a clean rubric.
3. Printing a draft explanation with rubric examples and scoring levels.
4. Showing the 22-item reviewer checklist.
5. Loading the mismatched rubric and displaying its flags.
6. Approving the clean analysis through named human review.
7. Blocking approval of the mismatched analysis.
8. Confirming that no final grade was assigned.

Captured output: [`outputs/demo_transcript.md`](outputs/demo_transcript.md).

## Design Decisions

- **Rule-based, not generative.** The assistant must not accidentally invent requirements, examples, or grading language. Deterministic templates and verbatim rubric content are safer than free-form generation.
- **Source-first.** Declared points and weights are never silently corrected. Contradictions are surfaced for a human to fix in the source rubric.
- **No invented examples.** Missing examples and missing full-credit descriptors are explicit review actions.
- **Separate structural checks from judgment.** Arithmetic and duplicate checks are automated; prose contradictions and accessibility are left to the reviewer.
- **Fail closed.** Critical mismatches block approval. Warnings cannot be approved without a note.
- **No grades at all.** The safest interpretation of "never assign final grades without human review" is to keep grading entirely outside the tool.
- **Local-only processing.** No network calls, API keys, or paid services.
- **Traceability.** Analyses include a content fingerprint, stable ID, UTC timestamp, review history, and flag evidence.

## Limitations

- Only structured JSON and the documented Markdown/plain-text format are supported. PDF, DOCX, images, scanned rubrics, and arbitrary prose are not parsed.
- The Markdown parser expects headings and `Label: value` fields; formatting variations outside the documented template may fail.
- Validation cannot detect semantic contradictions that exist only in prose.
- The assistant does not judge whether an example is pedagogically strong; it checks that an example exists and quotes it.
- The assistant does not evaluate student work, calculate scores, or produce grades.
- Reviewer identity is self-declared. There is no login, signature, or institutional approval integration.
- The review gate detects stale or inconsistently edited analysis files by revalidation and fingerprint comparison, but these are not cryptographic signatures. Someone with write access could recompute every field.
- Accessibility, reading-level adaptation, translation, and localization are not automated.
- The CLI records a whole-analysis decision; item-level checklist notes must be kept in the exported Markdown or review note.
- Weights are compared with a 0.1 percentage-point tolerance; unusual rounding policies may require a config change.
- The tool cannot know whether the source rubric itself matches school policy. A qualified reviewer must confirm that.

## Tests

```bash
python -m unittest discover -s tests -v
```

The suite contains **185 tests** covering:

- Numeric parsing and criteria normalization.
- JSON and Markdown loading, BOM handling, invalid input, extensions, and size limits.
- Every critical and warning validation path.
- Explanation fidelity, examples, levels, weights, and missing-evidence behavior.
- Checklist counts, action items, and unchecked state.
- Full analysis structure, determinism, fingerprints, and no-grade guarantees.
- Human review approval, warning acknowledgement, rejection, changes requested, blocked approval, and stale/tampered analysis rejection.
- Atomic storage, path safety, rendering, CLI success and error paths, and the demo transcript.

## Project Structure

```text
06-Exam-Rubric-Interpretation-Assistant/
├── config.json
├── data/
│   └── rubrics/
│       ├── sample_rubric.json
│       ├── sample_rubric.md
│       └── mismatch_rubric.json
├── demo.py
├── outputs/
│   └── demo_transcript.md
├── rubrics.py
├── src/
│   ├── analysis.py
│   ├── checklist.py
│   ├── cli.py
│   ├── config.py
│   ├── criteria.py
│   ├── errors.py
│   ├── explanations.py
│   ├── loader.py
│   ├── render.py
│   ├── review.py
│   ├── storage.py
│   ├── time_utils.py
│   └── validator.py
├── tests/
└── README.md
```

## Privacy and Security

- No network access and no third-party dependencies.
- Sample rubrics are fictional and contain no student records.
- The tool does not accept student submissions or personal data.
- Uploads are size-limited and decoded as UTF-8.
- File names for runtime artifacts are sanitized, and writes are atomic.
- `var/` is excluded by `.gitignore`; no secrets or API keys are used.
- Reviewed analyses retain the reviewer name and note, so choose a review record location appropriate for your institution.

## Requirements

- Python 3.10 or newer.
- Standard library only.
- No environment variables, credentials, or external services.
