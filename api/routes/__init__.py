# routes/__init__.py
#
# GET:  current (non-archived) routes at a location.
# POST: action = "add" | "archive" | "archive_location" (wall reset).

import datetime

import azure.functions as func

from shared.auth import get_username
from shared.db_pymssql import AzureSQLDB
from shared.responses import error, json_response, preflight, server_error, unauthorized

ROUTES_SQL = (
    "SELECT RID, CreationDate, CompanyName, Suburb, Location, GradingSystem, Grade, "
    "Type_column, Colour, NumberHolds "
    "FROM Routes WHERE Existing = 1 AND CompanyName = %s AND Suburb = %s AND Location = %s "
    "AND Type_column = %s"
)


def main(req: func.HttpRequest) -> func.HttpResponse:
    if req.method == "OPTIONS":
        return preflight()

    if not get_username(req):
        return unauthorized()

    if req.method == "GET":
        return _list_routes(req)
    if req.method == "POST":
        return _modify_routes(req)
    return error("Method not allowed", 405)


def _list_routes(req):
    params = [req.params.get(k) for k in ("company", "suburb", "location", "type_column")]
    if not all(params):
        return error("company, suburb, location and type_column are required", 400)
    try:
        return json_response({"routes": AzureSQLDB().fetch_all(ROUTES_SQL, tuple(params))})
    except Exception:
        return server_error("Error fetching routes")


def _grading_system(db, company_name, type_column):
    column = "BoulderGradeSystem" if (type_column or "").lower() == "boulder" else "SportGradeSystem"
    rows = db.fetch_all(f"SELECT {column} AS GS FROM Companys WHERE CompanyName = %s", (company_name,))
    return rows[0]["GS"] if rows else None


def _modify_routes(req):
    try:
        body = req.get_json()
    except ValueError:
        return error("Invalid JSON body", 400)

    action = (body.get("action") or "").lower()
    try:
        db = AzureSQLDB()

        if action == "archive":
            rid = body.get("rid")
            if not rid:
                return error("RID is required to archive a route", 400)
            db.execute("UPDATE Routes SET Existing = 0 WHERE RID = %s", (rid,))
            return json_response({"message": f"Route {rid} archived"})

        if action == "archive_location":
            # Wall reset: archive every current route at one location in one go.
            keys = ("company", "suburb", "location", "type_column")
            values = [body.get(k) for k in keys]
            if not all(values):
                return error("company, suburb, location and type_column are required", 400)
            count = db.execute(
                "UPDATE Routes SET Existing = 0 WHERE Existing = 1 AND CompanyName = %s "
                "AND Suburb = %s AND Location = %s AND Type_column = %s",
                tuple(values),
            )
            return json_response({"message": f"{count} route(s) archived", "archived": count})

        if action == "add":
            routes = body.get("routes") or ([body["route"]] if body.get("route") else None)
            if not routes or not isinstance(routes, list):
                return error("No routes provided", 400)

            today = datetime.date.today().isoformat()
            inserted = 0
            for route in routes:
                company_name = route.get("companyName")
                type_col = route.get("type_column")
                grading_system = _grading_system(db, company_name, type_col)
                if not grading_system:
                    return error(
                        f"Could not determine grading system for {company_name} / {type_col}", 400
                    )
                db.execute(
                    "INSERT INTO Routes (CreationDate, CompanyName, Suburb, Location, GradingSystem, "
                    "Grade, Type_column, Colour, NumberHolds, Existing) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 1)",
                    (
                        route.get("creationDate") or today,
                        company_name,
                        route.get("suburb"),
                        route.get("location"),
                        grading_system,
                        route.get("grade"),
                        type_col,
                        route.get("colour"),
                        route.get("numberHolds") or 0,
                    ),
                )
                inserted += 1
            return json_response({"message": f"{inserted} route(s) added"}, 201)

        return error('Invalid action. Use "add", "archive" or "archive_location".', 400)
    except Exception:
        return server_error(f"Error in POST /routes (action={action})")
