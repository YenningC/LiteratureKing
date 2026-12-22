<div align="center">

<img src="docs/brand.svg" width="100%" alt="LiteratureKing">

**A local macOS and Windows library that remembers why you cited a paper.**

[2.5.0 upgrade guide](docs/upgrade.md) · [中文](README.md) · [Illustrated guide in Chinese](docs/guide-zh-CN.pdf) · [AGPL-3.0](LICENSE)

</div>

![Per-paper matches, page navigation and reading notes in the sample library](docs/screens/hits.png)

## macOS

See the [Mac guide](docs/macos.md) for building or importing an existing library before first launch. Move LiteratureKing.app to Applications. Papers stay in your user Library under Application Support/LiteratureKing. Use ⌘K to search and ⌘F to find text in the reader. This build uses Apple Vision for OCR and opens single-slide PPTX files in your default application. Enter translated titles manually.

## Windows

1. Build this branch, extract the Windows package and run Install.cmd. Select 1 for a new library or 2 to back up and migrate an old installation to a new directory. Keep the old installation for rollback.
2. Accept the default location or choose a new writable folder on a local NTFS drive. The program stores its library under the installation folder.
3. Choose **Y** for a public sample paper, a highlight, a reading note and a slide, or **n** for an empty library.
4. Launch **我是文献大王**. Press **Ctrl + K**, enter **review**, and double-click the sample result. Choose a match to jump to the relevant page.

The interface and guide are in Chinese. Basic reading and search work locally without Codex. Desktop presentation software is needed to edit slides.

## Workflows

- **Organize** one PDF under multiple projects using hard links. Favorites create independent reading lists. Drop a file on an existing row to check its metadata before attaching it.
- **Search** original and translated titles, abstracts, authors, sections, notes, indexed supplements and slides. Combine up to eight rules. Choose title/abstract priority or order by occurrence count.
- **Read** continuously with tabs, a resizeable results list, a match panel, page thumbnails, four highlight colors and anchored comments. OCR and section recognition are approximate.
- **Write** rich notes, append supported DOCX content after review, and keep editable single-slide PPTX copies. Complex Word layouts and embedded objects may not transfer. Refresh and copy operations rely on WPS.
- **Review** intake counts by day, week, month and year. Counts use the first import date of each retained paper. Journal metrics require a separately supplied annual table.
- **Back up** before upgrading. Use the complete snapshot option to include PDFs and attachments. Restore to a separate copy before switching libraries.

## Optional Codex integration

Remove previous global integration with option 2 of the old Codex.cmd. Use the new Codex.cmd to grant access to a single library project and place the printed configuration in a trusted local workspace. Metadata search is read-only by default. PDF pages and recording existing paper IDs require separate opt-in. Revoke with option 2. See [configuration](docs/codex.md).

Keep databases and snapshots private. Existing notes and citation history are retained locally. No global hooks are registered. The historical reconciliation feature scans local Codex records on request.

[Build notes](docs/build.md) · [Privacy](PRIVACY.md) · [Release notes](CHANGELOG.md) · [Third-party notices](NOTICE.txt)

Original project code is available under [GNU AGPL version 3](LICENSE). Third-party components and sample material retain their respective licenses.
