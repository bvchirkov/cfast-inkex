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

from cfast_i18n import _
from cfast_properties import level_of, rectangle_bounds

class CfastBindingGeom(inkex.EffectExtension):
    def add_arguments(self, pars):
        pars.add_argument("--tab")
        pars.add_argument("--width",    type=float,          dest="width")
        pars.add_argument("--depth",    type=float,          dest="depth")

    def effect(self):
        opt = self.options

        selected_elem = self.svg.selection.filter(inkex.Rectangle).first()
        level_parent = level_of(selected_elem)
        if level_parent is None:
            raise inkex.AbortExtension(_("Select a rectangle on a Level layer to calibrate the floor."))
        
        bounds = rectangle_bounds(selected_elem)
        level_parent.set("cfast:k_width", opt.width / bounds.width)
        level_parent.set("cfast:k_height", opt.depth / bounds.height)

if __name__ == '__main__':
    CfastBindingGeom().run()
