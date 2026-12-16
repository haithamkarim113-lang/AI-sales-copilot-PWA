"""Offline fixtures only. No listener, browser, Google request or credential file."""
import unittest
from unittest.mock import patch, MagicMock
from urllib.parse import parse_qs, urlsplit
import json
import qa_windows as qa


class Checks(unittest.TestCase):
    def setUp(self):
        self.client = dict(client_id='fixture.apps.googleusercontent.com', client_secret='fixture',
                           token_uri=qa.TOKEN, auth_uri=qa.AUTH, redirect_uris=['http://localhost'])
        self.token = dict(token_type='Bearer', scope=qa.SCOPE, expires_in=3600,
                          access_token='fixture', refresh_token='fixture')

    def test_client(self):
        self.assertEqual(qa.desktop(json.dumps(dict(installed=self.client))), self.client)
        with self.assertRaises(ValueError):
            qa.desktop(json.dumps(dict(web=self.client)))
        self.client['token_uri'] = 'https://example.invalid'
        with self.assertRaises(ValueError):
            qa.desktop(json.dumps(dict(installed=self.client)))

    def test_pkce(self):
        v = 'dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk'
        url = qa.authorization(self.client, 'http://127.0.0.1:1234/', 'nonce', v)
        args = parse_qs(urlsplit(url).query)
        self.assertEqual(args['code_challenge'], ['E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM'])
        self.assertEqual(args['scope'], [qa.SCOPE])
        self.assertNotIn('client_secret', args)
        self.assertNotIn(v, url)

    def test_callback(self):
        self.assertEqual(qa.callback('/?code=x&state=y','y'), 'x')
        for s in ['state=z&code=x','state=y&code=x&code=z','state=y&state=y&code=x',
                  'state=y&error=denied&code=x','state=y&code=']:
            with self.assertRaises(ValueError):
                qa.callback('/?' + s, 'y')

    def test_grant(self):
        for bad in [dict(scope=qa.SCOPE+' other'), dict(refresh_token=''), dict(access_token='')]:
            with self.assertRaises(ValueError):
                qa.validate({**self.token, **bad})

    def test_mock_exchange(self):
        server = MagicMock()
        server.server_address = ('127.0.0.1', 1234)
        def receive():
            server.code = 'fixture'
        server.handle_request.side_effect = receive
        with patch.object(qa,'Loopback') as listener, patch.object(qa.os,'startfile',create=True), \
                patch.object(qa.http.client,'HTTPSConnection') as https:
            listener.return_value.__enter__.return_value = server
            res = https.return_value.getresponse.return_value
            res.status = 200
            res.getheader.return_value = 'application/json'
            res.read.return_value = json.dumps(self.token).encode()
            self.assertEqual(qa.consent(self.client), self.token)
            listener.assert_called_once_with(('127.0.0.1',0),qa.Handler)
            request = https.return_value.request.call_args.args
            self.assertEqual(request[:2], ('POST','/token'))
            self.assertEqual(parse_qs(request[2])['grant_type'], ['authorization_code'])
            res.status = 302
            with self.assertRaises(ValueError):
                qa.consent(self.client)


if __name__ == '__main__':
    unittest.main()
