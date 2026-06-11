from replit import db
import json

data = {}

for key in db.keys():
    data[key] = db[key]

with open("db_export.json", "w") as f:
    json.dump(data, f)

print("✅ База сохранена в db_export.json")