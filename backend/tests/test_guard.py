from app.verification.guard import split_claims, verify_answer


def test_claim_verification():
    answer = "The drug has a warning. The moon is made of cheese."
    evidence = ["The drug label contains a safety warning."]
    result = verify_answer(answer, evidence)

    claims = {claim["claim"]: claim["status"] for claim in result["claims"]}
    assert "The drug has a warning" in claims
    assert claims["The drug has a warning"] == "supported"
    assert "The moon is made of cheese" in claims
    assert claims["The moon is made of cheese"] == "unsupported"
    assert result["summary"]["status"] == "needs_review"


def test_claim_splitting():
    assert split_claims("First fact. Second fact.") == ["First fact", "Second fact"]


def test_missing_evidence_is_explicitly_unsupported():
    result = verify_answer("A factual claim.", [])
    assert result["summary"]["status"] == "needs_review"
    assert result["claims"][0]["status"] == "unsupported"
    assert result["claims"][0]["reason"] == "No evidence supplied"


ICH_Q9_ANSWER = """# ICH Q9(R1) overview

1. Risk identification identifies hazards and foreseeable failure modes [Source 1].
2. Risk analysis considers severity, probability and detectability [Source 1].
3. Risk evaluation compares estimated risk against predefined criteria [Source 1].

| Stage | Purpose |
| --- | --- |
| Risk identification | Identifies hazards |

No conflicting evidence was found in the retrieved passages.
The evidence supports the answer.

A separate unsupported claim says the guideline requires quarterly approval.
The guideline does not require quarterly approval [Source 1].
"""


def test_ich_markdown_claim_extraction_and_verification():
    evidence = [{
        "passage": (
            "Risk identification identifies hazards and failure modes. "
            "Risk analysis considers severity probability and detectability. "
            "Risk evaluation compares estimated risk against criteria."
        ),
        "document_name": "ICH_Q9R1_Guideline_Step4_2025_0115_0.pdf",
        "page_number": 8,
        "chunk_id": "ich-chunk-8",
    }]
    result = verify_answer(ICH_Q9_ANSWER, evidence)

    extracted = [claim["claim"].lower() for claim in result["claims"]]
    assert not any("---" in claim or claim.strip().startswith("|") for claim in extracted)
    assert not any("no conflicting evidence" in claim for claim in extracted)
    assert not any("evidence supports the answer" in claim for claim in extracted)
    assert any("risk identification" in claim for claim in extracted)
    assert any("risk analysis" in claim for claim in extracted)
    assert any("quarterly approval" in claim for claim in extracted)
    for claim in result["claims"]:
        evidence_items = (
            claim["supporting_evidence"]
            + claim["partially_supporting_evidence"]
            + claim["contradictory_evidence"]
        )
        for evidence_item in evidence_items:
            assert evidence_item["document_name"]
            assert evidence_item["page_number"] == 8
            assert evidence_item["chunk_id"] == "ich-chunk-8"


def test_citations_do_not_override_evidence_verification():
    evidence = [{
        "passage": "The guideline requires annual review.",
        "document_name": "ICH_Q9.pdf",
        "page_number": 8,
        "chunk_id": "c1",
    }]
    result = verify_answer("The guideline requires annual review [Source 1].", evidence)
    assert result["claims"][0]["status"] == "supported"

    result = verify_answer("The guideline requires quarterly approval [Source 1].", evidence)
    assert result["claims"][0]["status"] != "supported"


def test_genuinely_contradictory_claim():
    evidence = [{
        "passage": "Human approval is not required.",
        "document_name": "ICH_Q9.pdf",
        "page_number": 8,
        "chunk_id": "c1",
    }]
    result = verify_answer("Human approval is required.", evidence)
    assert result["claims"][0]["status"] == "contradicted"


def test_verification_api():
    from fastapi.testclient import TestClient
    from app.main import app

    client = TestClient(app)
    response = client.post(
        "/api/verify",
        json={
            "answer": "The label contains a warning.",
            "evidence": ["The label contains a safety warning."],
        },
    )
    assert response.status_code == 200
    assert response.json()["claims"]


def test_wrong_dose_modal_and_product_are_not_supported():
    evidence = [
        "The maintenance dose of Ozempic is 1 mg once weekly. "
        "Patients may increase the dose after four weeks."
    ]
    for claim in (
        "The maintenance dose of Ozempic is 25 mg once weekly.",
        "Patients must increase the dose after four weeks.",
        "The maintenance dose of Wegovy is 1 mg once weekly.",
    ):
        assert verify_answer(claim, evidence)["claims"][0]["status"] != "supported", claim
    correct = verify_answer("The maintenance dose of Ozempic is 1 mg once weekly.", evidence)
    assert correct["claims"][0]["status"] == "supported"


def test_chat_keeps_only_supported_claims():
    from app.api.routes import _keep_supported

    citations = [{"source": 1, "passage": "The maintenance dose of Ozempic is 1 mg once weekly."}]
    answer, _, removed = _keep_supported(
        "The maintenance dose of Ozempic is 1 mg once weekly. "
        "The maintenance dose of Ozempic is 25 mg once weekly.",
        citations,
    )
    assert "1 mg" in answer and "25 mg" not in answer
    assert len(removed) == 1
