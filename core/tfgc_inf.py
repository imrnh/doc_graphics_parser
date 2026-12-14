import json
import os
from pathlib import Path

from PIL import Image

from core.yolo_inference import YOLOInferenceManager
from utils.image_ops import place_rectangle_over_image


def tfgc_extraction(model_path, directories):
    """Detect tables/figures on every rendered page.

    Returns a list of (detections, image_path) tuples, one per page.
    """
    tfgc_infer = YOLOInferenceManager(model_path)

    pages_dir = directories["pages"]
    results = []
    for image_name in sorted(os.listdir(pages_dir)):
        image_path = pages_dir / image_name
        detections, path = tfgc_infer.inference(image_path)
        results.append((detections, path))
        print(f"  {image_name}: {len(detections)} block(s)")

    return results


def _dedupe_boxes(detections, iou_threshold=0.6):
    """Drop same-class boxes that heavily overlap a larger one (duplicate detections)."""
    def iou(a, b):
        ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
        ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
        if ix2 <= ix1 or iy2 <= iy1:
            return 0.0
        inter = (ix2 - ix1) * (iy2 - iy1)
        area_a = (a[2] - a[0]) * (a[3] - a[1])
        area_b = (b[2] - b[0]) * (b[3] - b[1])
        return inter / (area_a + area_b - inter)

    ordered = sorted(detections, key=lambda d: (d["box"][2] - d["box"][0]) * (d["box"][3] - d["box"][1]),
                     reverse=True)
    kept = []
    for det in ordered:
        if any(det["cls"] == other["cls"] and iou(det["box"], other["box"]) > iou_threshold
               for other in kept):
            continue
        kept.append(det)
    return kept


def process_tfgc_output(tfgc_results, directories):
    """Crop every detected block into its class folder and blank that region on a copy.

    Also writes blocks.json - a manifest of every crop (class, page, pixel box,
    relative path) that the caption map is built from.
    """
    clean_dir = directories["pages_no_tfgc"]
    root_dir = directories["root"]
    manifest = []

    for detections, image_path in tfgc_results:
        page_image = Image.open(image_path)
        page_name = Path(image_path).name
        page_number = Path(page_name).stem
        per_class_count = {}

        for det in _dedupe_boxes(detections):
            box = det["box"]

            # One folder per class: tables/ and figures/ for the shipped model.
            class_dir = directories["root"] / (det["cls"].lower().replace(" ", "_") + "s")
            class_dir.mkdir(parents=True, exist_ok=True)

            # p7_tab2.jpg = second table on page 7 (numbered per page and class).
            short_class = det["cls"].lower()[:3]
            per_class_count[short_class] = per_class_count.get(short_class, 0) + 1
            crop_name = f"p{page_number}_{short_class}{per_class_count[short_class]}.jpg"
            cropped_image = page_image.crop(box)
            cropped_image.save(class_dir / crop_name)

            manifest.append({
                "class": det["cls"],
                "page": page_name,
                "box": box,
                "crop": str((class_dir / crop_name).relative_to(root_dir)),
            })

            # Place a white rectangle over that part of the page.
            page_image = place_rectangle_over_image(page_image, box=box, color="white", single_box=True)

        page_image.save(clean_dir / page_name)

    (root_dir / "blocks.json").write_text(json.dumps(manifest, indent=2))
