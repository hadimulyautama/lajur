"""Full-page section navigation, distinct from in-page tabs and form actions."""
from html import escape

STYLE='''<style>
.page-sections{margin:12px 0 22px;padding:0;border:0}
.page-sections .page-sections-title{margin:0 0 6px;font-size:13px;font-weight:600;color:var(--muted,#53665b)}
.page-sections ul{display:flex;flex-wrap:wrap;gap:4px;padding:0;margin:0;list-style:none;border-bottom:1px solid var(--line,#dce6de)}
.page-sections li{min-width:0;max-width:100%}
.page-sections a,.page-sections [aria-current=page]{display:inline-flex;align-items:center;min-height:44px;padding:9px 12px;box-sizing:border-box;border-bottom:2px solid transparent;color:var(--link,#245f47);text-decoration:none;overflow-wrap:anywhere;line-height:1.4}
.page-sections [aria-current=page]{font-weight:700;border-bottom-color:var(--link,#245f47);color:var(--ink,#1b3027)}
.page-sections a:hover{background:var(--soft,#edf3ed)}
.page-sections a:focus-visible{outline:3px solid var(--focus,#28754e);outline-offset:-3px}
</style>'''


def halaman(label,links,current='',*,show_title=True):
    """Links open a page. Current page is a label, never an interactive tab."""
    e=lambda value:escape(str(value),quote=True)
    links=tuple(links)
    items=[]
    for key,url,title in links:
        content=e(title)
        if key==current:content='<span aria-current="page">'+content+'</span>'
        else:content='<a href="'+e(url)+'">'+content+'</a>'
        items.append('<li>'+content+'</li>')
    if not items or all(key==current for key,_,_ in links):return ''
    title='<p class="page-sections-title">'+e(label)+'</p>' if show_title else ''
    return STYLE+'<nav class="page-sections" aria-label="'+e(label)+'">'+title+'<ul>'+''.join(items)+'</ul></nav>'
