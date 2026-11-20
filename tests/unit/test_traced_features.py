"""Traced features (trees, water, bunkers) the map is missing."""
import json

import pytest
import yaml

from ai_caddie.caddie.course.hole_builder import build_course
from ai_caddie.caddie.course.models import (
    CourseOverrides,
    ExtraFeature,
    FeatureKind,
    load_features,
    save_features,
)
from ai_caddie.caddie.course.overpass import parse_elements
from ai_caddie.caddie.course.queries import hazards_in_play
from ai_caddie.caddie.ui.server import App

from .osm_fixture import _ll, local, overpass_json
from .test_agent import ctx  # noqa: F401  (fixture)


def _square(cx, cy, r):
    return [tuple(_ll(cx + dx, cy + dy).values()) for dx, dy in ((-r, -r), (r, -r), (r, r), (-r, r))]


def test_traced_trees_become_hazards_in_play():
    trees = ExtraFeature(id="abc123", kind="trees", polygon=_square(30, 150, 12), name="Big pines")
    course = build_course(parse_elements(overpass_json()), CourseOverrides(features=[trees]))
    hole = course.hole("1")
    assert any(z.osm_id == "drawn-abc123" and z.kind is FeatureKind.TREES for z in hole.hazards)
    hits = hazards_in_play(hole, local(0, 0), max_yards=250)
    assert any(h.osm_id == "drawn-abc123" and h.side == "right" for h in hits)


def test_features_file_round_trip(tmp_path):
    p = tmp_path / "f.yaml"
    assert load_features(p) == []
    feats = [ExtraFeature(id="a1", kind="water", polygon=_square(0, 0, 5))]
    save_features(p, feats)
    assert load_features(p) == feats and p.read_text().startswith("# Features traced")
    with pytest.raises(ValueError, match="at least 3"):
        ExtraFeature(id="x", kind="trees", polygon=[(40.0, -111.0), (40.1, -111.0)])


def test_ui_add_and_delete_traced_feature(ctx, tmp_path, monkeypatch):  # noqa: F811
    feats_file = tmp_path / "traced.yaml"
    cfg = tmp_path / "caddie.yaml"
    cfg.write_text(yaml.safe_dump({"course": {"features": str(feats_file)}}))

    def rebuild(_path):
        ovr = CourseOverrides(features=load_features(feats_file))
        return build_course(parse_elements(overpass_json()), ovr)

    monkeypatch.setattr("ai_caddie.caddie.agent.cli.build_from_config", rebuild)
    app = App(ctx, None, str(cfg))
    status, _ = app.handle("POST", "/api/features", {"kind": "trees", "polygon": [list(p) for p in _square(30, 150, 12)]})
    assert status == 200 and len(load_features(feats_file)) == 1
    traced = [f for f in app.geojson["features"] if f["properties"].get("traced_id")]
    assert len(traced) == 1 and traced[0]["properties"]["kind"] == "trees"
    assert any(z.osm_id.startswith("drawn-") for z in ctx.course.hole("1").hazards)  # the live context was rebuilt
    assert app.handle("POST", "/api/features", {"kind": "lava", "polygon": []})[0] == 400
    assert app.handle("POST", "/api/features", {"kind": "out_of_bounds", "polygon": [list(p) for p in _square(0, 0, 5)]})[0] == 400
    status, _ = app.handle("POST", "/api/features/delete", {"id": traced[0]["properties"]["traced_id"]})
    assert status == 200 and load_features(feats_file) == []
    assert json.dumps(app.geojson).count("traced_id\": \"") == 0
