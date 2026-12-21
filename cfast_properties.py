"""CFAST dimensions in metres, shared by the property editor and both exporters."""

import math

import inkex


LEVEL_STEP = 3.0
DEFAULTS = {
    "room_height": 3.0,
    "door_height": 2.0,
    "door_bottom": 0.0,
}

BUILDING_ATTRIBUTES = {
    "room_height": "cfast:room_height",
    "door_height": "cfast:door_height",
    "door_bottom": "cfast:door_bottom",
}
LEVEL_ATTRIBUTES = BUILDING_ATTRIBUTES.copy()
LEVEL_ATTRIBUTES["elevation"] = "cfast:elevation"

ATTRIBUTES = {
    "building": BUILDING_ATTRIBUTES,
    "level": LEVEL_ATTRIBUTES,
    "room": {"room_height": "cfast:height"},
    "door": {"door_height": "cfast:height", "door_bottom": "cfast:bottom"},
}
TITLES = {"building": "Здание", "level": "Этаж", "room": "Помещение", "door": "Проём"}


def object_kind(element):
    if not isinstance(element, inkex.Rectangle):
        return None
    for parent in element.iterancestors():
        if is_level(parent):
            break
        label = (parent.label or "").lower()
        for kind in ("room", "door"):
            if kind in label:
                return kind
    return None


def rectangle_bounds(rect):
    """Measure an axis-aligned rectangle in document coordinates, before calibration."""
    transform = rect.composed_transform()
    aligned = abs(transform.b) < 1e-12 and abs(transform.c) < 1e-12
    swapped = abs(transform.a) < 1e-12 and abs(transform.d) < 1e-12
    
    if not (aligned or swapped):
        raise inkex.AbortExtension(f"Объект {rect.get_id()}: стороны должны быть параллельны осям X и Y.")

    x1, y1 = transform.apply_to_point((rect.left, rect.top))
    x2, y2 = transform.apply_to_point((rect.right, rect.bottom))
    
    bounds = inkex.BoundingBox((x1, x2), (y1, y2))
    if not bounds.width or not bounds.height:
        raise inkex.AbortExtension(f"Объект {rect.get_id()}: нулевой размер после преобразования.")
    
    return bounds


def is_level(element):
    return isinstance(element, inkex.Layer) and "level" in (element.label or "").lower()


def level_of(element):
    while element is not None:
        if is_level(element):
            return element
        element = element.getparent()
    return None


def collect_levels(building):
    """Keep SVG layer order for levels without an explicit elevation."""
    levels = {}
    for layer in building.element.iter():
        if is_level(layer):
            levels[layer] = Properties(layer, "level", building, index=len(levels))
    return levels


class Properties:
    """Only explicit values belong to this scope. Resolve inherited values on demand."""

    def __init__(self, element, kind="building", parent=None, index=0):
        self.element = element
        self.kind = kind
        self.parent = parent
        self.index = index
        self.title = TITLES[kind]
        identifier = element.get("id") or element.label
        if identifier:
            self.title += " " + identifier
        self.attributes = ATTRIBUTES[kind]
        self.values = {key: element.get(attr) for key, attr in self.attributes.items()}

    def resolve(self, key):
        """Return the effective value in metres and the name of its source."""
        raw = self.values[key]
        if raw is None:
            if key == "elevation":
                return self.index * LEVEL_STEP, "Плагин"
            if self.parent is None:
                return DEFAULTS[key], "Плагин"
            return self.parent.resolve(key)

        error = f"{self.title}, {self.attributes[key]} = «{raw}»"
        try:
            value = float(raw)
        except ValueError as exc:
            raise inkex.AbortExtension(f"{error}: укажите число в метрах.") from exc
        if not math.isfinite(value):
            raise inkex.AbortExtension(f"{error}: укажите конечное число.")
        if key in ("room_height", "door_height") and value <= 0:
            raise inkex.AbortExtension(f"{error}: высота должна быть больше нуля.")
        if key == "door_bottom" and value < 0:
            raise inkex.AbortExtension(f"{error}: низ проёма не может быть ниже пола.")
        return value, self.title

    def validate(self):
        for key in self.values:
            self.resolve(key)

    def write_attributes(self):
        """Write the explicit values after the entire edit has passed validation."""
        for key, attr in self.attributes.items():
            if self.element.get(attr) != self.values[key]:
                self.element.set(attr, self.values[key])
