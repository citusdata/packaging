# Package release checks

- Keep the product tag immutable; use a new package revision for packaging fixes.
- Select the latest published minor and patch in the immediately previous
  product major from authoritative release/package metadata. Install that
  exact package and record `SELECT extname, extversion FROM pg_extension WHERE
  extname IN ('citus', 'citus_columnar');` on every node. Product versions and
  the two extension SQL versions can differ; do not infer one from another.
- Inspect actual built DEB/RPM inventories (`dpkg-deb --contents FILE` or
  `rpm -qlp FILE`), not just source files. Both extensions must include their
  normal SQL scripts and existing signed-source downgrade ladders.
- Replace the preceding package with the exact built revision on a coordinator
  and workers. Query `pg_extension_update_paths('citus')` and
  `pg_extension_update_paths('citus_columnar')` on every node and require
  non-NULL paths from the recorded starting versions to the packaged control
  defaults. Do not rely on files from the replaced package.
- Update Citus workers first, then the coordinator, and update distributed
  extensions from the coordinator. Verify existing heap/columnar rows, new
  writes, and restart persistence. Script inventory and graph checks alone
  are not runtime validation.
- Record exact starting package/product/SQL versions and distinguish missing
  historical artifacts, architecture gaps, inventory checks, and actual runtime
  coverage. Verify that downstream runtime tests select the new package
  revision rather than a hardcoded revision 1.

These are release-owner checks, not an automatic CI upgrade certification.
The pipeline intentionally has no fixed release-version upgrade baselines.
