# add-frontmatter-end-check

`/b:lint` names two frontmatter mistakes that make `/b:export --okf` keep a note at home: an indented `---` outside a `|` or `>` block or a quoted value, and a closing line with something after its `---`; both under a new issue class `frontmatter_end`, which does not block the pre-commit hook; merged in PR #60 and released in 0.9.0
