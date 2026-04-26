from __future__ import annotations

from abc import ABC, abstractmethod

from usage_overlay.models import ProviderSnapshot


class ProviderAdapter(ABC):
    provider_id: str
    display_name: str

    @abstractmethod
    def fetch(self) -> ProviderSnapshot:
        raise NotImplementedError
