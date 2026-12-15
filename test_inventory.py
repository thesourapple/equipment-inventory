import unittest
from uuid import uuid4

from app import app, connect


class InventoryTest(unittest.TestCase):
    def test_equipment_lifecycle(self):
        client = app.test_client()
        self.assertEqual(client.get("/").status_code, 200)
        with client.session_transaction() as session:
            token = session["token"]

        number = "TEST-" + uuid4().hex[:12].upper()
        with connect() as db:
            type_id = db.execute("SELECT id FROM equipment_types ORDER BY id LIMIT 1").fetchone()["id"]
        data = dict(token=token, inventory_number=number, name="Тестовый ПК",
                    room=number, type_id=type_id, status="working")
        self.addCleanup(self.remove_test_data, number)
        response = client.post("/", data=data, follow_redirects=True)
        self.assertIn(number, response.get_data(as_text=True))
        with connect() as db:
            item = db.execute("SELECT id FROM equipment WHERE inventory_number = %s", (number,)).fetchone()
        path = f"/equipment/{item['id']}"
        duplicate = dict(data, inventory_number=number.lower())
        self.assertEqual(client.post("/", data=duplicate).status_code, 409)
        self.assertEqual(client.post("/", data=dict(data, name=" ")).status_code, 400)

        data["status"] = "repair"
        self.assertEqual(client.post(path + "/edit", data=data).status_code, 303)
        response = client.get(path + "/edit")
        self.assertIn('value="repair" selected', response.get_data(as_text=True))
        self.assertEqual(client.post(path + "/delete", data={"token": token}).status_code, 303)
        self.assertEqual(client.get(path + "/edit").status_code, 404)

    @staticmethod
    def remove_test_data(number):
        with connect() as db:
            db.execute("DELETE FROM equipment WHERE inventory_number = %s", (number,))
            db.execute("DELETE FROM rooms WHERE number = %s", (number,))
