# cfast-inkex
## I. Inkscape extension for creating building models for CFAST

### System requirements
1. Inkscape 1.2 or later (*[download](https://inkscape.org/release/inkscape-1.2/)*)
2. CFAST 7.7 and Smokeview 6.11 (*[download](https://pages.nist.gov/cfast/downloads.html)*)

### Installation
1. Download the latest version of the extension from the [Releases](https://github.com/bvchirkov/cfast-inkex/releases) page.
2. Extract the archive into your Inkscape extensions folder. You can find the folder path under `Preferences -> System -> User extensions`.
3. Restart Inkscape.

----

## II. Usage

### Layer naming
To create your building model, start by creating floors. Each floor consists of a group of layers.

![](https://raw.githubusercontent.com/bvchirkov/imgs/main/cfast_inkex_layers_tree.png)

![](https://raw.githubusercontent.com/bvchirkov/imgs/main/cfast_inkex_create_levels.gif)

Each floor must have a name starting with `Level` followed by the floor number. For example, `Level1`, `Level2`, etc.

Each floor can contain any number of layers, but the extension extracts data only from the `rooms*` and `doors*` layers.

### Creating a model
You can create rooms and doors in any order. However, doors must be created on `doors*` layers and rooms on `rooms*` layers.

To create rooms and doors, use the Rectangle tool. Its settings don't matter. You can use any colour, fill and stroke width.

Doors must be placed on room boundaries. See the illustration below for placement rules.

![](https://raw.githubusercontent.com/bvchirkov/imgs/main/cfast_inkex_doors_position.png)

### Scale calibration
To calibrate the scale, select a room whose actual dimensions you know. Go to `Extensions -> CFAST -> Calibrate geometry...` and enter the actual width and depth of the room in metres.

Repeat this procedure for each floor. Each new calibration overrides the previous one.

### Floor alignment
Use the Align floors tool to link floors and ensure they are correctly aligned in the exported model.

Select the `rooms*` layer of the reference floor. Draw a circle centred on the alignment point. Repeat this step for each remaining floor, placing the circle at the corresponding point.

Then follow these steps.

1. Hold down the Shift key and select both circles, starting with the one on the lower floor.
2. Use `Extensions -> CFAST -> Align floors...` to link or unlink floors.

**Notes**
* The reference floor is always the lower of the two floors.
* Only adjacent floors can be linked.

### Export
Before exporting, make sure you have calibrated the scale for each floor.

#### Exporting to CFAST
`File > Save as... > CFAST geometry (*.in)`

#### Exporting to Smokeview
`File > Save as... > Smokeview geometry (*.smv)`

- useful for 3D visualisation
- useful for models with over 100 rooms

---

## III. Tips
1. Enable snapping
2. Use guides
