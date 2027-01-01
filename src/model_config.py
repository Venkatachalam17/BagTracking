"""Shared baggage model configuration and COCO compatibility mappings."""

from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MODEL_WEIGHTS = PROJECT_ROOT / "yolov8n.pt"
BAGGAGE_CATEGORIES = (
    "Suitcase",
    "Backpack",
    "Handbag",
)

COCO_BAGGAGE_CLASSES = {
    24: "Backpack",
    26: "Handbag",
    28: "Suitcase",
}

COCO_CATEGORY_ALIASES = {
    "backpack": "Backpack",
    "handbag": "Handbag",
    "suitcase": "Suitcase",
    "luggage": "Suitcase",
    "travel baggage": "Suitcase",
}


def resolve_model_weights(configured_weights: str | None = None) -> str:
    """Use the bundled COCO pretrained YOLO model for reliable baggage classes."""
    if configured_weights:
        candidate = Path(configured_weights).expanduser()
        if candidate.is_absolute():
            return str(candidate)
        return str(PROJECT_ROOT / candidate)
    return str(DEFAULT_MODEL_WEIGHTS)


def category_name(model: Any, class_id: int) -> str | None:
    """Resolve a category from custom model names or compatible COCO class IDs."""
    names = getattr(model, "names", {}) or {}
    configured_name = names.get(class_id, names.get(str(class_id), ""))
    normalized = str(configured_name).strip().lower()
    if normalized:
        alias = COCO_CATEGORY_ALIASES.get(normalized)
        if alias:
            return alias
        for category in BAGGAGE_CATEGORIES:
            if normalized == category.lower():
                return category
    return COCO_BAGGAGE_CLASSES.get(class_id)


def model_category_ids(model: Any) -> list[int]:
    """Return the three COCO baggage class IDs supported by the pretrained model."""
    names = getattr(model, "names", {}) or {}
    supported = []
    for class_id in COCO_BAGGAGE_CLASSES:
        configured_name = names.get(class_id, names.get(str(class_id), ""))
        if str(configured_name).strip().lower() in {"backpack", "handbag", "suitcase"}:
            supported.append(class_id)
    return supported
