from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from modules.artists.models import Artist
from modules.releases.models import Release
from modules.workspaces.models import WorkspaceMembership
from modules.workspaces.services import create_workspace
from .models import Expense

# Create your tests here.
User = get_user_model()
Role = WorkspaceMembership.Role


class ExpenseTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("owner", "o@x.com", "pass12345")
        self.mgr = User.objects.create_user("mgr", "m@x.com", "pass12345")
        self.acc = User.objects.create_user("acc", "a@x.com", "pass12345")
        self.other = User.objects.create_user("other", "x@x.com", "pass12345")
        self.ws = create_workspace(user=self.owner, name="Demo Workspace")
        WorkspaceMembership.objects.create(workspace=self.ws, user=self.mgr, role=Role.MANAGER)
        WorkspaceMembership.objects.create(workspace=self.ws, user=self.acc, role=Role.ACCOUNTANT)
        self.artist = Artist.objects.create(workspace=self.ws, name="Sushant")
        self.release = Release.objects.create(workspace=self.ws, artist=self.artist, title="Maya", release_type="single")
        self.kw = {"slug": self.ws.slug}
        self.data = {
            "category": "mixing", "description": "Mixing fee", "release": self.release.pk,
            "payee": "Studio X", "amount": "15000.00", "expense_date": date.today().isoformat(),
        }

    def test_manager_can_add_expense(self):
        self.client.force_login(self.mgr)
        r = self.client.post(reverse("expense_create", kwargs=self.kw), self.data)
        self.assertEqual(r.status_code, 302)
        self.assertEqual(Expense.objects.get().created_by, self.mgr)

    def test_accountant_can_view_but_not_add(self):
        self.client.force_login(self.acc)
        self.assertEqual(self.client.get(reverse("expense_list", kwargs=self.kw)).status_code, 200)
        self.assertEqual(self.client.post(reverse("expense_create", kwargs=self.kw), self.data).status_code, 403)

    def test_manager_cannot_delete_but_owner_can(self):
        e = Expense.objects.create(workspace=self.ws, category="mixing", description="x",
                                   amount="100", expense_date=date.today())
        url = reverse("expense_delete", kwargs={**self.kw, "pk": e.pk})
        self.client.force_login(self.mgr)
        self.assertEqual(self.client.post(url).status_code, 403)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post(url).status_code, 302)
        self.assertFalse(Expense.objects.filter(pk=e.pk).exists())

    def test_zero_or_negative_amount_rejected(self):
        self.client.force_login(self.owner)
        for bad in ("0", "-50"):
            r = self.client.post(reverse("expense_create", kwargs=self.kw), {**self.data, "amount": bad})
            self.assertEqual(r.status_code, 200)
        self.assertEqual(Expense.objects.count(), 0)

    def test_future_date_rejected(self):
        self.client.force_login(self.owner)
        future = (date.today() + timedelta(days=3)).isoformat()
        r = self.client.post(reverse("expense_create", kwargs=self.kw), {**self.data, "expense_date": future})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Expense.objects.count(), 0)

    def test_cannot_link_release_from_another_workspace(self):
        ws2 = create_workspace(user=self.other, name="Other")
        a2 = Artist.objects.create(workspace=ws2, name="Foreign")
        foreign = Release.objects.create(workspace=ws2, artist=a2, title="F", release_type="single")
        self.client.force_login(self.owner)
        r = self.client.post(reverse("expense_create", kwargs=self.kw), {**self.data, "release": foreign.pk})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Expense.objects.count(), 0)

    def test_non_member_gets_404(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse("expense_list", kwargs=self.kw)).status_code, 404)

    def test_dashboard_total_expenses(self):
        Expense.objects.create(workspace=self.ws, category="mixing", description="a", amount="15000", expense_date=date.today())
        Expense.objects.create(workspace=self.ws, category="mastering", description="b", amount="15000", expense_date=date.today())
        self.client.force_login(self.owner)
        r = self.client.get(reverse("workspace_dashboard", kwargs=self.kw))
        self.assertEqual(r.context["total_expenses"], 30000)

    def test_release_with_expenses_cannot_be_deleted(self):
        from modules.releases.services import ReleaseError, delete_release
        Expense.objects.create(workspace=self.ws, release=self.release, category="mixing",
                               description="a", amount="100", expense_date=date.today())
        with self.assertRaises(ReleaseError):
            delete_release(release=self.release)