"""Contract for a server-composed authority fence; no provider is installed.

Implementations require independent owner review. An object implementing this
interface is not itself proof of authentication or safe lock semantics.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass

@dataclass(frozen=True)
class FenceReceipt:
    actor_id: str
    company_id: str
    role: str
    backend_pid: int
    allowed: bool

class AuthorityFence(ABC):
    @abstractmethod
    def acquire(self, connection, binding, expected_role, backend_pid):
        """Lock and decide on this transaction; do not commit or start one."""
        raise NotImplementedError
