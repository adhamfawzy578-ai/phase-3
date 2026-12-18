from .domain import *
from .repository import SQLiteStore
from .services import CPMS
def build_demo(path="cpms.db"):
    app=CPMS(SQLiteStore(path))
    student=Student("U-STU-01","student1","DEMO_ONLY_CHANGE_ME",Role.STUDENT)
    staff=Staff("U-STF-01","staff1","DEMO_ONLY_CHANGE_ME",Role.STAFF)
    admin=Administrator("U-ADM-01","admin1","DEMO_ONLY_CHANGE_ME",Role.ADMIN)
    guard=SecurityGuard("U-GRD-01","guard1","DEMO_ONLY_CHANGE_ME",Role.GUARD)
    officer=ParkingOfficer("U-OFF-01","officer1","DEMO_ONLY_CHANGE_ME",Role.OFFICER)
    management=Management("U-MGT-01","manager1","DEMO_ONLY_CHANGE_ME",Role.MANAGEMENT)
    area=ParkingArea("Main Campus",50)
    app.areas[area.zone_id]=area
    return app,{"student":student,"staff":staff,"admin":admin,"guard":guard,"officer":officer,"management":management},area
