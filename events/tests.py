from rest_framework.test import APITestCase

from .models import Event


class EventHubTests(APITestCase):
    def make_event(self, **kw):
        data = {'title': 'PyCon India', 'venue': 'NIMHANS, Bangalore', 'date': '2025-09-20',
                'total_seats': 3, 'available_seats': 3, 'status': 'upcoming'}
        data.update(kw)
        return self.client.post('/api/events/', data, format='json')

    def reserve(self, event_id, seats):
        return self.client.post('/api/reservations/', {
            'event': event_id, 'attendee_name': 'Priya Sharma',
            'attendee_email': 'priya@example.com', 'seats_reserved': seats}, format='json')

    def test_event_create_list_filter(self):
        self.assertEqual(self.make_event().status_code, 201)
        self.make_event(title='Old', venue='Delhi Hall', status='completed')
        self.assertEqual(len(self.client.get('/api/events/').data), 2)
        self.assertEqual(len(self.client.get('/api/events/?status=completed').data), 1)
        self.assertEqual(len(self.client.get('/api/events/?venue=bangalore').data), 1)

    def test_available_cannot_exceed_total(self):
        self.assertEqual(self.make_event(available_seats=10).status_code, 400)
        event_id = self.make_event().data['id']
        r = self.client.patch(f'/api/events/{event_id}/', {'available_seats': 99}, format='json')
        self.assertEqual(r.status_code, 400)

    def test_reserve_overbook_cancel(self):
        event_id = self.make_event().data['id']

        r = self.reserve(event_id, 2)
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data['status'], 'confirmed')
        self.assertEqual(Event.objects.get(pk=event_id).available_seats, 1)

        r = self.reserve(event_id, 2)
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.data['non_field_errors'], ['Only 1 seat(s) available.'])

        self.assertEqual(self.reserve(event_id, 0).status_code, 400)

        res_id = self.client.get(f'/api/reservations/?event_id={event_id}').data[0]['id']
        r = self.client.post(f'/api/reservations/{res_id}/cancel/')
        self.assertEqual(r.data['status'], 'cancelled')
        self.assertEqual(Event.objects.get(pk=event_id).available_seats, 3)

        r = self.client.post(f'/api/reservations/{res_id}/cancel/')
        self.assertEqual(r.status_code, 400)
        self.assertEqual(Event.objects.get(pk=event_id).available_seats, 3)

    def test_cannot_reserve_completed_event(self):
        event_id = self.make_event(status='completed').data['id']
        self.assertEqual(self.reserve(event_id, 1).status_code, 400)

    def test_reservations_count(self):
        event_id = self.make_event().data['id']
        self.reserve(event_id, 1)
        self.assertEqual(self.client.get(f'/api/events/{event_id}/').data['reservations_count'], 1)
