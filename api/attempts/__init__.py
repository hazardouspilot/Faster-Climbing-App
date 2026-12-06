# attempts/__init__.py
#
# POST: log an attempt for the logged-in user.
# GET:  attempts for the logged-in user (per location, projects dashboard, or
#       all attempts sorted by difficulty).
# The user always comes from the bearer token, never from params/headers/body.

import azure.functions as func

from shared.auth import get_username
from shared.db_pymssql import AzureSQLDB
from shared.responses import error, json_response, preflight, server_error, unauthorized

MODE_PRIORITY = (
    "CASE WHEN A.Mode_column = 'Lead' THEN 1 WHEN A.Mode_column = 'Top Rope' THEN 2 "
    "WHEN A.Mode_column IN ('Auto-belay', 'Auto Belay') THEN 3 ELSE 4 END"
)

PROJECTS_SQL = f"""
    SELECT TOP 5
        R.RID, R.Grade, R.Colour, R.Location, R.GradingSystem, G.GradeOrder,
        A.Mode_column,
        COUNT(*) AS Attempts,
        MAX(A.Date_column) AS LastAttempt,
        BestAttempt.BestResult
    FROM Attempts A
    JOIN Routes R ON A.RID = R.RID
    JOIN Grades G ON R.Grade = G.Grade AND R.GradingSystem = G.GradingSystem
    OUTER APPLY (
        SELECT TOP 1 A2.Result AS BestResult
        FROM Attempts A2
        JOIN Results RS ON A2.Result = RS.Result
        WHERE A2.Username = A.Username AND A2.RID = A.RID AND A2.Mode_column = A.Mode_column
        ORDER BY RS.ResultOrder DESC
    ) AS BestAttempt
    WHERE A.Username = %s AND R.CompanyName = %s AND R.Suburb = %s AND R.Type_column = %s
      AND R.Existing = 1
      AND NOT EXISTS (
        SELECT 1 FROM Attempts A2
        WHERE A2.Username = A.Username AND A2.RID = A.RID
          AND A2.Mode_column = A.Mode_column AND A2.Result = 'Sent'
      )
    GROUP BY R.RID, R.Grade, R.Colour, R.Location, R.GradingSystem, G.GradeOrder,
             A.Mode_column, BestAttempt.BestResult
    ORDER BY G.GradeOrder DESC, {MODE_PRIORITY}, R.RID, Attempts DESC
"""

ALL_SORTED_SQL = f"""
    SELECT R.RID, R.Grade, R.Colour, R.Location, G.GradeOrder, A.Mode_column, A.AttemptNo,
           A.Result, RS.ResultOrder, A.Notes, A.Date_column, A.Time_column
    FROM Attempts A
    JOIN Routes R ON A.RID = R.RID
    JOIN Grades G ON R.Grade = G.Grade AND R.GradingSystem = G.GradingSystem
    JOIN Results RS ON A.Result = RS.Result
    WHERE A.Username = %s AND R.CompanyName = %s AND R.Suburb = %s AND R.Type_column = %s
      AND R.Existing = 1
    ORDER BY G.GradeOrder DESC, R.RID, {MODE_PRIORITY}, A.AttemptNo DESC
"""

AT_LOCATION_SQL = """
    SELECT A.RID, R.Grade, R.Colour, A.Mode_column, A.AttemptNo, A.Result, A.Notes,
           A.Date_column, A.Time_column
    FROM Attempts A
    JOIN Routes R ON A.RID = R.RID
    WHERE A.Username = %s AND R.CompanyName = %s AND R.Suburb = %s AND R.Location = %s
      AND R.Type_column = %s AND R.Existing = 1
    ORDER BY A.Date_column DESC, A.Time_column DESC
"""


def main(req: func.HttpRequest) -> func.HttpResponse:
    if req.method == "OPTIONS":
        return preflight()

    username = get_username(req)
    if not username:
        return unauthorized()

    if req.method == "POST":
        return _add_attempt(req, username)
    if req.method == "GET":
        return _get_attempts(req, username)
    return error("Method not allowed", 405)


def _add_attempt(req, username):
    try:
        body = req.get_json()
    except ValueError:
        return error("Invalid JSON body", 400)

    rid = body.get("rid")
    mode = body.get("mode")
    result = body.get("result")
    if not (rid and mode and result):
        return error("Route, mode and result are required", 400)

    attempt_no = body.get("attemptNo")  # optional; blank/None = automatic
    if attempt_no in ("", None):
        attempt_no = None
    else:
        try:
            attempt_no = int(attempt_no)
        except (TypeError, ValueError):
            return error("Attempt number must be a whole number", 400)

    try:
        db = AzureSQLDB()
        row = db.fetch_all(
            "SELECT MAX(AttemptNo) AS max_attempt FROM Attempts "
            "WHERE Username = %s AND RID = %s AND Mode_column = %s",
            (username, rid, mode),
        )
        max_attempt = row[0]["max_attempt"] if row and row[0]["max_attempt"] is not None else 0

        if attempt_no is None:
            next_attempt = max_attempt + 1
        elif attempt_no <= max_attempt:
            return error(
                f"Attempt number must be greater than your current highest attempt "
                f"({max_attempt}) for this route/mode. Leave it blank to number it automatically.",
                400,
            )
        else:
            next_attempt = attempt_no

        db.execute(
            "INSERT INTO Attempts (Username, RID, Mode_column, AttemptNo, Date_column, Time_column, "
            "Result, Rating, Notes, Video) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (
                username, rid, mode, next_attempt,
                body.get("date"), body.get("time"), result,
                body.get("rating", 0), body.get("notes", ""), body.get("video") or None,
            ),
        )
        return json_response({"message": "Attempt added", "attempt_no": next_attempt}, 201)
    except Exception:
        return server_error("Error adding attempt")


def _get_attempts(req, username):
    company = req.params.get("company")
    suburb = req.params.get("suburb")
    type_column = req.params.get("type_column")
    dashboard = req.params.get("dashboard")

    if not (company and suburb and type_column):
        return error("company, suburb and type_column are required", 400)

    try:
        db = AzureSQLDB()
        if dashboard == "projects":
            rows = db.fetch_all(PROJECTS_SQL, (username, company, suburb, type_column))
            return json_response({"projects": rows})

        if dashboard == "all_attempts_sorted":
            rows = db.fetch_all(ALL_SORTED_SQL, (username, company, suburb, type_column))
            return json_response({"sorted_attempts": rows})

        location = req.params.get("location")
        if not location:
            return error("location is required", 400)
        rows = db.fetch_all(AT_LOCATION_SQL, (username, company, suburb, location, type_column))
        return json_response({"attempts": rows})
    except Exception:
        return server_error("Error fetching attempts")
