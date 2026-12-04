from app import app
c = app.test_client()
r = c.get("/reports")
html = r.data.decode()
import re
vals = re.findall(r'\d+\.?\d*%', html)
print("Occupancy values found:", vals)
print("OK")
