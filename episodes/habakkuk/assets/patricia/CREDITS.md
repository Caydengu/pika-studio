# Patricia Lake scene provenance

## Sky

The sky is [Kloppenheim 06 (Pure Sky)](https://polyhaven.com/a/kloppenheim_06_puresky), original by Greg Zaal, sky edits by Jarod Guest, [CC0](https://polyhaven.com/license). [Original 4K HDR](https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/4k/kloppenheim_06_puresky_4k.hdr), verified against Poly Haven's API. SHA-256 `1bebd7cbbfb5c48a642f03d93bffbabb2c42d0b109061f37a72259d1cbdb3053`. This provides illumination and cloud cover. It contains no local geography.

## Skyline

SRTM data courtesy of the U.S. Geological Survey. The broad relief of Pyramid Mountain seen from Patricia Lake uses [Shuttle Radar Topography Mission](https://www.usgs.gov/centers/eros/science/usgs-eros-archive-digital-elevation-shuttle-radar-topography-mission-srtm) measurements from February 2000. We used the original 3 arc-second release, distributed in the public domain. See the [NASA release agreement](https://www.nasa.gov/wp-content/uploads/2023/04/sp-4407-etuv6.pdf#page=707) and [SRTM data attribution](https://github.com/tilezen/joerd/blob/master/docs/attribution.md#srtm).

- The [North America SRTM3 tile N52W119](https://srtm.kurviger.de/SRTM3/North_America/N52W119.hgt.zip) came from a mirror of the original HGT files. Its ZIP SHA-256 is `facd861edbf6b099ac5a83199e56c4632f54af43cbee4790ab6cbdb19329da2c`.
- The derived Blender input `pyramid.npz` has SHA-256 `7dbfb2cc086f5ccc835900df02c0ab420e50d7d87dbea02ba984669672dcb245`. The optional offline recipe `python prepare_terrain.py N52W119.hgt.zip pyramid.npz` uses NumPy, Numba and SciPy. Rendering only needs Blender with its bundled NumPy.
- The scene samples a view toward 325.8° from approximately 52.90278° N, 118.10194° W. The recipe fills missing samples, interpolates a 6 m working grid and adds finer channels and rock outcrops. The fine relief, rock colors, snow, lower hills, shoreline, trees, light and weather are artistic interpretations. The camera and model positions are approximate.

## Floating model

The boathouse is an original interpretive reconstruction. [Jasper Yellowhead Museum & Archives](https://jaspermuseum.org/habbakuk-1943-model-ice-sawdust-ship/) provided the main visual references, [summer JYMA 84.32.251](https://jaspermuseum.org/wp-content/uploads/2023/07/84.32.251-1024x755.jpg) for the gable, openings, waterline, moorings and surrounding ridge, and [earlier JYMA 84.32.252](https://jaspermuseum.org/wp-content/uploads/2023/07/84.32.252.jpg) for the roof ribs and timber. [Alberta Aviation Museum](https://albertaaviationmuseum.com/operation-habbakuk-the-iceberg-aircraft-carrier/) describes the roof covering the test model. No archival images are reproduced. The interior light, wear, colors, incidental props and camera movement are imagined.

## The return to the lake

The return to Patricia Lake imagines a period after the machinery was removed, with the same structure riding lower in the water. [Langley (1986), pp. 126–129](https://doi.org/10.7202/800233ar) describes removal, subsidence and the absence of the roof from the later underwater survey. The [Jasper Yellowhead Historical Society](https://jaspermuseum.org/habbakuk-1943-model-ice-sawdust-ship/) and [Alberta Aviation Museum](https://albertaaviationmuseum.com/operation-habbakuk-the-iceberg-aircraft-carrier/) differ on timing. The film assigns no date to this stage. The water level, list, remaining roof, visible empty framing and rain are visual interpretations. No accelerated collapse is shown.
