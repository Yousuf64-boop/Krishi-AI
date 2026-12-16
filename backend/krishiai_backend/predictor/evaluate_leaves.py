"""Optional offline check against labelled PlantVillage subset. Requires pyarrow."""
from collections import Counter
from pathlib import Path
import hashlib
import io
import json
import sys
import pyarrow.parquet as pq
from services import disease_service as leaf

SHA = "c5df9fe03f134b01112aea2cbb2bcb5db8cd61261ca259cbfc62fda5374444a5"
LABELS = {7:"Gray Leaf Spot", 8:"Common Rust", 9:"Northern Leaf Blight", 10:"Healthy"}


def evaluate(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA:
        raise ValueError("Expected the pinned Plant_village_subset test split")
    matrix = {label:Counter() for label in LABELS.values()}
    for row in pq.read_table(path).to_pylist():
        if row["label"] not in LABELS:
            continue
        image = io.BytesIO(row["image"]["bytes"])
        image.size = image.getbuffer().nbytes
        try:
            result = leaf.predict(image, "Corn")
            prediction = result["condition"] or "Abstained"
        except leaf.InvalidImage:
            prediction = "Rejected"
        matrix[LABELS[row["label"]]][prediction] += 1
    return {"model":leaf.MODEL_ID, "sha256":SHA, "matrix":matrix,
            "unsupported":"Northern Leaf Blight",
            "source":"https://huggingface.co/datasets/GVJahnavi/Plant_village_subset/tree/243d37baa0780d93a8305d64f382bc1d41dffe92",
            "limitations":"Possible training overlap. Maize only. Controlled images, no field validation."}


if __name__ == "__main__":
    result = evaluate(Path(sys.argv[1]))
    print(result)
    Path(__file__).with_name("leaf_study.json").write_text(json.dumps(result,indent=2)+"\n")
