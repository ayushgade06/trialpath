import json, pathlib
import pytest, relate
from trialpath.store import Store, DEFAULT_STORE

MANIFEST = json.loads((pathlib.Path(DEFAULT_STORE).parent / "MANIFEST.json").read_text())


@pytest.fixture(scope="module")
def store():
    s = Store()
    yield s
    s.close()


def test_counts_match_manifest(store):
    s = store.run("stats")[0]
    assert s["trials"] == MANIFEST["store"]["trials"] >= 3500
    assert s["criteria"] == MANIFEST["store"]["criteria"]
    assert s["structured"] == MANIFEST["store"]["structured_criteria"]


def test_every_facility_has_a_point(store):
    assert store.cypher("MATCH (f:Facility) WHERE f.location IS NULL RETURN count(f) AS n")[0]["n"] == 0


def test_mumbai_pune_distance(store):
    d = store.cypher("RETURN point.distance(point({latitude:19.076, longitude:72.8777}), point({latitude:18.5204, longitude:73.8567})) / 1000 AS km")[0]["km"]
    assert 110 <= d <= 130


def test_unique_constraint_rejects_duplicate(store):
    with pytest.raises(relate.Error):
        store.cypher("CREATE (:Trial {nct_id: 'NCT07190469'})")


def test_overlay_rolls_back(store):
    store.run("patient_upsert", pid="t", age=50, sex="FEMALE", max_km=None, lat=None, lon=None,
              conditions=["D001943"], drugs=["trastuzumab"], biomarkers=[], states=[])
    assert store.conn.execute("MATCH (p:Patient) RETURN count(p) AS n").fetchall()[0]["n"] == 1
    store.rollback()
    assert store.cypher("MATCH (p:Patient) RETURN count(p) AS n")[0]["n"] == 0


def test_drug_class_closure(store):
    rows = store.cypher("MATCH p = (:Drug {name:'trastuzumab emtansine'})-[:IN_CLASS|BROADER]->{1,4}(k:DrugClass {name:'HER2-directed therapy'}) RETURN count(p) AS n")
    assert rows[0]["n"] >= 1


def test_mesh_hierarchy_reaches_neoplasms(store):
    rows = store.cypher("MATCH (:Condition {cid:'D064726'})-[:BROADER]->{1,8}(n:Condition {name:'Neoplasms'}) RETURN count(*) AS n")
    assert rows[0]["n"] >= 1
