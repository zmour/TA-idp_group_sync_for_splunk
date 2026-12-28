IdP Group Sync & SAML Role Mapping Add-on for Splunk

**Download:** [idp-group-sync-and-saml-role-mapping-add-on-for-splunk_110.tgz](https://github.com/zmour/TA-idp_group_sync_for_splunk/releases/latest)
Version 1.1.0 - Author: Ali Zemour (ali.zemour@gmail.com)

Splunk SAML groups are long object IDs with no name, no description and no members. This add-on collects the groups of Microsoft Entra ID (Graph API) and Okta (Groups API) with their members, builds the `idp_groups_lookup` every hour, shows every Splunk SAML group with its IdP name and members, lists IdP groups mapped to no role, and creates or updates mappings with `| samlmap op=map` (dry run by default).

INSTALLATION
Install on the search head (Splunk Cloud: the search head, inputs run on it or on the IDM). Create an account (Entra ID: tenant ID, client ID and secret of an app registration with Group.Read.All and GroupMember.Read.All; Okta: domain and read-only API token), set the proxy if needed, then create an *IdP groups* input.

USAGE
- `sourcetype=idp:group` holds one event per group (group_id, display_name, description, members, member_count).
- The *SAML group mapping* page shows Splunk SAML groups with their IdP names; unmapped IdP groups are listed below.
- `| makeresults | eval group_id="<id>", roles="user,power" | samlmap op=map dryrun=true` previews a mapping.

CONFIGURATION
Configuration page (Splunk add-on standard): Account (secrets are stored encrypted in Splunk), Proxy (used by every outbound request), Logging (log level).

SUPPORT
Developer supported: ali.zemour@gmail.com

RELEASE NOTES
1.1.0
- Fixed: after repeated API errors a group could be indexed with an empty member list; the run now stops with an error.
- New icons.

## License

Apache-2.0. Bundled libraries keep their own license.
