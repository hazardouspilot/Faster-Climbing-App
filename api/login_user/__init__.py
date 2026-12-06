# login_user/__init__.py

import logging

import azure.functions as func

from shared.auth import issue_token
from shared.db_pymssql import AzureSQLDB
from shared.passwords import hash_password, verify_password
from shared.responses import error, json_response, preflight, server_error

INVALID_LOGIN = "Invalid username or password"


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
    if not username or not password:
        return error("Username and password are required", 400)

    # Never log the request body: it contains the password.
    logging.info("Login attempt for user '%s'", username)

    try:
        db = AzureSQLDB()
        rows = db.fetch_all(
            "SELECT Username, Pass, FirstName, LastName, Email, Access FROM Climbers WHERE Username = %s",
            (username,),
        )
        if not rows:
            return error(INVALID_LOGIN, 401)
        user = rows[0]

        ok, needs_rehash = verify_password(password, user["Pass"])
        if not ok:
            return error(INVALID_LOGIN, 401)

        if needs_rehash:
            # Transparently upgrade legacy single-SHA256 hashes to PBKDF2.
            try:
                db.execute(
                    "UPDATE Climbers SET Pass = %s WHERE Username = %s",
                    (hash_password(password), user["Username"]),
                )
                logging.info("Upgraded password hash for user '%s'", user["Username"])
            except Exception:
                logging.exception("Password re-hash failed (login still succeeds)")

        return json_response({
            "message": "Login successful",
            "token": issue_token(user["Username"]),
            "user": {
                "username": user["Username"],
                "firstName": user["FirstName"],
                "lastName": user["LastName"],
                "email": user["Email"],
                "access": user["Access"],
            },
        })
    except Exception:
        return server_error("Error during login")
