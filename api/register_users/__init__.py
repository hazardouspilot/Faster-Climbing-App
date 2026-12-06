# register_users/__init__.py

import logging

import azure.functions as func

from shared.db_pymssql import AzureSQLDB
from shared.passwords import hash_password
from shared.responses import error, json_response, preflight, server_error


def main(req: func.HttpRequest) -> func.HttpResponse:
    if req.method == "OPTIONS":
        return preflight()
    if req.method != "POST":
        return error("Method not allowed", 405)

    try:
        body = req.get_json()
    except ValueError:
        return error("Invalid JSON body", 400)

    username = (body.get("username") or "").strip()
    password = body.get("password") or ""
    first_name = body.get("firstName", "")
    last_name = body.get("lastName", "")
    email = body.get("email", "")

    if not username or not password:
        return error("Username and password are required", 400)
    if len(username) < 3:
        return error("Username must be at least 3 characters", 400)
    if len(password) < 6:
        return error("Password must be at least 6 characters", 400)

    # Never log the request body: it contains the password.
    logging.info("Registration attempt for user '%s'", username)

    try:
        db = AzureSQLDB()
        if db.fetch_all("SELECT Username FROM Climbers WHERE Username = %s", (username,)):
            return error("Username already exists", 409)

        db.execute(
            "INSERT INTO Climbers (Username, Pass, FirstName, LastName, Email, Access) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (username, hash_password(password), first_name, last_name, email, "Regular"),
        )
        return json_response({"message": "User registered successfully"}, 201)
    except Exception:
        return server_error("Error registering user")
