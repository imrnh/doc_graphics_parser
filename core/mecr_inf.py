import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from core.yolo_inference import YOLOInferenceManager
from utils.mecr_box_merger import make_mergeable_set, merge_from_set
from utils.config import MECR_MODEL_PATH


def _load_font(size=28):
    try:
        return ImageFont.truetype("lib/Roboto-Regular.ttf", size)
    except OSError:
        try:
            return ImageFont.load_default(size=size)
        except TypeError:  # Pillow < 10.1 has no size argument
            return ImageFont.load_default()


def mecr_extraction(directories):
    """Run the second-pass model over the TFGC-cleaned pages."""
    clean_pages_dir = directories["pages_no_tfgc"]

    mecr_blocks_dir = directories["root"] / "mecr_blocks"
    pages_no_mecr_dir = directories["root"] / "pages_no_mecr"
    mecr_blocks_dir.mkdir(parents=True, exist_ok=True)
    pages_no_mecr_dir.mkdir(parents=True, exist_ok=True)
    directories["mecr_blocks"] = mecr_blocks_dir
    directories["pages_no_mecr"] = pages_no_mecr_dir

    mecr_infer = YOLOInferenceManager(MECR_MODEL_PATH)

    results = []
    for image_name in sorted(os.listdir(clean_pages_dir)):
        image_path = clean_pages_dir / image_name
        detections, path = mecr_infer.inference(image_path)
        results.append((detections, path))
        print(f"  {image_name}: {len(detections)} block(s)")

    return results


"""
    MECR Processing:

        1. Merge all the overlapping boxes.
        2. Calculate each merged box's area and sort by it.
        3. Crop every merged block and blank it on the page copy.
"""


def process_mecr_output(mecr_results, directories):
    mecr_blocks_dir = directories["mecr_blocks"]
    pages_no_mecr_dir = directories["pages_no_mecr"]

    for detections, image_path in mecr_results:
        box_coords_list = [det["box"] for det in detections]

        mergeable_set = make_mergeable_set(box_coords_list)
        merged_boxes = merge_from_set(mergeable_set, box_coords_list)

        merged_boxes_w_area = []
        for box in merged_boxes:
            x1, y1, x2, y2 = box
            area = (x2 - x1) * (y2 - y1)
            merged_boxes_w_area.append([area, [x1, y1, x2, y2]])
        merged_boxes_w_area.sort()

        # Load the image and perform cropping.
        page_image = Image.open(image_path)
        page_draw = ImageDraw.Draw(page_image)
        font = _load_font()
        page_name = Path(image_path).name

        for box_index, (_, box) in enumerate(merged_boxes_w_area):
            cropped_image = page_image.crop(box)
            cropped_image.save(mecr_blocks_dir / f"{box_index}__{page_name}")

            # Place a white rectangle on the original image and label it.
            page_draw.rectangle(box, fill="white")

            text = f"ME-{box_index}"
            _, _, text_width, text_height = page_draw.textbbox((0, 0), text=text, font=font)

            text_x = box[0] + (box[2] - box[0] - text_width) // 2
            text_y = box[1] + (box[3] - box[1] - text_height) // 2
            page_draw.text((text_x, text_y), text, fill="blue", font=font)

        page_image.save(pages_no_mecr_dir / page_name)
