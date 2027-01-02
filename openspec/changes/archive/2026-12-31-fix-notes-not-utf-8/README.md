# fix-notes-not-utf-8

`/b:reindex`, `/b:lint` and the metrics of `/b:review` go on past a note that is not UTF-8 and name it, instead of stopping with an error that does not; the pre-commit hook still blocks such a note; merged in PR #72 and released in 0.9.1
