from datetime import timedelta
from decimal import Decimal
from .domain import *
from .repository import SQLiteStore

class CPMS:
    """Application services. Authorization and business rules are enforced here, not in the UI."""
    def __init__(self, store:SQLiteStore):
        self.db=store
        self.users={}; self.vehicles={}; self.areas={}; self.apps={}; self.permits={}
        self.visitors={}; self.violations={}; self.fines={}; self.notifications=[]; self.events=[]
    def add_user(self, user:User, actor:User):
        self._allow(actor,"manage_users"); self.users[user.user_id]=user
        self.db.save("User", {"user_id":user.user_id,"username":user.username,"role":user.role.value,"active":user.active}, "user_id")
        self.db.audit(actor.user_id,"ADD_USER",user.user_id)
    @staticmethod
    def _allow(user, permission):
        if not user or not user.active or not user.can(permission): raise PermissionError("Not authorized")
    def register_vehicle(self, actor, plate, vehicle_type, model):
        self._allow(actor,"manage_own_vehicle")
        plate=plate.strip().upper()
        if not plate or not vehicle_type.strip() or not model.strip(): raise ValueError("Vehicle fields are required")
        owned=[v for v in self.vehicles.values() if v.owner_id==actor.user_id and not v.archived]
        if len(owned)>=2: raise ValueError("Maximum two non-archived vehicles per account")
        if any(v.plate==plate for v in self.vehicles.values()): raise ValueError("Duplicate plate")
        v=Vehicle(actor.user_id,plate,vehicle_type,model); self.vehicles[v.vehicle_id]=v
        self.db.save("Vehicle",v,"vehicle_id"); self.db.audit(actor.user_id,"REGISTER_VEHICLE",v.vehicle_id); return v
    def create_area(self, actor, name, capacity):
        self._allow(actor,"manage_areas")
        if capacity<0 or not name.strip(): raise ValueError("Invalid area")
        a=ParkingArea(name,capacity); self.areas[a.zone_id]=a; self.db.save("ParkingArea",a,"zone_id")
        self.db.audit(actor.user_id,"CREATE_AREA",a.zone_id); return a
    def apply_permit(self, actor, vehicle_id, zone_id):
        self._allow(actor,"apply_permit")
        v=self.vehicles.get(vehicle_id); area=self.areas.get(zone_id)
        if not v or v.owner_id!=actor.user_id or v.archived or not area: raise ValueError("Invalid vehicle or parking area")
        active=[p for p in self.permits.values() if p.owner_id==actor.user_id and p.status=="Active" and p.expires_at>utcnow()]
        pending=[a for a in self.apps.values() if a.applicant_id==actor.user_id and a.status=="Pending"]
        if active or pending: raise ValueError("Account already has an active permit or pending application")
        app=PermitApplication(actor.user_id,vehicle_id,zone_id); self.apps[app.application_id]=app
        self.db.save("PermitApplication",app,"application_id"); return app
    def decide_permit(self, actor, application_id, approve, reason=""):
        self._allow(actor,"approve_permit"); app=self.apps.get(application_id)
        if not app or app.status!="Pending": raise ValueError("Application not pending")
        app.status="Approved" if approve else "Rejected"; app.decision_reason=reason
        self.db.save("PermitApplication",app,"application_id")
        if approve:
            now=utcnow(); p=Permit(app.application_id,app.vehicle_id,app.applicant_id,app.zone_id,now,now+timedelta(days=120))
            self.permits[p.permit_id]=p; self.db.save("Permit",p,"permit_id")
        self.notify(app.applicant_id,"PermitDecision",f"Permit application {app.status.lower()}")
        self.db.audit(actor.user_id,"DECIDE_PERMIT",application_id); return app
    def availability(self, actor, zone_id):
        self._allow(actor,"view_availability"); a=self.areas[zone_id]
        return {"capacity":a.capacity,"occupied":a.occupancy,"available":a.available,
                "freshness":"STALE" if utcnow()-a.updated_at>timedelta(minutes=15) else "CURRENT"}
    def request_visitor(self, staff, visitor_name, plate, zone_id, start, end):
        self._allow(staff,"sponsor_visitor")
        duration=end-start
        if not visitor_name.strip() or not plate.strip() or zone_id not in self.areas or duration<=timedelta(0) or duration>timedelta(hours=12):
            raise ValueError("Visitor details invalid; pass must be at most 12 hours")
        p=VisitorPass(staff.user_id,visitor_name,plate.strip().upper(),zone_id,start,end)
        self.visitors[p.pass_id]=p; self.db.save("VisitorPass",p,"pass_id"); return p
    def decide_visitor(self, admin, pass_id, approve):
        self._allow(admin,"approve_visitor"); p=self.visitors[pass_id]
        if p.status!="Waiting": raise ValueError("Pass is not awaiting approval")
        p.status="Approved" if approve else "Rejected"; self.db.save("VisitorPass",p,"pass_id"); return p
    def gate_entry(self, actor, plate, zone_id, gate_id="GATE-1", interface_ok=True, at=None):
        self._allow(actor,"validate_gate"); at=at or utcnow()
        decision="DENY"; reason="No valid permit or visitor pass"
        area=self.areas.get(zone_id)
        if not interface_ok: reason="Gate interface unavailable"
        elif not area: reason="Unknown parking area"
        elif area.occupancy>=area.capacity: reason="Parking area full"
        else:
            vehicle=next((v for v in self.vehicles.values() if v.plate==plate.strip().upper() and not v.archived),None)
            permit=next((p for p in self.permits.values() if vehicle and p.vehicle_id==vehicle.vehicle_id and p.zone_id==zone_id and p.status=="Active" and p.expires_at>at),None)
            visitor=next((p for p in self.visitors.values() if p.plate==plate.strip().upper() and p.zone_id==zone_id and p.status=="Approved" and p.valid_from<=at<=p.valid_until),None)
            if permit or visitor:
                decision="ALLOW"; reason="Valid permit/pass"
                area.occupancy+=1; area.updated_at=at
                if vehicle: vehicle.active_stay=True; self.db.save("Vehicle",vehicle,"vehicle_id")
                if visitor: visitor.status="Used"; visitor.used_at=at; self.db.save("VisitorPass",visitor,"pass_id")
                self.db.save("ParkingArea",area,"zone_id")
        event=GateEvent(plate.strip().upper(),gate_id,zone_id,decision,reason,at)
        self.events.append(event); self.db.save("GateEvent",event,"event_id"); self.db.audit(actor.user_id,"GATE_"+decision,event.event_id)
        return event
    def record_exit(self, actor, plate, zone_id, at=None):
        self._allow(actor,"validate_gate"); area=self.areas[zone_id]
        if area.occupancy<=0: raise ValueError("Occupancy cannot become negative")
        area.occupancy-=1; area.updated_at=at or utcnow()
        v=next((v for v in self.vehicles.values() if v.plate==plate.strip().upper()),None)
        if v: v.active_stay=False; self.db.save("Vehicle",v,"vehicle_id")
        self.db.save("ParkingArea",area,"zone_id")
        e=GateEvent(plate.strip().upper(),"EXIT",zone_id,"ALLOW","Accepted exit",area.updated_at,event_type="EXIT")
        self.events.append(e); self.db.save("GateEvent",e,"event_id"); return e
    def archive_vehicle(self, actor, vehicle_id):
        self._allow(actor,"manage_own_vehicle"); v=self.vehicles[vehicle_id]
        if v.owner_id!=actor.user_id: raise PermissionError("Not your vehicle")
        active=any(p.vehicle_id==vehicle_id and p.status=="Active" and p.expires_at>utcnow() for p in self.permits.values())
        pending=any(a.vehicle_id==vehicle_id and a.status=="Pending" for a in self.apps.values())
        if v.active_stay or active or pending: raise ValueError("Vehicle has an active stay, permit or pending application")
        v.archived=True; self.db.save("Vehicle",v,"vehicle_id")
    def record_violation(self, officer, vehicle_id, kind, location, occurred_at=None):
        self._allow(officer,"record_violation")
        if vehicle_id not in self.vehicles or not kind.strip() or not location.strip(): raise ValueError("Violation details required")
        v=Violation(vehicle_id,officer.user_id,kind,location,occurred_at or utcnow())
        self.violations[v.violation_id]=v; self.db.save("Violation",v,"violation_id"); return v
    def review_violation(self, admin, violation_id, confirm, amount=Decimal("0.00")):
        self._allow(admin,"review_violation"); v=self.violations[violation_id]
        if v.status!="UnderReview": raise ValueError("Violation already reviewed")
        if confirm:
            if amount<=0: raise ValueError("Fine amount must be positive")
            v.status="Confirmed"; vehicle=self.vehicles[v.vehicle_id]
            f=Fine(v.violation_id,vehicle.owner_id,Decimal(amount)); self.fines[f.fine_id]=f; self.db.save("Fine",f,"fine_id")
        else: v.status="Rejected"
        self.db.save("Violation",v,"violation_id"); return v
    def record_payment_evidence(self, actor, fine_id, evidence):
        self._allow(actor,"verify_payment")
        if not evidence.strip(): raise ValueError("Payment evidence is required")
        f=self.fines[fine_id]; f.payment_evidence=evidence.strip(); self.db.save("Fine",f,"fine_id")
        return f
    def verify_payment(self, actor, fine_id):
        self._allow(actor,"verify_payment"); f=self.fines[fine_id]
        if not f.payment_evidence: raise ValueError("Cannot mark paid without evidence")
        f.status="Paid"; f.verified_at=utcnow(); self.db.save("Fine",f,"fine_id"); return f
    def view_own_fines(self, actor):
        self._allow(actor,"view_own_fines")
        return [f for f in self.fines.values() if f.owner_id==actor.user_id]
    def notify(self, recipient, event_type, message):
        n=Notification(recipient,event_type,message); self.notifications.append(n); self.db.save("Notification",n,"notification_id"); return n
    def retry_notification(self, notification_id, sender):
        """Retry delivery through an injected sender; no external sender is bundled."""
        n=next((x for x in self.notifications if x.notification_id==notification_id),None)
        if n is None: raise ValueError("Unknown notification")
        n.retry_count += 1
        try:
            delivered=bool(sender(n))
        except Exception:
            delivered=False
        n.status="Delivered" if delivered else "Queued"
        self.db.save("Notification",n,"notification_id")
        return delivered
    def generate_report(self, actor, report_type="summary"):
        self._allow(actor,"generate_report")
        data={"vehicles":len([v for v in self.vehicles.values() if not v.archived]),
              "permits":len(self.permits),"violations":len(self.violations),
              "fines_unpaid":len([f for f in self.fines.values() if f.status!="Paid"]),
              "areas":{a.name:{"capacity":a.capacity,"occupancy":a.occupancy,"available":a.available} for a in self.areas.values()}}
        r=ParkingReport(report_type,datetime.min.replace(tzinfo=timezone.utc),utcnow(),data=data)
        self.db.save("ParkingReport",r,"report_id"); return r
