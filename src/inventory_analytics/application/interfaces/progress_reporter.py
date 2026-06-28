from abc import ABC, abstractmethod

class IProgressReporter(ABC):
    @abstractmethod
    def start(self, total: int, description: str):
        ...

    @abstractmethod
    def update(self, n: int = 1):
        ...

    @abstractmethod
    def finish(self):
        ...