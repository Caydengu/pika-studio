"""Forensic joins between the cut and a one-video Analytics response."""

from shutil import which
import subprocess
from types import SimpleNamespace

import pytest

from studio import retention


def test_intervals_include_a_cut_and_only_the_relevant_words():
    shots = [
        {"id": "rain", "start": 0, "end": 3, "source_in": 20},
        {"id": "sky", "start": 3, "end": 200, "source_in": 40},
    ]
    cards = [
        SimpleNamespace(start=0, end=2, text="A"),
        SimpleNamespace(start=2, end=3, text="B"),
        SimpleNamespace(start=3, end=4, text="C"),
    ]
    rows = retention.intervals(200, shots, cards, {"after": 4, "cut": 3, "wind": 2, "end": 199})
    assert len(rows) == 100
    assert rows[0] == dict(frame=1, local=22, picture="rain", shots=["rain"], cards=["A"], beats=[])
    assert rows[1] == dict(
        frame=3, local=41, picture="sky", shots=["rain", "sky"], cards=["B", "C"], beats=["wind", "cut"]
    )
    assert rows[2]["beats"] == ["after"]
    assert not rows[2]["cards"]
    assert rows[-1]["beats"] == ["end"] and rows[-1]["local"] == 237


def test_short_cut_fractional_edges():
    rows = retention.intervals(
        1080,
        [dict(id="one", start=0, end=11), dict(id="two", start=11, end=1080)],
        [SimpleNamespace(start=10, end=11, text="One frame")],
        {"impact": 10, "turn": 11},
    )
    assert rows[0]["shots"] == ["one"] and rows[0]["beats"] == ["impact"]
    assert rows[1]["shots"] == ["one", "two"] and rows[1]["beats"] == ["turn"]
    assert rows[0]["cards"] == rows[1]["cards"] == ["One frame"]
    assert rows[1]["frame"] == 16 and rows[-1]["frame"] == 1074


@pytest.mark.skipif(not which("node"), reason="Node required for the embedded importer")
def test_browser_importer():
    js = retention.TEMPLATE.read_text().split('<script id="math">', 1)[1].split("</script>", 1)[0]
    script = r"""
const assert = require("node:assert/strict");
const meta = {video:"privateTEST",from:"2024-02-29",to:"2024-03-02",audience:"ORGANIC"};
const id = "0".repeat(64);
const rows = Array.from({length:100}, (_,i)=>[i===0 ? 1.3 : i/100,null,(i+1)*0.01]);
const raw = {columnHeaders:["audienceWatchRatio","irrelevant","elapsedVideoTimeRatio"].map(name=>({name})),
              rows:rows.slice().reverse()};
const saved=checkedReport(raw,id,meta);
assert.deepEqual(saved.series,rows.map(r=>r[0]));
assert.deepEqual(checkedReport(saved,id),saved);
assert.throws(()=>checkedReport(saved,"other"),/different movie/);
assert.throws(()=>checkedReport({...saved,schema:"other"},id),/Unknown/);
assert.throws(()=>checkedReport({...saved,series:[0]},id),/finite/);
assert.throws(()=>checkedReport({...raw,rows:[]},id,meta),/100 intervals/);
assert.throws(()=>checkedReport({...raw,columnHeaders:raw.columnHeaders.slice(1)},id,meta),/Request/);
assert.throws(()=>checkedReport({...raw,columnHeaders:[...raw.columnHeaders,raw.columnHeaders[0]]},id,meta),/unique/);
for (const change of [{video:12345678901},{video:"123"},{from:"2023-02-29"},{to:"2023-02-04"},
                      {from:"2024-02-1"},{to:""},{audience:"other"}]) {
  assert.throws(()=>checkedReport(raw,id,{...meta,...change}));
}
for (const bad of [
  [1,null,0],[1,null,1.01],[1,null,0.012],[1,null,0.02],[0.1,null,"0.01"],
  [false,null,0.01],[null,null,0.01],["1.1",null,0.01],[1e308,null,0.01],
  [-1,null,0.01],[0.01],[1,null,{}],[1,null,null]
]) assert.throws(()=>checkedReport({...raw,rows:[bad,...rows.slice(1)]},id,meta));
assert.deepEqual(extremes([2,1,1,3,2]),[{n:1,delta:-1},{n:3,delta:2}]);
assert.deepEqual(extremes([0,0,0]),[undefined,undefined]);
"""
    subprocess.run([which("node"), "-e", js + script], check=True)
