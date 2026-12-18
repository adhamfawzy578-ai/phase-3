from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from abc import ABC, abstractmethod
from typing import Optional
from uuid import uuid4

def uid() -> str: return str(uuid4())
def utcnow() -> datetime: return datetime.now(timezone.utc)

class Role(str, Enum):
    STUDENT="student"; STAFF="staff"; ADMIN="administrator"
    GUARD="security_guard"; OFFICER="parking_officer"; MANAGEMENT="management"; IT="it"

class User(ABC):
    def __init__(self, user_id:str, username:str, password_hash:str, role:Role, active:bool=True):
        self.user_id=user_id; self.username=username; self.password_hash=password_hash
        self.role=role; self.active=active
    @abstractmethod
    def can(self, permission:str)->bool: ...
class Student(User):
    def can(self, permission:str)->bool:
        return permission in {"view_own","manage_own_vehicle","apply_permit","view_availability","view_own_fines"}
class Staff(User):
    def can(self, permission:str)->bool:
        return permission in {"view_own","manage_own_vehicle","apply_permit","view_availability","view_own_fines","sponsor_visitor"}
class Administrator(User):
    def can(self, permission:str)->bool:
        return permission in {"view_own","view_availability","approve_permit","approve_visitor","manage_users","manage_areas","review_violation","verify_payment","generate_report","correct_occupancy"}
class SecurityGuard(User):
    def can(self, permission:str)->bool:
        return permission in {"view_availability","validate_gate","view_permit"}
class ParkingOfficer(User):
    def can(self, permission:str)->bool:
        return permission in {"view_permit","record_violation"}
class Management(User):
    def can(self, permission:str)->bool:
        return permission in {"view_availability","generate_report"}
class ITUser(User):
    def can(self, permission:str)->bool:
        return permission in {"technical_admin"}

@dataclass
class Vehicle:
    owner_id:str; plate:str; vehicle_type:str; model:str; vehicle_id:str=field(default_factory=uid)
    archived:bool=False; active_stay:bool=False
@dataclass
class PermitApplication:
    applicant_id:str; vehicle_id:str; zone_id:str; application_id:str=field(default_factory=uid)
    status:str="Pending"; submitted_at:datetime=field(default_factory=utcnow); decision_reason:str=""
@dataclass
class Permit:
    application_id:str; vehicle_id:str; owner_id:str; zone_id:str; issued_at:datetime
    expires_at:datetime; permit_id:str=field(default_factory=uid); status:str="Active"
@dataclass
class ParkingArea:
    name:str; capacity:int; zone_id:str=field(default_factory=uid)
    occupancy:int=0; updated_at:datetime=field(default_factory=utcnow)
    @property
    def available(self): return max(0,self.capacity-self.occupancy)
@dataclass
class VisitorPass:
    sponsor_id:str; visitor_name:str; plate:str; zone_id:str; valid_from:datetime; valid_until:datetime
    pass_id:str=field(default_factory=uid); status:str="Waiting"; used_at:Optional[datetime]=None
@dataclass
class Violation:
    vehicle_id:str; officer_id:str; violation_type:str; location:str; occurred_at:datetime
    violation_id:str=field(default_factory=uid); status:str="UnderReview"; rejection_reason:str=""
@dataclass
class Fine:
    violation_id:str; owner_id:str; amount:Decimal; fine_id:str=field(default_factory=uid)
    status:str="Unpaid"; payment_evidence:Optional[str]=None; verified_at:Optional[datetime]=None
@dataclass
class Notification:
    recipient_id:str; event_type:str; message:str; notification_id:str=field(default_factory=uid)
    status:str="Queued"; retry_count:int=0; created_at:datetime=field(default_factory=utcnow)
@dataclass
class GateEvent:
    plate:str; gate_id:str; zone_id:str; decision:str; reason:str; occurred_at:datetime=field(default_factory=utcnow)
    event_id:str=field(default_factory=uid); event_type:str="ENTRY"
@dataclass
class ParkingReport:
    report_type:str; from_date:datetime; to_date:datetime; generated_at:datetime=field(default_factory=utcnow)
    report_id:str=field(default_factory=uid); data:dict=field(default_factory=dict)
