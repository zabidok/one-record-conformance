from __future__ import annotations

import time

import httpx

from .config import AuthConfig

EXPIRY_MARGIN_SECONDS = 30


class AuthError(Exception):
    pass


class TokenProvider:
    def __init__(self, config: AuthConfig, timeout: float = 30.0, verify: bool = True):
        self._config = config
        self._timeout = timeout
        self._verify = verify
        self._token = config.token
        self._expires_at = float('inf') if config.type == 'bearer' else 0.0

    def authorization(self) -> str | None:
        if self._config.type == 'none':
            return None
        if time.monotonic() >= self._expires_at:
            self._refresh()
        return f'Bearer {self._token}'

    def _refresh(self) -> None:
        data = {'grant_type': 'client_credentials'}
        if self._config.scope:
            data['scope'] = self._config.scope
        try:
            response = httpx.post(
                self._config.token_url,
                data=data,
                auth=(self._config.client_id, self._config.client_secret),
                timeout=self._timeout,
                verify=self._verify,
            )
        except httpx.HTTPError as error:
            raise AuthError(f'token request to {self._config.token_url} failed: {error}') from error
        if response.status_code != 200:
            raise AuthError(f'token endpoint answered {response.status_code}: {response.text[:300]}')
        payload = response.json()
        self._token = payload['access_token']
        lifetime = float(payload.get('expires_in', 300))
        self._expires_at = time.monotonic() + max(lifetime - EXPIRY_MARGIN_SECONDS, 0)
