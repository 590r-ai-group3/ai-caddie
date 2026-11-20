# Test fixtures

## augusta_national_overpass.json.gz

Raw Overpass API response for Augusta National Golf Club (Augusta, GA), used by
`tests/unit/test_augusta_regression.py` as a fixed real-world regression case.

- Data © OpenStreetMap contributors, available under the Open Database License
  (ODbL 1.0): https://www.openstreetmap.org/copyright
- OSM snapshot: 2026-11-19T04:02:20Z (Overpass `timestamp_osm_base`), fetched
  2026-11-18 with `overpass.build_query(33.500558, -82.0225816, 1500)`.
- Contents: the `leisure=golf_course` polygons within 1500 m (Augusta National
  and Augusta Country Club) and the golf, water and tree features inside them.

The expected scorecard (standard 2026 Masters setup) is embedded in the test,
from GOLF.com, "How long is Augusta National?" (2026-04-09), with totals
cross-checked against PGA Tour course stats.

To refresh: re-run the query, then update the snapshot date above and any
test expectations that changed. Don't hand-edit the JSON.
