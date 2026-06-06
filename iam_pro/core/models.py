from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


REQ_PREFIXES = ("REQ", "RITM", "INC")

SLA_HOURS: dict[str, int] = {
    "New Hire":  48,
    "Add":       24,
    "Modify":    24,
    "Remove":    24,
    "Departure":  4,
}

REQUEST_TYPES = ["Add", "Modify", "Remove", "New Hire", "Departure"]
STATUSES      = ["Open", "In Progress", "Pending", "Closed"]
IA_ACTIONS    = ["Add", "Remove"]


@dataclass
class Request:
    id:         Optional[int]      = None
    req_type:   str                = "Add"
    req_num:    str                = ""
    full_name:  str                = ""
    emp_email:  str                = ""
    short_id:   str                = ""
    emp_num:    str                = ""
    role:       str                = ""
    req_email:  str                = ""
    app_name:   str                = ""
    ia_action:  str                = "Add"
    ia_codes:   str                = ""
    notes:      str                = ""
    status:     str                = "Open"
    created_at: Optional[datetime] = None
    closed_at:  Optional[datetime] = None
    due_date:   Optional[datetime] = None

    def is_known_prefix(self) -> bool:
        return self.req_num.upper().startswith(REQ_PREFIXES)


@dataclass
class AuditEntry:
    id:         Optional[int]      = None
    request_id: int                = 0
    timestamp:  Optional[datetime] = None
    action:     str                = ""   # created | updated | auto_saved | closed | legacy
    field:      Optional[str]      = None
    old_value:  Optional[str]      = None
    new_value:  Optional[str]      = None


@dataclass
class Template:
    id:       Optional[int] = None
    name:     str           = ""
    app_name: str           = ""
    ia_codes: str           = ""
    notes:    str           = ""


@dataclass
class EmailTemplate:
    id:            Optional[int] = None
    name:          str           = ""
    body:          str           = ""
    template_type: str           = "standard"  # "standard" | "checklist"
    items:         str           = ""           # newline-separated app names; checklist only
