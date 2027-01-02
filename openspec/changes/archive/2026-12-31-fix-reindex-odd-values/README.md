# fix-reindex-odd-values

`/b:reindex` shows a `title`, `type` or `tags` value that is not text, such as `title: 2024`, as its text instead of stopping, joins characters written as two escapes, makes a missing `content/_indexes`, and writes the three indexes only after all of them are built; merged in PR #70 and released in 0.9.1
