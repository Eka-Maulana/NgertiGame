"""Ren'Py: .rpa polos lewat parser bawaan (core.archive_plain.rpa), tanpa rpatool/subprocess."""
from __future__ import annotations

from ..archive_plain import RpaAdapter
from ..models import Status
from .base import IntegrationResult, ToolIntegration


class RenpyIntegration(ToolIntegration):
    name = "renpy"
    defaults = {"only_scripts": False}

    def __init__(self, config=None):
        super().__init__(config)
        self.rpa = RpaAdapter()

    def can_handle(self, path):
        return self.rpa.can_handle(path)

    def list(self, path):
        lst = self.rpa.list_entries(path)
        if not lst.ok:
            return IntegrationResult(lst.status, self.name, message=lst.message)
        items = [{"name": e.name, "size": e.size, "script": e.name.lower().endswith((".rpy", ".rpyc"))}
                 for e in lst.entries]
        return IntegrationResult(Status.OK, self.name, items)

    def extract(self, path, out_dir):
        only = None
        if self.config["only_scripts"]:
            lst = self.rpa.list_entries(path)
            if not lst.ok:
                return IntegrationResult(lst.status, self.name, message=lst.message)
            only = [e.name for e in lst.entries if e.name.lower().endswith((".rpy", ".rpyc"))]
        res = self.rpa.extract(path, out_dir, only)
        return IntegrationResult(res.status, self.name, files=res.files, message=res.message)
