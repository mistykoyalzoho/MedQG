# MedQG

Generate original Step 2 CK practice questions from clinical notes. [Try a generated question](examples/step2-ck.md).

## Generate a Step 2 CK practice question

Run the commands from the repository root with Python 3. Set `OPENAI_API_KEY` in your shell
and set `ENGINE` to a chat-completions model available to your account. The Step 2 CK generator
uses the Python standard library. For another compatible provider, set `OPENAI_BASE_URL` to its
API base and supply that provider’s key and model. Choose a new output filename for each run.

```bash
python3 src/usmle/run.py batch-iter data/inputs/step2_ck_example.jsonl --output practice.jsonl
```

Each input row supplies a clinical note, a topic, and the single decision the question should test
(`clinical_note`, `topic`, `keypoint`). Use synthetic or de-identified notes suitable for your
configured provider. The synthetic example tests whether to image the bile duct or proceed directly to ERCP. A dilated duct makes ERCP tempting, but the patient has neither a stone visible in the duct nor the other high-risk findings. [ASGE clinical reference](https://www.asge.org/home/resources/publications/guidelines/asge-guideline-on-the-role-of-endoscopy-in-the-evaluation-and-management-of-choledocholithiasis)

Optional input fields let you request a specific `system`, `physician_task`, one or more
`disciplines`, and a `nutrition` flag. Use the labels in [the blueprint](src/usmle/blueprint.py).
Set `length` to `short`, `typical`, or `long` to select a band. Otherwise the batch mixes all three.

| Length | Words in the vignette and lead-in |
| --- | ---: |
| Short | 79 to 125 |
| Typical | 126 to 168 |
| Long | 169 to 209 |

These practice bands span the 10th through 90th percentiles of 115 standalone items in
the July 2023 public sample booklet. The median stem had 143 words. Across 590 options,
the median choice had three words. Longer choices make sense when the task calls for a
full response to a patient. The booklet includes narrative and chart cases. [Official sample booklet](https://www.usmle.org/sites/default/files/2021-10/Step2_CK_Sample_Questions.pdf) · [Measurement details](src/usmle/style_profile.py)

### Exam-style choices

A tempting wrong answer should become appropriate if one clinical fact changes. In the sample
case, direct ERCP would make sense if imaging showed a common duct stone. The learner must
decide whether the evidence already justifies that procedure. Each generated item identifies its
closest alternative and explains which finding separates it from the key.

A second model call answers the question without seeing the key or explanations. A third call
reviews the proposed answer and the distractors. A disagreement, a failed critique, or a
stem outside the requested length band triggers revision up to `--max-attempts` (default 3).
The JSONL keeps the final draft, the measured word counts, and the attempts. `model_reviewed`
and `needs_review` both require a clinician’s review. Measuring actual difficulty requires
learner responses, including how often each distractor is chosen.

### Blueprint and item-writing guidance

The generator writes standalone, patient-centered, one-best-answer practice questions.
The writer and reviewer use the patient's presentation to test a decision a physician would
make while practicing under supervision. A learner should be able to answer the lead-in
before seeing the options. Each distractor should be a credible alternative of the same kind
as the key. An educator should check the clinical reasoning and any time-sensitive recommendation
against a current clinical source before using an item with learners.
[NBME Item-Writing Guide, October 2024](https://info.nbme.org/rs/552-QHC-046/images/NBME_Item-Writing-Guide.pdf?version=0) ·
[USMLE Step 2 CK question formats](https://www.usmle.org/exam-resources/step-2-ck-materials/step-2-ck-test-question-formats)

The blueprint includes content systems, physician tasks, and clinical sciences. Nutrition has
a 15 to 20% exam target. A nutrition question also receives a system code. Clinical sciences can overlap,
so their percentages can exceed 100% in total. The mix in a practice bank depends on its source
cases. [Current USMLE Step 2 CK specifications](https://www.usmle.org/exam-resources/step-2-ck-materials/step-2-ck-content-outline-specifications)

To compare the generated bank with those ranges, run:

```bash
python3 -m src.usmle.coverage practice.jsonl
```

The report counts each model-reviewed draft once. It reports unresolved drafts separately.
A bank with no reviewed drafts has no coverage percentages.

## Original research components

MCQG-SRefine introduced question generation from clinical notes with iterative feedback. The original retrieval pipeline is preserved in [the research runner](src/usmle/archive/research_run.py). Its topic and test-point scripts use the original research environment. [Paper](https://arxiv.org/abs/2410.13191) · [Flow chart](usmle_flowchart.png)

### 1. **Topic Generation**

Generate topics relevant to a clinical note.

```bash
python3 src/usmle/topic_gen.py batch-iter <path_to_clinical_notes> ./data/prompt/usmle/topic_fewshot.jsonl
```

- `<path_to_clinical_notes>`: Path to the json file containing clinical notes.
- `./data/prompt/usmle/topic_fewshot.jsonl`: A JSONL file containing few-shot examples.

### 2. **Test Point Generation**

Generate key test points from a clinical note.

```bash
python3 src/usmle/keypoint_gen.py batch-iter <path_to_clinical_notes> ./data/prompt/usmle/keypoint_fewshot.jsonl
```

- `<path_to_clinical_notes>`: Path to the json file containing clinical notes.
- `./data/prompt/usmle/keypoint_fewshot.jsonl`: A JSONL file containing few-shot examples.

## Generated Data

The generated USMLE questions (both GPT-4 and MCQG-SRefine) and their GPT-4 LLM-as-judge comparison preferences (for both kinds of question ordering) can be found in `./data/gpt4_eval_data`
