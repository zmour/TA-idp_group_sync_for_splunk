"""| samlmap op=map|label dryrun=true : create or update Splunk SAML group mappings (role list) row by row."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
from urllib.parse import quote  # noqa: E402
from splunklib.searchcommands import dispatch, StreamingCommand, Configuration, Option, validators  # noqa: E402


def plan(op, row):
    gid, roles = (row.get("group_id") or "").strip(), row.get("roles") or ""
    roles = [r.strip() for r in (roles if isinstance(roles, list) else roles.replace(";", ",").split(",")) if r.strip()]
    if op != "map" or not gid or not roles:
        return []
    current = row.get("current_roles") or ""
    current = sorted(r.strip() for r in (current if isinstance(current, list) else current.split(",")) if r.strip())
    if current == sorted(roles):
        return []
    if current:
        return [("POST", "/services/admin/SAML-groups/" + quote(gid, safe=""), {"roles": roles}, "update " + gid + " -> " + ",".join(roles))]
    return [("POST", "/services/admin/SAML-groups", {"name": gid, "roles": roles}, "create " + gid + " -> " + ",".join(roles))]


@Configuration(distributed=False)
class SamlMap(StreamingCommand):
    op = Option(require=True, validate=validators.Set("map"))
    dryrun = Option(require=False, default=True, validate=validators.Boolean())

    def stream(self, records):
        for r in records:
            try:
                calls = plan(self.op, r)
                for method, path, body, _ in calls:
                    if not self.dryrun:
                        self.service.post(path, **body)
                r["result"] = ("dry run" if self.dryrun else "applied") if calls else "ok"
                r["detail"] = "; ".join(c[3] for c in calls) or "nothing to change"
            except Exception as e:
                r["result"], r["detail"] = "error", str(e)[:300]
            yield r


if __name__ == "__main__":
    dispatch(SamlMap, sys.argv, sys.stdin, sys.stdout, __name__)
