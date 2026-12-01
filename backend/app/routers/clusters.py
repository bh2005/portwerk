"""Cluster: mehrere Geräte (Nodes) gehören logisch zusammen, z. B. ein FortiGate-HA-Paar oder ein Stack.

Jeder Node ist ein eigenes Gerät (eigene Ports, Kabel, Rack-Position). Das Cluster-Kopf-Gerät (Node 1) ist das Gerät, auf das die
übrigen Nodes über ``cluster_id`` zeigen; Ketten gibt es nicht."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .. import access, audit, db
from ..access import require_writer
from ..auth import Principal

router = APIRouter(prefix="/api", tags=["cluster"])


class ClusterIn(BaseModel):
    cluster_id: Optional[int] = None                 # Kopf-Gerät; None = kein Mitglied (eigenständig bzw. selbst Kopf)
    node_label: str = Field(default="", max_length=40)


def cluster_info(d: dict) -> None:
    """Ergänzt ein Geräte-Dict um ``cluster_name`` (bei Mitgliedern) bzw. ``nodes`` (beim Kopf)."""
    if d.get("cluster_id"):
        head = db.row("SELECT hostname FROM devices WHERE id = ?", (d["cluster_id"],))
        d["cluster_name"] = head["hostname"] if head else ""
        d["nodes"] = []
        return
    d["cluster_name"] = ""
    d["nodes"] = db.rows("""SELECT n.id, n.hostname, n.node_label, n.status, n.location_id, n.rack_position, n.height_u
                            FROM devices n WHERE n.cluster_id = ? ORDER BY n.node_label COLLATE NOCASE, n.hostname COLLATE NOCASE""", (d["id"],))


@router.put("/devices/{did}/cluster")
def set_cluster(did: int, body: ClusterIn, me: Principal = Depends(require_writer)):
    """Ordnet ein Gerät als Node einem Cluster zu (``cluster_id`` = Kopf-Gerät) oder löst die Zuordnung (``cluster_id`` = null).
    Die Node-Bezeichnung lässt sich auch beim Kopf-Gerät setzen."""
    d = db.row("SELECT * FROM devices WHERE id = ?", (did,))
    if not d:
        raise HTTPException(404, "Gerät nicht gefunden")
    access.require_write(me, access.site_of_location(d["location_id"]))
    label = body.node_label.strip()
    if body.cluster_id is not None:
        if body.cluster_id == did:
            raise HTTPException(400, "Ein Gerät kann nicht sein eigener Cluster-Kopf sein")
        head = db.row("SELECT * FROM devices WHERE id = ?", (body.cluster_id,))
        if not head:
            raise HTTPException(400, "Cluster-Kopf nicht gefunden")
        if head["cluster_id"]:
            raise HTTPException(400, f"{head['hostname']} ist selbst Node eines Clusters – bitte den Kopf des Clusters wählen")
        if db.row("SELECT id FROM devices WHERE cluster_id = ?", (did,)):
            raise HTTPException(400, f"{d['hostname']} ist Kopf eines Clusters; erst dessen Nodes umhängen oder lösen")
        access.require_read(me, access.site_of_location(head["location_id"]), "Gerät")
        if not label:
            n = db.row("SELECT COUNT(*) AS n FROM devices WHERE cluster_id = ?", (head["id"],))["n"]
            label = f"Node {n + 2}"
        if not head["node_label"]:
            db.execute("UPDATE devices SET node_label = 'Node 1' WHERE id = ?", (head["id"],))
    db.execute("UPDATE devices SET cluster_id = ?, node_label = ? WHERE id = ?", (body.cluster_id, label if body.cluster_id is not None else (label or d["node_label"]), did))
    audit.log(me.name, "device.cluster", "device", did,
              f"{d['hostname']} → Cluster {body.cluster_id}" if body.cluster_id is not None else f"{d['hostname']} aus Cluster gelöst")
    out = db.row("SELECT * FROM devices WHERE id = ?", (did,))
    cluster_info(out)
    return out
