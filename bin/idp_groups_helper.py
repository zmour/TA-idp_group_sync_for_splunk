"""Modular input: read groups (name, description, members) from Microsoft Entra ID or Okta."""
import json
import time

import requests
from splunklib import modularinput as smi

import ta_common

GRAPH = "https://graph.microsoft.com/v1.0"


def entra_token(acc, proxies, session=requests):
    r = session.post("https://login.microsoftonline.com/%s/oauth2/v2.0/token" % acc["tenant_id"],
                     data={"grant_type": "client_credentials", "client_id": acc["client_id"], "client_secret": acc["client_secret"],
                           "scope": "https://graph.microsoft.com/.default"}, proxies=proxies, timeout=30)
    r.raise_for_status()
    return r.json()["access_token"]


def _get_all(url, headers, proxies, session, items_key="value", next_key="@odata.nextLink"):
    out = []
    while url:
        for attempt in range(4):
            r = session.get(url, headers=headers, proxies=proxies, timeout=60)
            if (r.status_code == 429 or r.status_code >= 500) and attempt < 3:
                ra = str(r.headers.get("Retry-After", "2"))
                time.sleep(min(int(ra) if ra.isdigit() else 2, 30) * (attempt + 1))
                continue
            r.raise_for_status()  # never return a group with an incomplete member list
            break
        body = r.json()
        if isinstance(body, list):  # Okta: list + Link header
            out += body
            url = r.links.get("next", {}).get("url") if hasattr(r, "links") else None
        else:
            out += body.get(items_key, [])
            url = body.get(next_key)
    return out


def collect_entra(acc, proxies, with_members=True, session=requests):
    h = {"Authorization": "Bearer " + entra_token(acc, proxies, session)}
    groups = _get_all(GRAPH + "/groups?$select=id,displayName,description,mail,securityEnabled,createdDateTime&$top=999", h, proxies, session)
    for g in groups:
        ev = {"provider": "entra", "group_id": g.get("id"), "display_name": g.get("displayName"), "description": g.get("description") or "",
              "mail": g.get("mail") or "", "security_enabled": g.get("securityEnabled"), "created": g.get("createdDateTime")}
        if with_members:
            m = _get_all(GRAPH + "/groups/%s/members?$select=userPrincipalName,displayName&$top=999" % g["id"], h, proxies, session)
            ev["members"] = [x.get("userPrincipalName") or x.get("displayName") for x in m]
            ev["member_count"] = len(ev["members"])
        yield ev


def collect_okta(acc, proxies, with_members=True, session=requests):
    base = "https://%s/api/v1" % acc["okta_domain"].replace("https://", "").rstrip("/")
    h = {"Authorization": "SSWS " + acc["api_token"], "Accept": "application/json"}
    for g in _get_all(base + "/groups?limit=200", h, proxies, session):
        p = g.get("profile") or {}
        ev = {"provider": "okta", "group_id": g.get("id"), "display_name": p.get("name"), "description": p.get("description") or "",
              "created": g.get("created"), "group_type": g.get("type")}
        if with_members:
            users = _get_all(base + "/groups/%s/users?limit=200" % g["id"], h, proxies, session)
            ev["members"] = [(u.get("profile") or {}).get("login") for u in users]
            ev["member_count"] = len(ev["members"])
        yield ev


def collect(acc, proxies, with_members=True, session=requests):
    provider = (acc.get("provider") or "entra").lower()
    if provider == "okta":
        return collect_okta(acc, proxies, with_members, session)
    return collect_entra(acc, proxies, with_members, session)


def validate_input(definition):
    return


def stream_events(inputs, ew):
    sk = inputs.metadata["session_key"]
    for name, item in inputs.inputs.items():
        logger = ta_common.logger_for(sk, "idp_groups")
        try:
            acc = ta_common.get_account(sk, item["account"])
            proxies = ta_common.proxies_from(ta_common.get_settings(sk))
            n = 0
            for ev in collect(acc, proxies, str(item.get("include_members", "1")) in ("1", "true")):
                ew.write_event(smi.Event(data=json.dumps(ev), index=item.get("index", "default"), sourcetype="idp:group", source=name))
                n += 1
            logger.info("input=%s account=%s groups=%d", name, item["account"], n)
        except Exception as e:  # never log the secret, only the error type and message
            logger.error("input=%s account=%s error=%s: %s", name, item.get("account"), type(e).__name__, str(e)[:300])
