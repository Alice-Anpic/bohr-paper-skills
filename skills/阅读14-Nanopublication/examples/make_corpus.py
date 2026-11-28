import json, os, shutil
import pymupdf

ROOT = os.path.join("build", "corpus_nanopub")
if os.path.isdir(ROOT):
    shutil.rmtree(ROOT)

def build_pdf(path, sentences):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((72, 72), "A Synthetic Result Paper", fontsize=16)
    y = 110
    page.insert_text((72, y), "4 Results", fontsize=13)
    y += 22
    body = " ".join(sentences)
    page.insert_textbox(pymupdf.Rect(72, y, 523, y + 200), body, fontsize=11)
    doc.save(path)
    doc.close()

CASES = {
    "00_three_single": (["Accuracy improves by 2.4% over the baseline.",
                         "Latency reduces by 18% on long inputs.",
                         "The method requires 3 GPUs to train."], 3),
    "01_two_clauses": (["Accuracy improves by 2.4% over the baseline and latency reduces by 18% on long inputs."], 2),
    "02_semicolon": (["Accuracy improves by 2.4% over the baseline; latency reduces by 18% on long inputs."], 2),
    "03_no_conclusion": (["We describe the setup of our experiments.", "The dataset contains two partitions."], 0),
}
for name, (sents, expected) in CASES.items():
    d = os.path.join(ROOT, name)
    os.makedirs(d, exist_ok=True)
    build_pdf(os.path.join(d, "paper.pdf"), sents)
    json.dump({"claims": expected}, open(os.path.join(d, "expected.json"), "w", encoding="utf-8"), indent=2)
print("cases:", len(CASES))
