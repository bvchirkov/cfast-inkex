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

import inkex
from inkex import ShapeElement, Layer, Rectangle, Circle, Ellipse

LR = '\n'
DEFAULT_HEIGHT_LEVEL = 3.0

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
    def __init__(self, k_height:float, k_width:float):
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
    def __init__(self, comparaments:list, wallvents:list):
        self.comparaments = comparaments
        self.wallvents = wallvents
    
    def to_string(self) -> str:
        content = self.HEAD + LR
        
        content += LR + "!! Scenario Configuration" + LR
        content += self.TIME + LR
        content += self.INIT + LR
        content += self.MISC + LR

        content += LR + "!! Compartments" + LR
        for comp in self.comparaments:
            content += str(comp) + LR
        
        content += LR + "!! Wall vents" + LR
        for wallvent in self.wallvents:
            content += str(wallvent) + LR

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

    def __init__(self, id:str, comp_ids:list, offset:float, width:float, top=float(2), bottom=float(0)):
        self.type = 'WALL'
        self.id:str = id
        self.comp_ids:list = comp_ids
        self.offset = offset
        self.width = width
        self.top = top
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
               '      BOTTOM = {bottom} HEIGHT = {height} WIDTH = {width}\n'.format(bottom=self.bottom, height=self.top, width=self.width) + \
               '      FACE = \'{face}\' OFFSET = {offset} /'.format(face=self.face, offset=self.offset)

class CfastRectangle():
    def __init__(self, rect:Rectangle, z:float, scale:CfastScale):
        self.rect:Rectangle = rect
        self.scale = scale
        self.x0 = self.scale.convert_width(rect.left)
        self.y0 = (-1)*self.scale.convert_depth(rect.bottom)
        self.z0 = z
        
        self.width  = scale.convert_width(rect.width)
        self.height = scale.convert_depth(rect.height)

    def set_offset(self, dx:float, dy:float):
        self.x0 = round(self.x0 + dx, 4)
        self.y0 = round(self.y0 + dy, 4)

    def bounds(self):
        # Убираем погрешность сложения на общей границе после привязки этажей.
        return self.x0, self.y0, round(self.x0 + self.width, 4), round(self.y0 + self.height, 4)


def object_order(identifier):
    # Сохраняем порядок rect1, rect2, rect10 и допускаем именованные объекты.
    suffix = identifier[4:].replace('-', '')
    if identifier.startswith('rect') and suffix.isdecimal():
        return (0, int(suffix))
    
    return (1, identifier)


class CfastProcessing:

    def mapping(self, elements):
        comps_raw = {}
        wallvents_raw = {}
        spots = {}
        scale:CfastScale = None
        origin_z = 0.0
        levels_links = {}
        num_of_levels = 0
        
        for elem in elements:
            if isinstance(elem, Layer):
                if 'level' in elem.label.lower():
                    origin_z = DEFAULT_HEIGHT_LEVEL * num_of_levels
                    scale = CfastScale(float(elem.get('cfast:k_width')), float(elem.get('cfast:k_height')))
                    link_id = elem.get('cfast:link_id')
                    if link_id is not None:
                        levels_links[origin_z] = link_id.split(',')
                    num_of_levels += 1
            elif isinstance(elem, Rectangle):
                parent_name = (elem.getparent().label or '').lower()
                if 'room' in parent_name:
                    comps_raw[elem.get_id()] = CfastRectangle(elem, origin_z, scale)
                elif 'door' in parent_name:
                    wallvents_raw[elem.get_id()] = CfastRectangle(elem, origin_z, scale)
            elif isinstance(elem, Circle) or isinstance(elem, Ellipse):
                spots[elem.get_id()] = {'x':scale.convert_width(elem.center[0]),
                                        'y':-scale.convert_depth(elem.center[1])}
        

        for z in levels_links:
            bottom_spot_id:str = levels_links[z][0]
            top_spot_id:str = levels_links[z][1]
            bottom_spot = spots[bottom_spot_id]
            top_spot = spots[top_spot_id]
            d_x:float = bottom_spot['x'] - top_spot['x']
            d_y:float = bottom_spot['y'] - top_spot['y']
            spots[top_spot_id] = {'x': top_spot['x'] + d_x, 'y': top_spot['y'] + d_y}

            for comp_rect in list(comps_raw.values()) + list(wallvents_raw.values()):
                if comp_rect.z0 == z:
                    comp_rect.set_offset(d_x, d_y)


        # Порядок помещений в COMP и у каждой пары COMP_IDS должен совпадать.
        rooms = sorted(comps_raw.items(), key=lambda item: (item[1].z0, object_order(item[0])))
        comps = [
            CfastComparament(cid, room.height, room.width, DEFAULT_HEIGHT_LEVEL, CfastPoint(room.x0, room.y0, room.z0))
            for cid, room in rooms
        ]
        vents = [
            self.process_wallvent(vid, wallvents_raw[vid], rooms)
            for vid in sorted(wallvents_raw, key=object_order)
        ]
        
        return comps, vents

    @staticmethod
    def process_wallvent(vid, vent, rooms):
        def invalid(reason):
            raise inkex.AbortExtension(f"Проём {vid}: {reason}.")

        x0, y0, x1, y1 = vent.bounds()
        if x0 >= x1 or y0 >= y1:
            invalid("нулевой размер проёма")

        # Считаем пересечения по площади. Узкое третье помещение может
        # пересекать проём, даже если в нём нет ни одного угла проёма.
        hits = []
        for cid, room in rooms:
            if room.z0 != vent.z0:
                continue
            left, bottom, right, top = room.bounds()
            if x0 < right and x1 > left and y0 < top and y1 > bottom:
                hits.append((cid, room))

        if not hits:
            invalid("находится вне помещений и не пересекает стену")
        if len(hits) > 2:
            invalid(f"неоднозначное пересечение с помещениями ({len(hits)}): " + ", ".join(cid for cid, _ in hits))

        def crossing(cid, room):
            left, bottom, right, top = room.bounds()
            # Два соседних угла внутри, два за одной стеной. Смещение
            # отсчитывается от начала стены при обходе против часовой стрелки.
            if left <= x0 and x1 <= right:
                if y0 < bottom < y1 < top:
                    return CfastFace.FRONT, x0 - left, vent.width
                if bottom < y0 < top < y1:
                    return CfastFace.REAR, right - x1, vent.width
            if bottom <= y0 and y1 <= top:
                if x0 < left < x1 < right:
                    return CfastFace.LEFT, top - y1, vent.height
                if left < x0 < right < x1:
                    return CfastFace.RIGHT, y0 - bottom, vent.height
            if left <= x0 and x1 <= right and bottom <= y0 and y1 <= top:
                invalid(f"целиком внутри помещения {cid}, не пересекает стену")
            invalid(f"должен пересекать ровно одну стену помещения {cid}")

        face, offset, width = crossing(*hits[0])
        if len(hits) == 2:
            other_face, _, _ = crossing(*hits[1])
            if {face, other_face} not in ({CfastFace.FRONT, CfastFace.REAR},
                                         {CfastFace.LEFT, CfastFace.RIGHT}):
                invalid("помещения должны находиться по разные стороны проёма")
            l1, b1, r1, t1 = hits[0][1].bounds()
            l2, b2, r2, t2 = hits[1][1].bounds()
            if max(l1, l2) < min(r1, r2) and max(b1, b2) < min(t1, t2):
                invalid("помещения перекрываются в области проёма")

        result = CfastWallVent(vid, [cid for cid, _ in hits], round(offset, 3), width)
        result.face = face
        return result


class GeometryOutput(inkex.OutputExtension):
    select_all = (ShapeElement,)

    def effect(self):
        # inkex открывает выходной файл после effect(), до вызова save().
        self.geometry = CfastProcessing().mapping(self.svg.selection.filter(ShapeElement).values())


class ExportCfastGeometry(GeometryOutput):
    def save(self, stream):
        comps, w_vents = self.geometry
        cfast_content = CfastFile(comps, w_vents).to_string()
        stream.write("{}\n".format(cfast_content).encode('utf-8'))

        self.msg('Экспорт данных успешно произведен')
        self.msg('=================================')
        self.msg('Количество помещений: {}'.format(len(comps)))
        self.msg('Количество проемов: {}'.format(len(w_vents)))
        if len(w_vents) > 100:
            self.msg('---------------------------------')
            self.msg('Внимание! Ваше здание содержит более 100 помещений.')
            self.msg('CFAST не работает с таким количеством помещений.')
            self.msg('Для просмотра здания, сохраните файл в формате \'smv\'')
        self.msg('---------------------------------')
        self.msg(cfast_content)
    

if __name__ == '__main__':
    ExportCfastGeometry().run()
