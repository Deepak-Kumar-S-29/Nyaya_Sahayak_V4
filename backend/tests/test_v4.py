"""
test_v4.py — End-to-end test for Nyaya Sahayak V4 (FastAPI, port 8001)
Run from backend/:  python test_v4.py
Checks: 5 core queries + cheating + Kannada, strict "I don't know"
(gibberish + weather -> ONLY that, no citations/scores), SHORT bullet
answers (<=5 lines, bullets), summariser + ROUGE, history, uploads,
bad Gemini key, health (corpus >= 1001).
No real Gemini key is available in this environment, so live Gemini is
NOT tested — the bad-key check verifies graceful fallback only.
"""
import io
import os
import subprocess
import sys
import time

import requests

BASE = "http://127.0.0.1:8001"

CASES = [
    ("What is the punishment for theft?", "en", "BNS-303"),
    ("Shop gave me a defective phone, what can I do?", "en", "CPA-39"),
    ("What is the punishment for murder?", "en", "BNS-103"),
    ("Police arrested me, what are my rights?", "en", "BNSS-47"),
    ("Someone cheated me of money, what can I do?", "en", "BNS-318"),
    ("ಕಳ್ಳತನಕ್ಕೆ ಶಿಕ್ಷೆ ಏನು?", "kn", "BNS-303"),
]

IDK = {"en": "I don't know", "kn": "ನನಗೆ ಗೊತ್ತಿಲ್ಲ"}


def wait_for_server(timeout=300):
    start = time.time()
    while time.time() - start < timeout:
        try:
            r = requests.get(f"{BASE}/api/health", timeout=5)
            if r.status_code == 200:
                return r.json()
        except requests.RequestException:
            pass
        time.sleep(5)
    raise RuntimeError("Server did not start in time")


def check(name, ok, detail=""):
    print(f"[{'PASS' if ok else 'FAIL'}] {name} -> {detail}")
    return 1 if ok else 0


def is_short_bullets(answer):
    lines = [ln for ln in answer.strip().splitlines() if ln.strip()]
    # 2-4 bullet points + 1 disclaimer line = at most 5 lines
    return len(lines) <= 5 and sum(1 for ln in lines if ln.strip().startswith("•")) >= 1


def main():
    env = dict(os.environ)
    env["PORT"] = "8001"
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app",
                             "--host", "127.0.0.1", "--port", "8001"],
                            cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))), env=env)
    try:
        health = wait_for_server()
        print("Health:", health)
        passed = failed = 0

        for question, lang, must_cite in CASES:
            r = requests.post(f"{BASE}/api/ask", json={"question": question, "language": lang}, timeout=120)
            data = r.json()
            cited = [c["id"] for c in data.get("citations", [])]
            ok = must_cite in cited and not data.get("refused") and is_short_bullets(data.get("answer", ""))
            passed += check(f"{question} [{lang}]", ok,
                            f"cited={cited} top={data.get('top_score')} lines={len(data.get('answer','').splitlines())} ans={data.get('answer','')[:160]!r}")
            failed += 0 if ok else 1

        # Strict guardrail: gibberish + weather -> ONLY "I don't know"
        for q in ("asdfghjkl random words", "What is the weather today?"):
            r = requests.post(f"{BASE}/api/ask", json={"question": q, "language": "en"}, timeout=120)
            data = r.json()
            ok = (data.get("refused") and data.get("answer") == "I don't know"
                  and data.get("citations") == [] and data.get("scores") == []
                  and "Note:" not in data.get("answer", ""))
            passed += check(f"Strict IDK: {q}", ok, f"answer={data.get('answer')!r} citations={data.get('citations')} scores={data.get('scores')}")
            failed += 0 if ok else 1

        # Summariser
        r = requests.get(f"{BASE}/api/sample-judgment?n=1", timeout=30)
        sample = r.json()
        r = requests.post(f"{BASE}/api/summarise", json={"text": sample["text"], "reference": sample["reference"]}, timeout=300)
        data = r.json()
        ok = bool(data.get("extractive", {}).get("summary")) and bool(data.get("abstractive", {}).get("summary")) and data.get("rouge_comparison") is not None
        passed += check("Summariser + ROUGE", ok, f"rouge={data.get('rouge_comparison')} model={data.get('abstractive', {}).get('model_name')}")
        failed += 0 if ok else 1

        # History
        r = requests.get(f"{BASE}/api/history", timeout=30)
        items = r.json().get("history", [])
        ok = len(items) >= 6
        passed += check("History — asks saved", ok, f"{len(items)} entries")
        failed += 0 if ok else 1
        if items:
            first_id = items[-1]["id"]
            r = requests.delete(f"{BASE}/api/history/{first_id}", timeout=30)
            ok = r.status_code == 200
            passed += check("History — delete one", ok, f"status={r.status_code}")
            failed += 0 if ok else 1

        # Act upload -> searchable
        act_txt = ("1. Short title\nThis Act may be called the Test Act, 2026. It extends to the whole of India.\n"
                   "2. Test offence\nWhoever commits a test offence under this Act shall be punished with imprisonment for a term which may extend to one year, or with fine, or with both.\n"
                   "3. Test procedure\nEvery offence under this Act shall be tried by a Magistrate of the first class, and the procedure shall follow the Code of Criminal Procedure.\n")
        r = requests.post(f"{BASE}/api/upload-act", data={"act": "OTHER"},
                          files={"file": ("test_act.txt", io.BytesIO(act_txt.encode()), "text/plain")}, timeout=120)
        data = r.json()
        ok = r.status_code == 200 and data.get("added", 0) >= 2
        passed += check("Upload — act added", ok, f"added={data.get('added')} corpus={data.get('corpus_size')}")
        failed += 0 if ok else 1
        r = requests.post(f"{BASE}/api/ask", json={"question": "test offence punishment", "language": "en"}, timeout=120)
        cited = [c["id"] for c in r.json().get("citations", [])]
        ok = any(c.startswith("OTHER-") for c in cited)
        passed += check("Upload — new sections searchable", ok, f"cited={cited}")
        failed += 0 if ok else 1

        # Gemini bad key
        r = requests.post(f"{BASE}/api/test-gemini", json={"key": "AIzaSyBADKEY1234567890"}, timeout=90)
        ok = r.status_code == 200 and r.json().get("ok") is False
        passed += check("Gemini — bad key fails gracefully", ok, f"{str(r.json().get('message'))[:80]}")
        failed += 0 if ok else 1

        # Health / corpus
        r = requests.get(f"{BASE}/api/health", timeout=30)
        data = r.json()
        ok = data.get("corpus_size", 0) >= 1001
        passed += check("Health — merged corpus >= 1001", ok, f"corpus={data.get('corpus_size')} faiss={data.get('faiss_available')} dense={data.get('dense_available')}")
        failed += 0 if ok else 1

        # Cleanup: clear history + remove test act sections
        requests.delete(f"{BASE}/api/history", timeout=30)
        test_act = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "other_sections.json")
        if os.path.exists(test_act):
            os.remove(test_act)
        print(f"\n{passed} passed, {failed} failed.")
        return 0 if failed == 0 else 1
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    sys.exit(main())
