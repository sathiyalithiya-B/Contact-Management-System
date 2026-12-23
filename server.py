import json
import mimetypes
import os
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse


BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "contacts.json"
ALLOWED_CATEGORIES = {"Personal", "Work", "Family", "Other"}
lock = threading.Lock()


def load_contacts():
    if not DATA_FILE.exists():
        return []
    try:
        with DATA_FILE.open("r", encoding="utf-8") as file:
            contacts = json.load(file)
        return contacts if isinstance(contacts, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def save_contacts(contacts):
    temp_file = DATA_FILE.with_suffix(".json.tmp")
    with temp_file.open("w", encoding="utf-8") as file:
        json.dump(contacts, file, ensure_ascii=False, indent=2)
    os.replace(temp_file, DATA_FILE)


def validate_contact(payload, require_all=True):
    if not isinstance(payload, dict):
        return None, "Invalid JSON body."

    name = payload.get("name")
    phone = payload.get("phone")
    category = payload.get("category", "Personal")

    if require_all:
        if not isinstance(name, str) or not name.strip():
            return None, "Name is required."
        if not isinstance(phone, str) or not phone.strip():
            return None, "Phone number is required."
    else:
        if "name" in payload and (not isinstance(payload["name"], str) or not payload["name"].strip()):
            return None, "Name cannot be empty."
        if "phone" in payload and (not isinstance(payload["phone"], str) or not payload["phone"].strip()):
            return None, "Phone number cannot be empty."

    if "name" in payload:
        name = payload["name"].strip()
        if len(name) > 70:
            return None, "Name must be 70 characters or fewer."
    if "phone" in payload:
        phone = payload["phone"].strip()
        digits = "".join(character for character in phone if character.isdigit())
        if len(digits) < 7 or len(digits) > 15:
            return None, "Phone number must contain 7 to 15 digits."
        if any(character not in "+0123456789 ()-" for character in phone):
            return None, "Phone number contains invalid characters."
    if "category" in payload:
        category = payload["category"]
        if category not in ALLOWED_CATEGORIES:
            return None, "Category must be Personal, Work, Family, or Other."

    existing = payload
    return {
        "name": name if isinstance(name, str) else existing.get("name"),
        "phone": phone if isinstance(phone, str) else existing.get("phone"),
        "category": category if isinstance(category, str) else "Personal",
    }, None


class ContactHandler(BaseHTTPRequestHandler):
    server_version = "ContactHub/1.0"

    def send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(body)

    def read_json(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return None, "Invalid Content-Length."
        if length <= 0 or length > 1_000_000:
            return None, "Request body is too large or empty."
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None, "Invalid JSON body."
        return payload, None

    def do_OPTIONS(self):
        self.send_json(204, {})

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/contacts":
            params = parse_qs(parsed.query)
            query = params.get("search", [""])[0].strip().lower()
            category = params.get("category", ["All"])[0]
            with lock:
                contacts = load_contacts()
            filtered = [
                contact for contact in contacts
                if (not query or query in contact.get("name", "").lower()
                    or query in contact.get("phone", "").lower())
                and (category == "All" or contact.get("category") == category)
            ]
            self.send_json(200, {"contacts": filtered, "count": len(filtered)})
            return

        if parsed.path.startswith("/api/contacts/"):
            contact_id = unquote(parsed.path.split("/")[-1])
            with lock:
                contact = next((item for item in load_contacts() if item["id"] == contact_id), None)
            if contact is None:
                self.send_json(404, {"error": "Contact not found."})
            else:
                self.send_json(200, {"contact": contact})
            return

        self.serve_static(parsed.path)

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path != "/api/contacts":
            self.send_json(404, {"error": "Endpoint not found."})
            return

        payload, error = self.read_json()
        if error:
            self.send_json(400, {"error": error})
            return
        contact, error = validate_contact(payload)
        if error:
            self.send_json(400, {"error": error})
            return

        contact["id"] = str(uuid.uuid4())
        with lock:
            contacts = load_contacts()
            contacts.insert(0, contact)
            save_contacts(contacts)
        self.send_json(201, {"contact": contact})

    def do_PUT(self):
        parsed = urlparse(self.path)
        if not parsed.path.startswith("/api/contacts/"):
            self.send_json(404, {"error": "Endpoint not found."})
            return

        contact_id = unquote(parsed.path.split("/")[-1])
        payload, error = self.read_json()
        if error:
            self.send_json(400, {"error": error})
            return

        with lock:
            contacts = load_contacts()
            index = next((i for i, item in enumerate(contacts) if item["id"] == contact_id), None)
            if index is None:
                self.send_json(404, {"error": "Contact not found."})
                return
            updated, error = validate_contact({**contacts[index], **payload}, True)
            if error:
                self.send_json(400, {"error": error})
                return
            updated["id"] = contact_id
            contacts[index] = updated
            save_contacts(contacts)
        self.send_json(200, {"contact": updated})

    def do_DELETE(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/contacts":
            with lock:
                save_contacts([])
            self.send_json(200, {"message": "All contacts cleared."})
            return

        if parsed.path.startswith("/api/contacts/"):
            contact_id = unquote(parsed.path.split("/")[-1])
            with lock:
                contacts = load_contacts()
                index = next((i for i, item in enumerate(contacts) if item["id"] == contact_id), None)
                if index is None:
                    self.send_json(404, {"error": "Contact not found."})
                    return
                deleted = contacts.pop(index)
                save_contacts(contacts)
            self.send_json(200, {"contact": deleted, "message": "Contact deleted."})
            return

        self.send_json(404, {"error": "Endpoint not found."})

    def serve_static(self, path):
        relative = "index.html" if path in ("", "/") else unquote(path).lstrip("/")
        file_path = (BASE_DIR / relative).resolve()
        try:
            file_path.relative_to(BASE_DIR.resolve())
        except ValueError:
            self.send_json(403, {"error": "Forbidden."})
            return
        if not file_path.is_file():
            self.send_json(404, {"error": "Not found."})
            return
        content_type = mimetypes.guess_type(str(file_path))[0] or "application/octet-stream"
        body = file_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        print(f"[ContactHub] {self.address_string()} - {format % args}")


def run(host="127.0.0.1", port=8000):
    server = ThreadingHTTPServer((host, port), ContactHandler)
    print(f"ContactHub backend running at http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    run()
