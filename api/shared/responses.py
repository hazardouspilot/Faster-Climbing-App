"""Shared HTTP response helpers (JSON + CORS) for all functions."""

import json
import logging
import os

import azure.functions as func

ALLOWED_ORIGIN = os.environ.get("ALLOWED_ORIGIN", "*")

CORS_HEADERS = {
    "Access-Control-Allow-Origin": ALLOWED_ORIGIN,
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type, Authorization",
}

GENERIC_ERROR = "Something went wrong on the server. Please try again."


def json_response(body, status: int = 200) -> func.HttpResponse:
    # default=str serialises date/time/Decimal values from SQL as strings
    return func.HttpResponse(
        json.dumps(body, default=str),
        status_code=status,
        mimetype="application/json",
        headers=CORS_HEADERS,
    )


def preflight() -> func.HttpResponse:
    return func.HttpResponse("", status_code=200, headers=CORS_HEADERS)


def error(message: str, status: int) -> func.HttpResponse:
    return json_response({"error": message}, status)


def unauthorized() -> func.HttpResponse:
    return error("Please log in again.", 401)


def server_error(context: str) -> func.HttpResponse:
    """Log the full exception server-side; return a generic message to the client."""
    logging.exception(context)
    return error(GENERIC_ERROR, 500)
