from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

import yaml

ENV_REFERENCE = re.compile(r'\$\{([A-Za-z_][A-Za-z0-9_]*)\}')


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class AuthConfig:
    type: str
    token: str = ''
    token_url: str = ''
    client_id: str = ''
    client_secret: str = ''
    scope: str = ''


@dataclass(frozen=True)
class NodeConfig:
    base_url: str
    auth: AuthConfig
    organization: str | None = None
    other_auth: AuthConfig | None = None
    other_organization: str | None = None
    api_version: str = '2.3.0'
    timeout: float = 30.0
    verify_tls: bool = True

    def url(self, path_or_url: str) -> str:
        if path_or_url.startswith(('http://', 'https://')):
            return path_or_url
        return self.base_url.rstrip('/') + '/' + path_or_url.lstrip('/')


def load_config(path: str | Path) -> NodeConfig:
    text = Path(path).read_text(encoding='utf-8')
    raw = yaml.safe_load(_expand_environment(text)) or {}
    if not isinstance(raw, dict):
        raise ConfigError(f'{path}: expected a mapping at the top level')
    return parse_config(raw)


def parse_config(raw: dict) -> NodeConfig:
    base_url = raw.get('base_url')
    if not base_url:
        raise ConfigError('base_url is required')
    return NodeConfig(
        base_url=str(base_url).rstrip('/'),
        auth=_auth(raw.get('auth') or {'type': 'none'}),
        organization=str(raw['organization']) if raw.get('organization') else None,
        other_auth=_auth(raw['other_auth']) if raw.get('other_auth') else None,
        other_organization=str(raw['other_organization']) if raw.get('other_organization') else None,
        api_version=str(raw.get('api_version', '2.3.0')),
        timeout=float(raw.get('timeout', 30)),
        verify_tls=bool(raw.get('verify_tls', True)),
    )


def _auth(raw: dict) -> AuthConfig:
    kind = raw.get('type', 'none')
    if kind == 'none':
        return AuthConfig(type='none')
    if kind == 'bearer':
        if not raw.get('token'):
            raise ConfigError('auth.token is required for auth.type bearer')
        return AuthConfig(type='bearer', token=str(raw['token']))
    if kind == 'client_credentials':
        for key in ('token_url', 'client_id', 'client_secret'):
            if not raw.get(key):
                raise ConfigError(f'auth.{key} is required for auth.type client_credentials')
        return AuthConfig(
            type='client_credentials',
            token_url=str(raw['token_url']),
            client_id=str(raw['client_id']),
            client_secret=str(raw['client_secret']),
            scope=str(raw.get('scope', '')),
        )
    raise ConfigError(f'auth.type {kind!r} is not one of none, bearer, client_credentials')


def _expand_environment(text: str) -> str:
    def replace(match: re.Match) -> str:
        name = match.group(1)
        if name not in os.environ:
            raise ConfigError(f'environment variable {name} is referenced in the config but not set')
        return os.environ[name]

    return ENV_REFERENCE.sub(replace, text)
