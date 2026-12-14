import torch
from ultralytics import YOLO


class YOLOInferenceManager:
    """Thin wrapper around an ultralytics YOLO model for page-level inference."""

    def __init__(self, model_path):
        self.Model = YOLO(model_path, verbose=False)
        self.model_path = model_path

    def inference(self, image_path):
        """Run detection on one image.

        Returns (detections, image_path). Each detection is a dict with:
            box  - [x1, y1, x2, y2] pixel coordinates
            cls  - class name from the model
            conf - confidence score
        """
        inf_res = self.Model(str(image_path), device="cuda" if torch.cuda.is_available() else "cpu")
        result = inf_res[0]

        names = result.names or {}
        detections = []

        res_box_list = result.boxes.xyxy
        for i in range(len(res_box_list)):
            x1, y1, x2, y2 = res_box_list[i].tolist()
            cls_id = int(result.boxes.cls[i])

            detections.append({
                "box": [int(round(x1)), int(round(y1)), int(round(x2)), int(round(y2))],
                "cls": names.get(cls_id, f"class_{cls_id}"),
                "conf": float(result.boxes.conf[i]),
            })

        return detections, image_path

    def delete_model(self):
        self.Model.cpu()
        del self.Model
