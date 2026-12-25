"""Godot: .pck polos lewat parser bawaan (core.archive_plain.pck), tanpa godotpcktool/subprocess."""
from __future__ import annotations

from ..archive_plain import PckAdapter
from ..models import Status
from .base import IntegrationResult, ToolIntegration

TEXT_EXT = (".csv", ".po", ".translation", ".tscn", ".tres", ".json", ".txt", ".cfg", ".gd", ".dialogue")


class GodotIntegration(ToolIntegration):
    name = "godot"
    defaults = {"only_text_resources": False}

    def __init__(self, config=None):
        super().__init__(config)
        self.pck = PckAdapter()

    def can_handle(self, path):
        return self.pck.can_handle(path)

    def list(self, path):
        lst = self.pck.list_entries(path)
        if not lst.ok:
            return IntegrationResult(lst.status, self.name, message=lst.message)
        items = [{"name": e.name, "size": e.size, "text": e.name.lower().endswith(TEXT_EXT)} for e in lst.entries]
        return IntegrationResult(Status.OK, self.name, items)

    def extract(self, path, out_dir):
        only = None
        if self.config["only_text_resources"]:
            lst = self.pck.list_entries(path)
            if not lst.ok:
                return IntegrationResult(lst.status, self.name, message=lst.message)
            only = [e.name for e in lst.entries if e.name.lower().endswith(TEXT_EXT)]
        res = self.pck.extract(path, out_dir, only)
        return IntegrationResult(res.status, self.name, files=res.files, message=res.message)
