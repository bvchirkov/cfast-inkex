#!/usr/bin/env python3
"""Edit device properties without exposing building or floor defaults."""

import inkex
from lxml import etree

from cfast_edit_properties import edit_properties
from cfast_i18n import _
from cfast_properties import level_of, object_kind
from cfast_targets import TargetIndex, ThermalTarget


def device_scopes(svg):
    markers = list(svg.selection.values())
    if not markers:
        raise inkex.AbortExtension(_("Select one or more thermal targets."))

    for element in markers:
        if object_kind(element) != "target":
            message = _("Object {id}: select a circle or ellipse on a targets layer.")
            raise inkex.AbortExtension(message.format(id=element.get_id()))

        if level_of(element) is None:
            raise inkex.AbortExtension(_("Object {id}: no parent Level layer found.").format(id=element.get_id()))

    index = TargetIndex(svg)
    devices = [ThermalTarget(marker, index) for marker in markers]
    return devices, len(devices) > 1


class EditDeviceProperties(inkex.EffectExtension):
    def effect(self):
        devices, bulk = device_scopes(self.svg)
        if not edit_properties(devices, bulk):
            return

        # Validate the entire selection before changing any marker.
        for device in devices:
            device.validate()

        etree.register_namespace("cfast", "cfast")
        for device in devices:
            device.write_attributes()


if __name__ == "__main__":
    EditDeviceProperties().run()
