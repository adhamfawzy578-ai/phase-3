from .views import ConsoleView
class ConsoleController:
    """MVC controller: translates user choices into application-service calls."""
    def __init__(self, service, view=None):
        self.service=service; self.view=view or ConsoleView()
    def show_area_availability(self, actor, zone_id):
        result=self.service.availability(actor,zone_id); self.view.show_availability(result); return result
