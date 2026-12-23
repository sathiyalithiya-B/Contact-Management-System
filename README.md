# ContactHub

A contact management application with a Python REST API and persistent JSON storage.

## Run

From the project directory, start the backend:

```powershell
python server.py
# If "python" is not recognized, use: py server.py
```

Keep that terminal open, then open `http://127.0.0.1:8000` in a browser. Do not open `index.html` directly or use Live Server; contacts are saved by the Python backend.

## API

- `GET /api/contacts` - list contacts
- `GET /api/contacts/:id` - get one contact
- `POST /api/contacts` - create a contact
- `PUT /api/contacts/:id` - update a contact
- `DELETE /api/contacts/:id` - delete a contact
- `DELETE /api/contacts` - clear all contacts

Contacts are stored in `contacts.json` in the project directory.
