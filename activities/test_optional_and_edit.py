from datetime import datetime, time, timezone

import pytest
from django.urls import reverse

from activities.models import Activity, ActivityResponse
from activities.services import (
    InvalidActivity,
    NotAllowed,
    create_activity,
    respond,
    update_activity,
)
from groups.services import create_group, join_group
from notifications.models import Notification
from scheduler.models import ScheduledEvent, ScheduledParticipant

NOW = datetime(2030, 1, 1, tzinfo=timezone.utc)


@pytest.fixture
def group(alice, bob):
    g = create_group("Draugi", alice)  # alice is the administrator
    join_group(bob, g.invite_code)
    return g


def make(group, user, **overrides):
    params = {"title": "Boulings", "description": "", "duration_min": 120, "now": NOW}
    params.update(overrides)
    return create_activity(group, user, **params)


def test_minimum_is_optional(group, alice):
    assert make(group, alice).min_participants is None


@pytest.mark.parametrize("duration", [45, 31, 90 + 1])
def test_duration_must_be_a_multiple_of_half_an_hour(group, alice, duration):
    with pytest.raises(InvalidActivity):
        make(group, alice, duration_min=duration)


def test_window_needs_both_times(group, alice):
    with pytest.raises(InvalidActivity):
        make(group, alice, window_start=time(14))


def test_window_start_and_end_must_differ(group, alice):
    with pytest.raises(InvalidActivity):
        make(group, alice, window_start=time(14), window_end=time(14))


def test_window_must_use_half_hour_precision(group, alice):
    with pytest.raises(InvalidActivity):
        make(group, alice, window_start=time(14, 15), window_end=time(17))


def test_duration_must_fit_into_the_window(group, alice):
    with pytest.raises(InvalidActivity):
        make(group, alice, duration_min=240, window_start=time(14), window_end=time(16))


def test_window_may_cross_midnight(group, alice):
    activity = make(group, alice, window_start=time(22), window_end=time(2))
    assert (activity.window_start, activity.window_end) == (time(22), time(2))


def test_deadline_is_rounded_down_to_half_an_hour(group, alice):
    deadline = datetime(2030, 1, 20, 18, 20, tzinfo=timezone.utc)
    activity = make(group, alice, deadline=deadline)
    assert activity.deadline == datetime(2030, 1, 20, 18, 0, tzinfo=timezone.utc)


def test_organizer_cannot_opt_out(group, alice):
    activity = make(group, alice)
    with pytest.raises(NotAllowed):
        respond(activity, alice, False)
    assert ActivityResponse.objects.get(activity=activity, user=alice).interested


def test_other_members_can_opt_out(group, alice, bob):
    activity = make(group, alice)
    respond(activity, bob, True)
    respond(activity, bob, False)
    assert not ActivityResponse.objects.get(activity=activity, user=bob).interested


def test_organizer_can_edit(group, alice):
    activity = make(group, alice)
    update_activity(activity, alice, "Jauns", "apraksts", 90, now=NOW)
    activity.refresh_from_db()
    assert (activity.title, activity.description, activity.duration_min) == ("Jauns", "apraksts", 90)


def test_group_admin_can_edit_someone_elses_activity(group, alice, bob):
    activity = make(group, bob)
    update_activity(activity, alice, "Labots", "", 120, now=NOW)
    activity.refresh_from_db()
    assert activity.title == "Labots"


def test_regular_member_cannot_edit_others_activity(group, alice, bob):
    activity = make(group, alice)
    with pytest.raises(NotAllowed):
        update_activity(activity, bob, "Labots", "", 120, now=NOW)


def test_changing_a_scheduling_parameter_drops_the_event(group, alice, bob):
    activity = make(group, alice)
    event = ScheduledEvent.objects.create(
        activity=activity,
        start_at=datetime(2030, 1, 10, 9, tzinfo=timezone.utc),
        end_at=datetime(2030, 1, 10, 11, tzinfo=timezone.utc),
    )
    ScheduledParticipant.objects.create(event=event, user=bob)
    activity.status = Activity.Status.SCHEDULED
    activity.save()

    update_activity(activity, alice, "Boulings", "", 60, now=NOW)

    activity.refresh_from_db()
    assert activity.status == Activity.Status.PROPOSED
    assert not ScheduledEvent.objects.filter(activity=activity).exists()
    assert Notification.objects.filter(user=bob, message__contains="parametri").count() == 1


def test_changing_only_the_title_keeps_the_event(group, alice):
    activity = make(group, alice)
    ScheduledEvent.objects.create(
        activity=activity,
        start_at=datetime(2030, 1, 10, 9, tzinfo=timezone.utc),
        end_at=datetime(2030, 1, 10, 11, tzinfo=timezone.utc),
    )
    update_activity(activity, alice, "Cits nosaukums", "", 120, now=NOW)
    assert ScheduledEvent.objects.filter(activity=activity).exists()


EDIT_DATA = {
    "title": "Jauns",
    "description": "",
    "duration_min": "90",
    "min_participants": "",
    "deadline": "",
    "window_start": "",
    "window_end": "",
}


def test_edit_view_updates_the_activity(client, group, alice):
    activity = make(group, alice)
    client.force_login(alice)
    response = client.post(reverse("activities:edit", kwargs={"pk": activity.pk}), EDIT_DATA)
    assert response.status_code == 302
    activity.refresh_from_db()
    assert (activity.title, activity.duration_min, activity.min_participants) == ("Jauns", 90, None)


def test_edit_view_forbidden_for_regular_member(client, group, alice, bob):
    activity = make(group, alice)
    client.force_login(bob)
    response = client.post(reverse("activities:edit", kwargs={"pk": activity.pk}), EDIT_DATA)
    assert response.status_code == 403


def test_edit_view_not_found_for_non_member(client, group, alice, carol):
    activity = make(group, alice)
    client.force_login(carol)
    response = client.get(reverse("activities:edit", kwargs={"pk": activity.pk}))
    assert response.status_code == 404


def test_edit_page_shows_current_values(client, group, alice):
    activity = make(group, alice, title="Slēpošana")
    client.force_login(alice)
    html = client.get(reverse("activities:edit", kwargs={"pk": activity.pk})).content.decode()
    assert "Slēpošana" in html


def test_create_view_accepts_the_daily_window(client, group, alice):
    client.force_login(alice)
    response = client.post(
        reverse("activities:create", kwargs={"group_pk": group.pk}),
        {
            "title": "Kafija",
            "description": "",
            "duration_min": "60",
            "min_participants": "",
            "deadline": "",
            "window_start": "14:00",
            "window_end": "17:00",
        },
    )
    assert response.status_code == 302
    activity = Activity.objects.get(title="Kafija")
    assert (activity.window_start, activity.window_end) == (time(14), time(17))
    assert activity.min_participants is None


def test_view_rejects_half_a_window(client, group, alice):
    client.force_login(alice)
    response = client.post(
        reverse("activities:create", kwargs={"group_pk": group.pk}),
        {"title": "Kafija", "description": "", "duration_min": "60", "window_start": "14:00"},
    )
    assert response.status_code == 200
    assert Activity.objects.count() == 0


def test_organizer_cannot_opt_out_through_the_view(client, group, alice):
    activity = make(group, alice)
    client.force_login(alice)
    response = client.post(
        reverse("activities:respond", kwargs={"pk": activity.pk}), {"interested": "0"}
    )
    assert response.status_code == 302
    assert ActivityResponse.objects.get(activity=activity, user=alice).interested