from tqdm import tqdm
from ....application.interfaces.progress_reporter import IProgressReporter

class TqdmProgressReporter(IProgressReporter):
    def __init__(self):
        self.pbar = None

    def start(self, total: int, description: str):
        self.pbar = tqdm(total=total, desc=description, unit="tx")

    def update(self, n: int = 1):
        if self.pbar:
            self.pbar.update(n)

    def finish(self):
        if self.pbar:
            self.pbar.close()
            self.pbar = None