# fix-okf-first-line

`/b:export --okf` keeps a note at home with the reason `header` when its first line starts with `---` but is not exactly `---`, such as `----` or `--- # c`, instead of copying it as a note without a header and missing a `publish: false` below that line; merged in PR #65 and released in 0.9.0
