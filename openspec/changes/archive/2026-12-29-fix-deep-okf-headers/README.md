# fix-deep-okf-headers

`/b:export --okf` keeps a note whose header nests lists and mappings more than 100 levels deep at home with the reason `header`, instead of ending the whole run with a `RecursionError`; the walks over a header no longer call themselves per level; merged in PR #62 and released in 0.9.0
