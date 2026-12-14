"""Prüfung ohne Tool-Ausführung oder stillschweigende Argumentänderung."""
import json
import math
import re
from jsonschema import Draft202012Validator, exceptions
from referencing.exceptions import Unresolvable


class BridgeError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("Doppelter JSON-Schlüssel")
        result[key] = value
    return result


def _constant(value):
    raise ValueError("Ungültige JSON-Zahl")


def _float(value):
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("Ungültige JSON-Zahl")
    return result


def strict_json(value):
    return json.loads(value, object_pairs_hook=_pairs, parse_constant=_constant, parse_float=_float)


def _local_refs(node):
    if isinstance(node, dict):
        for key, value in node.items():
            if key in ("$ref", "$dynamicRef") and (
                not isinstance(value, str) or not value.startswith("#")
            ):
                raise BridgeError("Externe Schema-Referenzen sind nicht erlaubt.")
            if key in ("$id", "$schema", "$anchor", "$dynamicAnchor"):
                raise BridgeError("Schema-Identifikatoren und Dialektwechsel werden nicht unterstützt.")
            _local_refs(value)
    elif isinstance(node, list):
        for item in node:
            _local_refs(item)


def prepare(request):
    if not isinstance(request, dict):
        raise BridgeError("Die Anfrage muss ein JSON-Objekt sein.")
    if type(request.get("stream", False)) is not bool:
        raise BridgeError("stream muss ein boolescher Wert sein.")
    options = request.get("stream_options", {})
    if not isinstance(options, dict) or set(options) - {"include_usage"} or type(options.get("include_usage", False)) is not bool:
        raise BridgeError("Ungültige Streaming-Optionen.")
    if "stream_options" in request and not request.get("stream"):
        raise BridgeError("stream_options erfordert stream=true.")
    if type(request.get("n", 1)) is not int or request.get("n", 1) != 1:
        raise BridgeError("Nur n=1 wird unterstützt.")
    if "parallel_tool_calls" in request and not isinstance(request["parallel_tool_calls"], bool):
        raise BridgeError("parallel_tool_calls muss ein boolescher Wert sein.")
    if not isinstance(request.get("model"), str) or not request["model"].strip():
        raise BridgeError("Ein Modellname ist erforderlich.")
    messages = request.get("messages")
    if not isinstance(messages, list) or not messages or not all(isinstance(m, dict) for m in messages):
        raise BridgeError("messages muss eine nichtleere Liste von Objekten sein.")
    if "functions" in request or "function_call" in request:
        raise BridgeError("Die veraltete functions-Schnittstelle wird nicht unterstützt.")
    tools = request.get("tools", [])
    if not isinstance(tools, list):
        raise BridgeError("tools muss eine Liste sein.")
    validators = {}
    for tool in tools:
        if not isinstance(tool, dict) or tool.get("type") != "function" or not isinstance(tool.get("function"), dict):
            raise BridgeError("Nur Funktions-Tools werden unterstützt.")
        func = tool["function"]
        name = func.get("name")
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", name) or name in validators:
            raise BridgeError("Ungültiger oder doppelter Tool-Name.")
        schema = func.get("parameters", {"type": "object", "additionalProperties": False})
        if not isinstance(schema, dict):
            raise BridgeError("Tool-Parameter müssen ein JSON-Schema-Objekt sein.")
        _local_refs(schema)
        try:
            Draft202012Validator.check_schema(schema)
        except exceptions.SchemaError as e:
            raise BridgeError("Ungültiges Tool-Parameterschema.") from e
        validators[name] = Draft202012Validator(schema)
    choice = request.get("tool_choice", "auto" if validators else "none")
    if isinstance(choice, str):
        if choice not in ("auto", "none", "required") or (choice == "required" and not validators):
            raise BridgeError("Ungültige Tool-Auswahl.")
    elif isinstance(choice, dict):
        f = choice.get("function")
        if choice.get("type") != "function" or not isinstance(f, dict) or not isinstance(f.get("name"), str) or f["name"] not in validators:
            raise BridgeError("Das ausgewählte Tool ist nicht definiert.")
    else:
        raise BridgeError("Ungültige Tool-Auswahl.")
    return validators, choice


def validate_response(response, validators, choice, parallel=True):
    if not isinstance(response, dict):
        return "Ungültiges Antwortformat"
    choices = response.get("choices")
    if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict):
        return "Genau eine Antwort erwartet"
    entry = choices[0]
    message = entry.get("message")
    if not isinstance(message, dict) or message.get("role") != "assistant":
        return "Ungültige Assistentenantwort"
    if message.get("function_call") is not None:
        return "Veralteter Funktionsaufruf"
    if entry.get("finish_reason") == "length":
        return "Antwort unvollständig"
    calls = message.get("tool_calls")
    if calls is None:
        calls = []
    if not isinstance(calls, list):
        return "Ungültiges Tool-Aufrufformat"
    if choice == "none" and calls:
        return "Tool-Aufrufe sind nicht erlaubt"
    if (choice == "required" or isinstance(choice, dict)) and not calls:
        return "Ein Tool-Aufruf ist erforderlich"
    if not parallel and len(calls) > 1:
        return "Parallele Tool-Aufrufe sind nicht erlaubt"
    ids = set()
    for call in calls:
        if not isinstance(call, dict) or call.get("type") != "function":
            return "Ungültiger Aufruftyp"
        cid = call.get("id")
        if not isinstance(cid, str) or not cid.strip() or cid in ids:
            return "Fehlende oder doppelte Aufruf-ID"
        ids.add(cid)
        func = call.get("function")
        if not isinstance(func, dict):
            return "Funktionsobjekt fehlt"
        name = func.get("name")
        if not isinstance(name, str) or name not in validators:
            return "Unbekannter Tool-Name"
        if isinstance(choice, dict) and name != choice["function"]["name"]:
            return "Falsches Tool ausgewählt"
        args = func.get("arguments")
        if not isinstance(args, str):
            return "Argumente müssen als JSON-Zeichenkette vorliegen"
        try:
            parsed = strict_json(args)
            if not isinstance(parsed, dict):
                return "Argumente müssen ein JSON-Objekt sein"
            if not validators[name].is_valid(parsed):
                return "Argumente entsprechen nicht dem Tool-Schema"
        except (ValueError, RecursionError, Unresolvable):
            return "Argumente oder Schema-Referenz ungültig"
    if (entry.get("finish_reason") == "tool_calls") != bool(calls):
        return "Abschlussgrund passt nicht zu den Tool-Aufrufen"
    return None


def complete(request, upstream, retries=1):
    validators, choice = prepare(request)
    original = dict(request)
    original.pop("stream_options", None)
    if original.get("stream"):
        original["stream"] = False
    attempt = original
    for index in range(retries + 1):
        response = upstream(attempt)
        error = validate_response(response, validators, choice, request.get("parallel_tool_calls", True))
        if error is None:
            return response, index
        if index < retries:
            attempt = {**original, "messages": list(original["messages"])}
            attempt["messages"].append({"role": "user", "content": (
                "Technischer Wiederholungsversuch: Die vorige Ausgabe war ungültig (" + error + "). "
                "Bearbeite die ursprüngliche Anfrage erneut. Verwende ausschließlich die bereitgestellten "
                "Tool-Definitionen, eindeutige Aufruf-IDs und gültige JSON-Argumente. Beachte tool_choice. "
                "Erfinde keine Tool-Namen oder Argumentwerte."
            )})
    raise BridgeError("Modellantwort nach Validierung verworfen: " + error + ".", 502)
