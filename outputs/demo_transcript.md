Exam Rubric Interpretation Assistant - Demo
===============================================
Deterministic rubric extraction, draft explanations and human review.

1. Upload and extract the rubric
-----------------------------------------------
Source: sample_rubric.json (json format)
Exam: BIO-101-MID - Biology 101: Cells and Genetics Midterm
Criteria: 4 | Points: 100 declared / 100 criteria total | Declared weights: 100%
  C1: Cell Structure and Function - 30 points, 30%
  C2: Cell Division - 25 points, 25%
  C3: Genetics and Inheritance - 30 points, 30%
  C4: Scientific Explanation and Evidence - 15 points, 15%

2. Validate the clean rubric
-----------------------------------------------
Flags: 0 critical, 0 warning(s).
Structural and arithmetic checks found no mismatch.

3. Draft explanation with rubric-supplied examples
-----------------------------------------------
**DRAFT — HUMAN REVIEW REQUIRED. No grade has been assigned.**

**Criterion C1: Cell Structure and Function — 30 points**
Weight: 30%.

**What the rubric asks:** Explains the structure and function of the cell membrane, nucleus, mitochondria, and chloroplasts, and connects each structure to a specific cellular process.

**Full-credit descriptor:** Exemplary (30 points): Explains all four structures accurately, connects each to a specific process, and uses precise scientific vocabulary.

**Scoring levels from the rubric:**
- **Exemplary (30 points):** Explains all four structures accurately, connects each to a specific process, and uses precise scientific vocabulary.
- **Proficient (24 points):** Explains all four structures accurately and connects most of them to a cellular process.
- **Developing (18 points):** Describes most structures but includes one or two inaccuracies or leaves some connections incomplete.
- **Beginning (10 points):** Names some structures with limited or inaccurate explanations.

**Rubric-supplied examples:**
- A full-credit response might explain that the cell membrane controls what enters and leaves the cell while the mitochondria release energy from glucose.
- A labeled diagram earns credit only when each label is paired with an accurate function.

**Common errors named in the rubric:**
- Confusing chloroplasts with mitochondria.
- Naming an organelle without explaining its function.

*Rule note: This draft uses only the rubric's own description, level descriptors, examples, and common errors. It does not add requirements or change the scoring rules.*

4. Reviewer checklist
-----------------------------------------------
Items: 22 | To verify: 22 | Action required: 0 | Checked: 0
The checklist starts unchecked; generating it does not complete review.

5. Flag mismatches in a second rubric
-----------------------------------------------
Source: mismatch_rubric.json | 5 critical, 3 warning(s)
  [critical] total_points_mismatch (exam): The exam declares 100 points but the criteria sum to 90.
  [critical] weight_sum_mismatch (exam): Declared weights sum to 110%, not 100%.
  [critical] level_points_out_of_range (criterion C1): Scoring level `Exemplary` has 45 points, outside the 0-40 criterion range.
  [critical] duplicate_criterion_id (criterion C1): Criterion ID `C1` is also used by criterion 1.
  [critical] weight_points_mismatch (criterion C3): The declared weight 40% does not match the points share (20%).
  [warning] passing_points_out_of_range (exam): The passing threshold 105 is outside the valid point range.
  [warning] missing_example (criterion C1): The criterion has no rubric-supplied example. The assistant will not invent one.
  [warning] no_full_credit_level (criterion C1): No scoring level matches the criterion maximum points, so the full-credit explanation cannot quote an exact descriptor.
The mismatched rubric remains a draft and cannot be approved as-is.

6. Human review gate
-----------------------------------------------
Reviewer: Dr. Maya Chen
Decision: approved
Review status: approved
Explanation status: approved_for_use
Checklist items checked: 22
Final grade: None (not assigned)

7. Approval is blocked when critical mismatches remain
-----------------------------------------------
Blocked: Approval blocked: 5 critical rubric mismatches must be resolved and the rubric re-analyzed. Codes: duplicate_criterion_id, level_points_out_of_range, missing_example, no_full_credit_level, passing_points_out_of_range, total_points_mismatch, weight_points_mismatch, weight_sum_mismatch.

8. Safety check
-----------------------------------------------
- No student work was scored.
- No final grade was assigned before or after human review.
- Examples came from the rubric; none were invented.
- The source rubric must be corrected or updated before re-analysis.
- All processing was local and used only the Python standard library.
