"""Keyword-based classification of reason_for_recall into cause families and subcategories."""

import re

UNCLASSIFIED = ("Unclassified", "Unclassified")
GMP_UNSPECIFIED = ("GMP & process controls", "GMP deviation (unspecified)")

VAGUE_PREFIX = (
    r"\bc?gmps?\b"  # "cgmp deviation(s)", "gmp deviations", "cgmps deviations"
)
NITROSAMINE = r"nitros|ndma|ndea|nmba"
STABILITY_PREFIX = (
    r"stability"  # stability is a context (when), not a defect (what)
)

# Rules applied in priority order: the first matching rule wins.
# Order matters, e.g. "microbial contamination of non-sterile products" must be
# tested before "non-steril", and "foreign tablets/capsules" before "tablet/capsule".
CAUSE_RULES = [
    (
        r"without .{0,10}approv|unapproved",
        "Regulatory (non-quality)",
        "Unapproved product",
    ),
    (
        r"not registered",
        "Regulatory (non-quality)",
        "Unregistered manufacturer",
    ),
    (
        r"microbial",
        "Sterility & microbiology",
        "Microbial contamination (non-sterile products)",
    ),
    (r"non-?steril", "Sterility & microbiology", "Non-sterility"),
    (
        r"steril|sterlity",
        "Sterility & microbiology",
        "Lack of sterility assurance",
    ),
    (
        r"impurit|degradat|related substance",
        "Impurities & degradation",
        "Impurity/degradation OOS",
    ),
    (r"sub[- ]?poten", "Potency & content", "Subpotent"),
    (r"super[- ]?poten", "Potency & content", "Superpotent"),
    (r"assay", "Potency & content", "Assay OOS (direction not specified)"),
    (r"content uniformity", "Potency & content", "Content uniformity"),
    (r"dissolution", "Physicochemical & dosage form tests", "Dissolution"),
    (
        r"foreign tablet|foreign capsule",
        "Labeling & mix-ups",
        "Foreign tablets/capsules",
    ),
    (
        r"tablets?/capsules?|tablet (thickness|separation|specification)",
        "Physicochemical & dosage form tests",
        "Tablet/capsule specifications",
    ),
    (
        r"\bph\b|moisture|viscosit|resuspen|disintegrat|reconstitution|conductivit|particle size",
        "Physicochemical & dosage form tests",
        "Other physicochemical tests",
    ),
    (
        r"identification",
        "Physicochemical & dosage form tests",
        "Identification test",
    ),
    (
        r"cross[- ]?contamination",
        "Contamination (non-microbial)",
        "Cross-contamination",
    ),
    (
        r"chemical contamination",
        "Contamination (non-microbial)",
        "Other chemical contamination",
    ),
    (
        r"for(ei|ie)gn (substance|matter|object|material)",
        "Contamination (non-microbial)",
        "Foreign substance",
    ),
    (
        r"particulate|particular matter|particles",
        "Contamination (non-microbial)",
        "Particulate matter",
    ),
    (r"discolou?r", "Physical defects", "Discoloration"),
    (
        r"crystalli|precipitat",
        "Physical defects",
        "Crystallization/precipitate",
    ),
    (
        r"stability data|support(ing)? (the )?expiry|beyond use date|lacks stability|without supporting stability",
        "Stability & storage",
        "Stability data does not support expiry",
    ),
    (
        r"failed stability|stability (spec|test|result|failure)",
        "Stability & storage",
        "Stability OOS (test not specified)",
    ),
    (r"temperature", "Stability & storage", "Temperature abuse"),
    (
        r"mix[- ]?up|wrong id|imprint|misprint|co-?mingl|out of sequence|mispack|mixed strength|emboss",
        "Labeling & mix-ups",
        "Product mix-up",
    ),
    (r"excipient", "Formulation & excipients", "Excipient issues"),
    (r"formulation", "Formulation & excipients", "Incorrect formulation"),
    (r"label|expiration date|misbrand", "Labeling & mix-ups", "Labeling"),
    (r"short ?fill|underfill", "Packaging & delivery system", "Short fill"),
    (
        r"container|packaging defect|leak",
        "Packaging & delivery system",
        "Defective container",
    ),
    (
        r"delivery system|metered dose",
        "Packaging & delivery system",
        "Defective delivery system",
    ),
    (
        r"process(ing)? controls?",
        "GMP & process controls",
        "Lack of processing controls",
    ),
]

# Specific causes searched in the full text first, when the prefix is vague or missing
SPECIFIC_TEXT_RULES = [
    (NITROSAMINE, "Impurities & degradation", "Nitrosamines"),
    (r"methanol", "Contamination (non-microbial)", "Methanol"),
    (r"benzene", "Contamination (non-microbial)", "Benzene"),
]

# Refinement of "chemical contamination" into subcategories
CHEMICAL_SUBCATEGORIES = [
    (r"methanol", "Methanol"),
    (r"benzene", "Benzene"),
    (r"leachab|\bink\b|migrat", "Packaging leachables"),
]


def _first_match(rules, text):
    """Return (family, subcategory) of the first rule whose pattern is found in text."""
    for pattern, family, subcategory in rules:
        if re.search(pattern, text):
            return family, subcategory
    return None


def _refine(result, text):
    """Refine the subcategory using the full text (nitrosamines, chemical contaminants)."""
    family, subcategory = result
    if family == "Impurities & degradation" and re.search(NITROSAMINE, text):
        return family, "Nitrosamines"
    if subcategory == "Other chemical contamination":
        for pattern, refined in CHEMICAL_SUBCATEGORIES:
            if re.search(pattern, text):
                return family, refined
    return result


def classify_reason(reason):
    """Classify one normalised reason_for_recall into (family, subcategory)."""
    if not isinstance(reason, str):
        return UNCLASSIFIED

    parts = re.split(r"[:;]", reason, maxsplit=1)
    prefix = parts[0].strip()  # whole text when there is no ":" or ";"
    is_vague = (
        len(parts) == 1
        or re.search(VAGUE_PREFIX, prefix)
        or re.search(STABILITY_PREFIX, prefix)
    )

    # Step 1: a specific FDA prefix decides
    if not is_vague:
        result = _first_match(CAUSE_RULES, prefix)
        if result:
            return _refine(result, reason)

    # Step 2: vague, missing or unknown prefix -> search the full text
    result = _first_match(SPECIFIC_TEXT_RULES + CAUSE_RULES, reason)
    if result:
        return _refine(result, reason)

    # Step 3: nothing found
    return GMP_UNSPECIFIED if re.search(VAGUE_PREFIX, prefix) else UNCLASSIFIED


def classify(df):
    """Add cause_family and cause_subcategory columns based on reason_norm."""
    df = df.copy()
    results = df["reason_norm"].map(classify_reason)
    df["cause_family"] = results.str[0]
    df["cause_subcategory"] = results.str[1]
    return df
