# Package release checks

- Keep the product tag immutable; use a new package revision for packaging fixes.
- Verify the preceding supported release's actual installed SQL versions for
  both `citus` and `citus_columnar`. Update the build workflow's `--from-version`
  when that upgrade baseline changes; set `--columnar-from-version` separately
  when the extensions have different installed versions.
- Before uploading, run `check_package_upgrade_paths.py --from-version VERSION
  packages` against the built DEBs/RPMs, not just the source tree. The check reads
  each packaged control file's default version and requires an installed SQL
  script path from the baseline for both extensions.
- Install the exact built package revision and check
  `pg_extension_update_paths()` for both extensions. Replace the preceding
  package on a real coordinator and workers, update Citus workers first, then
  the coordinator, and update distributed extensions from the coordinator.
  Verify existing heap/columnar rows, new writes, and restart persistence.
- Record exact starting package/product/SQL versions and distinguish missing
  historical artifacts, architecture gaps, inventory checks, and actual runtime
  coverage. Verify that downstream runtime tests select the new package
  revision rather than a hardcoded revision 1.
