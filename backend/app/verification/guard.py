import re
from collections import Counter


STOP_WORDS = {
    "the", "a", "an", "is", "of", "and", "to", "in", "has", "have", "was", "were",
    "it", "that", "this", "as", "for", "with", "on", "by", "from",
}

STRUCTURAL_RE = re.compile(
    r"^(?:"
    r"[-*_]{3,}|"
    r"\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?$|"
    r"(?:source\s*\d+|sources?|evidence|answer|summary|interpretation|verification)"
    r"\s*:?\s*)$",
    re.I,
)
PROCESS_STATEMENTS_RE = re.compile(
    r"\b(?:no conflicting evidence|evidence supports (?:the )?answer|"
    r"supports (?:this|the) answer|based on (?:the )?(?:retrieved )?evidence|"
    r"cannot find (?:any )?conflicting evidence|verification process)\b",
    re.I,
)


def tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower())) - STOP_WORDS


def normalize_markdown(answer: str) -> list[str]:
    raw_lines = answer.replace("\r", "").split("\n")
    lines = []
    for index, raw in enumerate(raw_lines):
        line = raw.strip()
        if not line:
            continue
        if "|" in line:
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            cleaned = [re.sub(r"\s+", " ", cell).strip() for cell in cells]
            if all(re.fullmatch(r":?-{3,}:?", cell) for cell in cleaned):
                continue
            next_line = raw_lines[index + 1].strip() if index + 1 < len(raw_lines) else ""
            next_cells = [cell.strip() for cell in next_line.strip("|").split("|")] if "|" in next_line else []
            if next_cells and all(re.fullmatch(r":?-{3,}:?", cell) for cell in next_cells):
                continue
            lines.append(" | ".join(cleaned))
            continue
        line = re.sub(r"^#{1,6}\s*", "", line)
        line = re.sub(r"^\s*(?:[-*+]\s+|\d+[.)]\s+)", "", line)
        line = re.sub(r"\*{1,3}|`", "", line)
        lines.append(line)
    return lines


def split_claims(answer: str) -> list[str]:
    claims = []
    for line in normalize_markdown(answer):
        line = re.sub(r"^>\s*", "", line).strip()
        if not line or STRUCTURAL_RE.match(line):
            continue
        if PROCESS_STATEMENTS_RE.search(line):
            continue
        for claim in re.split(r"(?<=[.!?])\s+|\n", line):
            claim = re.sub(r"\s+", " ", claim).strip(" .!?")
            if not claim or STRUCTURAL_RE.match(claim) or PROCESS_STATEMENTS_RE.search(claim):
                continue
            if len(tokens(claim)) < 2:
                continue
            claims.append(claim)
    return claims


def _metadata_for_evidence(evidence_item) -> dict:
    if isinstance(evidence_item, dict):
        return evidence_item
    return {"passage": str(evidence_item)}


def verify_claim(claim: str, evidence_passages: list) -> dict:
    clean_claim = re.sub(
        r"\[?(?:Source|source)\s*\d+\]?|[【\[]\d+[】\]]",
        "",
        claim,
    ).strip()
    claim = clean_claim or claim
    if not evidence_passages:
        return {
            "claim": claim,
            "status": "unsupported",
            "supporting_evidence": [],
            "contradictory_evidence": [],
            "reason": "No evidence supplied",
        }

    claim_tokens = tokens(claim)
    supported = []
    partial = []
    contradictory = []
    negation_terms = (" not ", " never ", " no ", " absent ", "does not")
    claim_negated = any(term in f" {claim.lower()} " for term in negation_terms)

    for evidence_item in evidence_passages:
        metadata = _metadata_for_evidence(evidence_item)
        passage = str(metadata.get("passage") or metadata.get("text") or "")
        if not passage:
            continue
        passage_tokens = tokens(passage)
        overlap = claim_tokens.intersection(passage_tokens)
        ratio = len(overlap) / len(claim_tokens) if claim_tokens else 0
        passage_negated = any(term in f" {passage.lower()} " for term in negation_terms)
        evidence_result = dict(metadata)
        evidence_result["passage"] = passage
        if claim_negated != passage_negated and ratio >= 0.35:
            contradictory.append(evidence_result)
        elif ratio >= 0.55:
            supported.append(evidence_result)
        elif ratio >= 0.25:
            partial.append(evidence_result)

    if contradictory:
        status = "contradicted"
    elif supported:
        status = "supported"
    elif partial:
        status = "partially_supported"
    else:
        status = "unsupported"
    return {
        "claim": claim,
        "status": status,
        "supporting_evidence": supported,
        "partially_supporting_evidence": partial,
        "contradictory_evidence": contradictory,
        "reason": {
            "supported": "The claim substantially overlaps the retrieved passage.",
            "partially_supported": "The claim overlaps the retrieved passage but is not fully established.",
            "unsupported": "No retrieved passage substantially supports this claim.",
            "contradicted": "A retrieved passage expresses the opposite or a conflicting negation.",
        }[status],
    }


def verify_answer(answer: str, evidence_passages: list) -> dict:
    extracted_claims = split_claims(answer)
    claims = []
    for claim in extracted_claims:
        cited = [
            int(value)
            for value in (
                re.findall(r"(?:Source|source)\s*(\d+)", claim)
                + re.findall(r"[【\[](\d+)[】\]]", claim)
            )
        ]
        evidence_for_claim = evidence_passages
        if cited:
            evidence_for_claim = [
                item for item in evidence_passages
                if isinstance(item, dict) and item.get("source") in cited
            ] or evidence_passages
        claims.append(verify_claim(claim, evidence_for_claim))
    statuses = Counter(claim["status"] for claim in claims)
    return {
        "answer": answer,
        "claims": claims,
        "summary": {
            "supported": statuses["supported"],
            "partially_supported": statuses["partially_supported"],
            "unsupported": statuses["unsupported"],
            "contradictory": statuses["contradicted"],
            "status": (
                "verified"
                if claims and statuses["supported"] == len(claims)
                else "needs_review"
            ),
        },
    }
