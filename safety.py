"""Safety primitives for YueJian Eval: network policy, budget, secret handling.

Pure standard library; no third-party imports. Default posture is deny/offline.
"""
import ipaddress
import os
import socket
import urllib.parse


class PolicyError(Exception):
    pass


class BudgetExceeded(Exception):
    pass


class NetworkPolicy:
    """Default deny. HTTPS only to allowlisted hosts; HTTP only for a loopback mock."""

    def __init__(self, allow_hosts=(), allow_http_loopback_mock=False, tls_verify=True):
        self.allow_hosts = {h.lower() for h in allow_hosts}
        self.allow_http_loopback_mock = allow_http_loopback_mock
        self.tls_verify = tls_verify

    @staticmethod
    def _is_loopback(host):
        return host in ("127.0.0.1", "localhost", "::1")

    @staticmethod
    def _is_private(host):
        try:
            infos = socket.getaddrinfo(host, None)
        except Exception:
            return False
        for info in infos:
            try:
                ip = ipaddress.ip_address(info[4][0])
            except ValueError:
                continue
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
                return True
        return False

    def check_url(self, url):
        u = urllib.parse.urlparse(url)
        scheme, host = u.scheme.lower(), (u.hostname or "").lower()
        if scheme not in ("http", "https"):
            raise PolicyError("scheme not allowed: %s" % scheme)
        if not host:
            raise PolicyError("missing host")
        if u.username or u.password:
            raise PolicyError("credentials in URL not allowed")
        if self._is_loopback(host):
            if scheme == "http" and self.allow_http_loopback_mock:
                return u
            if scheme == "https":
                return u
            raise PolicyError("http loopback mock not enabled")
        if self._is_private(host):
            raise PolicyError("private/link-local address blocked: %s" % host)
        if scheme == "http":
            raise PolicyError("plain http not allowed for remote host")
        if host not in self.allow_hosts:
            raise PolicyError("host not in allowlist: %s" % host)
        return u


class Budget:
    """Conservative request/token/cost budget. Reserve worst-case before each call."""

    def __init__(self, max_requests=None, max_input_tokens=None, max_output_tokens=None,
                 max_total_tokens=None, max_cost=None,
                 price_input_per_1k=None, price_output_per_1k=None):
        self.max_requests = max_requests
        self.max_input_tokens = max_input_tokens
        self.max_output_tokens = max_output_tokens
        self.max_total_tokens = max_total_tokens
        self.max_cost = max_cost
        self.price_input_per_1k = price_input_per_1k
        self.price_output_per_1k = price_output_per_1k
        self.requests = 0
        self.input_tokens = 0
        self.output_tokens = 0
        self.cost = 0.0

    def price_known(self):
        return self.price_input_per_1k is not None and self.price_output_per_1k is not None

    def preview(self, est_requests, est_input, est_output):
        cost = None
        if self.price_known():
            cost = (est_input / 1000.0 * self.price_input_per_1k
                    + est_output / 1000.0 * self.price_output_per_1k)
        return {"requests": est_requests, "est_input_tokens": est_input,
                "est_output_tokens": est_output, "est_cost": cost,
                "known_cost": cost is not None}

    def reserve(self, max_input, max_output):
        if self.max_requests is not None and self.requests + 1 > self.max_requests:
            raise BudgetExceeded("max_requests reached")
        if self.max_input_tokens is not None and self.input_tokens + max_input > self.max_input_tokens:
            raise BudgetExceeded("max_input_tokens reached")
        if self.max_output_tokens is not None and self.output_tokens + max_output > self.max_output_tokens:
            raise BudgetExceeded("max_output_tokens reached")
        if self.max_total_tokens is not None and (
                self.input_tokens + self.output_tokens + max_input + max_output) > self.max_total_tokens:
            raise BudgetExceeded("max_total_tokens reached")
        if self.max_cost is not None:
            if not self.price_known():
                raise BudgetExceeded("cost budget set but pricing unknown; refusing paid request")
            worst = (max_input / 1000.0 * self.price_input_per_1k
                     + max_output / 1000.0 * self.price_output_per_1k)
            if self.cost + worst > self.max_cost:
                raise BudgetExceeded("max_cost reached")

    def commit(self, input_tokens, output_tokens):
        self.requests += 1
        self.input_tokens += input_tokens
        self.output_tokens += output_tokens
        if self.price_known():
            self.cost += (input_tokens / 1000.0 * self.price_input_per_1k
                          + output_tokens / 1000.0 * self.price_output_per_1k)


def key_from_env(env_name):
    """Read a secret by environment-variable NAME only; never store it in code."""
    if not env_name:
        raise PolicyError("no api_key_env configured")
    value = os.environ.get(env_name)
    if not value:
        raise PolicyError("api key env not set: %s" % env_name)
    return value


def scrub(text, secrets):
    text = str(text)
    for s in secrets:
        if s:
            text = text.replace(s, "***")
    return text
