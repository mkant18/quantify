# Changelog

## 2.4.1 - 2025-02-11
- Fixed a crash when exporting empty tables to CSV.
- Upgraded the `libxml2` dependency to 2.12.6.
- Reduced cold-start time of the dashboard by 18%.

## 2.4.0 - 2025-01-27
### Added
- Dark mode for the settings panel.
- Keyboard shortcut `Ctrl+K` for quick search.
- `--dry-run` flag for the `sync` command.

### Changed
- The default page size for list views is now 50 (was 25).
- Renamed "Workspaces" to "Projects" in the sidebar.

## 2.3.2 - 2024-12-09
- Patched an off-by-one error in pagination.
- Improved error messages for expired API tokens.

## 2.3.0 - 2024-11-18
- Added webhook retries with exponential backoff.
- Removed support for Node 16.
