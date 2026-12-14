from pathlib import Path

# Repository root, so model paths work no matter where the CLI is launched from.
ROOT_DIR = Path(__file__).resolve().parent.parent

MODELS_DIR = ROOT_DIR / "lib" / "models"

# Main model: detects tables, figures, graphs and charts on a page.
TFGC_MODEL_PATH = str(MODELS_DIR / "tfgc_yolov26l.pt")

# Optional second-pass model. The pipeline skips this stage when the file is absent.
MECR_MODEL_PATH = str(MODELS_DIR / "mecr_y8e_v1.pt")
