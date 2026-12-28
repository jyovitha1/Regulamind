"""Ask RegulaMind your own questions and score the results.

questions.csv columns: question, document, page, expected
Leave document and page empty for a question your documents cannot answer.
Start the backend first, then run: python evaluate.py
"""
import csv
import json
import time
import urllib.request

URL = "http://127.0.0.1:8000/api/chat"


def ask(question):
    body = json.dumps({"query": question, "top_k": 5}).encode()
    request = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=180) as response:
        return json.load(response)


with open("questions.csv", encoding="utf-8-sig", newline="") as handle:
    questions = list(csv.DictReader(handle))

results, hits, answerable, abstained, unanswerable, failed = [], 0, 0, 0, 0, 0
for number, row in enumerate(questions, start=1):
    print(f"{number}/{len(questions)} {row['question']}")
    try:
        reply = ask(row["question"])
    except Exception as error:
        print("   failed:", error)
        failed += 1
        continue
    page = (row.get("page") or "").strip()
    found = ""
    if page:
        answerable += 1
        hit = any(
            str(c.get("page_number")) == page
            and row["document"].strip().lower() in str(c.get("document_name")).lower()
            for c in reply["citations"]
        )
        hits += hit
        found = "yes" if hit else "no"
    else:
        unanswerable += 1
        abstained += bool(reply["evidence_insufficient"])
    results.append(
        {
            "question": row["question"],
            "expected": row.get("expected", ""),
            "answer": reply["answer"],
            "right_page_in_top_5": found,
            "abstained": "yes" if reply["evidence_insufficient"] else "no",
            "answer_correct": "",
        }
    )
    time.sleep(30)  # stay within free API rate limits

if results:
    with open("results.csv", "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(results[0]))
        writer.writeheader()
        writer.writerows(results)

if answerable:
    print(f"\nRecall@5: {hits}/{answerable} = {100 * hits / answerable:.1f}%")
if unanswerable:
    print(f"Correctly refused: {abstained}/{unanswerable}")
if failed:
    print(f"Failed requests (not scored): {failed}")

