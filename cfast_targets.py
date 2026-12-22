"""Thermal target markers on targets* layers in Inkscape."""

import math

import inkex

from cfast_i18n import _
from cfast_properties import object_kind


class TargetIndex:
    """Reserve CFAST IDs across all floors before editing or exporting."""

    # A configured marker keeps these attributes after a layer move or conversion to a path.
    # Height alone can also belong to a room or an opening.
    TARGET_ATTRIBUTES = ("cfast:id", "cfast:id_owner", "cfast:target_type",
                         "cfast:normal_x", "cfast:normal_y", "cfast:normal_z")

    def __init__(self, svg):
        self.owners = {}
        self.ids = {}
        self.markers = []

        for element in svg.iter():
            kind = object_kind(element)
            if kind in ("room", "door"):
                self.owners[element.get("id")] = element

            if kind == "target" or any(element.get(key) is not None for key in self.TARGET_ATTRIBUTES):
                self.markers.append(element)
                svg_id = element.get("id")
                owner = element.get("cfast:id_owner") or svg_id

                # Reserve the original's ID even when a copy comes first.
                name = element.get("cfast:id")
                if name and owner == svg_id:
                    self.owners.setdefault(name, element)

        self._assign_ids()

    def _assign_ids(self):
        # Keep legacy IDs and IDs whose original marker is gone.
        for marker in self.markers:
            name = self.saved_id(marker)
            if name:
                self.owners.setdefault(name, marker)

        # Editing a subset must use the same IDs as exporting the entire drawing.
        number = 1
        for marker in self.markers:
            name = self.saved_id(marker)
            if not name or self.owners[name] is not marker:
                while f"T{number}" in self.owners:
                    number += 1

                name = f"T{number}"
                self.owners[name] = marker
                number += 1

            self.ids[marker] = name

    @staticmethod
    def saved_id(marker):
        name = marker.get("cfast:id")
        if name is not None:
            return name

        # Keep existing T1, T2, ... names in older drawings.
        svg_id = marker.get("id", "")
        if svg_id.startswith("T") and svg_id[1:].isdecimal():
            return svg_id
        return None

    def validate_export(self):
        """Check configured markers and their saved IDs before writing the file."""
        for marker in self.markers:
            if object_kind(marker) != "target":
                message = _("Object {id} has thermal target data. Restore a circle or ellipse on a targets* layer, then apply Device properties.")
                raise inkex.AbortExtension(message.format(id=marker.get_id()))

            name = self.saved_id(marker)
            if name == "":
                message = _("Target {id} has an empty CFAST ID. Select {id} and apply Device properties.")
                raise inkex.AbortExtension(message.format(id=marker.get_id()))

            if name and self.owners[name] is not marker:
                message = _("CFAST ID {name} is shared by {other} and {id}. Select {id} and apply Device properties.")
                raise inkex.AbortExtension(message.format(name=name, other=self.owners[name].get_id(), id=marker.get_id()))


class ThermalTarget:
    """Edit an SVG marker and resolve its properties for CFAST export."""

    kind = "target"

    DEFAULTS = {
        "target_type": "PLATE",
        "height": 1.0,
        "normal_x": 0.0,
        "normal_y": 0.0,
        "normal_z": 1.0,
    }

    # Read material attributes only on export. Defaults from CFAST 7.7.7, input.f90.
    MATERIAL_DEFAULTS = {
        "thickness": 0.012,
        "conductivity": 0.12,
        "density": 800.0,
        "specific_heat": 0.9,  # kJ/(kg K)
        "emissivity": 0.9,
    }

    CHOICES = {
        "target_type": {"PLATE": _("Plate"), "CYLINDER": _("Cylinder")},
    }

    NORMAL_KEYS = ("normal_x", "normal_y", "normal_z")

    GRADIENT_STOPS = (
        (0, "#b32038"),
        (0.35, "#b32038"),
        (0.35, "white"),
        (0.7, "white"),
        (0.7, "#b32038"),
        (1, "#b32038"),
    )

    def __init__(self, element, index):
        self.element = element
        self.svg_id = element.get_id()
        self.index = index
        self.id = index.ids[element]

        self.values = {key: element.get("cfast:" + key) for key in self.DEFAULTS}

    @property
    def title(self):
        name = self.id if self.id == self.svg_id else f"{self.id} ({self.svg_id})"
        return _("Thermal target") + " " + name

    def resolve(self, key):
        """Return the effective value and its source for the properties dialog."""
        source = _("Plugin") if self.values[key] is None else self.title

        return self.value(key), source

    def value(self, key):
        raw = self.values[key]
        if raw is None:
            return self.DEFAULTS[key]

        return self._parse_value(key, raw)

    def _parse_value(self, key, raw):
        error = _("{object}, {attribute} = “{value}”").format(object=self.title, attribute="cfast:" + key, value=raw)

        if key in self.CHOICES:
            if raw not in self.CHOICES[key]:
                raise inkex.AbortExtension(_("{error}: unsupported option.").format(error=error))
            return raw

        value = self._parse_number(raw, error)
        self._validate_range(key, value, error)

        return value

    @staticmethod
    def _parse_number(raw, error):
        try:
            number = float(raw)
        except ValueError as exc:
            raise inkex.AbortExtension(_("{error}: enter a finite number.").format(error=error)) from exc

        if not math.isfinite(number):
            raise inkex.AbortExtension(_("{error}: enter a finite number.").format(error=error))

        return number

    def _validate_range(self, key, value, error):
        if key in self.NORMAL_KEYS:
            return

        if key == "height":
            if value < 0:
                raise inkex.AbortExtension(_("{error}: height must be zero or greater.").format(error=error))
            return

        if key == "emissivity":
            if not 0 < value <= 1:
                message = _("{error}: emissivity must be greater than 0 and at most 1.")
                raise inkex.AbortExtension(message.format(error=error))
            return

        if value <= 0:
            raise inkex.AbortExtension(_("{error}: the material property must be positive.").format(error=error))

    def normal(self):
        x = self.value("normal_x")
        y = self.value("normal_y")
        z = self.value("normal_z")

        length = math.hypot(x, y, z)
        if length == 0 or not math.isfinite(length):
            raise inkex.AbortExtension(_("{target}: enter a non-zero normal vector.").format(target=self.title))

        return x / length, y / length, z / length

    def validate_id(self):
        # CFAST matches device IDs in a 50-byte field and writes them to CSV without quoting.
        length = len(self.id.encode("utf-8"))
        invalid_character = "," in self.id or "'" in self.id or '"' in self.id
        if not 1 <= length <= 50 or self.id != self.id.strip() or invalid_character:
            message = _("Object {id}: in Device properties, enter a CFAST ID of 1 to 50 UTF-8 bytes without commas, apostrophes, double quotes or surrounding spaces.")
            raise inkex.AbortExtension(message.format(id=self.svg_id))

        owner = self.index.owners.get(self.id)
        if owner is not None and owner is not self.element:
            message = _("CFAST ID {name} is already used by {id}.")
            raise inkex.AbortExtension(message.format(name=self.id, id=owner.get_id()))

    def validate(self):
        """Validate the editable fields and normalise the direction vector."""
        self.validate_id()

        properties = {}
        for key in self.values:
            if key not in self.NORMAL_KEYS:
                properties[key] = self.value(key)

        properties["normal"] = self.normal()

        return properties

    def export_properties(self):
        """Include material data from the SVG without changing the marker."""
        properties = self.validate()

        for key, default in self.MATERIAL_DEFAULTS.items():
            raw = self.element.get("cfast:" + key)
            properties[key] = default if raw is None else self._parse_value(key, raw)

        return properties

    def _find_room(self, level, rooms, x, y):
        matches = []
        for cid, room in rooms.items():
            if room.level is not level:
                continue

            left, bottom, right, top = room.bounds()
            if left <= x <= right and bottom <= y <= top:
                matches.append(cid)

        if not matches:
            message = _("{target}: the centre is outside all rooms on this floor.")
            raise inkex.AbortExtension(message.format(target=self.title))

        if len(matches) > 1:
            message = _("{target}: the centre belongs to multiple rooms: {rooms}.")
            raise inkex.AbortExtension(message.format(target=self.title, rooms=", ".join(matches)))

        return matches[0]

    def locate(self, level, scale, rooms, height):
        """Calculate room-relative coordinates before floor alignment."""
        center = self.element.composed_transform().apply_to_point(self.element.center)
        x = scale.convert_width(center.x)
        y = -scale.convert_depth(center.y)

        comp_id = self._find_room(level, rooms, x, y)
        room = rooms[comp_id]

        if height > room.height:
            message = _("{target}: height exceeds the ceiling of room {room} ({height} m).")
            raise inkex.AbortExtension(message.format(target=self.title, room=comp_id, height=room.height))

        local_x = round(x - room.x0, 3)
        local_y = round(y - room.y0, 3)

        return comp_id, (local_x, local_y, height)

    def write_attributes(self):
        self.element.set("cfast:id", self.id)
        self.element.set("cfast:id_owner", self.svg_id)
        self.element.label = self.id
        self.element.style["fill"] = self._fill()

        for key, value in self.values.items():
            attr = "cfast:" + key
            if self.element.get(attr) != value:
                self.element.set(attr, value)

    def _fill(self):
        """Reuse the same bullseye gradient for every marker in the document."""
        defs = self.element.root.defs
        for gradient in defs:
            if gradient.get("cfast:target_symbol") == "1":
                return gradient.get_id(as_url=2)

        gradient = defs.add(inkex.RadialGradient())
        gradient.set("cfast:target_symbol", "1")

        for offset, colour in self.GRADIENT_STOPS:
            gradient.add(inkex.Stop(offset=str(offset), style="stop-color:" + colour))

        return gradient.get_id(as_url=2)
