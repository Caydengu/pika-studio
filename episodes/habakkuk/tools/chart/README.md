# North Atlantic chart artwork

The episode already includes the finished chart in `scenes/chart_art/`. The two scripts here rebuild its five assets from the bundled coastline data and seeded drawing routines. Blender needs only those assets to render the relief. No network access or GPU is needed to generate them once the Python packages are available.

## Source and credit

Made with [Natural Earth](https://www.naturalearthdata.com/downloads/50m-physical-vectors/50m-land/). The 1:50 million Land polygons are [public domain under Natural Earth’s terms](https://www.naturalearthdata.com/about/terms-of-use/). The [original ZIP](https://naturalearth.s3.amazonaws.com/50m_physical/ne_50m_land.zip) is preserved intact at `source/ne_50m_land.zip` beside these scripts. It contains the provider’s metadata and version file. That file reports **4.1.0** while the download page lists **4.0.0**. The pinned SHA-256 below identifies the exact input. The generator rejects any other archive before writing artwork.

The coastline represents modern generalized geography. This is an original tabletop illustration of a proposed airfield. The thickness of the land, coast-parallel engraved strokes, waves, lights, figures and their movement are artistic choices. They do not document bathymetry, historical routes, aircraft range, operational boundaries or a proposed site. The models are deliberately enlarged against the map.

## Rebuild

Run these commands from the **episode directory**. The example creates a fresh export in `chart-check/`. Both scripts accept `--output DIR` relative to the working directory. Omitting that option writes to the episode’s `scenes/chart_art/` relative to the scripts. Existing files of the same names are replaced. Other files are left alone.

The optional [uv](https://docs.astral.sh/uv/) commands install the pinned dependencies in an isolated environment without editing the project. The first run may need network access for Python or wheels. With those libraries already installed, ordinary `python tools/chart/prepare.py --output chart-check` and `python tools/chart/etch.py --output chart-check` work as well.

```sh
uv run --no-project --isolated --python 3.12 \
  --with numpy==2.5.5 --with opencv-python-headless==5.1.0.95 --with shapely==2.2.0 \
  python tools/chart/prepare.py --output chart-check
uv run --no-project --isolated --python 3.12 \
  --with numpy==2.5.5 --with opencv-python-headless==5.1.0.95 --with shapely==2.2.0 \
  python tools/chart/etch.py --output chart-check
```

Each script prints SHA-256 values. Compare the clean export byte for byte with the original scene assets using the following shell loop.

```sh
for name in coast.json engraving.png land.png paper.png sea.png
do
  cmp "chart-check/$name" "scenes/chart_art/$name" || exit 1
done
```

## What the scripts draw

- `prepare.py` reads exterior rings from the zipped shapefile, joins adjoining polygons, omits interior holes and filters tiny fragments. It uses a spherical azimuthal equidistant projection centred at 52° N, 31° W. One model unit represents 1,000 km on the projected chart. The simplified coordinates are rounded to five decimals. The resulting `coast.json` contains 700 outlines with 19,908 vertices.
- The same outlines anchor the 3,840 × 5,440 grayscale masks. `land.png` and `sea.png` carry ink density, the ten-degree graticule and coastal linework. `paper.png` carries paper grain and folds. The drawing seed is 1943.
- `etch.py` draws and feathers fine wave strokes for the opening close-up in a 3,072 × 3,072 grayscale `engraving.png`. Its independent seed is 157.
- The production relief and extended shot load those four PNGs and the geometry. Only a discarded standalone `ink` study requested `pencil.png`. That experiment and the contact-sheet preview are excluded from this rebuild.

## Verification

Two fresh exports, one using an explicit destination and one using the default, matched all five original scene assets byte for byte. No tolerance was applied. Tests used Linux x86-64, uv 0.12.5, CPython 3.12.3, NumPy 2.5.5, opencv-python-headless 5.1.0.95, Shapely 2.2.0 and GEOS 3.14.1. Blender 4.2.9 LTS constructed both the base relief and its extended version from the clean export without a pencil texture. This was a scene construction check. The tools do not render frames.

Other library builds or hardware can affect geometry ordering, numerical rounding or PNG compression. Check the hashes before replacing scene assets. The following reference values are relative to the episode directory.

```text
0b8e670cf80dce9cbebe2a193bc44ba5602758c22e1fa603980553646d7ff162  tools/chart/source/ne_50m_land.zip
bc76b1b596322c661652bb7512661b41772ac53c5b79177906bfbae713e3c8fb  tools/chart/prepare.py
708d537527c86f636afdce1c6a50c4219ddc936f9b976221815441ac8618b56f  tools/chart/etch.py
f1af82d87185209e75b0befdcf0334c98748cedc8900e851a0e598869ac75053  scenes/chart_art/coast.json
e4ba4639d8c2be3b7214f0b44454574670307ae4f277b44093fedc498eff0361  scenes/chart_art/engraving.png
10cee2c83afc09b50348f9f23287db915288f3a1815de48b118acbd6db6da7c2  scenes/chart_art/land.png
725488a8204dc9e31651c041eefbfc9ff338d295260612f4a026cd964a2acc06  scenes/chart_art/paper.png
ced04d3886eb2bebf261a988fd637bb85241aa22d45520a4e39c99413f33f295  scenes/chart_art/sea.png
```
