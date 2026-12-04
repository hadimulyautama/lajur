"""Full-page section navigation, distinct from in-page tabs and form actions."""
from html import escape

STYLE='''<style>
.page-sections{margin:12px 0 22px;padding:12px 0;border-block:1px solid #dce6de}
.page-sections .page-sections-title{margin:0 0 8px;font-size:13px;font-weight:650;color:#53665b}
.page-sections ul{display:flex;flex-wrap:wrap;gap:4px 24px;padding:0;margin:0;list-style:none}
.page-sections li{min-width:0;max-width:100%}
.page-sections a,.page-sections [aria-current=page]{display:inline-flex;align-items:center;gap:8px;min-height:44px;overflow-wrap:anywhere}
.page-sections a{color:#245f47;text-underline-offset:4px}
.page-sections [aria-current=page]{font-weight:700;color:#1b3027}
.page-sections a:focus-visible{outline:3px solid #28754e;outline-offset:3px}
</style>'''


def halaman(label,links,current=''):
    """Links open a page. Current page is a label, never an interactive tab."""
    e=lambda value:escape(str(value),quote=True)
    links=tuple(links)
    items=[]
    for key,url,title in links:
        content=e(title)
        if key==current:content='<span aria-current="page">'+content+'</span>'
        else:content='<a href="'+e(url)+'">'+content+'<span aria-hidden="true">→</span></a>'
        items.append('<li>'+content+'</li>')
    if not items or all(key==current for key,_,_ in links):return ''
    return STYLE+'<nav class="page-sections" aria-label="'+e(label)+'"><p class="page-sections-title">'+e(label)+'</p><ul>'+''.join(items)+'</ul></nav>'
