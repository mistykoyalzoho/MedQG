"""Current official USMLE Step 2 CK content specifications.

Ranges are percentages of items per test as published by USMLE. System and
discipline labels follow the official Step 2 CK content page; the page groups
Nutrition and social sciences with system content in its first table.
"""

from copy import deepcopy


STEP2_CK_BLUEPRINT = {
    "exam": "USMLE Step 2 Clinical Knowledge (CK)",
    "systems": [
        {"name": "Nutrition", "min_pct": 15, "max_pct": 20},
        {
            "name": "Social Sciences: Legal/Ethical Issues & Professionalism/Systems-based Practice & Patient Safety",
            "min_pct": 10,
            "max_pct": 15,
        },
        {"name": "Renal & Urinary System & Reproductive Systems", "min_pct": 7, "max_pct": 13},
        {"name": "Cardiovascular System", "min_pct": 6, "max_pct": 12},
        {"name": "Musculoskeletal System/Skin & Subcutaneous Tissue", "min_pct": 6, "max_pct": 12},
        {"name": "Behavioral Health", "min_pct": 5, "max_pct": 10},
        {"name": "Blood & Lymphoreticular/Immune Systems", "min_pct": 5, "max_pct": 10},
        {"name": "Gastrointestinal System", "min_pct": 5, "max_pct": 10},
        {"name": "Nervous System & Special Senses", "min_pct": 5, "max_pct": 10},
        {"name": "Respiratory System", "min_pct": 5, "max_pct": 10},
        {"name": "Multisystem Processes & Disorders", "min_pct": 4, "max_pct": 8},
        {"name": "Endocrine System", "min_pct": 3, "max_pct": 7},
        {"name": "Pregnancy, Childbirth & the Puerperium", "min_pct": 3, "max_pct": 7},
        {
            "name": "Biostatistics & Epidemiology/Population Health/Interpretation of Medical Literature",
            "min_pct": 3,
            "max_pct": 5,
        },
        {"name": "Human Development", "min_pct": 2, "max_pct": 4},
    ],
    "physician_tasks": [
        {"name": "Patient Care: Diagnosis", "min_pct": 16, "max_pct": 20},
        {"name": "Patient Care: Laboratory/Diagnostic Studies", "min_pct": 13, "max_pct": 17},
        {"name": "Patient Care: Mixed Management", "min_pct": 12, "max_pct": 16},
        {"name": "Patient Care: Pharmacotherapy", "min_pct": 8, "max_pct": 12},
        {"name": "Patient Care: Clinical Interventions", "min_pct": 6, "max_pct": 10},
        {"name": "Patient Care: Health Maintenance/Disease Prevention", "min_pct": 5, "max_pct": 10},
        {"name": "Patient Care: Prognosis/Outcome", "min_pct": 5, "max_pct": 9},
        {"name": "Systems-based Practice & Patient Safety", "min_pct": 5, "max_pct": 7},
        {"name": "Professionalism", "min_pct": 5, "max_pct": 7},
        {"name": "Practice-based Learning & Improvement", "min_pct": 3, "max_pct": 5},
        {"name": "Medical Knowledge: Applying Foundational Science Concepts", "min_pct": 0, "max_pct": 0},
        {"name": "Patient Care: History and Physical Exam", "min_pct": 0, "max_pct": 0},
    ],
    "disciplines": [
        {"name": "Medicine", "min_pct": 55, "max_pct": 65},
        {"name": "Pediatrics", "min_pct": 17, "max_pct": 27},
        {"name": "Obstetrics & Gynecology", "min_pct": 10, "max_pct": 20},
        {"name": "Psychiatry", "min_pct": 10, "max_pct": 15},
        {"name": "Surgery", "min_pct": 5, "max_pct": 15},
    ],
    "sources": [
        "https://www.usmle.org/exam-resources/step-2-ck-materials/step-2-ck-content-outline-specifications",
        "https://www.usmle.org/sites/default/files/2022-01/USMLE_Content_Outline_0.pdf",
        "https://www.usmle.org/sites/default/files/2022-01/USMLE_Physician_Tasks_Competencies_2.pdf",
    ],
    "notes": [
        "USMLE states that percentages may change at any time.",
        "Nutrition items are also coded to a system content category; the ranges are not mutually exclusive.",
        "Clinical science discipline totals may exceed 100% because items can be classified to multiple sciences.",
        "The 0% physician-task categories are identified by USMLE as covered in other Step exams or as underlying concepts assessed through patient-care items.",
        "Human Development includes normal age-related findings and care of the well patient.",
    ],
}


def load_blueprint():
    """Return a fresh dict so callers can safely customize a generation request."""
    return deepcopy(STEP2_CK_BLUEPRINT)
