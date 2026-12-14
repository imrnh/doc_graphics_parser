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


def process_tfgc_output(tfgc_results, directories):
    """Crop every detected block into its class folder and blank that region on a copy."""
    clean_dir = directories["pages_no_tfgc"]

    for detections, image_path in tfgc_results:
        page_image = Image.open(image_path)
        page_name = Path(image_path).name

        for idx, det in enumerate(detections):
            box = det["box"]

            # One folder per class: tables/ and figures/ for the shipped model.
            class_dir = directories["root"] / (det["cls"].lower().replace(" ", "_") + "s")
            class_dir.mkdir(parents=True, exist_ok=True)

            cropped_image = page_image.crop(box)
            cropped_image.save(class_dir / f"{idx}_{det['cls']}__{page_name}")

            # Place a white rectangle over that part of the page.
            page_image = place_rectangle_over_image(page_image, box=box, color="white", single_box=True)

        page_image.save(clean_dir / page_name)
