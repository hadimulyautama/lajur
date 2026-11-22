"""Strict Flow v1 endpoint/response types; no discovery or defaults."""
from dataclasses import dataclass
import re

VERSION = 'hmu.lajur.permission.v1'

_NAME = re.compile(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\Z')

_PATH = re.compile(r'/(?:[A-Za-z0-9_-]+)(?:/[A-Za-z0-9_-]+)*/?\Z')

@dataclass(frozen=True)
class Endpoint:
    service: str
    host: str
    port: int
    path: str

    def __post_init__(self):
        if (type(self.service) is not str or not _NAME.fullmatch(self.service)
                or self.host != self.service + '.railway.internal'
                or type(self.port) is not int or not 1 <= self.port <= 65535
                or type(self.path) is not str or not _PATH.fullmatch(self.path)):
            raise ValueError('Invalid internal endpoint configuration')

@dataclass(frozen=True)
class Response:
    status: int
    allowed: bool

    def body(self):
        return {'version': VERSION, 'allowed': self.allowed}
