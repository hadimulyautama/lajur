"""Bounded lookup windows; retained form choices never consume page results.

Only presentation shape is shared here. Each reader keeps its tenant, eligibility,
ordering and selected-record query. SSR callers retain every supplied selection;
HTTP lookup callers opt into main20 plus separate retained metadata.
"""
PAGE_SIZE = 20


def choice_page(main, retained=(), *, page=1, more=False, bounded=False, prepend=False):
    current = {row['value']: row for row in main}
    saved = {row['value']: row for row in retained}
    extras = [row for key, row in saved.items() if key not in current]
    if bounded:
        return dict(items=list(current.values()), page=page, more=more,
                    selected_extra=extras[0] if len(extras) == 1 else None,
                    selected_extras=extras)
    if prepend:
        items = [*extras, *current.values()]
    else:
        items = list({**current, **saved}.values())
    return dict(items=items, page=page, more=more)
