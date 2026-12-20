# EventHub

A backend API for a simple event ticketing platform, built with Django and Django REST Framework.
Users can browse events, reserve seats and cancel reservations.

## How to run

```bash
git clone https://github.com/aman99dex/eventhub.git
cd eventhub
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

The API is now at `http://127.0.0.1:8000/api/`. Open that address in a browser to use DRF's built-in browsable API.

Run the tests with:

```bash
python manage.py test events
```

A Postman collection with every request is in `EventHub.postman_collection.json` (Postman → Import).

## Endpoints

### Events

| Method | URL | What it does |
|---|---|---|
| GET | `/api/events/` | List all events, ordered by date |
| GET | `/api/events/?status=upcoming` | Only events with that status (`upcoming`, `ongoing`, `completed`, `cancelled`) |
| GET | `/api/events/?venue=bangalore` | Only events whose venue contains the text (case-insensitive) |
| POST | `/api/events/` | Create an event. `available_seats` cannot exceed `total_seats` |
| GET | `/api/events/{id}/` | One event, including `reservations_count` (confirmed reservations) |
| PUT / PATCH | `/api/events/{id}/` | Update an event (full or partial) |
| DELETE | `/api/events/{id}/` | Delete an event and its reservations |

### Reservations

| Method | URL | What it does |
|---|---|---|
| GET | `/api/reservations/` | List all reservations, newest first |
| GET | `/api/reservations/?event_id=1` | Only reservations for that event |
| POST | `/api/reservations/` | Reserve seats. Takes them off the event's `available_seats`. Returns 400 if there aren't enough seats, the event isn't `upcoming`/`ongoing`, or `seats_reserved` < 1 |
| GET | `/api/reservations/{id}/` | One reservation |
| POST | `/api/reservations/{id}/cancel/` | Cancel a reservation and give its seats back to the event. Returns 400 if it is already cancelled |

Every request is logged to the terminal by `events/middleware.py`, for example `POST /api/reservations/ - 201 - 0.01s`.

### Sample: reserve seats

`POST /api/reservations/`

```json
{
  "event": 1,
  "attendee_name": "Priya Sharma",
  "attendee_email": "priya@example.com",
  "seats_reserved": 2
}
```

201 Created returns the reservation with `"status": "confirmed"`. Asking for more seats than are left returns 400:

```json
{ "non_field_errors": ["Only 1 seat(s) available."] }
```

## Screenshots

Taken in DRF's browsable API (open `http://127.0.0.1:8000/api/` in a browser) against an event with 3 seats.

**Successful reservation: 201 Created** (2 of 3 seats)

![201 Created](screenshots/1-reservation-201.png)

**Overbooking: 400 Bad Request** (asking for 2 when 1 is left)

![400 Bad Request](screenshots/2-overbooking-400.png)

**Cancellation: 200 OK**, status is now `cancelled`

![Cancelled](screenshots/3-cancel-200.png)

**Seats restored**: the event is back to 3 available seats

![Seats restored](screenshots/4-seats-restored.png)

## Design decisions

**1. Seats are taken with one conditional database update, inside `transaction.atomic()`.**
The serializer's `validate()` checks that enough seats are left, but two people can pass that check
at the same moment for the last seat. So `create()` does not do `event.available_seats -= n; event.save()`.
It runs a single SQL statement that subtracts the seats *only if they are still available*:

```python
Event.objects.filter(pk=event.pk, available_seats__gte=seats) \
     .update(available_seats=F('available_seats') - seats)
```

The database runs that statement as one step, so only one of the two requests can win. The loser
gets the same 400 "Only N seat(s) available" error. Taking the seats and creating the reservation sit in
one `transaction.atomic()` block, so either both happen or neither does. Cancelling works the same
way: the status only flips from `confirmed` to `cancelled` once, so a double click cannot return the
seats twice.

**2. Reservations cannot be edited or deleted. They can only be cancelled.**
`ReservationViewSet` allows only GET and POST. A PUT/PATCH could change `seats_reserved`, and a
DELETE would remove a reservation, without the seats going back to the event. Then
`available_seats` would be wrong. The `cancel` action is the one safe way to end a reservation.

## Project structure

```
eventhub/
├── manage.py
├── eventhub/            project settings and root URLs
│   ├── settings.py
│   └── urls.py
├── events/              the app
│   ├── models.py        Event, Reservation
│   ├── serializers.py   validation + seat deduction
│   ├── views.py         ViewSets, filtering, cancel action
│   ├── urls.py          DefaultRouter
│   ├── middleware.py    RequestLoggingMiddleware
│   ├── tests.py         API tests for the checklist
│   └── migrations/
└── requirements.txt
```
