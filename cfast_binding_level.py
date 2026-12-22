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

import inkex
from inkex import ShapeElement

from cfast_i18n import _
from cfast_properties import level_of, object_kind

LINK = 'link'
UNLINK = 'unlink'


class CfastLinkingLevels(inkex.EffectExtension):
    """Align the second marker to the first. Store the link on the second marker's floor."""
    def add_arguments(self, pars):
        pars.add_argument("--tab")
        pars.add_argument("--linking", type=str, dest="linking")

    def effect(self):
        opt = self.options

        selected_elems = list(self.svg.selection.filter(ShapeElement).values())
        if len(selected_elems) != 2:
            raise inkex.AbortExtension(_("Select two floor markers."))
        selected_elem_1 = selected_elems[0]
        selected_elem_2 = selected_elems[1]
        if any(object_kind(elem) == "target" for elem in selected_elems):
            raise inkex.AbortExtension(_("Thermal targets cannot be used to align floors."))
        attr_name = 'cfast:link_id'

        markers = (inkex.Circle, inkex.Ellipse)
        if isinstance(selected_elem_1, markers) and isinstance(selected_elem_2, markers):
            level_parent = level_of(selected_elem_2)
            if level_parent is None:
                raise inkex.AbortExtension(_("Select a marker on a Level layer to align the floors."))
            if opt.linking == LINK:
                level_parent.set(attr_name, '{},{}'.format(selected_elem_1.get_id(), selected_elem_2.get_id()))
            elif opt.linking == UNLINK:
                level_parent.pop(attr_name, None)
        else:
            raise inkex.AbortExtension(_("Use circles or ellipses as floor markers."))

if __name__ == '__main__':
    CfastLinkingLevels().run()
