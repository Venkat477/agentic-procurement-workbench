"""Bounded, credential-free retrieval of public search-result pages."""
from __future__ import annotations

import http.client
import ipaddress
import re
import socket
import ssl
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit


class _PageText(HTMLParser):
    ignored = {'script', 'style', 'nav', 'header', 'footer', 'noscript', 'svg'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.depth = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in self.ignored:
            self.depth += 1

    def handle_endtag(self, tag):
        if tag in self.ignored:
            self.depth = max(0, self.depth - 1)

    def handle_data(self, data):
        if not self.depth:
            self.parts.append(data)


def _public_addresses(host, port):
    addresses = sorted({item[4][0] for item in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)})
    if not addresses or any(not ipaddress.ip_address(address).is_global or ipaddress.ip_address(address).is_multicast for address in addresses):
        raise ValueError('Source hostname does not resolve exclusively to public addresses')
    return addresses


def read_public_source(url, *, max_bytes=262144, max_chars=6000):
    """Pin each connection to a checked IP while retaining hostname TLS verification.

    Redirects are independently checked. No cookies, authorization or ambient proxy
    settings are forwarded. Unsupported/binary/blocked pages remain explicit gaps.
    """
    original = url
    try:
        for hop in range(3):
            parts = urlsplit(url)
            host = parts.hostname or ''
            port = parts.port or (443 if parts.scheme == 'https' else 80)
            if (parts.scheme not in {'http', 'https'} or not host or parts.username or parts.password
                    or port not in {80, 443} or host == 'localhost' or host.endswith(('.local', '.internal', '.localhost'))):
                raise ValueError('Unsupported public source address')
            addresses = _public_addresses(host, port)
            cls = http.client.HTTPSConnection if parts.scheme == 'https' else http.client.HTTPConnection
            kwargs = {'context': ssl.create_default_context()} if parts.scheme == 'https' else {}
            connection = cls(host, port=port, timeout=5, **kwargs)
            # HTTPConnection's connector is overridable; HTTPS still wraps using self.host.
            connection._create_connection = lambda address, timeout=5, source_address=None: socket.create_connection((addresses[0], port), timeout, source_address)
            try:
                connection.request('GET', (parts.path or '/') + ('?' + parts.query if parts.query else ''),
                                   headers={'Accept':'text/html, text/plain, application/xhtml+xml', 'User-Agent':'Procurement-PoC/0.1 public-source-reader'})
                response = connection.getresponse()
                try:
                    if response.status in {301, 302, 303, 307, 308}:
                        target = response.getheader('Location')
                        if not target or hop == 2:
                            raise ValueError('Source redirect limit reached')
                        url = urljoin(url, target)
                        continue
                    if response.status != 200:
                        raise ValueError(f'Source returned HTTP {response.status}')
                    content_type = response.getheader('Content-Type', '').split(';')[0].strip().lower()
                    if content_type not in {'text/html', 'application/xhtml+xml', 'text/plain'}:
                        raise ValueError('Source format is not supported for excerpt retrieval')
                    body = response.read(max_bytes + 1)
                    if len(body) > max_bytes:
                        raise ValueError('Source exceeds the excerpt retrieval size limit')
                    text = body.decode(response.headers.get_content_charset() or 'utf-8', errors='replace')
                finally:
                    response.close()
            finally:
                connection.close()
            if content_type != 'text/plain':
                parser = _PageText(); parser.feed(text)
                text = ' '.join(parser.parts)
            excerpt = re.sub(r'\s+', ' ', text).strip()[:max_chars]
            if not excerpt:
                raise ValueError('Source did not provide readable text')
            return {'excerpt':excerpt, 'resolved_url':url, 'retrieval_status':'retrieved_excerpt', 'excerpt_origin':'source_page'}
    except (OSError, ValueError, http.client.HTTPException, LookupError) as error:
        # Never include provider bodies, query strings or credentials in errors.
        return {'excerpt':'', 'resolved_url':original, 'retrieval_status':'unavailable',
                'retrieval_reason':str(error) if isinstance(error, ValueError) else type(error).__name__}
    return {'excerpt':'', 'retrieval_status':'unavailable', 'retrieval_reason':'Source could not be retrieved'}
