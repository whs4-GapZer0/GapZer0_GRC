"""Explicit SQLite demo catalog adapter; never a production fallback."""
from domain_service import meta
from framework_api import CatalogUnavailable

class LocalCatalog:
    # SQLite demo fixtures have no canonical revision/relationship data.
    def get_control(self, access, release_id, control_id):
        raise CatalogUnavailable("Control detail requires PostgreSQL")

    def list_instance_controls(self, access, release_id, control_id, *, after, limit, status, owner_id):
        raise CatalogUnavailable("Control relationships require PostgreSQL")

    def __init__(self, store):
        self.store = store
    def list_frameworks(self, access, *, after, limit):
        if after and after >= "040001000001":
            return []
        return [{**meta({"id":"040001000001"}), "framework_key":"local-demo", "title":"Local demo", "authority":"Local demo",
                 "latest_release_id":"050001000001", "releases":[{"id":"050001000001", "version":"demo", "status":"published", "source_published_at":None,"effective_at":None}]}][:limit]
    def get_release(self, access, release_id):
        if release_id != "050001000001":
            return None
        with self.store.transaction() as s:
            controls = []
            for c in s.all("SELECT * FROM grc_common_controls ORDER BY control_key"):
                count = sum(r["instance_id"] in access.allowed_instance_ids for r in s.all("SELECT instance_id FROM grc_instance_controls WHERE common_control_id=?", (c["id"],)))
                controls.append({k:c[k] for k in ("id","control_key","title","domain")}|dict(control_class="common",statement="Local synthetic fixture",responsible_role="Local developer",mapped_isms_p_items=[],mapped_csf_items=[],instance_control_count=count))
        return {**meta({"id":release_id}), "framework_id":"040001000001", "version":"demo", "status":"published", "source_uri":None,"source_published_at":None,"effective_at":None,"content_digest":"sha256:"+"0"*64,"common_control_count":len(controls),"common_controls":controls}
