"""Public-page retrieval boundaries; all DNS and HTTP calls are doubles."""
from email.message import Message
import socket
import unittest
from unittest.mock import Mock, patch

from procurement_poc.public_sources import read_public_source


def page(body=b'<html><script>ignore me</script><main>GDP guidance &amp; evidence</main></html>', *, status=200, content_type='text/html', location=None):
    response=Mock(status=status)
    response.headers=Message(); response.headers['Content-Type']=content_type
    response.getheader.side_effect=lambda name,default=None: {'Content-Type':content_type,'Location':location}.get(name,default)
    response.read.return_value=body
    return response


class PublicSourceTests(unittest.TestCase):
    def dns(self,host,port,**_):
        return [(socket.AF_INET,socket.SOCK_STREAM,6,'',('93.184.216.34',port))]

    def test_public_excerpt_uses_pinned_address_and_hostname_tls_without_credentials(self):
        response=page(); connection=Mock(); connection.getresponse.return_value=response
        with patch('procurement_poc.public_sources.socket.getaddrinfo',side_effect=self.dns), \
             patch('procurement_poc.public_sources.http.client.HTTPSConnection',return_value=connection) as factory, \
             patch('procurement_poc.public_sources.socket.create_connection') as connect:
            result=read_public_source('https://authority.example.org/rules')
            connection._create_connection(('untrusted.example',443),5)
        self.assertEqual(result['excerpt'],'GDP guidance & evidence')
        self.assertEqual(result['excerpt_origin'],'source_page')
        self.assertEqual(factory.call_args.args,('authority.example.org',))
        context=factory.call_args.kwargs['context']; self.assertTrue(context.check_hostname)
        connect.assert_called_once_with(('93.184.216.34',443),5,None)
        headers=connection.request.call_args.kwargs['headers']
        self.assertNotIn('Authorization',headers); self.assertNotIn('Cookie',headers)
        response.close.assert_called_once(); connection.close.assert_called_once()

    def test_private_dns_and_redirects_are_rejected_before_private_connection(self):
        def dns(host,port,**_):
            return [(socket.AF_INET,socket.SOCK_STREAM,6,'',('127.0.0.1' if host=='internal.example' else '93.184.216.34',port))]
        response=page(status=302,location='http://internal.example/secret'); connection=Mock(); connection.getresponse.return_value=response
        with patch('procurement_poc.public_sources.socket.getaddrinfo',side_effect=dns), \
             patch('procurement_poc.public_sources.http.client.HTTPSConnection',return_value=connection) as https, \
             patch('procurement_poc.public_sources.http.client.HTTPConnection') as http:
            direct=read_public_source('https://internal.example/secret')
            self.assertEqual(direct['retrieval_status'],'unavailable'); https.assert_not_called()
            redirected=read_public_source('https://authority.example.org/rules')
            self.assertEqual(redirected['excerpt'],''); http.assert_not_called()
        response.close.assert_called_once(); connection.close.assert_called_once()

    def test_large_binary_empty_and_failed_pages_remain_explicit_gaps_and_close_resources(self):
        for response in [page(b'x'*33), page(content_type='application/pdf'), page(b''), page(status=403)]:
            connection=Mock(); connection.getresponse.return_value=response
            with self.subTest(response=response), patch('procurement_poc.public_sources.socket.getaddrinfo',side_effect=self.dns), \
                 patch('procurement_poc.public_sources.http.client.HTTPSConnection',return_value=connection):
                result=read_public_source('https://authority.example.org/rules',max_bytes=32)
            self.assertEqual(result['retrieval_status'],'unavailable'); self.assertEqual(result['excerpt'],'')
            response.close.assert_called_once(); connection.close.assert_called_once()
        connection=Mock(); connection.getresponse.side_effect=TimeoutError('private server body')
        with patch('procurement_poc.public_sources.socket.getaddrinfo',side_effect=self.dns), \
             patch('procurement_poc.public_sources.http.client.HTTPSConnection',return_value=connection):
            result=read_public_source('https://authority.example.org/rules')
        self.assertEqual(result['retrieval_reason'],'TimeoutError'); connection.close.assert_called_once()
