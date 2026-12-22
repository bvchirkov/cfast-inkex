#!/usr/bin/env python
# coding=utf-8
#
# Copyright © 2021 bvchirkov
# 
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
# 
#     http://www.apache.org/licenses/LICENSE-2.0
# 
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""
Export a cfast geometry file (.in)
"""

import math

import inkex
from inkex import ShapeElement, Rectangle, Circle, Ellipse

from cfast_i18n import _
from cfast_properties import Properties, collect_levels, level_of, object_kind, rectangle_bounds
from cfast_targets import TargetIndex, ThermalTarget

LR = '\n'

class CfastFace:
    REAR  = 'REAR'
    FRONT = 'FRONT'
    LEFT  = 'LEFT'
    RIGHT = 'RIGHT'

class CfastPoint:
    def __init__(self, x:float, y:float, z:float):
        self.x = x
        self.y = y
        self.z = z
    
    def __str__(self):
        return '({},{},{})'.format(round(self.x, 2), round(self.y, 2), round(self.z, 2))

class CfastScale:
    def __init__(self, k_width:float, k_height:float):
        self.k_height = k_height
        self.k_width  = k_width
    
    def convert_width(self, value:float) -> float:
        return self.convert(value, self.k_width)
    
    def convert_depth(self, value:float) -> float:
        return self.convert(value, self.k_height)
    
    def convert(self, value:float, k:float) -> float:
        return round(value * k, 3)

class CfastFile:
    HEAD = "&HEAD VERSION = 7600, TITLE = 'CFAST Simulation' /"
    TAIL = "&TAIL /"
    TIME = "&TIME SIMULATION = 3600 PRINT = 60 SMOKEVIEW = 15 SPREADSHEET = 15 /"
    INIT = "&INIT PRESSURE = 101325 RELATIVE_HUMIDITY = 50 INTERIOR_TEMPERATURE = 20 EXTERIOR_TEMPERATURE = 20 /"   
    MISC = "&MISC LOWER_OXYGEN_LIMIT = 0.15 ADIABATIC = .TRUE. /"
    
    # comparaments - array of class CfastComparament
    # wallvents - array of class CfastWallvents
    def __init__(self, comparaments:list, wallvents:list, devices:list):
        self.comparaments = comparaments
        self.wallvents = wallvents
        self.devices = devices
    
    def to_string(self) -> str:
        content = self.HEAD + LR
        
        content += LR + "!! Scenario Configuration" + LR
        content += self.TIME + LR
        content += self.INIT + LR
        content += self.MISC + LR

        materials = {}
        if self.devices:
            used_ids = {item.id for item in self.comparaments + self.wallvents + self.devices}
            content += LR + "!! Target materials" + LR
            index = 1
            for target in self.devices:
                if target.material in materials:
                    continue
                # CFAST uses only the first 16 characters for target material lookup.
                while f"TM{index}" in used_ids:
                    index += 1
                material_id = f"TM{index}"
                materials[target.material] = material_id
                content += target.material_record(material_id) + LR
                index += 1

        content += LR + "!! Compartments" + LR
        for comp in self.comparaments:
            content += str(comp) + LR
        
        content += LR + "!! Wall vents" + LR
        for wallvent in self.wallvents:
            content += str(wallvent) + LR

        if self.devices:
            content += LR + "!! Thermal targets" + LR
            for target in self.devices:
                content += target.device_record(materials[target.material]) + LR

        content += LR + self.TAIL
        return content

class CfastComparament():
    def __init__(self, id:str, depth:float, width:float, height:float, origin:CfastPoint):
        self.id = id
        self.depth = depth
        self.width = width
        self.height = height
        self.origin = (origin.x, origin.y, origin.z)
    
    def __str__(self):
        return '&COMP ID = \'{id}\'\n'.format(id=self.id) + \
               '      DEPTH = {depth} HEIGHT = {height} WIDTH = {width}\n'.format(depth=self.depth, width=self.width, height=self.height) + \
               '      CEILING_MATL_ID = \'OFF\' WALL_MATL_ID = \'OFF\' FLOOR_MATL_ID = \'OFF\'\n' + \
               '      ORIGIN = {origin} GRID = 50, 50, 50 /'.format(origin=str(self.origin)[1:-1])

class CfastWallVent():
    OUTSIDE = 'OUTSIDE'

    def __init__(self, id:str, comp_ids:list, offset:float, width:float, height:float, bottom:float):
        self.type = 'WALL'
        self.id:str = id
        self.comp_ids:list = comp_ids
        self.offset = offset
        self.width = width
        self.height = height
        self.bottom = bottom
        self.face = None
    
    def __str__(self):
        comp_ids:str = None
        if len(self.comp_ids) == 2:
            comp_ids = str(['\'{}\''.format(comp_id) for comp_id in self.comp_ids])[1:-1].replace('\"', '')
        elif len(self.comp_ids) == 1:
            comp_ids = '\'{}\', \'{}\''.format(str(self.comp_ids[0]), self.OUTSIDE)

        return '&VENT TYPE = \'{wall_type}\' ID = \'{id}\'\n'.format(wall_type=self.type, id=self.id) + \
               '      COMP_IDS = {comp_ids}\n'.format(comp_ids=comp_ids) + \
               '      BOTTOM = {bottom} HEIGHT = {height} WIDTH = {width}\n'.format(bottom=self.bottom, height=self.height, width=self.width) + \
               '      FACE = \'{face}\' OFFSET = {offset} /'.format(face=self.face, offset=self.offset)

class CfastTarget:
    """CFAST device and material records for a validated thermal target."""

    def __init__(self, target_id, comp_id, location, properties):
        self.id = target_id
        self.comp_id = comp_id
        self.location = location

        self.normal = properties["normal"]
        self.type = properties["target_type"]

        self.material = (
            properties["thickness"],
            properties["conductivity"],
            properties["density"],
            properties["specific_heat"],
            properties["emissivity"],
        )

    def material_record(self, material_id):
        thickness, conductivity, density, heat, emissivity = self.material
        return (f"&MATL ID = '{material_id}' MATERIAL = '{material_id}'\n"
                f"      THICKNESS = {thickness} CONDUCTIVITY = {conductivity} DENSITY = {density}\n"
                f"      SPECIFIC_HEAT = {heat} EMISSIVITY = {emissivity} /")

    def device_record(self, material_id):
        location = ", ".join(map(str, self.location))
        normal = ", ".join(map(str, self.normal))
        return (f"&DEVC ID = '{self.id}' TYPE = '{self.type}' COMP_ID = '{self.comp_id}'\n"
                f"      LOCATION = {location} NORMAL = {normal}\n"
                f"      MATL_ID = '{material_id}' TEMPERATURE_DEPTH = 0.5 DEPTH_UNITS = 'FRACTION' /")


class CfastRectangle:
    def __init__(self, rect: Rectangle, level: Properties, scale: CfastScale, kind: str):
        self.level = level
        bounds = rectangle_bounds(rect)
        self.x0 = scale.convert_width(bounds.left)
        self.y0 = -scale.convert_depth(bounds.bottom)
        self.z0, _ = level.resolve("elevation")
        # Round each wall position once so adjacent rooms keep the same boundary.
        self.width = round(scale.convert_width(bounds.right) - self.x0, 3)
        self.depth = round(-scale.convert_depth(bounds.top) - self.y0, 3)

        properties = Properties(rect, kind, level)
        if kind == "room":
            self.height, _ = properties.resolve("room_height")
        elif kind == "door":
            self.height, _ = properties.resolve("door_height")
            self.bottom, _ = properties.resolve("door_bottom")

    def set_offset(self, dx:float, dy:float):
        self.x0 = round(self.x0 + dx, 4)
        self.y0 = round(self.y0 + dy, 4)

    def bounds(self):
        # Round shared boundaries after aligning the floors.
        return self.x0, self.y0, round(self.x0 + self.width, 4), round(self.y0 + self.depth, 4)


def object_order(identifier):
    # Sort rect1, rect2, rect10 numerically and allow named objects.
    suffix = identifier[4:].replace('-', '')
    if identifier.startswith('rect') and suffix.isdecimal():
        return (0, int(suffix))
    
    return (1, identifier)


class CfastProcessing:

    def mapping(self, svg, *, include_targets=True):
        comps_raw = {}
        wallvents_raw = {}
        spots = {}
        building = Properties(svg)
        building.validate()
        levels = collect_levels(building)
        scales = {}
        for layer, level in levels.items():
            level.validate()
            try:
                width = float(layer.get('cfast:k_width'))
                depth = float(layer.get('cfast:k_height'))
            except (TypeError, ValueError):
                width = depth = 0
            if not all(math.isfinite(value) and value > 0 for value in (width, depth)):
                raise inkex.AbortExtension(_("Floor {id}: calibrate the scale before export.").format(id=layer.get_id()))
            scales[layer] = CfastScale(width, depth)

        index = TargetIndex(svg) if include_targets else None
        markers = index.markers if index else ()
        if markers:
            # Check every target against all rooms, even with an active selection.
            index.validate_export()
            elements = svg.iter()
        else:
            elements = svg.selection.filter(ShapeElement).values()

        for elem in elements:
            kind = object_kind(elem)
            if kind == "target":
                continue

            is_marker = isinstance(elem, (Circle, Ellipse))
            if not kind and not is_marker:
                continue
            layer = level_of(elem)
            if layer is None:
                if kind:
                    raise inkex.AbortExtension(_("Object {id}: no parent Level layer found.").format(id=elem.get_id()))
                continue
            scale = scales[layer]
            if is_marker:
                center = elem.composed_transform().apply_to_point(elem.center)
                spots[elem.get_id()] = {'x': scale.convert_width(center.x),
                                        'y': -scale.convert_depth(center.y)}
                continue

            rectangle = CfastRectangle(elem, levels[layer], scale, kind)
            if kind == "room":
                comps_raw[elem.get_id()] = rectangle
            elif kind == "door":
                wallvents_raw[elem.get_id()] = rectangle

        # A target's room-relative location is invariant under floor and origin shifts.
        devices = []
        for marker in markers:
            layer = level_of(marker)
            if layer is None:
                raise inkex.AbortExtension(_("Object {id}: no parent Level layer found.").format(id=marker.get_id()))

            target = ThermalTarget(marker, index)
            properties = target.export_properties()
            comp_id, location = target.locate(levels[layer], scales[layer], comps_raw, properties["height"])
            devices.append(CfastTarget(target.id, comp_id, location, properties))

        rectangles = list(comps_raw.values()) + list(wallvents_raw.values())
        for layer, level in levels.items():
            link = layer.get('cfast:link_id')
            if link is None:
                continue
            bottom_spot_id, top_spot_id = link.split(',')
            for marker_id in (bottom_spot_id, top_spot_id):
                if marker_id not in spots:
                    raise inkex.AbortExtension(_("Object {id}: missing or invalid floor marker.").format(id=marker_id))
            bottom_spot = spots[bottom_spot_id]
            top_spot = spots[top_spot_id]
            d_x:float = bottom_spot['x'] - top_spot['x']
            d_y:float = bottom_spot['y'] - top_spot['y']
            spots[top_spot_id] = {'x': top_spot['x'] + d_x, 'y': top_spot['y'] + d_y}

            for comp_rect in rectangles:
                if comp_rect.level is level:
                    comp_rect.set_offset(d_x, d_y)

        # Exterior openings can extend beyond the walls. Only rooms define the origin.
        min_x = min_y = 0.0
        for room in comps_raw.values():
            min_x = min(min_x, room.x0)
            min_y = min(min_y, room.y0)

        if min_x < 0 or min_y < 0:
            for rectangle in rectangles:
                rectangle.set_offset(-min_x, -min_y)

        # Keep COMP records and each COMP_IDS pair in the same room order.
        rooms = sorted(comps_raw.items(), key=lambda item: (item[1].z0, object_order(item[0])))
        comps = [
            CfastComparament(cid, room.depth, room.width, room.height, CfastPoint(room.x0, room.y0, room.z0))
            for cid, room in rooms
        ]
        vents = [
            self.process_wallvent(vid, wallvents_raw[vid], rooms)
            for vid in sorted(wallvents_raw, key=object_order)
        ]

        # Keep device and material records in compartment order, then SVG order.
        if devices:
            room_order = {room.id: index for index, room in enumerate(comps)}
            devices.sort(key=lambda device: room_order[device.comp_id])

        return comps, vents, devices

    @staticmethod
    def process_wallvent(vid, vent, rooms):
        def invalid(message, **values):
            raise inkex.AbortExtension(message.format(opening=vid, **values))

        x0, y0, x1, y1 = vent.bounds()
        if x0 >= x1 or y0 >= y1:
            invalid(_("Opening {opening}: zero width or depth."))

        # Test area overlap. A narrow third room can cross the opening without containing a corner.
        hits = []
        for cid, room in rooms:
            if room.level is not vent.level:
                continue
            left, bottom, right, top = room.bounds()
            if x0 < right and x1 > left and y0 < top and y1 > bottom:
                hits.append((cid, room))

        if not hits:
            invalid(_("Opening {opening}: outside all rooms and does not cross a wall."))
        if len(hits) > 2:
            invalid(_("Opening {opening}: intersects {count} rooms ({rooms})."),
                    count=len(hits), rooms=", ".join(cid for cid, _ in hits))

        def crossing(cid, room):
            left, bottom, right, top = room.bounds()
            # Two adjacent corners must lie on each side of one wall.
            # Measure the offset counterclockwise from the start of that wall.
            if left <= x0 and x1 <= right:
                if y0 < bottom < y1 < top:
                    return CfastFace.FRONT, x0 - left, vent.width
                if bottom < y0 < top < y1:
                    return CfastFace.REAR, right - x1, vent.width
            if bottom <= y0 and y1 <= top:
                if x0 < left < x1 < right:
                    return CfastFace.LEFT, top - y1, vent.depth
                if left < x0 < right < x1:
                    return CfastFace.RIGHT, y0 - bottom, vent.depth
            if left <= x0 and x1 <= right and bottom <= y0 and y1 <= top:
                invalid(_("Opening {opening}: entirely inside room {room} and does not cross a wall."), room=cid)
            invalid(_("Opening {opening}: must cross exactly one wall of room {room}."), room=cid)

        face, offset, width = crossing(*hits[0])
        if len(hits) == 2:
            other_face = crossing(*hits[1])[0]
            if {face, other_face} not in ({CfastFace.FRONT, CfastFace.REAR},
                                         {CfastFace.LEFT, CfastFace.RIGHT}):
                invalid(_("Opening {opening}: rooms must be on opposite sides of the opening."))
            l1, b1, r1, t1 = hits[0][1].bounds()
            l2, b2, r2, t2 = hits[1][1].bounds()
            if max(l1, l2) < min(r1, r2) and max(b1, b2) < min(t1, t2):
                invalid(_("Opening {opening}: rooms overlap at the opening."))

        for cid, room in hits:
            if vent.bottom + vent.height > room.height + 1e-9:
                invalid(_("Opening {opening}: cfast:bottom + cfast:height exceeds the height of room {room} ({height} m)."),
                        room=cid, height=room.height)

        result = CfastWallVent(vid, [cid for cid, _ in hits], round(offset, 3), width, vent.height, vent.bottom)
        result.face = face
        return result


class GeometryOutput(inkex.OutputExtension):
    select_all = (ShapeElement,)
    include_targets = False

    def effect(self):
        # inkex opens the output file after effect() and before save().
        self.geometry = CfastProcessing().mapping(self.svg, include_targets=self.include_targets)


class ExportCfastGeometry(GeometryOutput):
    include_targets = True

    def save(self, stream):
        comps, w_vents, devices = self.geometry
        model = CfastFile(comps, w_vents, devices)
        cfast_content = model.to_string()
        stream.write("{}\n".format(cfast_content).encode('utf-8'))

        self.msg(_("Export completed successfully."))
        self.msg('=================================')
        self.msg(_("Rooms: {count}").format(count=len(comps)))
        self.msg(_("Openings: {count}").format(count=len(w_vents)))
        if devices:
            self.msg(_("Thermal targets: {count}").format(count=len(devices)))
        if len(w_vents) > 100:
            self.msg('---------------------------------')
            self.msg(_("Warning: the building has more than 100 rooms."))
            self.msg(_("CFAST does not support this many rooms."))
            self.msg(_("Save the geometry as a .smv file to view it in Smokeview."))
        self.msg('---------------------------------')
        self.msg(cfast_content)
    

if __name__ == '__main__':
    ExportCfastGeometry().run()
