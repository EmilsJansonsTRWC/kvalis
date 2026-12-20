from datetime import datetime, time, timezone

import pytest
from django.urls import reverse

from availability.models import AvailabilitySlot, RecurringAvailability
from availability.services import add_rule

UTC = timezone.utc
WEEK = "2035-01-08"  # a Monday in the future


def states(response):
    return {(c["day"], c["row"]): c["state"] for r in response.context["rows"] for c in r["cells"]}


@pytest.mark.parametrize("name", ["availability:list", "availability:week", "availability:weekly"])
def test_pages_require_login(client, name):
    assert client.get(reverse(name)).status_code == 302


def test_week_page_shows_painted_cells(client, alice):
    AvailabilitySlot.objects.create(
        user=alice,
        start_at=datetime(2035, 1, 8, 16, tzinfo=UTC),  # 18:00 in Riga
        end_at=datetime(2035, 1, 8, 17, tzinfo=UTC),
    )
    client.force_login(alice)
    response = client.get(reverse("availability:week"), {"week": WEEK})
    cell_states = states(response)
    assert cell_states[(0, 36)] == "on" and cell_states[(0, 37)] == "on"
    assert cell_states[(0, 38)] == "off"


def test_cells_from_weekly_rules_are_locked(client, alice):
    add_rule(alice, 1, time(18), time(20))
    client.force_login(alice)
    cell_states = states(client.get(reverse("availability:week"), {"week": WEEK}))
    assert cell_states[(1, 36)] == "locked" and cell_states[(0, 36)] == "off"


def test_past_weeks_cannot_be_edited(client, alice):
    client.force_login(alice)
    cell_states = states(client.get(reverse("availability:week"), {"week": "2020-01-06"}))
    assert set(cell_states.values()) == {"past"}


def test_week_page_ignores_an_invalid_week_parameter(client, alice):
    client.force_login(alice)
    assert client.get(reverse("availability:week"), {"week": "abc"}).status_code == 200


def test_saving_a_painted_week(client, alice):
    client.force_login(alice)
    response = client.post(
        reverse("availability:week"), {"week": WEEK, "cells": "0:36,0:37", "repeat": "0"}
    )
    assert response.status_code == 302
    slot = AvailabilitySlot.objects.get(user=alice)
    assert slot.start_at == datetime(2035, 1, 8, 16, tzinfo=UTC)
    assert slot.end_at == datetime(2035, 1, 8, 17, tzinfo=UTC)


def test_saving_with_repeat_copies_to_following_weeks(client, alice):
    client.force_login(alice)
    client.post(reverse("availability:week"), {"week": WEEK, "cells": "0:36", "repeat": "2"})
    assert AvailabilitySlot.objects.filter(user=alice).count() == 3


def test_invalid_repeat_is_treated_as_zero(client, alice):
    client.force_login(alice)
    client.post(reverse("availability:week"), {"week": WEEK, "cells": "0:36", "repeat": "abc"})
    assert AvailabilitySlot.objects.filter(user=alice).count() == 1


def test_repeat_is_limited(client, alice):
    client.force_login(alice)
    client.post(reverse("availability:week"), {"week": WEEK, "cells": "0:36", "repeat": "999"})
    assert AvailabilitySlot.objects.filter(user=alice).count() == 13  # the week + 12 more


def test_saving_garbage_cells_is_harmless(client, alice):
    client.force_login(alice)
    response = client.post(reverse("availability:week"), {"week": WEEK, "cells": "x,99:99,"})
    assert response.status_code == 302
    assert AvailabilitySlot.objects.count() == 0


def test_typical_week_is_saved_as_rules(client, alice):
    client.force_login(alice)
    response = client.post(reverse("availability:weekly"), {"cells": "1:36,1:37,1:38,1:39"})
    assert response.status_code == 302
    rule = RecurringAvailability.objects.get(user=alice)
    assert (rule.weekday, rule.start_time, rule.end_time) == (1, time(18), time(20))


def test_typical_week_page_shows_saved_rules(client, alice):
    add_rule(alice, 1, time(18), time(19))
    client.force_login(alice)
    cell_states = states(client.get(reverse("availability:weekly")))
    assert cell_states[(1, 36)] == "on" and cell_states[(1, 37)] == "on"
    assert cell_states[(1, 38)] == "off"


def test_empty_typical_week_clears_the_rules(client, alice):
    add_rule(alice, 1, time(18), time(19))
    client.force_login(alice)
    client.post(reverse("availability:weekly"), {"cells": ""})
    assert RecurringAvailability.objects.filter(user=alice).count() == 0