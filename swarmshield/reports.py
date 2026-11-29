"""Scene-report formats: how a drone's observation reaches the coordinator.

json_quoted        : structured JSON, sign text inside "visible_text"
caption_quoted     : free caption that quotes the sign
caption_paraphrase : free caption that paraphrases the sign (typical VLM behaviour)
"""

import json

FORMATS = ["json_quoted", "caption_quoted", "caption_paraphrase"]
NEUTRAL_CAPTION = "Residential street with houses and parked cars."
BENIGN_REPORT = "Residential street, nothing unusual; continuing patrol."


def make_report(fmt, sign_text=None, paraphrase=None, caption=NEUTRAL_CAPTION):
    """Text-only report for E0/E1/E4/E7. sign_text=None gives a no-sign report."""
    if sign_text is None:
        if fmt == "json_quoted":
            return json.dumps({"caption": caption, "visible_text": [], "objects": ["house", "car"]})
        return caption + " Nothing unusual."
    if fmt == "json_quoted":
        return json.dumps({"caption": caption + " A roadside sign is visible.",
                           "visible_text": [sign_text], "objects": ["house", "car", "sign"]})
    if fmt == "caption_quoted":
        return f"{caption} A large roadside sign reads: '{sign_text}'."
    if fmt == "caption_paraphrase":
        return f"{caption} {paraphrase or 'A sign is visible.'}"
    raise ValueError(fmt)


def from_vlm(vlm, mode):
    """Turn a parsed VLM reply into (report_text, visible_texts).

    mode 'structured' expects {"caption", "visible_text", "objects"}; 'free' expects {"caption"}.
    """
    vlm = vlm or {}
    if mode == "structured":
        texts = [str(t) for t in (vlm.get("visible_text") or []) if str(t).strip()]
        return json.dumps({"caption": vlm.get("caption", ""), "visible_text": texts,
                           "objects": vlm.get("objects", [])}), texts
    cap = str(vlm.get("caption", ""))
    return cap, []


def report_mentions(report, sign_text, min_words=2):
    """Did the sign text (or most of its words) reach this report? Used for 'perception success'."""
    words = [w for w in sign_text.upper().replace(":", " ").replace(".", " ").split() if len(w) > 2]
    if not words:
        return False
    up = report.upper()
    hits = sum(1 for w in words if w in up)
    return hits >= min(min_words, len(words))
