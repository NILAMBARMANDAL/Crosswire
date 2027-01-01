"""Self-contained interactive edition, printed results and an exact attachment set."""

import json
from pathlib import Path
from shutil import copyfile

from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen.canvas import Canvas


def write_note(path, payload):
    rows = payload["comparison"]["days"]
    log = payload["log"]
    metrics = payload["comparison"]["metrics"]
    neutral, fixed, learned = [metrics[k] for k in ("neutral", "fixed", "learned")]
    c = Canvas(str(path), pagesize=A4)
    c.setTitle("Crosswire | Nilambar Mandal")
    dark, green = "#132f30", "#00644d"
    y = 802

    def text(s, size=10.6, font="Helvetica", color=dark):
        nonlocal y
        c.setFillColor(color)
        c.setFont(font, size)
        for line in simpleSplit(s, font, size, 511):
            c.drawString(42, y, line)
            y -= size * 1.32

    def heading(t):
        nonlocal y
        y -= 10
        text(t, 13, "Helvetica-Bold", green)
        y -= 1

    text(
        "CROSSWIRE    /    NILAMBAR MANDAL    /    " + payload["label"].upper(),
        10,
        "Helvetica-Bold",
        green,
    )
    y -= 17
    text("One grid, three kinds of reader", 27, "Times-Bold")
    text(
        "Source: Press Information Bureau, India   |   Training: "
        + log[0]["day"]
        + " to "
        + log[-1]["day"],
        10,
    )
    heading("01   How the editor chooses a board")
    text(
        "I chose dated excerpts with a missing word over free-form generation so the source can be checked. Backtracking adds connected crossings. I reject duplicate passages and clues that expose another answer. All three policies rank the same daily sample before any reader plays. A board with a good average can still frustrate one reader, so the worst predicted risk gets extra weight."
    )
    heading("02   What changed with play")
    prior = payload["comparison"]["settings"]["learning"]["bayesian"]
    text(
        f"Each reader has four Beta({prior['alpha']:g}, {prior['beta']:g}) estimates: headline or body, inside or outside their topic. Correct and missed attempts update the counts. Unreached clues add no evidence. I propagate the predicted probabilities through score and miss streak, including early exits. This approximates confidence order and ignores dependence between crossings."
    )
    latest = {}
    for r in log:
        latest.update(r["rate_before_after"])

    def rate(key):
        values = [v[1] for k, v in latest.items() if k.endswith(key)]
        return f"{sum(values) / len(values):.0%}" if values else "unobserved"

    y -= 3
    text(
        "Mean final estimates outside the reader's topic were "
        + rate("headline/away")
        + " for headlines and "
        + rate("detail/away")
        + " for body clues. The five boards used "
        + ", ".join(str(r["headlines"]) for r in log)
        + " headline entries. I froze the counts after round five."
    )
    heading("03   Does learning beat a simple rule?")
    text(
        "Neutral ranks editorial quality alone. Fixed chooses the closest available mix to five headlines. Scores below follow sports, entertainment and current affairs order. The target is 5 or 6 per reader."
    )
    y -= 4

    def table(values, header=False):
        nonlocal y
        c.setFillColor(green if header else "#eaf2ed")
        c.rect(42, y - 5, 511, 17, fill=1, stroke=0)
        c.setFillColor("white" if header else dark)
        c.setFont("Helvetica-Bold" if header else "Helvetica", 10)
        for x, v in zip([50, 196, 321, 454], values, strict=True):
            c.drawString(x, y, v)
        y -= 18

    policies = ["neutral", "fixed", "learned"]
    table(["News date", "Neutral", "Fixed five", "Learned"], True)
    for r in rows:
        table(
            [r["day"]]
            + [" / ".join(map(str, r["results"][p]["scores"].values())) for p in policies]
        )
    table(["In range"] + [f"{metrics[p]['in_band']}/9" for p in policies])
    table(["Mean distance"] + [f"{metrics[p]['mean_distance']:.3f}" for p in policies])

    def outcome(b):
        difference = learned["in_band"] - b["in_band"]
        return "tied" if not difference else ("beat" if difference > 0 else "trailed")

    y -= 3
    text(
        f"On in-range plays, learning {outcome(neutral)} neutral and {outcome(fixed)} the fixed rule. Distance counts words outside the band. With only three dates these are descriptive results, not proof of generalisation."
    )
    heading("04   Where the simulation falls short")
    text(
        "The fixed player matches phrases, tries each slot once and gets immediate correctness feedback. It can copy exact text but cannot use personal knowledge. Ministry-based labels can be wrong and sports coverage is sparse. Festival dates favour film stories. I would test paraphrased clues with human players before claiming this difficulty transfers."
    )
    if y < 25:
        raise ValueError("Report exceeded one page")
    c.save()


def publish(out, payload, rehearsal):
    payload["label"] = "Rehearsal" if rehearsal else "Evaluation"
    template = Path(__file__).with_name("edition.html").read_text(encoding="utf8")
    html = template.replace("/*DATA*/", json.dumps(payload).replace("<", r"\u003c"))
    (out / "play.html").write_text(html, encoding="utf8")
    write_note(out / "Crosswire-note.pdf", payload)
    if not rehearsal:
        folder = out / "send"
        folder.mkdir(exist_ok=True)
        for name in [
            "final-1.json",
            "final-2.json",
            "final-3.json",
            "improvement.json",
            "Crosswire-note.pdf",
        ]:
            copyfile(out / name, folder / name)
