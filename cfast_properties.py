"""CFAST properties shared by the property editor and the exporters."""

import math

import inkex

from cfast_i18n import _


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
TITLES = {"building": _("Building"), "level": _("Floor"), "room": _("Room"), "door": _("Opening")}


def object_kind(element):
    marker = isinstance(element, (inkex.Circle, inkex.Ellipse))
    if not marker and not isinstance(element, inkex.Rectangle):
        return None
    for parent in element.iterancestors():
        if is_level(parent):
            break
        label = (parent.label or "").lower()
        if marker:
            if isinstance(parent, inkex.Layer) and label.startswith("targets"):
                return "target"
            continue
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
        raise inkex.AbortExtension(_("Object {id}: the sides must be parallel to the X and Y axes.").format(id=rect.get_id()))

    x1, y1 = transform.apply_to_point((rect.left, rect.top))
    x2, y2 = transform.apply_to_point((rect.right, rect.bottom))
    
    bounds = inkex.BoundingBox((x1, x2), (y1, y2))
    if not bounds.width or not bounds.height:
        raise inkex.AbortExtension(_("Object {id}: the transformed rectangle has zero width or depth.").format(id=rect.get_id()))
    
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
        """Return the effective value and the name of its source."""
        raw = self.values[key]
        if raw is None:
            if key == "elevation":
                return self.index * LEVEL_STEP, _("Plugin")
            if self.parent is None:
                return DEFAULTS[key], _("Plugin")
            return self.parent.resolve(key)

        error = _("{object}, {attribute} = “{value}”").format(object=self.title, attribute=self.attributes[key], value=raw)
        try:
            value = float(raw)
        except ValueError as exc:
            raise inkex.AbortExtension(_("{error}: enter a number in metres.").format(error=error)) from exc
        if not math.isfinite(value):
            raise inkex.AbortExtension(_("{error}: enter a finite number.").format(error=error))
        if key in ("room_height", "door_height") and value <= 0:
            raise inkex.AbortExtension(_("{error}: height must be greater than zero.").format(error=error))
        if key == "door_bottom" and value < 0:
            raise inkex.AbortExtension(_("{error}: the bottom of the opening cannot be below the floor.").format(error=error))
        return value, self.title

    def validate(self):
        for key in self.values:
            self.resolve(key)

    def write_attributes(self):
        """Write the explicit values after the entire edit has passed validation."""
        for key, attr in self.attributes.items():
            if self.element.get(attr) != self.values[key]:
                self.element.set(attr, self.values[key])
