"""Supplement the existing pilot boundary; never grants access by itself."""
from django.http import HttpResponseNotFound, HttpResponseRedirect


class DraftOnlyBoundary:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path_info == '/' and request.method in {'GET', 'HEAD'}:
            response = HttpResponseRedirect('/manual-drafts')
        elif request.path_info.startswith('/documents'):
            response = HttpResponseNotFound('Posting belum tersedia untuk uji coba.')
        else:
            return self.get_response(request)
        response['Cache-Control'] = 'no-store'
        return response
