"""Create demo users, a group, availability and activities for manual testing."""
from datetime import datetime, time, timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from activities.services import create_activity, respond
from availability.services import InvalidSlot, add_slot
from groups.models import Group
from groups.services import AlreadyMember, create_group, join_group
from scheduler.services import recalculate_group

DEMO_PASSWORD = "demo12345"
DEMO_GROUP = "Demo group"
USER_COUNT = 5


class Command(BaseCommand):
    help = "Create 5 demo users (demo1..demo5), a group with availability and two activities."

    def handle(self, *args, **options):
        User = get_user_model()

        # 1. Users (re-running the command reuses the existing ones)
        users = []
        for number in range(1, USER_COUNT + 1):
            user, created = User.objects.get_or_create(
                username=f"demo{number}", defaults={"email": f"demo{number}@example.com"}
            )
            if created:
                user.set_password(DEMO_PASSWORD)
                user.save()
            users.append(user)

        # 2. Group: demo1 is the administrator, the others join with the code
        group = Group.objects.filter(name=DEMO_GROUP).first()
        if group is None:
            group = create_group(DEMO_GROUP, users[0])
        for user in users[1:]:
            try:
                join_group(user, group.invite_code)
            except AlreadyMember:
                pass

        # 3. Free time for the next week: 4 hours every evening, staggered by user
        tz = timezone.get_current_timezone()
        today = timezone.localdate()
        for index, user in enumerate(users):
            for offset in range(1, 8):
                day = today + timedelta(days=offset)
                start = datetime.combine(day, time(17 + index % 2), tzinfo=tz)
                try:
                    add_slot(user, start, start + timedelta(hours=4))
                except InvalidSlot:
                    pass

        # 4. Two activities (only if the group has none yet)
        if not group.activities.exists():
            bowling = create_activity(group, users[0], "Bowling", "Demo activity", 120, 3)
            for user in users[1:4]:
                respond(bowling, user, True)
            games = create_activity(
                group,
                users[1],
                "Board games",
                "Demo activity",
                180,
                None,  # no minimum: everybody interested has to attend
                window_start=time(18),
                window_end=time(23),
            )
            for user in (users[2], users[4]):
                respond(games, user, True)

        recalculate_group(group)
        self.stdout.write(self.style.SUCCESS(f"Demo data ready. Group invite code: {group.invite_code}"))
        self.stdout.write(f"Log in as demo1..demo{USER_COUNT} with password {DEMO_PASSWORD}")