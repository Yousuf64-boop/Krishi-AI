import os, ipaddress
class TrustedProxyIP:
    """Use Caddy's sanitized rightmost X-Forwarded-For only on isolated Docker network."""
    def __init__(self,get_response):self.get_response=get_response
    def __call__(self,request):
        if os.getenv('TRUST_CADDY_PROXY')=='true':
            try: request.META['REMOTE_ADDR']=str(ipaddress.ip_address(request.META.get('HTTP_X_FORWARDED_FOR','').split(',')[-1].strip()))
            except ValueError:pass
        return self.get_response(request)


class PrivateApiResponses:
    """Prevent intermediate/browser caches from retaining API account data."""
    def __init__(self, get_response): self.get_response = get_response
    def __call__(self, request):
        response = self.get_response(request)
        if request.path.startswith('/api/') or request.path not in ('/',):
            response['Cache-Control'] = 'private, no-store'
        return response
