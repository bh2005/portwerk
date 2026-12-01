-- Cluster aus mehreren Nodes (z. B. FortiGate-HA-Paar): jeder Node bleibt ein eigenes Gerät (eigene Ports, Kabel, Rack-Position);
-- cluster_id verweist auf das Cluster-Kopf-Gerät (Node 1), node_label ist die Bezeichnung des Nodes ("Node 1", "Node 2" …).
ALTER TABLE devices ADD COLUMN cluster_id INTEGER REFERENCES devices(id) ON DELETE SET NULL;
ALTER TABLE devices ADD COLUMN node_label TEXT NOT NULL DEFAULT '';
CREATE INDEX IF NOT EXISTS idx_devices_cluster ON devices(cluster_id);
