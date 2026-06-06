from __future__ import annotations
from abc import ABC, abstractmethod


class EmailClient(ABC):
    @abstractmethod
    def send_compose_window(
        self, to: str, cc: str, subject: str,
        body: str, from_addr: str = "",
    ) -> None:
        """Open the OS mail client with a pre-filled compose window."""
