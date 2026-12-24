# add-okf-lint-checks

`/b:lint` names three defects it passed over until now: frontmatter that does not read as YAML, a key written twice, and a note called `index.md` or `log.md` (names OKF reserves) without the layout OKF gives them; and the optional pre-commit hook blocks a note without a `type`; merged in PR #55 and released in 0.8.0
