import tempfile, unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from cpms.demo import build_demo
from cpms.domain import Student, Staff, Administrator, SecurityGuard, ParkingOfficer, Role

class Cpmstests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.app,self.u,self.area=build_demo(self.tmp.name+"/test.db")
    def tearDown(self): self.tmp.cleanup()
    def vehicle(self):
        return self.app.register_vehicle(self.u["student"],"abc-123","Car","Sedan")
    def permit(self):
        v=self.vehicle()
        a=self.app.apply_permit(self.u["student"],v.vehicle_id,self.area.zone_id)
        self.app.decide_permit(self.u["admin"],a.application_id,True)
        return v
    def test_vehicle_registers_and_normalizes_plate(self):
        self.assertEqual(self.vehicle().plate,"ABC-123")
    def test_two_vehicle_limit(self):
        self.vehicle(); self.app.register_vehicle(self.u["student"],"DEF-456","Car","SUV")
        with self.assertRaises(ValueError): self.app.register_vehicle(self.u["student"],"GHI-789","Car","Van")
    def test_duplicate_plate_rejected(self):
        self.vehicle()
        with self.assertRaises(ValueError): self.app.register_vehicle(self.u["student"],"abc-123","Car","Sedan")
    def test_permit_approval_creates_120_day_permit(self):
        self.permit(); p=list(self.app.permits.values())[0]
        self.assertEqual((p.expires_at-p.issued_at).days,120)
    def test_one_pending_or_active_application_per_account(self):
        v=self.vehicle(); self.app.apply_permit(self.u["student"],v.vehicle_id,self.area.zone_id)
        with self.assertRaises(ValueError): self.app.apply_permit(self.u["student"],v.vehicle_id,self.area.zone_id)
    def test_gate_interface_failure_denies_and_logs(self):
        self.permit(); e=self.app.gate_entry(self.u["guard"],"ABC-123",self.area.zone_id,interface_ok=False)
        self.assertEqual(e.decision,"DENY"); self.assertEqual(self.area.occupancy,0)
    def test_valid_permit_allows_entry_and_updates_occupancy(self):
        self.permit(); e=self.app.gate_entry(self.u["guard"],"ABC-123",self.area.zone_id)
        self.assertEqual(e.decision,"ALLOW"); self.assertEqual(self.area.occupancy,1)
    def test_full_area_denies_entry(self):
        self.area.capacity=0; self.vehicle()
        e=self.app.gate_entry(self.u["guard"],"ABC-123",self.area.zone_id)
        self.assertEqual(e.decision,"DENY")
    def test_visitor_pass_staff_sponsored_and_single_use(self):
        now=datetime.now(timezone.utc)
        p=self.app.request_visitor(self.u["staff"],"Guest","VIS-1",self.area.zone_id,now,now+timedelta(hours=2))
        self.app.decide_visitor(self.u["admin"],p.pass_id,True)
        first=self.app.gate_entry(self.u["guard"],"VIS-1",self.area.zone_id,at=now+timedelta(minutes=1))
        second=self.app.gate_entry(self.u["guard"],"VIS-1",self.area.zone_id,at=now+timedelta(minutes=2))
        self.assertEqual(first.decision,"ALLOW"); self.assertEqual(second.decision,"DENY")
    def test_visitor_duration_over_12_hours_rejected(self):
        now=datetime.now(timezone.utc)
        with self.assertRaises(ValueError):
            self.app.request_visitor(self.u["staff"],"Guest","VIS-2",self.area.zone_id,now,now+timedelta(hours=13))
    def test_fine_requires_violation_review(self):
        v=self.vehicle()
        violation=self.app.record_violation(self.u["officer"],v.vehicle_id,"No permit","Zone A")
        with self.assertRaises(KeyError): self.app.fines[violation.violation_id]
        self.app.review_violation(self.u["admin"],violation.violation_id,True,Decimal("100"))
        self.assertEqual(len(self.app.fines),1)
    def test_fine_cannot_be_paid_without_evidence(self):
        v=self.vehicle(); x=self.app.record_violation(self.u["officer"],v.vehicle_id,"Wrong zone","Zone B")
        self.app.review_violation(self.u["admin"],x.violation_id,True,Decimal("50"))
        fid=next(iter(self.app.fines))
        with self.assertRaises(ValueError): self.app.verify_payment(self.u["admin"],fid)
        self.app.record_payment_evidence(self.u["admin"],fid,"receipt-ref-001")
        self.assertEqual(self.app.verify_payment(self.u["admin"],fid).status,"Paid")
    def test_student_cannot_manage_users(self):
        from cpms.domain import Staff
        with self.assertRaises(PermissionError): self.app.add_user(Staff("X","x","x",Role.STAFF),self.u["student"])
    def test_archive_blocked_while_active_permit_exists(self):
        v=self.permit()
        with self.assertRaises(ValueError): self.app.archive_vehicle(self.u["student"],v.vehicle_id)
    def test_exit_decrements_occupancy(self):
        self.permit(); self.app.gate_entry(self.u["guard"],"ABC-123",self.area.zone_id)
        self.app.record_exit(self.u["guard"],"ABC-123",self.area.zone_id)
        self.assertEqual(self.area.occupancy,0)
    def test_availability_reports_capacity(self):
        result=self.app.availability(self.u["student"],self.area.zone_id)
        self.assertEqual(result["available"],50)
    def test_management_can_generate_report(self):
        report=self.app.generate_report(self.u["management"])
        self.assertIn("areas",report.data)
    def test_student_cannot_generate_report(self):
        with self.assertRaises(PermissionError): self.app.generate_report(self.u["student"])
    def test_area_capacity_cannot_be_negative(self):
        with self.assertRaises(ValueError): self.app.create_area(self.u["admin"],"Bad",-1)
    def test_non_staff_cannot_sponsor_visitor(self):
        now=datetime.now(timezone.utc)
        with self.assertRaises(PermissionError):
            self.app.request_visitor(self.u["student"],"Guest","VIS-3",self.area.zone_id,now,now+timedelta(hours=1))
    def test_non_admin_cannot_approve_permit(self):
        v=self.vehicle(); a=self.app.apply_permit(self.u["student"],v.vehicle_id,self.area.zone_id)
        with self.assertRaises(PermissionError): self.app.decide_permit(self.u["staff"],a.application_id,True)
    def test_non_owner_cannot_archive_vehicle(self):
        v=self.vehicle()
        with self.assertRaises(PermissionError): self.app.archive_vehicle(self.u["staff"],v.vehicle_id)
    def test_unknown_zone_denied_at_gate(self):
        e=self.app.gate_entry(self.u["guard"],"NO-PLATE","unknown")
        self.assertEqual(e.decision,"DENY")
    def test_notification_is_queued(self):
        n=self.app.notify("U-STU-01","test","hello")
        self.assertEqual(n.status,"Queued")
    def test_rejected_permit_has_no_permit_record(self):
        v=self.vehicle(); a=self.app.apply_permit(self.u["student"],v.vehicle_id,self.area.zone_id)
        self.app.decide_permit(self.u["admin"],a.application_id,False,"Incomplete")
        self.assertEqual(len(self.app.permits),0)
    def test_repeated_violation_review_is_rejected(self):
        v=self.vehicle(); x=self.app.record_violation(self.u["officer"],v.vehicle_id,"Violation","Zone")
        self.app.review_violation(self.u["admin"],x.violation_id,False)
        with self.assertRaises(ValueError): self.app.review_violation(self.u["admin"],x.violation_id,True,Decimal("5"))
    def test_administrator_can_add_user(self):
        from cpms.domain import Staff
        new=Staff("U-NEW","newstaff","placeholder",Role.STAFF)
        self.app.add_user(new,self.u["admin"])
        self.assertEqual(self.app.db.get("User","U-NEW")["username"],"newstaff")
    def test_owner_can_view_own_fines(self):
        v=self.vehicle(); x=self.app.record_violation(self.u["officer"],v.vehicle_id,"Violation","Zone")
        self.app.review_violation(self.u["admin"],x.violation_id,True,Decimal("20"))
        self.assertEqual(len(self.app.view_own_fines(self.u["student"])),1)
    def test_notification_retry_uses_injected_sender(self):
        n=self.app.notify("U-STU-01","test","message")
        self.assertTrue(self.app.retry_notification(n.notification_id,lambda item: True))
        self.assertEqual(n.status,"Delivered")

if __name__=="__main__": unittest.main()
