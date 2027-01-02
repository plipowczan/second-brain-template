# add-frontmatter-start-and-alias-check

`/b:lint` names the last two frontmatter mistakes that make `/b:export --okf` keep a note at home while lint said nothing: a first line with white space after its `---`, under `frontmatter_end`, and a value that holds itself through an alias (`a: &x [*x]`), under a new issue class `alias_loop`; neither blocks the pre-commit hook; builds on `add-frontmatter-end-check`; merged in PR #63 and released in 0.9.0
