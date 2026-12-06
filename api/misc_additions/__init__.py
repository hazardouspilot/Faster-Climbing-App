# misc_additions/__init__.py
#
# GET:  reference data (companies, gyms, locations, grades, colours, modes,
#       results, grade systems). Public: no secrets, and the frontend uses
#       ?entity=mode as a cheap "wake the database" ping on page load.
# POST: add a company, gym, location(s) or colour (requires login).

import azure.functions as func

from shared.auth import get_username
from shared.db_pymssql import AzureSQLDB
from shared.responses import error, json_response, preflight, server_error, unauthorized

SIMPLE_QUERIES = {
    "grade_system": "SELECT GradingSystem FROM GradeSystems",
    "company": "SELECT CompanyName FROM Companys ORDER BY CompanyName",
    "mode": "SELECT Mode_column FROM Modes ORDER BY Mode_column",
    # Best result first ("Sent" at the top of the dropdown)
    "result": "SELECT Result FROM Results ORDER BY ResultOrder DESC",
}


def main(req: func.HttpRequest) -> func.HttpResponse:
    if req.method == "OPTIONS":
        return preflight()
    if req.method == "GET":
        return _get(req)
    if req.method == "POST":
        if not get_username(req):
            return unauthorized()
        return _post(req)
    return error("Method not allowed", 405)


def _get(req):
    entity = req.params.get("entity")
    company = req.params.get("company")
    suburb = req.params.get("suburb")

    try:
        db = AzureSQLDB()

        if entity in SIMPLE_QUERIES:
            return json_response({"results": db.fetch_all(SIMPLE_QUERIES[entity])})

        if entity == "gym":
            if not company:
                return error("company is required for gyms", 400)
            rows = db.fetch_all("SELECT Suburb FROM Gyms WHERE CompanyName = %s ORDER BY Suburb", (company,))
            return json_response({"results": rows})

        if entity in ("location", "climbtype_location"):
            if not (company and suburb):
                return error("company and suburb are required", 400)
            locations = db.fetch_all(
                "SELECT Location, Type AS ClimbType FROM Locations "
                "WHERE CompanyName = %s AND Suburb = %s ORDER BY Location",
                (company, suburb),
            )
            if entity == "location":
                return json_response({"results": locations})
            climbtypes = db.fetch_all(
                "SELECT DISTINCT Type AS ClimbType FROM Locations "
                "WHERE CompanyName = %s AND Suburb = %s ORDER BY Type",
                (company, suburb),
            )
            return json_response({"climbtypes": climbtypes, "locations": locations})

        if entity == "grades":
            climb_type = req.params.get("climbType")
            if not (company and suburb and climb_type):
                return error("company, suburb and climbType are required for grades", 400)
            column = "BoulderGradeSystem" if climb_type.lower() == "boulder" else "SportGradeSystem"
            gs = db.fetch_all(f"SELECT {column} AS GS FROM Companys WHERE CompanyName = %s", (company,))
            if not gs or not gs[0]["GS"]:
                return error(f"Could not determine grading system for {company} / {climb_type}", 400)
            rows = db.fetch_all(
                "SELECT Grade, GradeOrder FROM Grades WHERE GradingSystem = %s ORDER BY GradeOrder",
                (gs[0]["GS"],),
            )
            return json_response({"results": rows})

        if entity == "colours":
            if not company:
                return error("company is required for colours", 400)
            rows = db.fetch_all("SELECT Colour FROM Colours WHERE CompanyName = %s ORDER BY Colour", (company,))
            return json_response({"results": rows})

        return error("Invalid or missing entity parameter", 400)
    except Exception:
        return server_error(f"Error fetching reference data (entity={entity})")


def _post(req):
    try:
        body = req.get_json()
    except ValueError:
        return error("Invalid JSON body", 400)

    entity = body.get("entity")
    data = body.get("data") or {}
    try:
        db = AzureSQLDB()

        if entity == "company":
            db.execute(
                "INSERT INTO Companys (CompanyName, BoulderGradeSystem, SportGradeSystem, PrimaryCountry) "
                "VALUES (%s, %s, %s, %s)",
                (data.get("companyName"), data.get("boulderGradeSystem"),
                 data.get("sportGradeSystem"), data.get("primaryCountry")),
            )
            return json_response({"message": "Company added"}, 201)

        if entity == "gym":
            db.execute(
                "INSERT INTO Gyms (CompanyName, Suburb, City, Country) VALUES (%s, %s, %s, %s)",
                (data.get("companyName"), data.get("suburb"), data.get("city"), data.get("country")),
            )
            return json_response({"message": "Gym added"}, 201)

        if entity == "location":
            locations = data if isinstance(data, list) else [data]
            for loc in locations:
                db.execute(
                    "INSERT INTO Locations (CompanyName, Suburb, Location, Type) VALUES (%s, %s, %s, %s)",
                    (body.get("companyName"), body.get("suburb"),
                     loc.get("location"), loc.get("type", "not specified")),
                )
            return json_response({"message": f"{len(locations)} location(s) added"}, 201)

        if entity == "colour":
            db.execute(
                "INSERT INTO Colours (CompanyName, Colour) VALUES (%s, %s)",
                (data.get("companyName"), data.get("colour")),
            )
            return json_response({"message": "Colour added"}, 201)

        return error("Invalid entity type", 400)
    except Exception:
        return server_error(f"Error adding {entity}")
