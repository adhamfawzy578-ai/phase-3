from .demo import build_demo
from .controllers import ConsoleController
app, users, area = build_demo()
print("Campus Parking Management System — coursework prototype")
print("Demo roles:", ", ".join(users))
print("Demo passwords are placeholders; this CLI demo does not implement university SSO.")
ConsoleController(app).show_area_availability(users["student"], area.zone_id)
