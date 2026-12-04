import os
import unittest
from unittest.mock import patch

import aiohttp
from aiohttp import web
from aiohttp.test_utils import TestServer

from mcp_server_askecho_search_infinity import server
from mcp_server_askecho_search_infinity.api.api_key_auth import web_search_api_key_auth
from mcp_server_askecho_search_infinity.config import load_config
from mcp_server_askecho_search_infinity.model import build_web_search_request


API_KEY = "ASK_ECHO_SEARCH_INFINITY_API_KEY"
API_URL = "ASK_ECHO_SEARCH_INFINITY_API_URL"
AK_SK = {"VOLCENGINE_ACCESS_KEY": "ak", "VOLCENGINE_SECRET_KEY": "sk"}


class ApiUrlConfigTest(unittest.TestCase):
    def test_endpoint_is_optional_for_existing_auth_modes(self):
        for auth in ({API_KEY: "key"}, AK_SK):
            with self.subTest(auth=auth), patch.dict(os.environ, auth, clear=True):
                self.assertIsNone(load_config().api_url)

    def test_custom_endpoint_requires_api_key(self):
        url = "https://proxy.example/search"
        with patch.dict(os.environ, {API_KEY: "key", API_URL: url}, clear=True):
            self.assertEqual(load_config().api_url, url)
        with patch.dict(os.environ, {**AK_SK, API_URL: url}, clear=True):
            with self.assertRaises(ValueError):
                load_config()

    def test_invalid_endpoints_are_rejected(self):
        for url in (
            "", "/services/search", "https://", "ftp://example.com/search",
            "https://user@example.com/search", "https://example.com/search#fragment",
        ):
            env = {API_KEY: "key", API_URL: url}
            with self.subTest(url=url), patch.dict(os.environ, env, clear=True):
                with self.assertRaises(ValueError):
                    load_config()


class ApiUrlRequestTest(unittest.IsolatedAsyncioTestCase):
    async def test_connection_errors_do_not_retry_another_endpoint(self):
        req = build_web_search_request(query="example")
        default_url = "https://open.feedcoopapi.com/search_api/web_search"
        for url in (None, "https://proxy.example/search"):
            with self.subTest(url=url), patch.object(
                aiohttp.ClientSession, "post", side_effect=aiohttp.ClientConnectionError
            ) as post:
                with self.assertRaises(aiohttp.ClientConnectionError):
                    await web_search_api_key_auth("key", req, "search", api_url=url)
                post.assert_called_once()
                args, kwargs = post.call_args
                self.assertEqual(args[0] if args else kwargs["url"], url or default_url)

    async def test_proxy_receives_existing_request_and_redirect_is_rejected(self):
        calls = []

        async def search(request):
            calls.append((request.path_qs, request.headers, await request.json()))
            return web.json_response({"results": []})

        async def redirect(request):
            raise web.HTTPTemporaryRedirect("/services/search")

        app = web.Application()
        app.router.add_post("/services/search", search)
        app.router.add_post("/redirect", redirect)
        req = build_web_search_request(query="example", count=3)
        async with TestServer(app) as proxy:
            url = str(proxy.make_url("/services/search?region=cn"))
            with patch.dict(os.environ, {API_KEY: "proxy-key", API_URL: url}, clear=True):
                config = load_config()
            with patch.object(server, "config", config):
                result = await server.web_search(Query="example", Count=3)
            self.assertEqual(result, {"results": []})

            with self.assertRaises(RuntimeError):
                await web_search_api_key_auth(
                    "proxy-key", req, "search", api_url=str(proxy.make_url("/redirect"))
                )

        self.assertEqual(len(calls), 1)
        path, headers, payload = calls[0]
        self.assertEqual(path, "/services/search?region=cn")
        self.assertEqual(headers["Authorization"], "Bearer proxy-key")
        self.assertEqual(headers["X-Traffic-Tag"], "ark_mcp_server_web_search")
        self.assertEqual(headers["Content-Type"], "application/json")
        self.assertEqual(payload, req.to_payload())


if __name__ == "__main__":
    unittest.main()
