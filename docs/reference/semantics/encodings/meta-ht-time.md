
# `meta-ht-time.lp`

Adds a time argument to the meta predicates in [`meta.lp`](./meta.md).
Has the explicit H and T traces.
It can be used instead of [`meta-time.lp`](./meta-time.md) when the encoding requires precise access to the H and T traces.

Use together with [`show-ht-time.lp`](./show-ht-time.md) to handle show statements.

::: src/metasp/encodings/meta-ht-time.lp
    handler: asp
    options:
        glossary:
            include_references: false
        predicate_info:
            include_undocumented: false
        encodings:
            git_link: true
            source: true
            include_title: false
        start_level: 1
