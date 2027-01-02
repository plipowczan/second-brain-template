# fix-index-header-end

`/b:reindex` ends a note's frontmatter where `/b:lint` ends it, at the first line after the opening that starts with `---`, so an indented `---` inside a `|` block or a quoted value no longer cuts the header and drops the keys after it from `catalog.md`, `graph.md` and `vault-map.md`; merged in PR #61 and released in 0.9.0
