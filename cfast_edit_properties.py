#!/usr/bin/env python3
"""Edit explicit CFAST properties without materialising inherited values in SVG."""

import sys

import inkex
from lxml import etree

from cfast_i18n import _
from cfast_properties import Properties, collect_levels, level_of, object_kind


LABELS = {
    "room_height": _("Room height"),
    "door_height": _("Opening height"),
    "door_bottom": _("Opening bottom above floor"),
    "elevation": _("Floor elevation"),
    "target_type": _("Target type"),
    "height": _("Height above floor (m)"),
    "normal_x": _("Normal X"),
    "normal_y": _("Normal Y"),
    "normal_z": _("Normal Z"),
}


def editor_scopes(svg):
    """Return the editable scopes and whether this is a bulk edit."""
    selected = list(svg.selection.values())
    bulk = len(selected) > 1
    building = Properties(svg)
    scopes = []
    if not bulk:
        scopes.append(building)

    # get_current_layer() would create a namedview even on Cancel.
    if not selected:
        if svg.findone("//sodipodi:namedview") is None:
            return scopes, bulk
        selected = [svg.get_current_layer()]

    levels = collect_levels(building)
    for target in selected:
        kind = object_kind(target)
        if kind == "target":
            raise inkex.AbortExtension(_("Use Device properties to edit device markers."))

        if bulk and not kind:
            raise inkex.AbortExtension(_("Object {id}: select only rooms and openings.").format(id=target.get_id()))
        level = levels.get(level_of(target))
        if kind and level is None:
            raise inkex.AbortExtension(_("Object {id}: no parent Level layer found.").format(id=target.get_id()))
        if not bulk and level is not None:
            scopes.append(level)
        if kind:
            scopes.append(Properties(target, kind, level))
    return scopes, bulk


class PropertyField:
    """One dialog row shared by the selected objects of the same kind."""

    def __init__(self, targets, key):
        self.targets = targets
        self.key = key
        scope = targets[0]
        self.choices = scope.CHOICES.get(key) if scope.kind == "target" else None
        self.default = scope.DEFAULTS[key] if self.choices else None
        self.original = [target.values[key] for target in targets]

    def display(self):
        values = set()
        sources = set()
        for target in self.targets:
            value, source = target.resolve(self.key)
            values.add(value)
            if len(self.targets) > 1 and target.values[self.key] is not None:
                source = _("Set on objects")
            sources.add(source)
        value_text = _("Mixed values")
        if len(values) == 1:
            value = values.pop()
            value_text = self.choices[value] if self.choices else str(value)
        source_text = _("Mixed sources")
        if len(sources) == 1:
            source_text = sources.pop()
        return value_text, source_text

    def change(self, text, bulk):
        value = text.strip().replace(",", ".")
        for target, original in zip(self.targets, self.original):
            if value:
                target.values[self.key] = value
            elif bulk:
                # Clearing a bulk entry cancels the edit. Only Reset removes overrides.
                target.values[self.key] = original
            else:
                target.values[self.key] = None

    def reset(self):
        for target in self.targets:
            target.values[self.key] = None

    def can_reset(self):
        return any(target.values[self.key] is not None for target in self.targets)


def load_gtk():
    # Inkscape 1.4.4 on macOS ships a GioUnix override for a missing DesktopAppInfo.
    override = "gi.overrides.GioUnix"
    skip_override = sys.platform == "darwin" and override not in sys.modules
    if skip_override:
        sys.modules[override] = None
    try:
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk
        return Gtk
    except (ImportError, ValueError) as exc:
        raise inkex.AbortExtension(_("The properties dialog requires GTK 3: {error}").format(error=exc)) from exc
    finally:
        if skip_override:
            del sys.modules[override]


def build_pages(Gtk, tabs, scopes, bulk):
    """Build one tab per object type or one per inheritance scope."""
    pages = {}
    for scope in scopes:
        pages.setdefault(scope.kind, []).append(scope)

    if scopes[0].kind == "target":
        value, effective, new_value = _("Value"), _("Effective value"), _("Set value")
    else:
        value, effective, new_value = _("Value (m)"), _("Effective value (m)"), _("Set value (m)")

    if bulk:
        titles = {"room": _("Rooms"), "door": _("Openings"), "target": _("Thermal targets")}
        headers = (_("Property"), effective, _("Source"), new_value)
    else:
        headers = (_("Property"), value, _("Source"))

    rows = []
    for kind, targets in pages.items():
        scope = targets[0]
        title = scope.title
        if bulk:
            title = f"{titles[kind]} ({len(targets)})"
        grid = Gtk.Grid(row_spacing=5 if kind == "target" else 10, column_spacing=14, border_width=14)
        tabs.append_page(grid, Gtk.Label(label=title))
        for col, header in enumerate(headers):
            grid.attach(Gtk.Label(label=header, xalign=0), col, 0, 1, 1)

        for row, (key, raw) in enumerate(scope.values.items(), start=1):
            field = PropertyField(targets, key)
            label = Gtk.Label(label=LABELS[key], xalign=0)
            if field.choices:
                entry = Gtk.ComboBoxText()
                if bulk:
                    entry.append("", _("Keep current"))
                for option, text in field.choices.items():
                    entry.append(option, text)
                entry.set_active_id("" if bulk else raw or field.default)
            else:
                entry = Gtk.Entry(width_chars=10, activates_default=True)
                if not bulk:
                    entry.set_text(raw or "")
            source = Gtk.Label(xalign=0)
            reset = Gtk.Button(label=_("Reset"))
            if bulk:
                current = Gtk.Label(xalign=0)
                widgets = (label, current, source, entry, reset)
            else:
                current = None
                widgets = (label, entry, source, reset)

            for col, widget in enumerate(widgets):
                grid.attach(widget, col, row, 1, 1)
            rows.append((field, entry, current, source, reset))
    return rows


def edit_properties(scopes, bulk):
    Gtk = load_gtk()
    devices = scopes[0].kind == "target"
    title = _("Device properties") if devices else _("CFAST properties")
    dialog = Gtk.Dialog(title=title, modal=True, resizable=False)
    dialog.add_button(_("Cancel"), Gtk.ResponseType.CANCEL)
    apply_button = dialog.add_button(_("Apply"), Gtk.ResponseType.OK)
    dialog.set_default_response(Gtk.ResponseType.OK)
    content = dialog.get_content_area()
    content.set_border_width(12)
    content.set_spacing(10)

    id_entry = None
    if devices and not bulk:
        device = scopes[0]
        id_row = Gtk.Box(spacing=10)
        id_row.add(Gtk.Label(label=_("CFAST ID")))
        id_entry = Gtk.Entry(activates_default=True)
        id_entry.set_text(device.id)
        id_row.pack_start(id_entry, True, True, 0)
        id_row.add(Gtk.Label(label=_("SVG ID: {id}").format(id=device.svg_id)))
        content.add(id_row)

    tabs = Gtk.Notebook()
    content.add(tabs)
    status = Gtk.Label(xalign=0, wrap=True, max_width_chars=65)
    content.add(status)
    rows = build_pages(Gtk, tabs, scopes, bulk)
    if devices and bulk:
        hint = _("Each device keeps its own CFAST ID. Leave a field blank to keep its value.")
    elif devices:
        hint = _("Normals use CFAST axes. The CFAST ID appears in Layers and Objects.")
    elif bulk:
        hint = _("Leave the field blank to keep the original values. Reset restores inheritance for each object.")
    else:
        hint = _("A blank field inherits its value. Reset removes only the override.")

    def refresh():
        error = None
        if id_entry is not None:
            device.id = id_entry.get_text()

        for field, entry, current, source, reset in rows:
            reset.set_sensitive(field.can_reset())
            try:
                value, origin = field.display()
            except inkex.AbortExtension as exc:
                value, origin = "", _("Error")
                error = error or str(exc)
            if bulk:
                current.set_text(value)
            elif not field.choices:
                entry.set_placeholder_text(value)
            source.set_text(origin)

        if devices and not error:
            try:
                for scope in scopes:
                    scope.validate_id()
                    scope.normal()
            except inkex.AbortExtension as exc:
                error = str(exc)

        status.set_text(error or hint)
        apply_button.set_sensitive(error is None)

    def changed(entry, field):
        text = entry.get_active_id() if field.choices else entry.get_text()
        field.change(text or "", bulk)
        refresh()

    def clear(button, entry, field):
        if field.choices:
            entry.set_active_id("" if bulk else field.default)
        else:
            entry.set_text("")
        field.reset()
        refresh()

    if id_entry is not None:
        id_entry.connect("changed", lambda entry: refresh())

    for field, entry, current, source, reset in rows:
        entry.connect("changed", changed, field)
        reset.connect("clicked", clear, entry, field)

    refresh()
    dialog.show_all()
    tabs.set_current_page(0 if bulk else -1)
    try:
        return dialog.run() == Gtk.ResponseType.OK
    finally:
        dialog.destroy()


class EditCfastProperties(inkex.EffectExtension):
    def effect(self):
        scopes, bulk = editor_scopes(self.svg)
        if not edit_properties(scopes, bulk):
            return

        # Validate the whole selection before changing any SVG attributes.
        for scope in scopes:
            scope.validate()
        etree.register_namespace("cfast", "cfast")
        for scope in scopes:
            scope.write_attributes()


if __name__ == "__main__":
    EditCfastProperties().run()
