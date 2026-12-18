class ConsoleView:
    def show_message(self, message): print(message)
    def show_availability(self, values):
        print(f"Capacity: {values['capacity']} | Occupied: {values['occupied']} | Available: {values['available']} | Data: {values['freshness']}")
