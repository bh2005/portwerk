"""Cluster aus mehreren Nodes: Zuordnung, Regeln, Ausgabe in der Geräteliste."""


def dev(client, admin, hostname, **kw):
    r = client.post("/api/devices", headers=admin, json={"hostname": hostname, "type": "firewall", **kw})
    assert r.status_code == 201, r.text
    return r.json()


def test_cluster_assign_and_output(client, admin, site):
    a = dev(client, admin, "fw-1")
    b = dev(client, admin, "fw-1-n2")
    r = client.put(f"/api/devices/{b['id']}/cluster", headers=admin, json={"cluster_id": a["id"]})
    assert r.status_code == 200, r.text
    assert r.json()["cluster_id"] == a["id"] and r.json()["node_label"] == "Node 2" and r.json()["cluster_name"] == "fw-1"
    head = client.get(f"/api/devices/{a['id']}", headers=admin).json()
    assert head["node_label"] == "Node 1" and [n["hostname"] for n in head["nodes"]] == ["fw-1-n2"] and head["cluster_id"] is None
    items = {d["hostname"]: d for d in client.get("/api/devices", headers=admin).json()["items"]}
    assert items["fw-1-n2"]["cluster_name"] == "fw-1" and len(items["fw-1"]["nodes"]) == 1
    # eigene Bezeichnung
    assert client.put(f"/api/devices/{b['id']}/cluster", headers=admin, json={"cluster_id": a["id"], "node_label": "Standby"}).json()["node_label"] == "Standby"


def test_cluster_rules(client, admin, site):
    a, b, c = dev(client, admin, "x-1"), dev(client, admin, "x-2"), dev(client, admin, "x-3")
    put = lambda did, cid: client.put(f"/api/devices/{did}/cluster", headers=admin, json={"cluster_id": cid})
    assert put(a["id"], a["id"]).status_code == 400                    # nicht sein eigener Kopf
    assert put(a["id"], 99999).status_code == 400                      # Kopf unbekannt
    assert put(b["id"], a["id"]).status_code == 200
    assert put(c["id"], b["id"]).status_code == 400                    # keine Ketten: b ist selbst Node
    assert put(a["id"], c["id"]).status_code == 400                    # a ist Kopf und darf kein Node werden
    assert put(404404, a["id"]).status_code == 404


def test_cluster_release_and_head_delete(client, admin, site):
    a, b = dev(client, admin, "h-1"), dev(client, admin, "h-2")
    client.put(f"/api/devices/{b['id']}/cluster", headers=admin, json={"cluster_id": a["id"]})
    assert client.put(f"/api/devices/{b['id']}/cluster", headers=admin, json={"cluster_id": None}).json()["cluster_id"] is None
    client.put(f"/api/devices/{b['id']}/cluster", headers=admin, json={"cluster_id": a["id"]})
    assert client.delete(f"/api/devices/{a['id']}", headers=admin).status_code == 200      # Kopf gelöscht → Node wird eigenständig
    assert client.get(f"/api/devices/{b['id']}", headers=admin).json()["cluster_id"] is None


def test_device_update_keeps_cluster(client, admin, site):
    a, b = dev(client, admin, "k-1"), dev(client, admin, "k-2")
    client.put(f"/api/devices/{b['id']}/cluster", headers=admin, json={"cluster_id": a["id"]})
    r = client.put(f"/api/devices/{b['id']}", headers=admin, json={"hostname": "k-2", "type": "firewall", "note": "geändert"})
    assert r.status_code == 200 and r.json()["cluster_id"] == a["id"]
