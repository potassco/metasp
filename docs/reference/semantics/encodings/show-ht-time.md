
# `show-ht-time.lp`

Handles show predicates which are generated during preprocessing for `#show` directives.
It includes the time argument in the show predicates, which is necessary for encodings that support time steps.

It can be used instead of [`show-time.lp`](./show-time.md) when the encoding requires precise access to the H and T traces.

::: src/metasp/encodings/show-ht-time.lp
    handler: asp
    options:
        encodings:
            git_link: true
            source: true
            include_title: false
        start_level: 1
